"""Profile the pinned LoL corpus locally. Stdout contains aggregate measures only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha1, sha256
from io import BufferedReader, BytesIO
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory

import time

import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import stage01_grid_extract as src
from scripts.process_grid_corpus import pinned_catalog
from scripts.stage01_delivery import Deliveries
from rift_oracle.adapters.grid.envelopes import ReaderLimits
from rift_oracle.adapters.grid.hygiene import RosterIdentity, classify_reversal, normalize_nickname


CUTS = (120, 360, 600)
PREP = src.PREFLIGHT / "kr-grid-02-prep"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def envelopes(sid, item, pre):
    """Read the same bounded bytes approved by the WF-076 strict parser."""
    limits = ReaderLimits()
    name = f"lol/events_{sid}_grid.jsonl.zst"
    if name != item["path"] or pre["source_path"] != name or pre["source_commit"] != src.COMMIT:
        raise ValueError("CORPUS_IDENTITY")
    with (src.SOURCE / name).open("rb") as stream:
        packed = stream.read(limits.max_compressed_bytes + 1)
    reader = pre["reader"]
    digest = sha256(packed).hexdigest()
    blob = sha1(f"blob {len(packed)}\0".encode() + packed).hexdigest()
    if (not reader["completed"] or len(packed) != item["bytes"] or len(packed) > limits.max_compressed_bytes
            or blob != item["git_blob_sha"] or digest != pre["sha256"]
            or reader["compressed_sha256"] != "sha256:" + digest):
        raise ValueError("PINNED_BLOB_OR_PREFLIGHT_MISMATCH")
    lines = size = 0
    decoder = zstandard.ZstdDecompressor(max_window_size=limits.max_window_bytes)
    with decoder.stream_reader(BytesIO(packed), read_across_frames=True) as decompressed:
        with BufferedReader(decompressed) as stream:
            while raw := stream.readline(limits.max_line_bytes + 1):
                lines += 1
                size += len(raw)
                if len(raw) > limits.max_line_bytes or size > limits.max_expanded_bytes:
                    raise ValueError("ARCHIVE_LIMIT")
                record = json.loads(raw)
                if str(record.get("seriesId")) != sid:
                    raise ValueError("SERIES_IDENTITY")
                yield lines, sha256(raw).digest(), record
    if size != reader["expanded_bytes"] or lines != reader["lines_seen"]:
        raise ValueError("ARCHIVE_EOF_MISMATCH")


def observe_roster(roster, teams, predraft):
    for team in teams:
        for player in team.get("players", ()):
            roster.observe(team.get("id"), player.get("id"), player.get("name"), predraft=predraft)


def hygiene_counts(roster):
    counts = Counter()
    for team, pid in roster.predraft | roster.in_game:
        counts[roster.reason(team, pid) or "STABLE_ID_BOTH_PHASES"] += 1
    for names in roster.raw_names.values():
        counts["ids_with_trimmed_nickname"] += any(name.strip() != name for name in names)
        normalized = {normalize_nickname(name) for name in names}
        counts["ids_with_multiple_display_names"] += len(normalized - {None}) > 1
    return counts


class PrefixCheck:
    """Independently stop a second consumer at the first physical cutoff crossing."""
    def __init__(self, game_id, teams, seconds):
        from rift_oracle.adapters.grid.macro_extract import MacroExtractor
        self.game_id = game_id
        self.seconds = seconds
        self.full = MacroExtractor(game_id, teams, cutoff_seconds=seconds)
        self.prefix = MacroExtractor(game_id, teams, cutoff_seconds=seconds)
        self.crossed = False

    def observe(self, event, line):
        self.full.observe(event, line)
        for game in (event.get("seriesState") or {}).get("games", ()):
            clock = (game.get("clock") or {}).get("currentSeconds")
            if game.get("id") == self.game_id and type(clock) in (float, int) and clock > self.seconds:
                self.crossed = True
        if not self.crossed:
            self.prefix.observe(event, line)

    def mismatch(self):
        if not self.crossed:
            raise ValueError("PREFIX_BOUNDARY_NOT_OBSERVED")
        return canonical(self.full.snapshot()) != canonical(self.prefix.snapshot())


def scan(job):
    from rift_oracle.adapters.grid.macro_extract import MacroExtractor
    from rift_oracle.adapters.grid.roles import RoleCollector
    sid, item, catalog, spot_check = job
    pre = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
    valid = {s["ordinal"] for s in pre["sessions"] if s["status"] == "VALID_ENDED"
             and pre["status"] in {"COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS"}}
    sessions = {s["start_line"]: s["ordinal"] for s in pre["sessions"]}
    roles = {ordinal: RoleCollector() for ordinal in valid}
    rosters = {ordinal: RosterIdentity() for ordinal in valid}
    windows, probes = defaultdict(dict), defaultdict(list)
    for game in catalog:
        ordinal = int(game["session"])
        if ordinal not in valid or game["session_valid"].lower() != "true":
            continue
        gid = game["game_id"]
        teams = [game["team1_id"], game["team2_id"]]
        windows[ordinal][gid] = MacroExtractor(gid, teams, allow_post_cutoff_witness=True)
        if spot_check and int(game["game_number"]) == 1:
            probes[ordinal].extend(PrefixCheck(gid, teams, cut) for cut in CUTS)
    hygiene = Counter()
    draft_started = set()
    ordinal = None
    latest = None
    for line, raw_digest, envelope in envelopes(sid, item, pre):
        if line in sessions:
            ordinal = sessions[line]
            deliveries = Deliveries()
        if ordinal not in valid:
            continue
        at = datetime.fromisoformat(envelope["occurredAt"])
        if at.utcoffset() is None:
            raise ValueError("MISSING_UTC_OFFSET")
        latest = max(at, latest or at)
        for _, event in deliveries.unique_events(envelope, raw_digest):
            if event is None:
                raise ValueError("SOURCE_DELIVERY_CONFLICT")
            reversal = classify_reversal(event)
            if reversal:
                hygiene["reversals_linked" if reversal.reverted_event_id is not None else "reversals_unlinked"] += 1
            state = event.get("seriesState") or {}
            if event["type"] in ("team-picked-character", "team-banned-character"):
                draft_started.add(ordinal)
            if ordinal not in draft_started:
                observe_roster(rosters[ordinal], state.get("teams", ()), True)
            for game in state.get("games", ()):
                if game.get("started") is not False:
                    observe_roster(rosters[ordinal], game.get("teams", ()), False)
            roles[ordinal].observe(event, at)
            for window in windows[ordinal].values():
                window.observe(event, line)
            for probe in probes[ordinal]:
                probe.observe(event, line)
    counts, private_maps, evidence = Counter(), [], []
    for ordinal, collector in roles.items():
        hygiene.update(hygiene_counts(rosters[ordinal]))
        for key, n in collector.potential_role_fields.items():
            counts["source_role_field_" + key] += n
        for gid, window in windows[ordinal].items():
            summary = macro_counts(window.snapshot())
            counts.update(summary)
            private_maps.append({"session": ordinal, "game_id": gid, "coverage": summary})
            gm = collector.maps.get(gid)
            if gm is not None:
                roster = rosters[ordinal]
                for team_id, players in gm.teams.items():
                    for pid, player in players.items():
                        if pid in roster.quarantined or roster.reason(team_id, pid) == "PLAYER_TEAM_CONFLICT":
                            player.quarantined = True
                gm.compact()
                evidence.append((ordinal, gid, gm))
        for probe in probes[ordinal]:
            counts["prefix_comparisons"] += 1
            counts["prefix_mismatches"] += probe.mismatch()
            earlier = probe.prefix.frame_slice(0, probe.seconds)
            full = windows[ordinal][probe.game_id].frame_slice(0, probe.seconds)
            counts["timeline_comparisons"] += 1
            counts["timeline_mismatches"] += canonical(earlier) != canonical(full)
            counts["prefix_nonempty"] += any(row["players"] or row["npcs"] for row in earlier)
    return (sid, latest, hygiene, counts, private_maps, evidence,
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def macro_counts(snapshot):
    """Each bin is an opportunity for an observation, including empty bins."""
    out = Counter(macro_maps=1)
    for reason in snapshot["reasons"]:
        out["map_reason_" + reason] += 1
    for group, by_team in snapshot["objectives"].items():
        out["objective_" + group + "_team_maps_with_positive_evidence"] += sum(
            value["count"] is not None and value["count"] > 0 for value in by_team.values())
        out["objective_" + group + "_team_maps_monotone_zero"] += sum(
            value["count"] == 0 and value["count_basis"] == "FIRST_FULL_MONOTONE_ZERO" for value in by_team.values())
        out["objective_" + group + "_team_maps_exact_zero"] += sum(
            value["count"] == 0 and value["count_basis"] == "OBSERVED_CUMULATIVE_AT_CUTOFF" for value in by_team.values())
    if snapshot["first_dragon"]["team_id"] is not None:
        out["first_dragon_team_identified"] += 1
    for team, dragon in snapshot["first_dragon_by_team"].items():
        grub = snapshot["objectives"]["VOID_GRUB"][team]
        label = "UNKNOWN" if grub["count"] is None else ("YES" if grub["count"] > 0 else "NO")
        out[f"joint_dragon_{dragon['label']}_grub_{label}"] += 1
        winner = snapshot["first_dragon"]["team_id"]
        first = "UNKNOWN" if winner is None else ("YES" if winner == team else "NO")
        out[f"joint_first_{first}_grub_{label}"] += 1
        out["grub_timestamped_events"] += len(grub["times"])
    out["ward_purchase_events"] += len(snapshot["ward_purchases"])
    out["ultimate_cast_events"] += len(snapshot["ultimate_casts"])
    for frame in snapshot["frames"]:
        if frame["evidence_basis"] != "OBSERVER_SPATIAL_PROXY" or frame["visibility"] != "TEAM_VISION_UNKNOWN":
            raise ValueError("PROXY_BASIS_MISMATCH")
        positions = sum(p["position"] is not None for p in frame["players"])
        out["two_second_bins"] += 1
        out["bins_any_position"] += positions > 0
        out["bins_ten_positions"] += positions == 10
        out["player_position_samples"] += positions
        if positions:
            out["maps_any_position"] = 1
        if any(any(n[k] is not None for k in ("alive", "position", "respawnClock")) for n in frame["npcs"]):
            out["maps_any_npc"] = 1
        for field in ("alive", "respawnClock", "position"):
            out["bins_npc_" + field] += any(n[field] is not None for n in frame["npcs"])
    return out


def strong_majority(votes):
    if not votes:
        return None
    role = max(votes, key=votes.get)
    return role if votes[role] * 2 > sum(votes.values()) else None


def evaluate_roles(maps, held_out):
    from rift_oracle.adapters.grid.roles import RoleObservation, build_priors, label_team, resolve_flex, silver_labels
    stats, history, diagnostics = Counter(), [], []
    cutoffs = []
    chronological_snapshots = {}
    # A release uses the latest timestamp from the completed series session.
    # No slot assignment from the completed team is ever passed to the draft.
    for as_of, sid, ordinal, gid, released_at, gm in sorted(maps, key=lambda m: m[:4]):
        priors = build_priors(history, as_of)
        diag = {"series_id": sid, "session": ordinal, "game_id": gid, "as_of": as_of.isoformat(),
                "released_at": released_at.isoformat(), "labels": [], "pick_status": []}
        cutoffs.append(as_of)
        if not (len(cutoffs) - 1) % 100:
            chronological_snapshots[as_of] = sha256(canonical(priors)).digest()
        if gm.draft_complete:
            stats["ordered_drafts"] += 1
            prefixes = defaultdict(list)
            for pick in gm.draft:
                prefixes[pick.team_id].append((None, pick.champion))
                result = resolve_flex(prefixes[pick.team_id], priors)
                stats["pick_" + result.status] += 1
                diag["pick_status"].append(result.status)
        if gm.completed_at is not None and not gm.invalid:
            stats["completed_maps"] += 1
            for players in gm.teams.values():
                labels = label_team(players, priors=priors, window="120_420")
                labels_0_540 = label_team(players, priors=priors, window="0_540")
                silver = silver_labels(players) if sid in held_out else {}
                for pid, label in labels.items():
                    stats["completed_players"] += 1
                    stats["resolved_roles"] += label.role is not None
                    stats["resolved_roles_window_0_540"] += labels_0_540[pid].role is not None
                    stats[label.basis] += 1
                    stats["provenance_" + label.provenance] += 1
                    champion = players[pid].champion
                    diag["labels"].append([pid, champion, label.role, label.basis])
                    if sid in held_out:
                        stats["held_out_player_maps"] += 1
                        ref = silver[pid].role
                        if ref and label.role:
                            stats["held_out_paired"] += 1
                            stats["held_out_agree"] += label.role == ref
                            stats["paired_" + ref] += 1
                            stats["agree_" + ref] += label.role == ref
                        if ref and labels_0_540[pid].role:
                            stats["held_out_paired_window_0_540"] += 1
                            stats["held_out_agree_window_0_540"] += labels_0_540[pid].role == ref
                        majority = strong_majority(priors["player"].get(pid))
                        if majority and label.role:
                            stats["prior_paired"] += 1
                            stats["prior_agree"] += label.role == majority
                    elif label.role:
                        history.append(RoleObservation(pid, champion, label.role, released_at))
        diagnostics.append(diag)
    # Compare all prior cells with/without future records at real interior cutoffs.
    # Mutate future labels as a second probe. Strict embargo equality is tested separately.
    for as_of in sorted(set(cutoffs))[::max(1, len(set(cutoffs)) // 12)]:
        prefix = [r for r in history if r.completed_at < as_of]
        suffix = [r for r in history if r.completed_at >= as_of]
        if not prefix or not suffix:
            continue
        mutated = [RoleObservation(r.player_id, r.champion, "TOP" if r.role != "TOP" else "JUNGLE",
                                   r.completed_at) for r in suffix]
        expected = canonical(build_priors(prefix, as_of))
        for all_records in (history, prefix + mutated):
            stats["prior_comparisons"] += 1
            stats["prior_mismatches"] += canonical(build_priors(all_records, as_of)) != expected
    for as_of, observed_digest in chronological_snapshots.items():
        stats["chronological_prior_comparisons"] += 1
        stats["chronological_prior_mismatches"] += sha256(canonical(build_priors(history, as_of))).digest() != observed_digest
    final_cut = max(cutoffs + [r.completed_at for r in history]) + timedelta(days=2)
    return stats, diagnostics, {"as_of": final_cut.isoformat(), "counts": build_priors(history, final_cut)}


def save_private(payloads):
    """Publish one complete content-addressed directory and verify every file on readback."""
    if PREP.is_symlink() or PREP.parent.resolve() != PREP.parent:
        raise ValueError("UNEXPECTED_PRIVATE_DESTINATION")
    PREP.mkdir(mode=0o700, exist_ok=True)
    files = {name: canonical(value) + b"\n" for name, value in payloads.items()}
    checks = {name: sha256(data).hexdigest() for name, data in files.items()}
    files["checksums.json"] = canonical(checks) + b"\n"
    digest = sha256(files["checksums.json"]).hexdigest()
    dest = PREP / digest
    if not dest.exists():
        with TemporaryDirectory(dir=PREP) as folder:
            staging = Path(folder) / "receipt"
            staging.mkdir(mode=0o700)
            for name, data in files.items():
                (staging / name).write_bytes(data)
            try:
                staging.rename(dest)
            except OSError:
                if not dest.is_dir():
                    raise
    if dest.is_symlink() or any((dest / name).is_symlink() or (dest / name).read_bytes() != data
                                for name, data in files.items()):
        raise ValueError("PRIVATE_RECEIPT_READBACK_MISMATCH")
    return digest


def repeat_v3():
    """Supply the exact registered document to the original registrar for a read-only comparison."""
    from scripts import stage01_dragon_remediation as study, stage01b_register as v3
    doc = v3.PROTOCOL.read_bytes()
    historical, marker, _ = doc.partition(b"\n## WF-084 analyst clarification after registration\n")
    if not marker or sha256(historical).hexdigest() != "2ccbd914252dabc03cc65fde78191b8ad7d0f0a41d4f139d89c18a734feb119b":
        raise ValueError("HISTORICAL_PROTOCOL_MISMATCH")
    with TemporaryDirectory() as temp:
        protocol = Path(temp) / "registered.md"
        protocol.write_bytes(historical)
        original = v3.PROTOCOL
        v3.PROTOCOL = protocol
        try:
            frame = v3.verify_inputs()
            admitted = {r["series_id"] for g in ("development", "portability") for r in frame[g]}
            admitted.update(frame["comparison_series"])
            parts = src.read(v3.v2.V1 / "registration.json")["parts"]
            protected = set(parts["final"]) | src.REGRESSION | {r["series_id"] for r in frame["provisional"]}
            if admitted & protected or not admitted <= set(parts["train"] + parts["tune"] + parts["cal"]):
                raise ValueError("EARLY_ONLY_FRAME_REQUIRED")
            rows, report = study.compute()
        finally:
            v3.PROTOCOL = original
    report["registration_sha256"] = src.digest(v3.RUN / "registration.json")
    if rows != src.read(v3.RUN / "dragon-early-rows-v3.json") or report != src.read(v3.RUN / "dragon-aggregates-v3.json"):
        raise ValueError("REGISTERED_EARLY_REPLAY_MISMATCH")
    return {"recomputed_rows": len(rows), "row_mismatches": 0, "aggregate_mismatches": 0,
            "development": report["development"], "portability": report["portability"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--save-private", action="store_true")
    parser.add_argument("--repeat-v3", action="store_true", help="Repeat only the registered early dragon comparison.")
    args = parser.parse_args()
    if args.repeat_v3:
        print(json.dumps(repeat_v3(), indent=2, sort_keys=True))
        return
    os.umask(0o077)
    started = time.monotonic()
    sample = src.read(ROOT / "data_sources/grid_starter_sample_v1.json")
    if sample["source_commit"] != src.COMMIT:
        raise ValueError("SAMPLE_SOURCE_IDENTITY")
    tree = pinned_catalog(src.PREFLIGHT / "pinned-github-tree.json", {f["path"]: f for f in sample["files"]})
    schedule = src.schedule()
    games = src.catalog(set(schedule))
    if (len(schedule) != len(tree) or len(schedule) != 745 or sum(map(len, games.values())) != 1741
            or {s["file"] for s in schedule.values()} != set(tree)):
        raise ValueError("CORPUS_DENOMINATORS")
    early = sorted((s for s in schedule if schedule[s]["scheduled_start"][:10] < src.EDGES[1]
                    and s not in src.REGRESSION), key=lambda s: sha256(("wf084:" + s).encode()).digest())
    held_out = set(early[::5])
    selected = set(early[:3])
    jobs = [(sid, tree[row["file"]], games[sid], sid in selected) for sid, row in sorted(schedule.items())]
    hygiene, macro, maps, private = Counter(), Counter(), [], []
    peak_worker = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for n, result in enumerate(pool.map(scan, jobs), 1):
            sid, released, hygiene_counts_, macro_counts_, diagnostics, evidence, rss = result
            peak_worker = max(peak_worker, rss)
            hygiene.update(hygiene_counts_)
            macro.update(macro_counts_)
            private.append({"series_id": sid, "hygiene": hygiene_counts_, "maps": diagnostics})
            for ordinal, gid, gm in evidence:
                as_of = gm.first_draft_at or gm.started_at
                if as_of and released:
                    maps.append((as_of, sid, ordinal, gid, released, gm))
            if n % 100 == 0:
                print(f"Verified {n} archives", file=sys.stderr, flush=True)
    role, role_rows, priors = evaluate_roles(maps, held_out)
    if (macro["prefix_mismatches"] or macro["prefix_comparisons"] != len(selected) * len(CUTS)
            or macro["timeline_mismatches"] or not macro["prefix_nonempty"]
            or role["prior_mismatches"] or role["chronological_prior_mismatches"] or not role["prior_comparisons"]):
        raise ValueError("INVARIANCE_VERIFICATION_FAILED")
    report = {"source_commit": src.COMMIT, "archives": len(tree), "catalog_maps": sum(map(len, games.values())),
              "compressed_bytes": sum(item["bytes"] for item in tree.values()), "hygiene": hygiene, "macro": macro,
              "roles": role, "held_out_series_selected": len(held_out),
              "held_out_series_observed": len({m[1] for m in maps if m[1] in held_out}),
              "workers": args.workers}
    report["implementation_sha256"] = {
        path.name: sha256(path.read_bytes()).hexdigest() for path in [
            Path(__file__), *(ROOT / "backend/rift_oracle/adapters/grid" / (name + ".py")
                             for name in ("roles", "hygiene", "macro_extract", "dragon_window")),
        ]
    }
    if args.save_private:
        report["private_receipt_sha256"] = save_private({"series.json": private, "map-roles.json": role_rows,
                                                         "role-priors.json": priors, "aggregates.json": report})
    rss_unit = 1 if sys.platform == "darwin" else 1024
    report["peak_worker_rss_mib"] = round(peak_worker * rss_unit / 2**20, 1)
    report["parent_peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * rss_unit / 2**20, 1)
    report["runtime_seconds"] = round(time.monotonic() - started, 1)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

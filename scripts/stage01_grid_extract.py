"""Private source projections for KR-GRID-01. Each call reads one allowed series."""
from __future__ import annotations

import csv
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path

from rift_oracle.adapters.grid import GridArchiveReader, acquire

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "stl-hackathon-2026-grid-starter"
PREFLIGHT = SOURCE / "kairon-stage01-v016"
RUN = PREFLIGHT / "kr-grid-01-v1"
PROTOCOL = ROOT / "docs/STAGE01_GRID_PROTOCOL.md"
COMMIT = "af2355877299e99b27e247951415e6fb5a40fc82"
EDGES = ["2025-08-13", "2026-01-24", "2026-02-27"]
PARTS = ["train", "tune", "cal", "final"]
REGRESSION = {"2754338", "2885343", "2953533"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def publish(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())


def timestamp(value):
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        raise ValueError("timezone required")
    return ts.astimezone(UTC).timestamp()


def verified_table(name):
    manifest = read(ROOT / "data_sources/grid_starter_sample_v1.json")
    item = next(row for row in manifest["files"] if row["path"] == name)
    path = SOURCE / name
    if manifest["source_commit"] != COMMIT or acquire.verified_sha256(path, item) != item["sha256"]:
        raise ValueError("metadata identity mismatch")
    return path


def schedule():
    with verified_table("lol/series.csv").open(encoding="utf-8-sig", newline="") as stream:
        return {row["series_id"]: row for row in csv.DictReader(stream)}


def register():
    os.umask(0o077)
    RUN.mkdir(mode=0o700, exist_ok=True)
    parts = {p: [] for p in PARTS}
    for sid, row in schedule().items():
        if sid not in REGRESSION:
            parts[PARTS[sum(timestamp(row["scheduled_start"]) >= timestamp(d + "T00:00:00Z") for d in EDGES)]].append(sid)
    assert sum(map(len, parts.values())) == 742
    reg = {"protocol": digest(PROTOCOL), "parts": parts, "source": COMMIT, "registered": datetime.now(UTC).isoformat()}
    publish(RUN / "registration.json", reg)
    print(reg["protocol"], {k: len(v) for k, v in parts.items()})


def catalog(allowed):
    """Route by the two unquoted leading identity fields before decoding a label."""
    from collections import defaultdict

    by_series = defaultdict(list)
    with verified_table("meta/games.csv").open("rb") as stream:
        header = next(csv.reader([stream.readline().decode("utf-8-sig")]))
        assert header[:2] == ["title", "series_id"]
        for line in stream:
            title, sid, _ = line.split(b",", 2)
            if title == b"lol" and sid.decode() in allowed:
                values = next(csv.reader([line.decode()]))
                if len(values) != len(header):
                    raise ValueError("unexpected catalog record")
                by_series[sid.decode()].append(dict(zip(header, values)))
    return by_series


def new_evidence():
    return {"pos": None, "zero": None, "bad": False, "last_count": None}


def dragon(evidence, seconds, line, count=None, capture=False):
    if type(seconds) not in (int, float) or seconds < 0:
        return
    if type(count) is int and count >= 0:
        if evidence["last_count"] is not None and count < evidence["last_count"]:
            evidence["bad"] = True
        evidence["last_count"] = count
        if count == 0 and 600 <= seconds <= 660:
            evidence["zero"] = evidence["zero"] or (seconds, line)
    if (capture or (type(count) is int and count > 0)) and seconds <= 600:
        evidence["pos"] = evidence["pos"] or (seconds, line)


def norm(name):
    return " ".join(name.casefold().split())


def extract_series(item):
    from collections import Counter, defaultdict
    from collections.abc import Mapping

    sid, schedule_row, metadata = item
    p = schedule_row["file"]
    if p != f"lol/events_{sid}_grid.jsonl.zst":
        raise ValueError("archive identity")
    integrity = read(PREFLIGHT / "integrity" / f"{sid}.json")
    pre = read(PREFLIGHT / "series" / f"{sid}.json")
    if (pre["source_commit"] != COMMIT or pre["source_path"] != p or pre["sha256"] != integrity["sha256"]
        or pre["reader"]["compressed_sha256"] != "sha256:" + integrity["sha256"]):
        raise ValueError("preflight mismatch")
    result = {"id": sid, "catalog": len(metadata), "maps": [], "macro": [], "raw_turns": {},
              "ordered_turns": {}, "pool_field_turns": 0, "exclusions": {}, "eligible_session": False}
    if pre["status"] not in ("COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS"):
        result["exclusions"]["structural_series"] = len(metadata)
        return result
    valid = {s["ordinal"]: s for s in pre["sessions"] if s["status"] == "VALID_ENDED"}
    result["eligible_session"] = True
    preteams, first, latest, session = {}, None, None, 0
    actions = defaultdict(list)
    evidence = defaultdict(new_evidence)
    reversals = set()
    clock_max, clock_resets = {}, set()
    counters, reasons, ordered = Counter(), Counter(), Counter()
    pool_fields = {"availableChampions", "legalChampions", "availableCharacters", "legalActions", "availableDraftables"}
    reader = GridArchiveReader(SOURCE / p, COMMIT, p)
    for env in reader.iter_envelopes():
        record = env.data
        ts = timestamp(record["occurredAt"])
        latest = max(ts, latest or ts)
        for event in record["events"]:
            kind = event["type"]
            if kind == "grid-started-feed":
                session += 1
            if session not in valid:
                continue
            st = event.get("seriesState") or {}
            games = st.get("games") or ()
            if kind in ("team-picked-character", "team-banned-character"):
                first = ts if first is None else first
                typ = "pick" if kind == "team-picked-character" else "ban"
                counters[typ] += 1
                if len(games) == 1:
                    g = games[0]
                    aa = g.get("draftActions") or ()
                    a = aa[0] if len(aa) == 1 else {}
                    actor, target = event.get("actor", {}), event.get("target", {})
                    correct = (a.get("type") == typ and bool(actor.get("id")) and bool(target.get("id"))
                               and a.get("drafter", {}).get("id") == actor["id"]
                               and a.get("draftable", {}).get("id") == target["id"])
                    actions[(session, g.get("id"))].append((typ, a.get("sequenceNumber"), correct))
                    result["pool_field_turns"] += bool(pool_fields.intersection(st) or pool_fields.intersection(g)
                                                       or pool_fields.intersection(a) or pool_fields.intersection(event))
            if first is None:
                for t in st.get("teams", ()):
                    if t.get("name") and t.get("id"):
                        preteams[str(t["id"])] = norm(t["name"])
            for g in games:
                gid = g.get("id")
                seconds = (g.get("clock") or {}).get("currentSeconds")
                if not gid:
                    continue
                key = (session, gid)
                if type(seconds) in (float, int) and seconds >= 0:
                    if seconds < clock_max.get(key, 0):
                        clock_resets.add(key)
                    clock_max[key] = max(clock_max.get(key, 0), seconds)
                if "-!" in kind and any(s in kind.casefold() for s in ("dragon", "drake")):
                    reversals.add((session, gid))
                if kind == "player-completed-slayDragon" and len(games) == 1:
                    team = (event.get("actor", {}).get("state") or {}).get("teamId")
                    if team:
                        dragon(evidence[(session, gid, str(team))], seconds, env.line_number, capture=True)
                for t in g.get("teams", ()):
                    for obj in t.get("objectives", ()):
                        if not isinstance(obj, Mapping) or not t.get("id"):
                            continue
                        objective = obj.get("type", "")
                        count = obj.get("completionCount")
                        team_evidence = evidence[(session, gid, str(t["id"]))]
                        if objective == "slayDragon":
                            dragon(team_evidence, seconds, env.line_number, count=count)
                        elif objective.startswith("slay") and objective.endswith("Drake") and type(count) is int and count > 0:
                            dragon(team_evidence, seconds, env.line_number, capture=True)
    if not reader.stats.completed or reader.stats.compressed_sha256 != "sha256:" + integrity["sha256"]:
        raise ValueError("archive integrity/EOF")
    for aa in actions.values():
        if len(aa) == 20 and all(seq == i and ok for i, (_, seq, ok) in enumerate(aa, 1)):
            ordered.update(typ for typ, _, _ in aa)
    result.update(raw_turns=dict(counters), ordered_turns=dict(ordered))
    names = sorted(norm(n) for n in schedule_row["teams"].split(" vs "))
    if len(set(names)) != 2 or len(names) != 2:
        raise ValueError("schedule identity")
    focal = names[int(hashlib.sha256((sid + "|" + "|".join(names)).encode()).hexdigest(), 16) % 2]
    result.update(start=min(first, timestamp(schedule_row["scheduled_start"])) if first else None,
                  released=latest + 86400, teams=[focal, next(n for n in names if n != focal)])
    for row in metadata:
        gid, ordinal = row["game_id"], int(row["session"])
        if ordinal not in valid or row["session_valid"].lower() != "true":
            reasons["invalid_session"] += 1
            continue
        winner = valid[ordinal]["winner_observations"].get(gid)
        if not winner or winner != row["winner_team_id"] or row["finished"].lower() != "true":
            reasons["unconfirmed_outcome"] += 1
            continue
        participants = {row[f"team{i}_id"]: norm(row[f"team{i}_name"]) for i in (1, 2)}
        prior_pair = {tid: preteams.get(tid) for tid in participants}
        if set(prior_pair.values()) == set(names):
            label_names = prior_pair
        else:
            label_names = participants
        if first and len(participants) == 2 and set(label_names.values()) == set(names) and winner in label_names:
            result["maps"].append({"number": int(row["game_number"]), "y": int(label_names[winner] == focal),
                                   "prefix_names": set(prior_pair.values()) == set(names), "patch": row["patch"]})
        else:
            reasons["missing_predraft_identity_or_cutoff"] += 1
        is_c9 = [i for i in (1, 2) if participants[row[f"team{i}_id"]].split()[:1] == ["cloud9"]]
        if len(is_c9) != 1:
            continue
        for i in (1, 2):
            team = row[f"team{i}_id"]
            ev = evidence[(ordinal, gid, team)]
            ambiguous = ev["bad"] or (ordinal, gid) in clock_resets or (ordinal, gid) in reversals or (ev["pos"] and ev["zero"])
            y = None if ambiguous else (1 if ev["pos"] else 0 if ev["zero"] else None)
            result["macro"].append({"c9": i == is_c9[0], "y": y, "side": row[f"team{i}_side"],
                    "censor_reason": ("CLOCK_OR_COUNTER_CONFLICT" if ambiguous else "NO_DECISIVE_COUNTER_OR_EVENT") if y is None else None,
                    "number": int(row["game_number"]), "game": gid, "session": ordinal,
                    "mark": (ev["pos"] or ev["zero"]) if y is not None else None})
    result["exclusions"] = dict(reasons)
    return result


def extract_partition(part, registration):
    from concurrent.futures import ProcessPoolExecutor
    allowed = set(registration["parts"][part])
    if part == "final" and not (RUN / "opened.json").exists():
        raise RuntimeError("holdout is sealed")
    rows = schedule()
    metadata = catalog(allowed)
    with ProcessPoolExecutor(max_workers=2) as pool:
        return list(pool.map(extract_series, [(sid, rows[sid], metadata.get(sid, [])) for sid in sorted(allowed)],
                             chunksize=3))


def projection_path(part):
    return RUN / f"{part}-{digest(Path(__file__))[:16]}.json"


def development():
    os.umask(0o077)
    reg = read(RUN / "registration.json")
    assert reg["protocol"] == digest(PROTOCOL)
    for part in PARTS[:-1]:
        path = projection_path(part)
        if not path.exists():
            rows = extract_partition(part, reg)
            publish(path, {"extractor": digest(Path(__file__)), "rows": rows})
            print(part, "series", len(rows), "eligible maps", sum(len(r["maps"]) for r in rows), flush=True)


if __name__ == "__main__":
    raise SystemExit("KR-GRID-01 v1 is frozen; use python -m scripts.stage01_draft_early for the registered v2 scan.")

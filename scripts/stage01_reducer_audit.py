"""Compare the 74 original early Cloud9 maps to independent full observations.

The checker samples the actual reducer *before* a full observation. It projects
intervening partial events from the same envelope in array order. For an event
that itself changes a team's objectives, its post-event full snapshot cannot
serve as a reference for that team's pre-event state. Those points are counted
separately. Records, objective IDs, rejected prefixes and item evidence stay
in memory. The command prints aggregate counts only.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from contextlib import closing
import json

from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.reconstruct import GridStateReducer, ReconstructionError

if __package__:
    from . import stage01_grid_extract as src
else:
    import stage01_grid_extract as src


def map_teams(state):
    for game in state.get("games") or ():
        for team in game.get("teams") or ():
            yield game["id"], team["id"], team


def objective_rows(team):
    """Compare complete source rows by typed ID, independently of array order."""
    if not isinstance(team.get("objectives"), (tuple, list)):
        return None
    result = {}
    for row in team["objectives"]:
        key = row.get("id")
        if type(key) not in (int, str) or key in result:
            raise ValueError("invalid checkpoint objective")
        result[key] = source_value(row)
    return result


def source_value(value):
    """Use JSON value semantics for reader tuples and reducer lists."""
    if isinstance(value, Mapping):
        return {k: source_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [source_value(v) for v in value]
    return value


def cumulative_values(rows):
    return {key: (row.get("type"), row.get("completionCount")) for key, row in rows.items()}


class Checkpoints:
    def __init__(self, snapshot):
        self.anchored = bool(snapshot and snapshot["has_observed_full_state"])
        self.prior = {} if not self.anchored else {
            (gid, tid): objective_rows(t) for gid, tid, t in map_teams(snapshot["observed_state"])
        }

    def observe(self, event, segment, maps, totals, rejected):
        if event["type"] == "grid-started-feed":
            self.anchored = False
            self.prior.clear()
        state = event.get("seriesState")
        if not isinstance(state, Mapping):
            return
        if event.get("includesFullState") is not True:
            # Apply absolute component values in earlier partial records only.
            for gid, tid, team in map_teams(state):
                known = self.prior.get((gid, tid))
                if known is None or "objectives" not in team:
                    continue
                patch = objective_rows(team)
                if patch is None:
                    self.prior[gid, tid] = None
                else:
                    for key, row in patch.items():
                        known[key] = {**known.get(key, {}), **row}
            return

        delta = event.get("seriesStateDelta")
        changed = {(g, t) for g, t, row in map_teams(delta or {}) if row.get("objectives")}
        # If the event describes objective completion/reversal without a game-team
        # delta, its team attribution cannot be resolved from the delta.
        unlocated_action = ("-completed-" in event["type"] or "-!completed-" in event["type"]) and not changed
        actual = {(g, t): objective_rows(row) for g, t, row in map_teams(state)}
        for game in state.get("games") or ():
            gid = game["id"]
            for tid in maps.get((segment, gid), ()):
                key = gid, tid
                totals["checkpoint_points"] += 1
                if rejected:
                    reason = "reducer_rejected"
                elif not self.anchored:
                    reason = "no_prior_full"
                elif not isinstance(delta, Mapping):
                    reason = "missing_event_delta"
                elif key in changed or unlocated_action:
                    reason = "current_objective_change"
                elif self.prior.get(key) is None or actual.get(key) is None:
                    reason = "collection_unobserved"
                else:
                    totals["checkpoint_checked"] += 1
                    exact = self.prior[key] == actual[key]
                    totals["complete_row_matched" if exact else "complete_row_different"] += 1
                    if (not exact and self.prior[key].keys() == actual[key].keys() and
                            all(all(field in actual[key][k] and value == actual[key][k][field]
                                    for field, value in row.items()) for k, row in self.prior[key].items())):
                        totals["full_only_additional_fields"] += 1
                    if cumulative_values(self.prior[key]) == cumulative_values(actual[key]):
                        totals["checkpoint_matched"] += 1
                        if any(row.get("type") == "slayDragon" and row.get("completionCount", 0) > 0
                               for row in actual[key].values()):
                            totals["checkpoint_matched_with_dragon"] += 1
                    else:
                        totals["checkpoint_mismatched"] += 1
                    continue
                totals["checkpoint_skipped_" + reason] += 1
        # A second full in the same envelope does not have an independently
        # accumulated reducer snapshot at this boundary.
        self.anchored = False
        self.prior.clear()


def audit_stream(stream, reducer, maps):
    totals = Counter(series=1, maps=len(maps))
    seen_events, starts, reached, recovered = set(), set(), set(), set()
    exact_starts, reached_from_zero, recovered_from_zero = set(), set(), set()
    undo_by_purchase, referenced = {}, set()
    segment, rejection = 0, None
    for envelope in stream:
        raw = envelope.data["events"]
        has_full = any(e.get("includesFullState") is True and "seriesState" in e for e in raw)
        before = reducer.snapshot() if has_full and segment and rejection is None else None
        checks = Checkpoints(before) if has_full else None
        failed_here = False
        if rejection is None:
            try:
                reducer.apply(envelope)
            except ReconstructionError as exc:
                rejection = exc.code
                failed_here = True
                totals["rejected_" + rejection] += 1

        for event in raw:
            eid = event["id"]
            if eid in seen_events:
                continue
            seen_events.add(eid)
            kind = event["type"]
            if kind == "grid-started-feed":
                segment += 1
                undo_by_purchase.clear()
                referenced.clear()
            if checks is not None:
                checks.observe(event, segment, maps, totals, rejection is not None)
            for game in (event.get("seriesState") or {}).get("games") or ():
                key = segment, game["id"]
                seconds = (game.get("clock") or {}).get("currentSeconds")
                if key not in maps or type(seconds) not in (int, float) or game.get("started") is False:
                    continue
                if 0 <= seconds <= 600:
                    starts.add(key)
                if seconds == 0:
                    exact_starts.add(key)
                if seconds >= 600 and key in starts:
                    reached.add(key)
                    if key in exact_starts:
                        reached_from_zero.add(key)
                    if rejection is None:
                        recovered.add(key)
                        if key in exact_starts:
                            recovered_from_zero.add(key)
            if rejection and not failed_here:
                continue
            target = event.get("revertedEventId")
            if target is not None:
                referenced.add(target)
            if kind == "player-!purchased-item":
                previous = undo_by_purchase.get(target)
                if failed_here and rejection == "PURCHASE_ALREADY_REVERSED" and previous:
                    first, first_time = previous
                    totals["distinct_undo_ids"] += first["id"] != eid
                    totals["same_undo_actor"] += (first.get("actor") or {}).get("id") == (event.get("actor") or {}).get("id")
                    totals["same_undo_item"] += (first.get("target") or {}).get("id") == (event.get("target") or {}).get("id")
                    totals["first_undo_previously_referenced"] += first["id"] in referenced
                    totals["different_undo_time"] += first_time != envelope.data["occurredAt"]
                    totals["different_undo_payload_except_id"] += (
                        {k: v for k, v in first.items() if k != "id"} != {k: v for k, v in event.items() if k != "id"})
                    failed_here = False
                undo_by_purchase[target] = event, envelope.data["occurredAt"]
    totals["series_reduced_to_eof"] = int(rejection is None)
    totals["source_map_prefixes_reaching_600"] = len(reached)
    totals["reducer_map_prefixes_reaching_600"] = len(recovered)
    totals["source_map_prefixes_with_zero_and_cutoff"] = len(reached_from_zero)
    totals["reducer_map_prefixes_with_zero_and_cutoff"] = len(recovered_from_zero)
    totals["map_prefixes_lost_at_rejection"] = len(reached - recovered)
    if rejection:
        totals["rejected_series_maps"] = len(maps)
        totals["rejected_series_map_prefixes_reaching_600"] = len(recovered)
    return totals


def early_maps():
    """The stored early cohort, independently corroborated by the pinned catalog."""
    if src.digest(src.RUN / "freeze.json") != "0bfce83f983c861146ee9bb34ddf67461570c71e8d1129123936d756d2d1629d":
        raise ValueError("historical freeze changed")
    frozen = src.read(src.RUN / "freeze.json")
    if src.digest(src.RUN / "registration.json") != frozen["registration.json"]:
        raise ValueError("historical registration changed")
    reg = src.read(src.RUN / "registration.json")
    selected = {}
    for part in ("train", "tune", "cal"):
        path = src.RUN / f"{part}-80600fe461566a85.json"
        if src.digest(path) != frozen[path.name]:
            raise ValueError("original early projection changed")
        rows = src.read(path)["rows"]
        allowed = set(reg["parts"][part])
        if {row["id"] for row in rows} != allowed or allowed & (set(reg["parts"]["final"]) | src.REGRESSION):
            raise ValueError("early partition mismatch")
        for row in rows:
            if row["macro"]:
                selected[row["id"]] = {(m["session"], m["game"]) for m in row["macro"]}
    catalog = src.catalog(set(selected))
    result = {}
    for sid, wanted in selected.items():
        observed = {}
        for row in catalog[sid]:
            key = int(row["session"]), row["game_id"]
            if key in wanted:
                participants = row["team1_id"], row["team2_id"]
                if key in observed or participants.count("47351") != 1 or row["session_valid"].lower() != "true":
                    raise ValueError("early stable team identity or session mismatch")
                observed[key] = participants
        if observed.keys() != wanted:
            raise ValueError("early selected map missing")
        result[sid] = observed
    if len(result) != 30 or sum(map(len, result.values())) != 74:
        raise ValueError("early cohort mismatch")
    return result


def aggregate(reducer_type=GridStateReducer):
    totals = Counter()
    for sid, maps in early_maps().items():
        logical = f"lol/events_{sid}_grid.jsonl.zst"
        integrity = src.read(src.PREFLIGHT / "integrity" / f"{sid}.json")
        preflight = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
        expected = "sha256:" + integrity["sha256"]
        if (preflight["source_commit"] != src.COMMIT or preflight["source_path"] != logical or
                preflight["reader"]["compressed_sha256"] != expected):
            raise ValueError("early preflight identity mismatch")
        reader = GridArchiveReader(src.SOURCE / logical, src.COMMIT, logical)
        with closing(reader.iter_envelopes()) as stream:
            def verified():
                for envelope in stream:
                    if reader.stats.compressed_sha256 != expected:
                        raise ValueError("source hash mismatch")
                    yield envelope
            counts = audit_stream(verified(), reducer_type(sid, src.COMMIT, logical), maps)
        if not reader.stats.completed or reader.stats.compressed_sha256 != expected:
            raise ValueError("early archive incomplete")
        totals.update(counts)
    return dict(sorted(totals.items()))


if __name__ == "__main__":
    print(json.dumps(aggregate(), sort_keys=True))

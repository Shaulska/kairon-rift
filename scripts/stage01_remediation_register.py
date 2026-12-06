"""Register KR-GRID-01 v2 by metadata; never open a candidate game feed."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import tempfile

import stage01_grid_extract as src

RUN = src.PREFLIGHT / "kr-grid-01-v2"
PROTOCOL = src.ROOT / "docs/STAGE01_REMEDIATION_PROTOCOL.md"
V1 = src.PREFLIGHT / "kr-grid-01-v1"
CLOUD9 = "47351"
SEED = "20261205"
V1_FREEZE = "0bfce83f983c861146ee9bb34ddf67461570c71e8d1129123936d756d2d1629d"
PROTOCOL_HASH = "e43676ef8d12ce1b2b2544b1fe11921d2f60a2476d91dc3094c79d3b9108e865"


def rank(*items):
    return hashlib.sha256("|".join((SEED, *map(str, items))).encode()).hexdigest()


def immutable_json(path, value):
    """Publish a fully flushed file once; an identical resume is idempotent."""
    content = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staging = Path(tmp.name)
        try:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(staging, path)
                fd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except FileExistsError:
                if path.read_bytes() != content:
                    raise ValueError(f"Existing {path.name} differs")
        finally:
            staging.unlink(missing_ok=True)


def choose_maps(rows, count, domain):
    by_series = defaultdict(list)
    excluded = set()
    for row in rows:
        teams = row["teams"]
        sid = row["series_id"]
        if CLOUD9 in teams or len(teams) != 2 or not all(teams) or len(set(teams)) != 2:
            excluded.add(sid)
        by_series[sid].append(row)
    series = sorted(by_series.keys() - excluded, key=lambda s: (rank(domain, "series", s), s))
    if len(series) < count:
        raise ValueError("Insufficient distinct eligible series")
    result = []
    for sid in series[:count]:
        def map_key(r):
            identity = (sid, r["session"], r["game_id"])
            return rank(domain, "map", *identity), identity
        row = min(by_series[sid], key=map_key)
        focal = min(row["teams"], key=lambda t: (rank(domain, "team", sid, row["game_id"], t), t))
        result.append(dict(row, focal=focal))
    return result


def verify_v1():
    if src.digest(V1 / "freeze.json") != V1_FREEZE or src.read(V1 / "opened.json")["freeze"] != V1_FREEZE:
        raise ValueError("V1 freeze/opening mismatch")
    expected = src.read(V1 / "freeze.json")
    for name, h in expected.items():
        path = V1 / name
        if not path.exists():
            path = V1 / "frozen-sources" / name
        if src.digest(path) != h:
            raise ValueError(f"V1 frozen artifact differs: {name}")
    return expected


def register():
    os.umask(0o077)
    freeze = verify_v1()
    if src.digest(PROTOCOL) != PROTOCOL_HASH:
        raise ValueError("Changed registered protocol")
    parts = src.read(V1 / "registration.json")["parts"]
    early = set(parts["train"] + parts["tune"] + parts["cal"])
    late = set(parts["final"])
    if early & late or (early | late) & src.REGRESSION:
        raise ValueError("Overlapping registered series")
    schedule = src.schedule()
    # Project identity columns only. No winner, scores, outcomes, events or clocks.
    rows = {sid: [dict(series_id=sid, session=int(r["session"]), game_id=r["game_id"],
                       game_number=int(r["game_number"]), teams=[r["team1_id"], r["team2_id"]])
                  for r in group] for sid, group in src.catalog(early | late).items()}
    early_keys = set()
    for part in ("train", "tune", "cal"):
        path = V1 / f"{part}-{freeze['stage01_grid_extract.py'][:16]}.json"
        for series in src.read(path)["rows"]:
            for record in series["macro"]:
                early_keys.add((series["id"], int(record["session"]), record["game"]))
    dev = [r for s in sorted(early) for r in rows.get(s, [])
           if (s, r["session"], r["game_id"]) in early_keys]
    if len(dev) != 74 or any(CLOUD9 not in r["teams"] for r in dev):
        raise ValueError("Development identity mismatch")
    def candidates(ids):
        return [r for s in sorted(ids) if "cloud9" not in schedule[s]["teams"].casefold()
                for r in rows.get(s, [])]
    baseline = sorted(s for s in early if schedule[s]["event"] == "LCS - Split 1 2026"
                      and "cloud9" not in schedule[s]["teams"].casefold() and rows.get(s)
                      and all(CLOUD9 not in r["teams"] for r in rows[s]))
    selection = {"development": dev, "portability": choose_maps(candidates(early), 40, "transfer"),
                 "comparison_series": baseline, "provisional": choose_maps(candidates(late), 60, "standby"),
                 "independence": "V1_TARGET_PREFIX_EXPOSURE_UNRESOLVED"}
    RUN.mkdir(mode=0o700, exist_ok=True)
    immutable_json(RUN / "selection.json", selection)
    register_path = RUN / "registration.json"
    old = src.read(register_path) if register_path.exists() else {}
    receipt = {"study": "KR-GRID-01-v2", "registered_utc": old.get("registered_utc") or datetime.now(UTC).isoformat(),
               "protocol": PROTOCOL_HASH, "v1_freeze": V1_FREEZE, "v1_opened": src.digest(V1 / "opened.json"),
               "code": src.digest(Path(__file__)), "selection": src.digest(RUN / "selection.json"),
               "source": src.COMMIT, "seed": SEED}
    immutable_json(register_path, receipt)
    print(json.dumps({"registration": src.digest(register_path), "selection": receipt["selection"],
                      "early_maps": len(dev), "transfer_maps": 40, "standby_maps": 60,
                      "reference_candidates": len(baseline), "frozen_v1_files": len(freeze)}))


if __name__ == "__main__":
    register()

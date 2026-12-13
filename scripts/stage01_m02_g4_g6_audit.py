"""WF-102. Offline diagnostics only, using the opened WF-088 holdout."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PINS = (
    "a6b4c9fb9fce58254c808e3db107e717acf34ddef8551f4a1bb197de25b7f0ba",
    "8a015121fd46975a5eef140532b0cf5cf332daccc8a52bde3d7419e8b5f084c2",
)
WALK = "WALK_FORWARD_24H_EMBARGO"
STATIC = "STATIC_STARTER_STATE"


def verify_pins(frozen, holdout):
    for folder, pin in zip((frozen, holdout), PINS, strict=True):
        if sha256((folder / "checksums.json").read_bytes()).hexdigest() != pin:
            raise ValueError("WF-088 manifest mismatch")


def g4(ece, gap5, gap10):
    return max(ece, abs(gap5), abs(gap10)) <= 0.05


def g6(n, delta):
    return delta <= 0.05 and (n < 50 or delta < 0)


def observation(p, baseline, target):
    if not all(0 <= x <= 1 for x in p) or abs(sum(p) - 1) > 1e-12:
        raise ValueError("Invalid distribution")
    order = sorted(range(len(p)), key=lambda i: -p[i])
    rank = order.index(target) + 1
    delta = math.log(max(baseline, 1e-12)) - math.log(max(p[target], 1e-12))
    brier = sum((x - (i == target)) ** 2 for i, x in enumerate(p))
    return [delta, brier, *(v for k in (1, 5, 10)
                            for v in (sum(p[i] for i in order[:k]), float(rank <= k)))]


def steps(k2, hold, bundle, series, rosters, regime):
    state = hold.deserialize_prequential_state(bundle["state_payload"])
    warm = {team for team, n in state.team_maps.items() if n}
    state.register_series([
        k2.ReleasedSeries(s["series_id"], k2.parse_utc(s["released_at"]), s["maps"])
        for s in series
    ] if regime == WALK else [])
    maps = [m for s in series for m in s["maps"] if m["outcome_valid"] and m["draft_complete"]]
    if len(series) != 56 or len(maps) != 138:
        raise ValueError("Unexpected holdout coverage")
    for m in sorted(maps, key=lambda m: (k2.parse_utc(m["as_of"]), m["series_id"], m["game_number"])):
        at = k2.parse_utc(m["as_of"])
        state.advance_to(at)
        recent = {k: state.recent_counts(k, at, days=30) for k in ("pick", "ban")}
        picks = defaultdict(list)
        used = set()
        patch = m["patch"]
        for action in m["draft_actions"]:
            kind, team, opp = action["type"], action["team_id"], action["opponent_id"]
            phase = k2.draft_phase(action["turn"], kind)
            pool = k2.build_legal_pool(rosters[patch], set(m["fearless_prior_picks"]), used)
            champ = action["champion_name"]
            target = pool.index(champ)
            features = k2.build_m02_step_matrix(
                pool, kind=kind, patch=patch, acting_team=team, opponent_team=opp,
                side=action["side"], phase=phase, as_of=at, state=state,
                acting_picks_so_far=picks[team], opponent_picks_so_far=picks[opp],
                recent_counts_pair=recent[kind],
            )
            model = bundle["m02_models"][kind]
            counts = Counter({c: state.global_actions[kind].get(c, 0) for c in pool})
            base = k2.masked_popularity_probs(pool, counts, alpha=model["b0_alpha"])
            p = model["l2_model"].predict_step_probs(features)
            labels = (patch, action["side"].lower(), phase,
                      "Game 3+" if m["game_number"] >= 3 else f"Game {m['game_number']}",
                      "starter-warm" if team in warm else "cold")
            yield kind, labels, m["series_id"], observation(p, base[target], target)
            used.add(champ)
            if kind == "pick":
                picks[team].append(champ)


def summarize(rows, full=False):
    """Resample series totals including signed bin residuals. Recompute ECE within each draw."""
    import numpy as np

    ids, values = zip(*rows)
    x = np.array(values)
    bins = np.minimum((x[:, 2] * 10).astype(int), 9)
    residuals = np.eye(10)[bins] * (x[:, 2] - x[:, 3])[:, None]
    data = np.column_stack((np.ones(len(x)), x, residuals))
    index = {sid: i for i, sid in enumerate(dict.fromkeys(ids))}
    totals = np.zeros((len(index), data.shape[1]))
    np.add.at(totals, [index[sid] for sid in ids], data)
    draws = np.random.default_rng(20261206).integers(0, len(index), (2000, len(index)))
    sums = np.vstack((totals.sum(axis=0), totals[draws].sum(axis=1)))
    means = sums[:, 1:] / sums[:, :1]
    metrics = dict(zip(("ΔLL", "Brier", "p1", "R1", "p5", "R5", "p10", "R10"), means[:, :8].T))
    metrics["ECE"] = np.abs(means[:, 8:]).sum(axis=1)
    for k in (5, 10):
        metrics[f"gap{k}"] = np.abs(metrics[f"p{k}"] - metrics[f"R{k}"])
    cells = {}
    for key, arr in metrics.items():
        cells[key] = f"{arr[0]:.6f}"
        if full or key == "ΔLL":
            lo, hi = np.percentile(arr[1:], [2.5, 97.5])
            cells[key] += f" [{lo:.6f}, {hi:.6f}]"
    return cells, {k: a[0] for k, a in metrics.items()}, x, bins


def verdict(passed):
    return "PASS_OFFLINE" if passed else "FAIL_OFFLINE"


def report(k2, hold, bundle, series, rosters):
    tables = []
    calibration = stability = True
    groups = defaultdict(list)
    for regime in (WALK, STATIC):
        overall = defaultdict(list)
        for kind, labels, sid, row in steps(k2, hold, bundle, series, rosters, regime):
            overall[kind].append((sid, row))
            if regime == WALK:
                for label in labels:
                    groups[kind, label].append((sid, row))
        for kind in ("pick", "ban"):
            rows = overall[kind]
            if len(rows) != 1380:
                raise ValueError("Incomplete M02 frame")
            cells, vals, x, bins = summarize(rows, full=True)
            result = "Sensitivity only"
            if regime == WALK:
                passed = g4(vals["ECE"], vals["gap5"], vals["gap10"])
                calibration &= bool(passed)
                result = verdict(passed)
            tables += [f"## {regime} · {kind}s · n = {len(rows)} · {result}", "",
                       "| Metric | Estimate [95% CI] |", "|---|---|"]
            labels = {"gap5": "gap5 / Other@5 error", "gap10": "gap10 / Other@10 error"}
            tables.extend(f"| {labels.get(key, key)} | {cell} |" for key, cell in cells.items())
            tables += ["", "| Top-1 bin | Steps | Mean confidence | Accuracy |", "|---|---:|---:|---:|"]
            for i in range(10):
                part = x[bins == i]
                stats = f"{part[:,2].mean():.6f} | {part[:,3].mean():.6f}" if len(part) else "— | —"
                tables.append(f"| {i/10:.1f}–{(i+1)/10:.1f} | {len(part)} | {stats} |")
            tables.append("")
    tables += ["## Walk-forward stability", "",
               "| Action | Group | Steps | ΔLL [95% CI] | R5 | R10 | ECE | gap5 | G6 |",
               "|---|---|---:|---|---:|---:|---:|---:|---|"]
    for (kind, label), rows in sorted(groups.items()):
        cells, vals, _, _ = summarize(rows)
        passed = g6(len(rows), vals["ΔLL"])
        stability &= bool(passed)
        stats = " | ".join(cells[k] for k in ("ΔLL", "R5", "R10", "ECE", "gap5"))
        tables.append(f"| {kind} | {label} | {len(rows)} | {stats} | {verdict(passed)} |")
    heading = f"G4 {verdict(calibration)} · G6 {verdict(stability)} · G8 OPEN · MODEL_NOT_ADMITTED"
    intro = f"""# WF-102 · M02_L2_cond calibration and subgroup audit

**{heading}**

Opened [WF-088](GRID_STAGE01_KR_GRID_02_HOLDOUT.md) diagnostic on 56 series and 138 maps.
PATCH_POOL_MINUS_FEARLESS, DISABLEMENTS_UNVERIFIED. No refit or temperature adjustment.
Use this to assess draft ranking reliability before H06. Coach benefit and causal impact remain NOT_MEASURED.
H06 and owner approval remain required.

Run `.local/stage01-research-venv/bin/python scripts/stage01_m02_g4_g6_audit.py`.
Verified checksums.json SHA-256 for kr-grid-02-frozen `{PINS[0]}`
and kr-grid-02-holdout `{PINS[1]}`, including all listed files.

WF-102 fixed bars apply only to walk-forward estimates before rounding.
G4 requires Top-1 ECE and both absolute gaps ≤ 0.05 for picks and bans separately.
pK is mean top-K mass, RK is recall. gapK = abs(pK − RK), identical to Other@K
absolute calibration error by complementation. ECE weights absolute Top-1 reliability
gaps by bin frequency (left inclusive, final bin includes 1). Brier sums squared
errors over all legal classes. Intervals use 2,000 whole-series percentile bootstrap
draws with replacement per slice, seed 20261206, weighted by steps.

G6 requires ΔLL (conditional minus popularity in nats) below zero at ≥50 steps
and no ΔLL above +0.05 at any size. Groups split by action, one dimension at a time.
Warmth uses acting team history at starter freeze. Game 3+ includes every later game.
Intervals are descriptive, with overlapping groups and no multiplicity adjustment.
"""
    return heading, "\n".join([intro, *tables]) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic-smoke", action="store_true")
    if parser.parse_args().synthetic_smoke:
        delta, brier, p, hit, p5, r5, p10, r10 = observation([0.75, 0.25], 0.5, 0)
        print("SYNTHETIC", "G4", verdict(g4(abs(p-hit), p5-r5, p10-r10)),
              "G6", verdict(g6(50, delta)), "Brier", brier)
        return
    sys.path.insert(0, str(ROOT))
    from scripts import stage01_kr_grid_02_holdout as hold

    verify_pins(hold.FROZEN_DIR, hold.HOLDOUT_DIR)
    hold.verify_dir_checksums(hold.HOLDOUT_DIR)
    bundle = hold.load_frozen_bundle()
    parsed = json.loads((hold.HOLDOUT_DIR / "parsed_holdout_series.json").read_bytes())
    rosters = {}
    for patch in ("16.18", "16.20", "16.22"):
        payload = json.loads((hold.HOLDOUT_ROSTER_CACHE / f"champion_{patch}.1.json").read_bytes())
        rosters[patch] = {c["name"].strip() for c in payload["data"].values()}
    heading, markdown = report(hold.k2, hold, bundle, [s for s in parsed if s["eligible"]], rosters)
    (ROOT / "docs/audits/GRID_M02_G4_G6_AUDIT.md").write_text(markdown, encoding="utf-8")
    print(heading)


if __name__ == "__main__":
    main()

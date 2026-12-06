"""Fit on earlier whole series, freeze artifacts, then evaluate KR-GRID-01 once."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
import heapq
import math
import os
from pathlib import Path
import pickle
import sys

if __package__:
    from . import stage01_grid_extract as src
else:
    import stage01_grid_extract as src

SEED = 7301
MODELS = ("frequency", "elo", "logistic", "catboost")


def elo_probability(difference):
    return 1 / (1 + 10 ** (-difference / 400))


class History:
    def __init__(self):
        self.rating = defaultdict(lambda: 1500.)
        self.games = Counter()
        self.wins = Counter()
        self.total_wins = self.total = 0
        self.patches = set()

    def release(self, series):
        a, b = series["teams"]
        for row in sorted(series["maps"], key=lambda r: r["number"]):
            y = row["y"]
            step = 24 * (y - elo_probability(self.rating[a] - self.rating[b]))
            self.rating[a] += step
            self.rating[b] -= step
            for name, won in ((a, y), (b, 1-y)):
                self.games[name] += 1
                self.wins[name] += won
            self.total_wins += y
            self.total += 1
            if row["patch"]:
                self.patches.add(row["patch"])

    def at(self, series):
        a, b = series["teams"]
        ra, rb = self.rating[a], self.rating[b]
        n, m = self.games[a], self.games[b]
        win_difference = (self.wins[a]+1)/(n+2) - (self.wins[b]+1)/(m+2)
        features = [(ra-rb)/400, win_difference, math.log1p(n)-math.log1p(m)]
        return [dict(id=series["id"], x=features, cold=min(n,m)==0, patch=r["patch"],
                     new_patch=r["patch"] not in self.patches if r["patch"] else None, y=r["y"],
                     frequency=(self.total_wins+1)/(self.total+2), elo=elo_probability(ra-rb))
                for r in series["maps"]]


def temporal_rows(partitions):
    history = History()
    pending = []
    output, exclusions = {}, {}
    boundaries = [-math.inf, *[src.timestamp(d+"T00:00:00Z") for d in src.EDGES], math.inf]
    for i, part in enumerate(src.PARTS):
        if part not in partitions:
            break
        rows = output[part] = []
        lost = Counter()
        for series in sorted(partitions[part], key=lambda r: (r.get("start") or 0, r["id"])):
            if not series["maps"]:
                continue
            start, released = series["start"], series["released"]
            if not boundaries[i] <= start < boundaries[i+1] or not start < released < boundaries[i+1]:
                lost["series"] += 1
                lost["maps"] += len(series["maps"])
                continue
            while pending and pending[0][0] < start:
                history.release(heapq.heappop(pending)[2])
            rows.extend(history.at(series))
            if part != "final":
                heapq.heappush(pending, (released, series["id"], series))
        exclusions[part] = dict(lost)
    return output, exclusions


def arrays(rows):
    import numpy as np
    return np.array([r["x"] for r in rows]), np.array([r["y"] for r in rows])


def logit_inputs(p):
    import numpy as np
    p = np.clip(p, 1e-12, 1-1e-12)
    return np.log(p/(1-p)).reshape(-1,1)


def fit(rows):
    import optuna
    from catboost import CatBoostClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import log_loss

    train, tune, cal = [arrays(rows[p]) for p in src.PARTS[:3]]
    def candidate(kind, params):
        if kind == "logistic":
            return make_pipeline(StandardScaler(), LogisticRegression(C=params["C"], max_iter=500))
        return CatBoostClassifier(**params, learning_rate=.05, random_seed=SEED, thread_count=2,
                                  task_type="CPU", verbose=False, allow_writing_files=False)
    models, calibrators, settings = {}, {}, {}
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    for name, grid in (("logistic", {"C":[.1,1.,10.]}),
                       ("catboost", {"depth":[2,4], "iterations":[50,120]})):
        def objective(trial):
            params = {k: trial.suggest_categorical(k, choices) for k, choices in grid.items()}
            clf = candidate(name,params).fit(*train)
            return float(log_loss(tune[1], clf.predict_proba(tune[0])[:,1], labels=[0,1]))
        study = optuna.create_study(sampler=optuna.samplers.GridSampler(grid, seed=SEED))
        study.optimize(objective, n_trials=math.prod(map(len, grid.values())), n_jobs=1)
        model = models[name] = candidate(name,study.best_params).fit(*train)
        if len(set(cal[1])) == 2:
            calibrators[name] = LogisticRegression(C=1.).fit(logit_inputs(model.predict_proba(cal[0])[:,1]),cal[1])
        settings[name] = {"selected":study.best_params, "tuning_log_loss":study.best_value,
                          "trials":len(study.trials), "calibrated":name in calibrators}
    return models, calibrators, settings


def score(rows, bundle):
    import numpy as np
    models, calibrators, _ = bundle
    x, y = arrays(rows)
    preds = {n:np.array([r[n] for r in rows]) for n in MODELS[:2]}
    for n, model in models.items():
        p = model.predict_proba(x)[:,1]
        if n in calibrators:
            p = calibrators[n].predict_proba(logit_inputs(p))[:,1]
        preds[n] = p
    ids = np.array([r["id"] for r in rows])
    def metrics(mask, bins=False):
        result = {"maps":int(mask.sum()), "series":len(set(ids[mask]))}
        if result["series"] < 5:
            return result
        for n, values in preds.items():
            p = np.clip(values[mask],1e-12,1-1e-12)
            targets = y[mask]
            reliability = []
            for k in range(5):
                selected = np.minimum((p*5).astype(int),4) == k
                if selected.any():
                    reliability.append(dict(bin=k, n=int(selected.sum()), predicted=float(p[selected].mean()),
                                            observed=float(targets[selected].mean())))
            result[n] = dict(log_loss=float((-targets*np.log(p)-(1-targets)*np.log1p(-p)).mean()),
                             brier=float(((p-targets)**2).mean()), mean_prediction=float(p.mean()),
                             observed=float(targets.mean()), ece=sum(b["n"]*abs(b["predicted"]-b["observed"])
                                                                     for b in reliability)/len(p))
            if bins:
                result[n]["bins"] = reliability
        return result
    overall = metrics(np.ones(len(rows),dtype=bool),True)
    groups = {key:metrics(np.array([r[field] == value for r in rows])) for key,field,value in
              [("cold","cold",True),("known","cold",False),("new_patch","new_patch",True),
               ("seen_patch","new_patch",False),("unknown_patch","new_patch",None)]}
    for patch in sorted({r["patch"] for r in rows if r["patch"]}):
        groups["patch_"+patch] = metrics(np.array([r["patch"]==patch for r in rows]))
    keys, index = np.unique(ids,return_inverse=True)
    n = np.bincount(index)
    batches = np.random.default_rng(SEED).integers(0,len(keys),size=(2000,len(keys)))
    deltas = {}
    for name in MODELS:
        p = np.clip(preds[name],1e-12,1-1e-12)
        loss = -y*np.log(p)-(1-y)*np.log1p(-p)
        by_series = np.bincount(index,weights=loss)
        if name == "frequency":
            reference = by_series
        else:
            diff = by_series-reference
            draws = diff[batches].sum(axis=1)/n[batches].sum(axis=1)
            deltas[name] = [float(diff.sum()/n.sum()), *np.quantile(draws,[.025,.975]).tolist()]
    return {"overall":overall,"groups":groups,"paired_loss_minus_frequency":deltas}, preds


def macro(target_series, earlier_series, lower):
    import numpy as np
    def collect(series, c9):
        opportunities = []
        for s in series:
            for row in s["macro"]:
                if row["c9"] == c9:
                    opportunities.append((s["id"],row))
        return opportunities
    target = collect([s for s in target_series if (s.get("start") or -math.inf) >= lower],True)
    earlier = collect([s for s in earlier_series if s.get("released",math.inf)<lower],False)
    def usable(rows):
        return [(sid,r) for sid,r in rows if r["y"] is not None and r["side"].lower() in ("blue","red")]
    def blocks(rows, strata):
        ids = sorted({sid for sid,_ in rows})
        index = {s:i for i,s in enumerate(ids)}
        mat = np.zeros((len(ids),len(strata),2))
        for sid,r in rows:
            key = (r["number"],r["side"].lower())
            if key in strata:
                mat[index[sid],strata.index(key)] += [r["y"],1]
        return mat[mat[:,:,1].sum(axis=1)>0]
    late, past = usable(target),usable(earlier)
    def strata_of(rows):
        return {(r["number"],r["side"].lower()) for _,r in rows}
    strata = sorted(strata_of(late)&strata_of(past))
    summary = {"target_observed":len(late),"target_opportunities":len(target),"earlier_observed":len(past),
               "earlier_opportunities":len(earlier),"matched_strata":len(strata),
               "target_positive_observed":sum(r["y"] for _,r in late),"earlier_positive_observed":sum(r["y"] for _,r in past)}
    for label, opportunities in (("target", target), ("earlier", earlier)):
        summary[label + "_censor_reasons"] = dict(Counter(r.get("censor_reason") or "SIDE_UNKNOWN"
            for _, r in opportunities if r["y"] is None or r["side"].lower() not in ("blue", "red")))
        if opportunities:
            positives = sum(r["y"] == 1 for _, r in opportunities)
            unknown = sum(r["y"] is None for _, r in opportunities)
            summary[label + "_all_opportunity_bounds"] = [positives / len(opportunities),
                                                           (positives + unknown) / len(opportunities)]
    # Sensitivity to censoring on the common side/map-number strata of all opportunities.
    # Unknown results take both endpoints. This interval concerns identification, not sampling error.
    possible_strata = sorted(strata_of(target) & strata_of(earlier))
    eligible_target = [(sid,r) for sid,r in target if (r["number"],r["side"].lower()) in possible_strata]
    if eligible_target:
        limits = [0., 0.]
        for group in possible_strata:
            values = [[r["y"] for _,r in cohort if (r["number"],r["side"].lower()) == group]
                      for cohort in (target, earlier)]
            bounds = [(v.count(1)/len(v), (v.count(1)+v.count(None))/len(v)) for v in values]
            weight = len(values[0])/len(eligible_target)
            limits[0] += weight * (bounds[0][0]-bounds[1][1])
            limits[1] += weight * (bounds[0][1]-bounds[1][0])
        summary["matched_censoring_difference_bounds"] = limits
        summary["matched_censoring_target_n"] = len(eligible_target)
    if not strata:
        return summary
    a,b = blocks(late,strata),blocks(past,strata)
    def difference(x,z):
        if (z[:,1]==0).any() or x[:,1].sum()==0:
            return None
        return float((x[:,0].sum() - (x[:,1]*z[:,0]/z[:,1]).sum())/x[:,1].sum())
    totals, ref = a.sum(axis=0), b.sum(axis=0)
    summary.update(target_n=int(totals[:,1].sum()),target_k=int(totals[:,0].sum()),target_series=len(a),
                   earlier_n=int(ref[:,1].sum()),earlier_k=int(ref[:,0].sum()),earlier_series=len(b),
                   earlier_standardized=float(np.average(ref[:,0]/ref[:,1],weights=totals[:,1])),
                   difference=difference(totals,ref))
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(2000):
        value = difference(a[rng.integers(len(a),size=len(a))].sum(axis=0),b[rng.integers(len(b),size=len(b))].sum(axis=0))
        if value is not None:
            draws.append(value)
    summary["bootstrap_supported"] = len(draws)
    if len(a)>=2 and len(b)>=2 and draws:
        summary["interval"] = np.quantile(draws,[.025,.975]).tolist()
    episodes = [(sid,r) for sid,r in late if r["y"]==1 and (r["number"],r["side"].lower()) in strata]
    if episodes:
        sid,r = sorted(episodes,key=lambda v:(v[0],v[1]["number"]))[0]
        summary["episode"] = {"source":f"lol/events_{sid}_grid.jsonl.zst","session":r["session"],
                              "game":r["game"],"game_number":r["number"],"seconds":r["mark"][0],"cursor":r["mark"][1],
                              "perspective":"OBSERVER","basis":"VIRTUAL_FILE_ORDER","historical_receipt":None}
    return summary


def coverage(series):
    raw, ordered, reasons = Counter(),Counter(),Counter()
    for s in series:
        raw.update(s["raw_turns"])
        ordered.update(s["ordered_turns"])
        reasons.update(s["exclusions"])
    return dict(series=len(series),catalog_maps=sum(s["catalog"] for s in series),m01_exclusions=dict(reasons),
                raw_turns=dict(raw),ordered_turns=dict(ordered),raw_series=sum(bool(s["raw_turns"]) for s in series),
                ordered_series=sum(bool(s["ordered_turns"]) for s in series),
                turns_with_pool_field=sum(s["pool_field_turns"] for s in series),
                incomplete_order={k:raw[k]-ordered[k] for k in raw},
                prefix_team_name_maps=sum(m["prefix_names"] for s in series for m in s["maps"]),
                legal_turns=(sum(s["legal_turns"] for s in series) if all("legal_turns" in s for s in series) else None),
                legal_series=(sum(s["legal_turns"] > 0 for s in series)
                              if all("legal_turns" in s for s in series) else None),
                ranking_metrics=None, reason="SEE_REGISTERED_LEAGUE_SEASON_POOL_PILOT")


def inputs():
    return [src.PROTOCOL, Path(src.__file__), Path(__file__), src.ROOT/"uv.lock", src.RUN/"registration.json",
            *[src.projection_path(p) for p in src.PARTS[:-1]]]


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["fit","final"])
    args = parser.parse_args()
    reg = src.read(src.RUN/"registration.json")
    if reg["protocol"] != src.digest(src.PROTOCOL):
        raise RuntimeError("registration changed")
    parts = {}
    for part in src.PARTS[:-1]:
        data = src.read(src.projection_path(part))
        if data["extractor"] != src.digest(Path(src.__file__)) or {s["id"] for s in data["rows"]} != set(reg["parts"][part]):
            raise RuntimeError("development identity mismatch")
        parts[part] = data["rows"]
    paths = inputs()
    weights = src.RUN/"development-models.pkl"
    if args.mode == "fit":
        rows, excluded = temporal_rows(parts)
        bundle = fit(rows)
        dev_macro = macro(parts["cal"], parts["train"]+parts["tune"], src.timestamp(src.EDGES[1]+"T00:00:00Z"))
        src.publish(src.RUN/"development-summary.json",dict(tuning=bundle[2],macro=dev_macro,
                  maps={p:len(r) for p,r in rows.items()},series={p:len({x["id"] for x in r}) for p,r in rows.items()},
                  boundary_exclusions=excluded,
                  coverage={p:coverage(r) for p,r in parts.items()}))
        with weights.open("xb") as f:
            pickle.dump(bundle,f)
        src.publish(src.RUN/"freeze.json",{str(p.name):src.digest(p) for p in paths+[weights]})
        print("Development fits and evaluation code frozen.", {p:len(r) for p,r in rows.items()})
        return
    if src.read(src.RUN/"freeze.json") != {p.name:src.digest(p) for p in paths+[weights]}:
        raise RuntimeError("frozen inputs changed")
    with weights.open("rb") as stream:
        bundle = pickle.load(stream)
    src.publish(src.RUN/"opened.json",{"utc":datetime.now(UTC).isoformat(),"freeze":src.digest(src.RUN/"freeze.json")})
    parts["final"] = src.extract_partition("final",reg)
    src.publish(src.RUN/"final-projection.json",parts["final"])
    rows,excluded = temporal_rows(parts)
    evaluation,preds = score(rows["final"],bundle) if rows["final"] else ({"status":"NO_ELIGIBLE_MAPS"},{})
    src.publish(src.RUN/"individual-predictions.json",{"labels_and_context":rows["final"],
                "predictions":{k:v.tolist() for k,v in preds.items()}})
    dev = [s for part in src.PARTS[:-1] for s in parts[part]]
    result = {"m01":evaluation,"boundary_exclusions":excluded,"m02_and_coverage":coverage(parts["final"]),
              "m06_m07":macro(parts["final"],dev,src.timestamp(src.EDGES[2]+"T00:00:00Z"))}
    evidence = result["m06_m07"].get("episode")
    if evidence:
        evidence.update(source_commit=src.COMMIT, archive_sha256=src.digest(src.SOURCE/evidence["source"]),
                        target="Cloud9 dragon by 10:00", cutoff_seconds=600)
        src.publish(src.RUN/"objective-episode.json",evidence)
    src.publish(src.RUN/"final-summary.json",result)
    print("Final evaluation persisted.")


if __name__ == "__main__":
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=2):
        main()

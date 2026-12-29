"""Chronological experiments. Run from securepay-ml: python src/train.py --help."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score
from behaviour_features import build_features, GROUPS
from data_loader import load, splits
from calibrate import fit_calibrator, calibrated, adequate
from evaluate import metrics, budget_threshold, plots

SEED = 42
VERSION = "wallet-v2"


def atomic_dump(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(obj, tmp)
    os.replace(tmp, path)


def raw_score(model, x, kind):
    if kind == "isolation":
        # Monotone bounded ranking score, explicitly uncalibrated.
        return 1/(1+np.exp(5*model.decision_function(x)))
    return model.predict_proba(x)[:, 1]


def estimator(name, weighted):
    weight = "balanced" if weighted else None
    if name == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(class_weight=weight, max_iter=1000,
                                                                  random_state=SEED))
    if name == "forest":
        return RandomForestClassifier(n_estimators=100, max_depth=14, min_samples_leaf=10,
            max_features="sqrt", max_samples=.3, class_weight=weight, n_jobs=4, random_state=SEED)
    if name == "xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=350, max_depth=5, learning_rate=.06, subsample=.8,
            colsample_bytree=.8, tree_method="hist", n_jobs=4, random_state=SEED)
    if name == "lightgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=350, num_leaves=31, learning_rate=.06,
            class_weight=weight, verbosity=-1, n_jobs=4, random_state=SEED)
    if name == "isolation":
        return IsolationForest(n_estimators=150, max_samples=1024, n_jobs=-1, random_state=SEED)
    if name == "hybrid":
        return estimator("xgboost", weighted)
    raise ValueError(name)


def train_one(name, imbalance, x, y):
    weighted = imbalance == "weights"
    if name == "isolation":
        return estimator(name, False).fit(x[y == 0]), None
    if imbalance in ("ros", "smote", "smotenc"):
        from imblearn.over_sampling import RandomOverSampler, SMOTE, SMOTENC
        # Resample only training feature vectors. Never synthesize identities or sequences.
        # SMOTE uses scaled distances. SMOTENC preserves binary indicator columns.
        scaler = StandardScaler()
        if imbalance == "smotenc":
            binary = [i for i,c in enumerate(x.columns) if c in
                      ("cold_start","missing_history","missing_intraday","new_recipient")]
            numeric = [i for i in range(x.shape[1]) if i not in binary]
            xx = x.to_numpy(copy=True)
            xx[:, numeric] = scaler.fit_transform(xx[:, numeric])
            sampler = SMOTENC(categorical_features=binary, sampling_strategy=.2, random_state=SEED)
            xx, yy = sampler.fit_resample(xx, y)
            xx[:, numeric] = scaler.inverse_transform(xx[:, numeric])
        elif imbalance == "smote":
            xx, yy = SMOTE(sampling_strategy=.2, random_state=SEED).fit_resample(scaler.fit_transform(x), y)
            xx = scaler.inverse_transform(xx)
        else:
            xx, yy = RandomOverSampler(sampling_strategy=.2, random_state=SEED).fit_resample(x, y)
        x, y = pd.DataFrame(xx, columns=x.columns), yy
    model = estimator(name, weighted)
    anomaly = None
    if name == "hybrid":
        anomaly = estimator("isolation", False).fit(x[y == 0])
        x = x.copy()
        x["isolation_score"] = anomaly.decision_function(x)
    if name in ("xgboost", "hybrid") and weighted:
        model.set_params(scale_pos_weight=float((y == 0).sum()/max(1, (y == 1).sum())))
    return model.fit(x, y), anomaly


def predict(bundle, x):
    x = x[bundle["columns"]].copy()
    if bundle.get("anomaly") is not None:
        x["isolation_score"] = bundle["anomaly"].decision_function(x)
    return raw_score(bundle["model"], x, bundle["kind"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", choices=["handbook","banksim"], required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--models", default="logistic,forest,xgboost,isolation")
    p.add_argument("--imbalance", default="original,weights,ros,smote,smotenc")
    p.add_argument("--groups", default="A,B,C")
    p.add_argument("--output", default="results")
    p.add_argument("--cache", default="models/experiments")
    p.add_argument("--budget", type=float, default=10)
    p.add_argument("--no-export", action="store_true", help="Keep the deployed candidate unchanged")
    p.add_argument("--feature-cache", default="data/features.joblib")
    args = p.parse_args()
    out, cache = Path(args.output), Path(args.cache)
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    code_hash = hashlib.sha256(b"".join(Path(__file__).with_name(n).read_bytes() for n in
        ["train.py","behaviour_features.py","data_loader.py","calibrate.py","evaluate.py"])).hexdigest()
    feature_hash = hashlib.sha256(b"".join(Path(__file__).with_name(n).read_bytes() for n in
        ["behaviour_features.py","data_loader.py"])).hexdigest()
    key = (digest, args.dataset, VERSION, feature_hash)
    fc = Path(args.feature_cache)
    cached = joblib.load(fc) if fc.exists() else None
    if cached and cached[0] == key:
        frame, features = cached[1:]
    else:
        print("Loading audited data", flush=True)
        frame = load(args.data, args.dataset)
        print("Building strictly historical features", len(frame), flush=True)
        features = build_features(frame, intraday=args.dataset == "handbook")
        atomic_dump((key, frame, features), fc)
        print("Feature cache saved", fc, flush=True)
    ix = splits(frame.time, args.dataset)
    if any(len(v) == 0 for v in ix.values()):
        raise ValueError("Dataset does not cover frozen split periods")
    y = frame.label.to_numpy()
    for stage in ("train","select","calibrate","policy"):
        if len(np.unique(y[ix[stage]])) < 2:
            raise ValueError(f"{stage} needs both classes")
    rows, winners = [], {}
    for group in args.groups.split(","):
        cols = GROUPS[group]
        for name in args.models.split(","):
            methods = ["original"] if name == "isolation" else args.imbalance.split(",")
            for method in methods:
                if method == "smotenc" and group == "A":
                    print("Skipping SMOTENC for A: no categorical indicators", flush=True)
                    continue
                ident = f"{args.dataset}-{group}-{name}-{method}-{digest[:10]}-{code_hash[:8]}"
                file = cache / (ident+".joblib")
                print("Running", ident, flush=True)
                if file.exists():
                    bundle = joblib.load(file)
                else:
                    tr = ix["train"]
                    start = time.perf_counter()
                    model, anomaly = train_one(name, method, features.iloc[tr][cols], y[tr])
                    bundle = dict(model=model, anomaly=anomaly, columns=cols, kind=name,
                                  train_seconds=time.perf_counter()-start)
                    atomic_dump(bundle, file)
                sel = ix["select"]
                start = time.perf_counter()
                score = predict(bundle, features.iloc[sel])
                latency = (time.perf_counter()-start)*1000/len(sel)
                threshold = budget_threshold(score, args.budget)
                m = metrics(y[sel], score, threshold, probability=name != "isolation")
                row = dict(group=group, model=name, imbalance=method, latency_ms_per_row=latency,
                           train_seconds=bundle["train_seconds"], **{k:v for k,v in m.items() if k != "confusion_matrix"})
                rows.append(row)
                # Prioritize recall within the budget, then AP and measured throughput.
                rank = (m["recall"], m["average_precision"], -latency)
                if group not in winners or rank > winners[group][0]:
                    winners[group] = (rank, bundle, ident, row)
                pd.DataFrame(rows).to_csv(out/"leaderboard.csv", index=False)
    # Freeze candidates and thresholds using calibration/policy periods only.
    frozen = {}
    for group, (_, b, ident, row) in winners.items():
        ca, po = ix["calibrate"], ix["policy"]
        cal = fit_calibrator(predict(b, features.iloc[ca]), y[ca])
        raw = predict(b, features.iloc[po])
        cp = calibrated(cal, raw)
        ok = adequate(y[po], raw, cp) and b["kind"] != "isolation"
        # Rank-only models keep an index when probability quality is inadequate.
        policy_scores = cp if ok else raw
        threshold = budget_threshold(policy_scores, args.budget)
        b = dict(b, calibrator=cal, probability_ok=bool(ok), threshold=threshold,
                 feature_version=VERSION, model_version=f"securepay-behaviour-v2-{ident}",
                 dataset=args.dataset, budget=args.budget)
        frozen[group] = b
        atomic_dump(b, cache/(ident+"-calibrated.joblib"))
    chosen = max(winners, key=lambda g: winners[g][0])
    # Export the chosen behavioural candidate only. A is a baseline.
    eligible = [g for g in winners if g in ("B","C") and winners[g][1]["kind"] != "isolation"]
    if eligible:
        chosen = max(eligible, key=lambda g: winners[g][0])
    report = dict(dataset=args.dataset, sha256=digest, code_hash=code_hash, seed=SEED,
                  budget_per_1000=args.budget, selected_group=chosen,
                  selection="validation recall at budget, AP, then latency", test={})
    te = ix["test"]
    for group, b in frozen.items():
        raw = predict(b, features.iloc[te])
        cp = calibrated(b["calibrator"], raw)
        score = cp if b["probability_ok"] else raw
        m = metrics(y[te], score, b["threshold"], frame.amount.iloc[te], probability=b["kind"] != "isolation" or b["probability_ok"])
        m["calibration_accepted"] = b["probability_ok"]
        cold = features.iloc[te].missing_history.to_numpy().astype(bool)
        m["cold_start"] = metrics(y[te][cold], score[cold], b["threshold"], probability=b["kind"] != "isolation") if cold.any() else None
        if "scenario" in frame:
            scenarios = frame.scenario.iloc[te].to_numpy()
            m["scenario"] = {str(s): metrics(y[te][scenarios==s], score[scenarios==s], b["threshold"], probability=b["kind"] != "isolation")
                             for s in np.unique(scenarios)}
        start = time.perf_counter()
        for i in te[:min(100, len(te))]:
            predict(b, features.iloc[[i]])
        m["inference_ms_per_row"] = (time.perf_counter()-start)*1000/min(100,len(te))
        report["test"][group] = m
        model = b["model"]
        if hasattr(model, "steps"):
            model = model.steps[-1][1]
        imp = getattr(model, "feature_importances_", None)
        if imp is None and hasattr(model, "coef_"):
            imp = np.abs(model.coef_[0])
        if imp is not None:
            imp = imp[:len(b["columns"])]
        plots(y[te], score, b["threshold"], b["columns"], imp, out/"plots"/group)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pd.DataFrame(rows).groupby(["group","model"]).recall.max().unstack().plot.bar()
    plt.ylabel("Validation recall at alert budget"); plt.tight_layout()
    plt.savefig(out/"plots"/"model_comparison.png"); plt.close()
    (out/"metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    if args.dataset == "handbook" and chosen in eligible and not args.no_export:
        atomic_dump(frozen[chosen], cache.parent/"selected.joblib")
        (cache.parent/"feature-schema.json").write_text(json.dumps({k:frozen[chosen][k] for k in
            ["columns","feature_version","model_version","probability_ok","threshold","dataset"]}, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

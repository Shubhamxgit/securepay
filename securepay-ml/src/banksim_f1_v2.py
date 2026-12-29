"""Exploratory BankSim category and past-only activity model.

Earlier versions have already evaluated the benchmark periods. Independent
validation is required before interpreting these results as deployment quality.
"""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
from xgboost import XGBClassifier

from banksim_f1 import DATA, ROOT, period, make_features
from customer_extremes import customer_extremes
from terminal_features import terminal_features
from improve_f1 import best_f1_threshold, measure, write_json

MODELS = ROOT / "models" / "banksim-f1-v2"
RESULTS = ROOT / "results" / "banksim-f1-v2"


def features():
    key, frame, base = joblib.load(DATA / "banksim-features.joblib")
    code = hashlib.sha256(b"".join(Path(__file__).with_name(name).read_bytes()
        for name in ["customer_extremes.py", "terminal_features.py"])).hexdigest()
    path = DATA / "banksim-activity.joblib"
    cached = joblib.load(path) if path.exists() else None
    if cached is not None and cached[0] == (key, code):
        extremes, merchant = cached[1:]
    else:
        print("Building past-only BankSim activity features", flush=True)
        extremes = customer_extremes(frame[["customer", "time", "amount"]])
        merchant = terminal_features(frame[["recipient", "time", "amount"]])
        merchant.columns = [c.replace("terminal_", "merchant_") for c in merchant.columns]
        joblib.dump(((key, code), extremes, merchant), path)
    return frame, base, extremes, merchant, (key, code)


def design(frame, base, extremes, merchant, categories, mode):
    parts = [make_features(frame, base, categories, True)]
    if mode in ("extremes", "both"):
        parts.append(extremes)
    if mode in ("merchant", "both"):
        parts.append(merchant)
    return pd.concat(parts, axis=1)


def train():
    frame, base, extremes, merchant, key = features()
    tr, va = period(frame, 14, 80), period(frame, 80, 100)
    categories = sorted(frame.loc[tr, "category"].unique().tolist())
    y = frame.label.to_numpy()
    MODELS.mkdir(parents=True, exist_ok=True)
    candidates, winner = [], None
    for mode in ["extremes", "merchant", "both"]:
        print("Training", mode, flush=True)
        x = design(frame, base, extremes, merchant, categories, mode)
        model = XGBClassifier(n_estimators=500, max_depth=6, learning_rate=.05,
            subsample=.85, colsample_bytree=.85, tree_method="hist", n_jobs=4,
            random_state=42, eval_metric="aucpr", early_stopping_rounds=35)
        model.fit(x.loc[tr], y[tr], eval_set=[(x.loc[va], y[va])], verbose=False)
        scores = model.predict_proba(x.loc[va])[:, 1]
        threshold = best_f1_threshold(y[va], scores)
        result = measure(y[va], scores, threshold)
        result.update(name=mode, best_iteration=int(model.best_iteration))
        candidates.append(result)
        print(json.dumps(result), flush=True)
        if winner is None or (result["f1"], result["average_precision"]) > (winner["f1"], winner["average_precision"]):
            winner = result
            joblib.dump(dict(model=model, categories=categories, mode=mode, columns=list(x.columns),
                threshold=threshold, data_key=key, validation=result), MODELS / "candidate.joblib")
    write_json(RESULTS / "validation.json", dict(train_days=[14, 79], validation_days=[80, 99],
        candidates=candidates, selected=winner["name"]))


def evaluate():
    bundle = joblib.load(MODELS / "candidate.joblib")
    frame, base, extremes, merchant, key = features()
    if key != bundle["data_key"]:
        raise ValueError("Dataset or feature code changed since training")
    x = design(frame, base, extremes, merchant, bundle["categories"], bundle["mode"])
    y = frame.label.to_numpy()
    results = {}
    for label, start, end in [("holdout_100_119", 100, 120), ("later_144_179", 144, 180)]:
        mask = period(frame, start, end)
        scores = bundle["model"].predict_proba(x.loc[mask, bundle["columns"]])[:, 1]
        results[label] = measure(y[mask], scores, bundle["threshold"])
        print(label, json.dumps(results[label]), flush=True)
    write_json(RESULTS / "evaluation.json", dict(selected=bundle["mode"],
        threshold_selected_on="days 80–99", benchmark_previously_explored=True,
        serving_status="BankSim research only", results=results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["train", "evaluate"])
    args = parser.parse_args()
    (train if args.action == "train" else evaluate)()

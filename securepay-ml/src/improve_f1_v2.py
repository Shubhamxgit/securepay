"""Second exploratory F1 experiment, with rolling customer amount extremes.

The benchmark periods were viewed in v1. Results are exploratory and require
independent real-world validation before deployment.
"""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier

from customer_extremes import customer_extremes
from improve_f1 import DATA, ROOT, load_features, period, best_f1_threshold, measure, write_json

MODELS = ROOT / "models" / "f1-research-v2"
RESULTS = ROOT / "results" / "f1-research-v2"


def features():
    frame, base, terminal, key = load_features()
    digest = hashlib.sha256(Path(__file__).with_name("customer_extremes.py").read_bytes()).hexdigest()
    path = DATA / "customer-extremes.joblib"
    cached = joblib.load(path) if path.exists() else None
    if cached is not None and cached[0] == (key, digest):
        extremes = cached[1]
    else:
        print("Building strictly historical customer extremes", flush=True)
        extremes = customer_extremes(frame[["customer", "time", "amount"]])
        joblib.dump(((key, digest), extremes), path)
    return frame, base, terminal, extremes, (key, digest)


def train():
    frame, base, terminal, extremes, key = features()
    y = frame.label.to_numpy()
    tr, va = period(frame, 14, 80), period(frame, 80, 100)
    MODELS.mkdir(parents=True, exist_ok=True)
    candidates, winner = [], None
    for name, use_terminal, weight in [("extremes", False, 1),
            ("extremes_terminal", True, 1), ("extremes_weighted", True, 8)]:
        print("Training", name, flush=True)
        x = pd.concat([base, extremes] + ([terminal] if use_terminal else []), axis=1)
        model = XGBClassifier(n_estimators=700, max_depth=6, learning_rate=.06,
            subsample=.85, colsample_bytree=.85, min_child_weight=2,
            tree_method="hist", max_bin=256, n_jobs=4, random_state=42,
            scale_pos_weight=weight, eval_metric="aucpr", early_stopping_rounds=40)
        model.fit(x.loc[tr], y[tr], eval_set=[(x.loc[va], y[va])], verbose=False)
        scores = model.predict_proba(x.loc[va])[:, 1]
        threshold = best_f1_threshold(y[va], scores)
        result = measure(y[va], scores, threshold)
        result.update(name=name, best_iteration=int(model.best_iteration), weight=weight)
        candidates.append(result)
        print(json.dumps(result), flush=True)
        if winner is None or (result["f1"], result["average_precision"]) > (winner["f1"], winner["average_precision"]):
            winner = result
            joblib.dump(dict(model=model, columns=list(x.columns), terminal=use_terminal,
                threshold=threshold, data_key=key, validation=result), MODELS / "candidate.joblib")
    write_json(RESULTS / "validation.json", dict(train_days=[14, 79], validation_days=[80, 99],
        candidates=candidates, selected=winner["name"]))
    print("Frozen candidate:", winner["name"], flush=True)


def evaluate():
    bundle = joblib.load(MODELS / "candidate.joblib")
    frame, base, terminal, extremes, key = features()
    if key != bundle["data_key"]:
        raise ValueError("Dataset or feature code changed since training")
    x = pd.concat([base, extremes] + ([terminal] if bundle["terminal"] else []), axis=1)
    y = frame.label.to_numpy()
    results = {}
    for label, start, end in [("holdout_100_119", 100, 120), ("later_146_182", 146, 183)]:
        mask = period(frame, start, end)
        scores = bundle["model"].predict_proba(x.loc[mask, bundle["columns"]])[:, 1]
        results[label] = measure(y[mask], scores, bundle["threshold"])
        print(label, json.dumps(results[label]), flush=True)
    write_json(RESULTS / "evaluation.json", dict(selected=bundle["validation"]["name"],
        threshold_selected_on="days 80–99", benchmark_previously_explored=True,
        serving_status="research only", results=results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["train", "evaluate"])
    args = parser.parse_args()
    (train if args.action == "train" else evaluate)()

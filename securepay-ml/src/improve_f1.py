"""Explore F1 with past-only terminal features. Run from securepay-ml.

Train and freeze on days 14–99, then evaluate on days 100–119 and 146–182.
The Handbook benchmark has been explored previously, so these are not blind
external test results. This model is research-only until serving is implemented.
"""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from xgboost import XGBClassifier

from data_loader import ORIGIN
from terminal_features import terminal_features

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MODELS = ROOT / "models" / "f1-research"
RESULTS = ROOT / "results" / "f1-research"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load_features():
    key, frame, base = joblib.load(DATA / "handbook-features.joblib")
    if key[1] != "handbook":
        raise ValueError("Expected Handbook cache")
    code_hash = hashlib.sha256(Path(__file__).with_name("terminal_features.py").read_bytes()).hexdigest()
    terminal_cache = DATA / "terminal-features.joblib"
    cached = joblib.load(terminal_cache) if terminal_cache.exists() else None
    if cached is not None and cached[0] == (key, code_hash):
        extra = cached[1]
    else:
        print("Building past-only terminal features", flush=True)
        extra = terminal_features(frame[["time", "amount", "recipient"]])
        joblib.dump(((key, code_hash), extra), terminal_cache)
    return frame, base.astype("float32"), extra, key


def best_f1_threshold(y, scores):
    p, r, thresholds = precision_recall_curve(y, scores)
    f1 = np.divide(2*p[:-1]*r[:-1], p[:-1]+r[:-1],
                   out=np.zeros(len(thresholds)), where=(p[:-1]+r[:-1]) > 0)
    # Predictions use >=, matching sklearn's threshold convention.
    return float(thresholds[int(np.argmax(f1))])


def measure(y, scores, threshold):
    pred = scores >= threshold
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y, pred, labels=[0, 1]).ravel())
    precision = tp / max(1, tp+fp)
    recall = tp / max(1, tp+fn)
    return dict(rows=len(y), fraud=int(np.sum(y)), threshold=threshold,
                f1=2*tp/max(1, 2*tp+fp+fn), precision=precision, recall=recall,
                alerts_per_1000=1000*(tp+fp)/len(y),
                average_precision=float(average_precision_score(y, scores)),
                confusion=dict(tn=tn, fp=fp, fn=fn, tp=tp))


def period(frame, start, end):
    day = (frame.time.to_numpy()-ORIGIN)//86400
    return (day >= start) & (day < end)


def train():
    frame, base, extra, key = load_features()
    y = frame.label.to_numpy()
    tr, va = period(frame, 14, 80), period(frame, 80, 100)
    if len(np.unique(y[tr])) < 2 or len(np.unique(y[va])) < 2:
        raise ValueError("Training and validation require both classes")
    MODELS.mkdir(parents=True, exist_ok=True)
    candidates = []
    for name, terminal, weight in [("customer", False, 1), ("terminal", True, 1),
                                    ("terminal_weighted", True, 8)]:
        print("Training", name, flush=True)
        x = pd.concat([base, extra], axis=1) if terminal else base
        model = XGBClassifier(n_estimators=600, max_depth=6, learning_rate=.06,
            subsample=.85, colsample_bytree=.85, min_child_weight=2,
            tree_method="hist", max_bin=256, n_jobs=4, random_state=42,
            scale_pos_weight=weight, eval_metric="aucpr", early_stopping_rounds=35)
        model.fit(x.loc[tr], y[tr], eval_set=[(x.loc[va], y[va])], verbose=False)
        scores = model.predict_proba(x.loc[va])[:, 1]
        threshold = best_f1_threshold(y[va], scores)
        result = measure(y[va], scores, threshold)
        result.update(name=name, best_iteration=int(model.best_iteration), weight=weight)
        candidates.append(result)
        print(json.dumps(result), flush=True)
        if len(candidates) == 1 or (result["f1"], result["average_precision"]) > (winner["f1"], winner["average_precision"]):
            winner = result
            joblib.dump(dict(model=model, columns=list(x.columns), terminal=terminal,
                             threshold=threshold, data_key=key, validation=result), MODELS / "candidate.joblib")
    write_json(RESULTS / "validation.json", dict(data_key=key, train_days=[14, 79],
        validation_days=[80, 99], candidates=candidates, selected=winner["name"]))
    print("Frozen candidate:", winner["name"], flush=True)


def evaluate():
    bundle = joblib.load(MODELS / "candidate.joblib")
    frame, base, extra, key = load_features()
    if key != bundle["data_key"]:
        raise ValueError("Dataset changed since training")
    x = pd.concat([base, extra], axis=1) if bundle["terminal"] else base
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

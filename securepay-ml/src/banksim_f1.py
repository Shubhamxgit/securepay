"""Category-aware BankSim F1 experiment, separate from wallet serving.

Category is available on each BankSim transaction. No demographic fields,
merchant identifiers, fraud labels or future observations enter the features.
"""
import argparse
import json

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier

from improve_f1 import ROOT, DATA, best_f1_threshold, measure, write_json

MODELS = ROOT / "models" / "banksim-f1"
RESULTS = ROOT / "results" / "banksim-f1"


def period(frame, start, end):
    day = frame.time.to_numpy()//86400
    return (day >= start) & (day < end)


def make_features(frame, base, categories, history):
    known = frame.category.where(frame.category.isin(categories))
    cat = pd.Categorical(known, categories=categories)
    encoded = pd.get_dummies(cat, dtype=np.float32)
    encoded.columns = ["category_" + str(c) for c in encoded.columns]
    encoded = encoded.reset_index(drop=True)
    amounts = base[["log_amount"]].reset_index(drop=True)
    return pd.concat([base.reset_index(drop=True) if history else amounts, encoded], axis=1)


def train():
    key, frame, base = joblib.load(DATA / "banksim-features.joblib")
    if key[1] != "banksim" or "category" not in frame:
        raise ValueError("BankSim category data required")
    tr, va = period(frame, 14, 80), period(frame, 80, 100)
    categories = sorted(frame.loc[tr, "category"].unique().tolist())
    y = frame.label.to_numpy()
    MODELS.mkdir(parents=True, exist_ok=True)
    candidates, winner = [], None
    for name, history, weight in [("category_amount", False, 1),
            ("category_history", True, 1), ("category_history_weighted", True, 5)]:
        x = make_features(frame, base, categories, history)
        model = XGBClassifier(n_estimators=400, max_depth=5, learning_rate=.06,
            subsample=.85, colsample_bytree=.85, tree_method="hist", n_jobs=4,
            random_state=42, scale_pos_weight=weight, eval_metric="aucpr", early_stopping_rounds=30)
        print("Training", name, flush=True)
        model.fit(x.loc[tr], y[tr], eval_set=[(x.loc[va], y[va])], verbose=False)
        scores = model.predict_proba(x.loc[va])[:, 1]
        threshold = best_f1_threshold(y[va], scores)
        result = measure(y[va], scores, threshold)
        result.update(name=name, best_iteration=int(model.best_iteration))
        candidates.append(result)
        print(json.dumps(result), flush=True)
        if winner is None or (result["f1"], result["average_precision"]) > (winner["f1"], winner["average_precision"]):
            winner = result
            joblib.dump(dict(model=model, categories=categories, history=history,
                columns=list(x.columns), threshold=threshold, data_key=key,
                validation=result), MODELS / "candidate.joblib")
    write_json(RESULTS / "validation.json", dict(train_days=[14, 79], validation_days=[80, 99],
        candidates=candidates, selected=winner["name"]))


def evaluate():
    bundle = joblib.load(MODELS / "candidate.joblib")
    key, frame, base = joblib.load(DATA / "banksim-features.joblib")
    if key != bundle["data_key"]:
        raise ValueError("Dataset changed since training")
    x = make_features(frame, base, bundle["categories"], bundle["history"])
    y = frame.label.to_numpy()
    results = {}
    for label, start, end in [("holdout_100_119", 100, 120), ("later_144_179", 144, 180)]:
        mask = period(frame, start, end)
        scores = bundle["model"].predict_proba(x.loc[mask, bundle["columns"]])[:, 1]
        results[label] = measure(y[mask], scores, bundle["threshold"])
        print(label, json.dumps(results[label]), flush=True)
    write_json(RESULTS / "evaluation.json", dict(selected=bundle["validation"]["name"],
        threshold_selected_on="days 80–99", benchmark_previously_explored=True,
        serving_status="BankSim research only", results=results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["train", "evaluate"])
    args = parser.parse_args()
    (train if args.action == "train" else evaluate)()

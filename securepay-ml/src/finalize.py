"""Fit policy bands for the selected frozen candidate and record policy results."""
import argparse
import json
import time
from pathlib import Path
import joblib
import numpy as np
from data_loader import splits
from train import predict, atomic_dump
from calibrate import calibrated
from risk_policy import fit_policy, policy_metrics
from evaluate import metrics


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", required=True)
    p.add_argument("--models", default="models")
    p.add_argument("--results", default="results/handbook")
    args = p.parse_args()
    _, frame, features = joblib.load(args.cache)
    models = Path(args.models)
    b = joblib.load(models/"selected.joblib")
    ix = splits(frame.time, b["dataset"])
    def scores(rows):
        raw = predict(b, features.iloc[rows])
        return calibrated(b["calibrator"], raw) if b["probability_ok"] else raw
    policy = fit_policy(scores(ix["policy"]), b["budget"])
    b["policy"] = policy
    atomic_dump(b, models/"selected.joblib")
    schema = models/"feature-schema.json"
    data = json.loads(schema.read_text())
    data["policy"] = policy
    schema.write_text(json.dumps(data, indent=2))
    report = Path(args.results)/"policy.json"
    decisions = policy_metrics(frame.label.iloc[ix["test"]], scores(ix["test"]), policy)
    legitimate = sum(v["legitimate"] for v in decisions.values())
    rates = dict(
        legitimate_hold_rate=decisions["ON_HOLD"]["legitimate"]/max(1, legitimate),
        legitimate_reject_rate=decisions["REJECTED"]["legitimate"]/max(1, legitimate),
        legitimate_review_rate=sum(decisions[a]["legitimate"] for a in ("VERIFY","ON_HOLD","REJECTED"))/max(1, legitimate))
    report.write_text(json.dumps(dict(policy=policy, budget_per_1000=b["budget"],
        hold_fraction=.3, reject_fraction=.05,
        test=decisions, rates=rates), indent=2))
    te = ix["test"]
    y = frame.label.iloc[te].to_numpy()
    score = scores(te)
    test = metrics(y, score, policy["verify"], frame.amount.iloc[te])
    test["legitimate_alert_rate"] = test.pop("legitimate_hold_rate")
    test["legitimate_hold_rate"] = rates["legitimate_hold_rate"]
    cold = features.iloc[te].missing_history.to_numpy().astype(bool)
    test["cold_start"] = metrics(y[cold], score[cold], policy["verify"]) if cold.any() else None
    if "scenario" in frame:
        scenario = frame.scenario.iloc[te].to_numpy()
        test["scenario"] = {str(s): metrics(y[scenario==s], score[scenario==s], policy["verify"])
                            for s in np.unique(scenario)}
    start = time.perf_counter()
    for i in te[:min(100, len(te))]:
        scores([i])
    test["inference_ms_per_row"] = (time.perf_counter()-start)*1000/min(100,len(te))
    (Path(args.results)/"selected-evaluation.json").write_text(json.dumps(dict(
        model_version=b["model_version"], calibration_accepted=b["probability_ok"], test=test), indent=2))


if __name__ == "__main__":
    main()

"""Select a behavioural candidate using validation data and calibration status only."""
import argparse
import json
from pathlib import Path
import joblib
import pandas as pd
from train import atomic_dump


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", nargs="+", required=True)
    p.add_argument("--cache", default="models/experiments")
    p.add_argument("--models", default="models")
    p.add_argument("--output", default="results/selection.json")
    args = p.parse_args()
    candidates = []
    for directory in map(Path, args.results):
        meta = json.loads((directory/"metrics.json").read_text())
        lb = pd.read_csv(directory/"leaderboard.csv")
        for group in ("B", "C"):
            rows = lb[(lb.group == group) & (lb.model != "isolation")]
            if rows.empty:
                continue
            r = rows.sort_values(["recall","average_precision","latency_ms_per_row"],
                                 ascending=[False,False,True]).iloc[0]
            ident = f"{meta['dataset']}-{group}-{r.model}-{r.imbalance}-{meta['sha256'][:10]}-{meta['code_hash'][:8]}"
            path = Path(args.cache)/(ident+"-calibrated.joblib")
            if not path.exists():
                continue
            bundle = joblib.load(path)
            if bundle["dataset"] != "handbook":
                continue
            candidates.append((bool(bundle["probability_ok"]), float(r.recall),
                float(r.average_precision), -float(r.latency_ms_per_row), path, directory, group, ident))
    if not candidates:
        raise ValueError("No calibrated behavioural candidate found")
    # Prefer candidates passing the independent calibration gate, then validation
    # recall at budget, AP and measured latency. No test metric enters this ranking.
    win = max(candidates, key=lambda c: c[:4])
    ok, recall, ap, negative_latency, path, directory, group, ident = win
    b = joblib.load(path)
    model_dir = Path(args.models); model_dir.mkdir(parents=True, exist_ok=True)
    atomic_dump(b, model_dir/"selected.joblib")
    schema = {k:b[k] for k in ["columns","feature_version","model_version","probability_ok","threshold","dataset"]}
    (model_dir/"feature-schema.json").write_text(json.dumps(schema, indent=2))
    out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(candidate=ident, source=str(directory), group=group,
        calibration_accepted=ok, validation_recall=recall, validation_ap=ap,
        validation_latency_ms_per_row=-negative_latency,
        rule="calibration gate, validation recall at budget, AP, latency"), indent=2))


if __name__ == "__main__":
    main()

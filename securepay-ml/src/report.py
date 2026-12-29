"""Create a research report from measured experiment outputs."""
import argparse
import json
from pathlib import Path
import pandas as pd


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    args = p.parse_args()
    root = Path(args.results)
    m = json.loads((root/"metrics.json").read_text())
    lb = pd.read_csv(root/"leaderboard.csv")
    selected = m["selected_group"]
    best = lb.sort_values(["recall","average_precision","latency_ms_per_row"],
                          ascending=[False,False,True]).groupby("group").first()
    lines = ["# SecurePay fraud detection research report", "",
        f"Dataset: {m['dataset']}. SHA-256: `{m['sha256']}`. Seed: {m['seed']}.",
        f"Selection uses {m['selection']}, with a budget of {m['budget_per_1000']} alerts per 1,000.",
        "", "## Method",
        "The benchmarks are synthetic. Handbook models card transactions and terminals. BankSim models merchant payments in daily steps. Neither establishes real wallet performance.",
        "Customer histories use strictly earlier observations, with tied times scored before history updates. Labels, scenarios and identifiers are excluded from predictors. History includes observed events, while the wallet uses settled payments.",
        "The model shares parameters across customers and uses individual historical aggregates. A uses transaction features, B adds behaviour, C adds recipient context. D applies calibrated or index-based policy bands to the selected behavioural model.",
        "The chronological train, selection, calibration, policy and test periods are separate. Resampling is confined to training vectors. Synthetic resampling may create implausible feature combinations.",
        "Logistic regression uses standardized inputs and a linear log-odds model. Random forest uses 100 trees, depth 14, minimum leaf size 10 and 30% bootstrap samples. XGBoost uses 350 histogram trees, depth 5 and learning rate 0.06. Isolation Forest uses 150 trees on legitimate training events. The hybrid adds its isolation score to XGBoost. LightGBM uses 350 trees and 31 leaves.",
        "", "## Model configuration and validation",
        "See leaderboard.csv for measured model, imbalance, recall, precision, AP, latency and training time. The leading candidate in each group is shown below.", ""]
    for group, row in best.iterrows():
        lines.append(f"- {group}: {row['model']}, {row['imbalance']}, validation recall {row['recall']:.4f}, AP {row['average_precision']:.4f}.")
    lines += ["", "### Imbalance comparisons",
              "The leaderboard records each executed method. The best method below is based on validation recall at the review budget, then AP."]
    for (group, model), rows in lb.groupby(["group","model"]):
        row = rows.sort_values(["recall","average_precision"], ascending=False).iloc[0]
        lines.append(f"- {group} / {model}: {row['imbalance']} (recall {row['recall']:.4f}, AP {row['average_precision']:.4f}).")
    lines += ["", "## Frozen test results", f"Selected behavioural group: {selected}.", ""]
    for group, result in m["test"].items():
        lines.append(f"- {group}: precision {result['precision']:.4f}, recall {result['recall']:.4f}, F1 {result['f1']:.4f}, "
                     f"AP {result['average_precision']:.4f}, alerts/1,000 {result['alerts_per_1000']:.2f}, "
                     f"Brier {result['brier']:.6f}, log loss {result['log_loss']:.6f}, "
                     f"single-row inference {result['inference_ms_per_row']:.3f} ms. "
                     f"Calibration accepted: {result['calibration_accepted']}.")
    if "A" in m["test"] and selected in m["test"]:
        a, b = m["test"]["A"], m["test"][selected]
        lines += ["", f"Behavioural change versus A: recall {b['recall']-a['recall']:+.4f}, "
                  f"AP {b['average_precision']-a['average_precision']:+.4f}, "
                  f"legitimate hold rate {b['legitimate_hold_rate']-a['legitimate_hold_rate']:+.4f}."]
    if (root/"policy.json").exists():
        lines += ["", "## Risk policy", "Policy bands were fitted on the policy period. Counts below are from the frozen test period.",
                  "```json", (root/"policy.json").read_text(), "```"]
    if (root/"selected-evaluation.json").exists():
        selected_result = json.loads((root/"selected-evaluation.json").read_text())
        lines += ["", "## Selected deployment candidate",
                  f"Model version: `{selected_result['model_version']}`.",
                  f"Calibration accepted: {selected_result['calibration_accepted']}.",
                  "The selection file records the validation-based ranking across executed comparisons.",
                  "```json", json.dumps(selected_result["test"], indent=2), "```"]
    lines += ["", "## Limitations",
        "Benchmark scores and calibration may drift substantially on real wallet data. Terminal identity is a proxy for a beneficiary. Scenario labels are used only for evaluation. Model contributions describe associations, not causes. Latency excludes network and database time.",
        "", "## Reproduction",
        "Run the notebook or follow README.md. Metrics and plots are generated from the supplied data and saved artifacts.",
        "", "## Viva questions",
        "- Why chronological splits? They simulate scoring future events using only information available earlier.",
        "- Why average precision? Fraud is rare and accuracy can hide poor detection.",
        "- Why separate calibration? Ranking scores can be useful without representing probabilities.",
        "- Why hold outside the scorer? Java owns settlement and enforces the final decision.",
        "- What is cold start? A customer has too little earlier history for a reliable personal comparison."]
    (root/"research-report.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()

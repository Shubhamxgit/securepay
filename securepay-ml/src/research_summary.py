"""Summarize executed experiments without inventing missing measurements."""
import argparse
import json
from pathlib import Path
import shutil
import pandas as pd


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", default="results")
    args = p.parse_args()
    root = Path(args.results)
    lines = ["# SecurePay research summary", "",
        "All transaction benchmarks are synthetic. Handbook terminals and BankSim merchants serve as recipient proxies. "
        "History contains earlier observed events, including fraudulent events. The wallet uses settled events. "
        "These differences limit transfer to real payments.", "",
        "## Method",
        "A uses transaction amount and time. B adds individual history. C adds recipient context. D applies risk bands "
        "to a selected behavioural candidate. Equal timestamps share the same prior history. Raw IDs, fraud labels "
        "and scenario identifiers are excluded from predictors.",
        "The fixed chronological periods separate training, model selection, calibration, policy selection and testing. "
        "Resampling occurs on training vectors only. SMOTE can produce implausible combinations of features.",
        "The budget is 10 alerts per 1,000. Selection prefers a passed calibration gate, then validation recall at "
        "budget, average precision and latency. Policy bands use the full, 30% and 5% shares of the review budget.",
        "", "## Executed imbalance comparisons"]
    tables = []
    for folder in ["handbook","imbalance","xgb-imbalance","extra","banksim"]:
        f = root/folder/"leaderboard.csv"
        if f.exists():
            t = pd.read_csv(f)
            t["dataset"] = "banksim" if folder == "banksim" else "handbook"
            tables.append(t)
    if tables:
        all_rows = pd.concat(tables, ignore_index=True).drop_duplicates(["dataset","group","model","imbalance"])
        all_rows.to_csv(root/"combined-leaderboard.csv", index=False)
        all_rows.to_csv(root/"leaderboard.csv", index=False)
        for (dataset, group, model), part in all_rows.groupby(["dataset","group","model"]):
            best = part.sort_values(["recall","average_precision","latency_ms_per_row"],
                                    ascending=[False,False,True]).iloc[0]
            methods = ", ".join(part.imbalance)
            lines.append(f"- {dataset} / {group} / {model} ({methods}): best validation method "
                f"{best.imbalance}, recall {best.recall:.4f}, AP {best.average_precision:.4f}.")
    if (root/"selection.json").exists():
        selection = json.loads((root/"selection.json").read_text())
        lines += ["", "## Selected candidate", "```json", json.dumps(selection, indent=2), "```"]
    selected = root/"handbook"/"selected-evaluation.json"
    if selected.exists():
        lines += ["", "## Frozen selected test results", "```json", selected.read_text(), "```"]
    policy = root/"handbook"/"policy.json"
    if policy.exists():
        lines += ["", "## Risk policy test counts", "```json", policy.read_text(), "```"]
    lines += ["", "## Independent benchmarks"]
    for dataset in ["handbook","banksim"]:
        f = root/dataset/"metrics.json"
        if f.exists():
            m = json.loads(f.read_text())
            a, b = m["test"].get("A"), m["test"].get(m["selected_group"])
            if a and b:
                lines.append(f"- {dataset}: core behavioural group {m['selected_group']} versus A, "
                    f"AP {b['average_precision']:.4f} versus {a['average_precision']:.4f}, "
                    f"recall {b['recall']:.4f} versus {a['recall']:.4f}, "
                    f"legitimate alert rate {b['legitimate_hold_rate']:.4f} versus {a['legitimate_hold_rate']:.4f}.")
    neural = root/"neural"
    if neural.exists():
        lines += ["", "## Neural pilots",
            "Pilot results use the recorded training-row limits and epochs. They are excluded from deployment selection. "
            "CNN-LSTM was not run because the simpler sequence pilots did not justify added complexity."]
        for f in sorted(neural.glob("*.json")):
            m = json.loads(f.read_text())
            lines.append(f"- {m['kind']} / length {m['length']}: {m['training_rows']} training rows, "
                f"{m['epochs']} epochs, validation AP {m['selection_ap']:.4f}, "
                f"test AP {m['test']['average_precision']:.4f}.")
    phish = root/"phishing-url.json"
    if phish.exists():
        m = json.loads(phish.read_text())["test"]
        lines += ["", "## Separate URL experiment",
            f"PhiUSIIL hostname-grouped test AP {m['average_precision']:.4f}, recall {m['recall']:.4f}. "
            "Prasad and Chandra, UCI PhiUSIIL, CC BY 4.0. No URLs were visited."]
    lines += ["QR image classification was not evaluated because no labelled QR image dataset was supplied. "
              "The separate image experiment accepts labelled image folders."]
    latency = root/"service-latency.json"
    if latency.exists():
        lines += ["", "## Service latency", "```json", latency.read_text(), "```"]
    aggregate = {}
    for name, path in [("selection", root/"selection.json"),
                       ("selected", root/"handbook"/"selected-evaluation.json"),
                       ("policy", root/"handbook"/"policy.json"),
                       ("handbook", root/"handbook"/"metrics.json"),
                       ("banksim", root/"banksim"/"metrics.json"),
                       ("phishing", phish), ("service_latency", latency)]:
        if path.exists():
            aggregate[name] = json.loads(path.read_text())
    (root/"metrics.json").write_text(json.dumps(aggregate, indent=2), encoding="utf-8")
    if (root/"selection.json").exists():
        selection = json.loads((root/"selection.json").read_text())
        folder = Path(selection["source"]).name
        src = root/folder/"plots"/selection["group"]
        dest = root/"plots"
        if src.exists():
            dest.mkdir(parents=True, exist_ok=True)
            for plot in src.glob("*.png"):
                shutil.copy2(plot, dest/plot.name)
        comparison = root/"handbook"/"plots"/"model_comparison.png"
        if comparison.exists():
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(comparison, dest/comparison.name)
    lines += ["", "## Architecture and limitations",
        "Logistic regression uses standardized inputs. Random forest uses bounded-depth trees. XGBoost and LightGBM "
        "use boosted trees. Isolation Forest ranks anomalies and the hybrid adds its score to XGBoost. "
        "Neural pilots use dense networks, an autoencoder or masked customer event sequences. "
        "SHAP contributions describe associations. Calibration on a synthetic benchmark does not establish "
        "real wallet probability calibration. Timing reflects the local machine and concurrent workloads.",
        "Benchmark amounts use their original units. Wallet inputs use INR without conversion, so amount-based "
        "features can shift substantially in deployment.",
        "", "## Reproduction and viva",
        "See README.md for commands and each dataset's research-report.md for detailed metrics and viva questions. "
        "The Java ledger retains settlement authority. Held and rejected payments do not move balances."]
    (root/"research-report.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()

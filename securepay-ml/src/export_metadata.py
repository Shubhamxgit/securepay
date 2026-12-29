"""Export selected calibration and preprocessing components."""
import argparse
import json
from pathlib import Path
import joblib
from behaviour_features import encode


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", default="models")
    args = p.parse_args()
    root = Path(args.models)
    b = joblib.load(root/"selected.joblib")
    joblib.dump(b["calibrator"], root/"calibrator.joblib")
    joblib.dump(dict(encoder=encode, columns=b["columns"], feature_version=b["feature_version"]),
                root/"preprocessing.joblib")
    (root/"model-version.txt").write_text(b["model_version"]+"\n", encoding="utf-8")
    (root/"preprocessing.json").write_text(json.dumps(dict(
        implementation="behaviour_features.encode", feature_version=b["feature_version"],
        columns=b["columns"], timestamp="Unix seconds UTC",
        history="Strictly prior customer aggregates"), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

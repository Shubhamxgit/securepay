# SecurePay fraud research

This project trains shared models on individual, strictly prior customer histories. The Colab notebook embeds the scripts and can be run top to bottom. Traditional models run on CPU. The optional PyTorch experiments use CUDA when available.

## Setup

Use Python 3.12 or newer and a virtual environment. Install dependencies from this directory.

```sh
python -m venv .venv
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Activate the environment before the install and subsequent commands. Model artifacts use joblib and must be treated as trusted code. Load only artifacts you generated or verified.

## Data

The primary dataset is the [Fraud Detection Handbook simulator](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html). Download its audited archive with the command below. The loader verifies the supplied audit checksum and reads numeric pickle literals without executing pickle instructions. A reviewed CSV with the documented Handbook columns is also accepted.

```sh
python -c "import sys; sys.path.insert(0,'src'); from data_loader import download_handbook; download_handbook('data/handbook.zip')"
```

For [BankSim](https://www.kaggle.com/datasets/ealaxi/banksim1), download the authorized Kaggle archive and place it at `data/bank.zip`. The loader expects `bs140513_032310.csv` inside, or accepts the CSV directly. The audited archive SHA-256 is `3bfd0c2bfbdec83ad36eed499eaf38c6951c36be864ecbe30f3bcb7d84895f66`.

## Train and resume

```sh
python src/train.py --dataset handbook --data data/handbook.zip --imbalance original,weights
python src/select_candidate.py --results results --output results/selection.json
python src/finalize.py --cache data/features.joblib --results results
python src/export_metadata.py
python src/report.py --results results
python src/train.py --dataset banksim --data data/bank.zip --imbalance original,weights --output results/banksim --feature-cache data/banksim-features.joblib
```

The default feature cache name `data/features.joblib` is used by the first command. For multiple datasets specify distinct cache paths. Cached experiments are keyed by data and code hashes. A changed configuration runs a new experiment. Model and feature caches may require several GB of disk. The full benchmark can take considerable CPU time.

Additional comparisons can be run with `--models logistic,forest,xgboost,lightgbm,isolation,hybrid` and `--imbalance original,weights,ros,smote,smotenc`. Isolation Forest is fitted on legitimate training events and produces a ranking score. Hybrid adds an isolation score to XGBoost. Resampling is restricted to training feature vectors. SMOTE and SMOTENC can create unrealistic combinations of derived features.

For neural experiments install PyTorch for your platform, then run for example

```sh
python src/neural.py --cache data/features.joblib --dataset handbook --kind lstm --length 10 --output results/lstm-10.json
```

Kinds include dense, autoencoder, lstm, gru, cnn and cnn_lstm. Sequence lengths 10 and 30 use real earlier customer events with masks and time gaps. Checkpoints resume at the last completed epoch. Neural results are research candidates and are not exported to the wallet service.

The local CPU pilots used one epoch and a deterministic 20,000-row training subset. Resume the LSTM pilot with `python src/neural.py --cache data/handbook-features.joblib --dataset handbook --kind lstm --length 30 --epochs 1 --train-limit 20000 --output results/neural/lstm-30.json`. Remove the training limit and choose a new output name for a full experiment.

## Method

Handbook days 0–13 warm history, 14–99 train, 100–119 select, 120–132 calibrate, 133–145 choose policy and 146–182 test. BankSim uses daily steps with the same first four boundaries, policy through step 143 and test through step 179. Equal timestamps are scored before any history updates. BankSim has no intraday information. The Handbook contains 42 zero-value events, retained for benchmark fidelity. Wallet payments must be positive.

Experiment A uses transaction amount and time. B adds historical amount statistics, ratios, velocity and hour patterns. C adds recipient context and BankSim category preference. Raw identities, fraud labels and scenario IDs never enter the predictor. Historical benchmark events include both legitimate and fraudulent observations. The wallet uses completed payments only, which introduces a deployment distribution difference.

Candidates within each group are ranked by validation recall at a budget of 10 alerts per 1,000, then average precision and measured batch latency. The cross-experiment selector prefers candidates passing the independent calibration gate, then uses the same validation ranking. A sigmoid is fitted on the calibration period. A separate policy period checks Brier score against a constant baseline and log loss against raw scores. If the gate fails, the service returns a risk index. The policy period sets verification, hold and rejection thresholds at the full, 30% and 5% shares of the review budget. Ties use strict greater-than comparisons. These bands are academic defaults and can be adjusted through `fit_policy`. Final test metrics are calculated after the candidates and thresholds are frozen.

Outputs include validation leaderboards, final metrics, plots, selected model and schema. The selected model is a behavioural Handbook candidate. A benchmark calibration pass provides an estimate for that synthetic population only. It does not validate probabilities for real SecurePay users.

In the binary experiment metrics, `legitimate_hold_rate` denotes the fraction of legitimate rows above the alert threshold. The finalized policy report separates verification, holds and rejections and reports their individual rates.

## Colab and deployment

Open `SecurePay_Fraud_Detection.ipynb` in Colab. Drive saving is enabled by default. Optional cells control resampling, extra models, BankSim and neural runs. Download the model and results archives from the final cell. Keep model artifacts private and trusted.

Copy `selected.joblib` and `feature-schema.json` into `securepay-ml/models/`. Run Compose from the repository root with the usual wallet setup. The risk container requires the selected model by default. `RISK_MODE=SHADOW` records model outputs without using them for decisions. `RISK_SCORER=mock` is an explicit test option whose predictions cannot drive required-mode payments. A missing or incompatible model makes `/ready` and assessment unavailable. Java retains settlement authority and holds uncertain required-mode assessments.

The canonical FastAPI implementation is in the repository's `fraud-service/` directory. The entry point in `securepay-ml/fraud-service/` runs that implementation locally. Build its Dockerfile with the repository root as the build context.

The service uses the wallet-v2 aggregate contract. Tree explanations use SHAP contributions where supported. History observations are separately labelled. No score is permitted to authorize settlement. Model responses and feature snapshots are checked again before settlement.

Measure the local FastAPI stack and explanation latency with `python fraud-service/benchmark.py --output securepay-ml/results/service-latency.json` from the repository root. This excludes network and Java time.

## Limitations

These are synthetic card and merchant benchmarks. A terminal is a proxy for a beneficiary. The simulator contains deliberately strong patterns, and the prior audit inspected test-period coverage. Real wallets need representative labelled data, independent calibration, drift monitoring and fresh evaluation. The QR scanner performs local decoding and lexical checks. No unknown URLs are visited.

The model uses amounts in the benchmark's original units. The wallet supplies INR amounts without a currency conversion. This distribution mismatch is a further reason to keep the model in shadow mode until it is retrained and calibrated on representative wallet data.

## F1 benchmark

The category-aware BankSim XGBoost model adds past-only customer and merchant activity. It reached **88.08% F1**, **91.16% precision**, and **85.21% recall** on steps 144–179 at 10.10 alerts per 1,000 transactions. On steps 100–119 it reached 87.13% F1. Training used steps 14–79. Candidate and threshold selection used steps 80–99. These synthetic benchmark periods were explored in earlier experiments.

The [BankSim model](models/banksim-f1-v2/candidate.joblib) is for offline benchmark scoring. The SecurePay service uses the separate `wallet-v2` feature schema. The best [Handbook F1 experiment](results/f1-research-v2/evaluation.json) reached 46.93% on days 146–182.

From `securepay-ml`, with the trusted `data/banksim-features.joblib` cache produced by the BankSim training command above, reproduce the [BankSim evaluation](results/banksim-f1-v2/evaluation.json) with:

```sh
python src/banksim_f1_v2.py evaluate
```

Run `python src/banksim_f1_v2.py train` first to retrain the candidate.

The optional URL experiment accepts the [UCI PhiUSIIL dataset](https://archive.ics.uci.edu/dataset/967/phiusil-phishing-url-dataset), by Arvind Prasad and Shalini Chandra, under CC BY 4.0. Run `python src/phishing.py --mode url --phiusiil --data data/phiusiil.zip --output results/phishing-url.json`. Source labels are inverted so 1 means phishing. Only URL text is used, and exact hostnames are grouped across splits. The image experiment accepts labelled folders `0/` and `1/` with `--mode image` and requires PyTorch. QR image data must be supplied separately.

Copy the resulting trusted `results/phishing-url.joblib` to `models/phishing-url.joblib` to enable a separate URL assessment in the risk service. The score is uncalibrated and does not influence settlement.

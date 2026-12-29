# SecurePay fraud detection research report

Dataset: banksim. SHA-256: `3bfd0c2bfbdec83ad36eed499eaf38c6951c36be864ecbe30f3bcb7d84895f66`. Seed: 42.
Selection uses validation recall at budget, AP, then latency, with a budget of 10 alerts per 1,000.

## Method
The benchmarks are synthetic. Handbook models card transactions and terminals. BankSim models merchant payments in daily steps. Neither establishes real wallet performance.
Customer histories use strictly earlier observations, with tied times scored before history updates. Labels, scenarios and identifiers are excluded from predictors. History includes observed events, while the wallet uses settled payments.
The model shares parameters across customers and uses individual historical aggregates. A uses transaction features, B adds behaviour, C adds recipient context. D applies calibrated or index-based policy bands to the selected behavioural model.
The chronological train, selection, calibration, policy and test periods are separate. Resampling is confined to training vectors. Synthetic resampling may create implausible feature combinations.

## Model configuration and validation
See leaderboard.csv for measured model, imbalance, recall, precision, AP, latency and training time. The leading candidate in each group is shown below.

- A: logistic, weights, validation recall 0.6362, AP 0.7088.
- B: xgboost, original, validation recall 0.7037, AP 0.7985.
- C: xgboost, original, validation recall 0.7075, AP 0.8110.

## Frozen test results
Selected behavioural group: C.

- A: precision 0.7141, recall 0.6174, F1 0.6622, AP 0.7029, alerts/1,000 9.34, Brier 0.005191, log loss 0.025216, single-row inference 57.570 ms. Calibration accepted: True.
- B: precision 0.7822, recall 0.6833, F1 0.7294, AP 0.7872, alerts/1,000 9.44, Brier 0.004207, log loss 0.017973, single-row inference 51.956 ms. Calibration accepted: True.
- C: precision 0.7871, recall 0.7035, F1 0.7429, AP 0.8062, alerts/1,000 9.66, Brier 0.004032, log loss 0.015581, single-row inference 38.124 ms. Calibration accepted: True.

Behavioural change versus A: recall +0.0861, AP +0.1033, legitimate hold rate -0.0006.

## Limitations
Benchmark scores and calibration may drift substantially on real wallet data. Terminal identity is a proxy for a beneficiary. Scenario labels are used only for evaluation. Model contributions describe associations, not causes. Latency excludes network and database time.

## Reproduction
Run the notebook or follow README.md. Metrics and plots are generated from the supplied data and saved artifacts.

## Viva questions
- Why chronological splits? They simulate scoring future events using only information available earlier.
- Why average precision? Fraud is rare and accuracy can hide poor detection.
- Why separate calibration? Ranking scores can be useful without representing probabilities.
- Why hold outside the scorer? Java owns settlement and enforces the final decision.
- What is cold start? A customer has too little earlier history for a reliable personal comparison.

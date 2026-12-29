# SecurePay fraud detection research report

Dataset: handbook. SHA-256: `ef3de0bf9a4795b85b9a2b7bd3fc194bb05caf571b11314cf6f7679eeef8d2ea`. Seed: 42.
Selection uses validation recall at budget, AP, then latency, with a budget of 10 alerts per 1,000.

## Method
The benchmarks are synthetic. Handbook models card transactions and terminals. BankSim models merchant payments in daily steps. Neither establishes real wallet performance.
Customer histories use strictly earlier observations, with tied times scored before history updates. Labels, scenarios and identifiers are excluded from predictors. History includes observed events, while the wallet uses settled payments.
The model shares parameters across customers and uses individual historical aggregates. A uses transaction features, B adds behaviour, C adds recipient context. D applies calibrated or index-based policy bands to the selected behavioural model.
The chronological train, selection, calibration, policy and test periods are separate. Resampling is confined to training vectors. Synthetic resampling may create implausible feature combinations.
Logistic regression uses standardized inputs and a linear log-odds model. Random forest uses 100 trees, depth 14, minimum leaf size 10 and 30% bootstrap samples. XGBoost uses 350 histogram trees, depth 5 and learning rate 0.06. Isolation Forest uses 150 trees on legitimate training events. The hybrid adds its isolation score to XGBoost. LightGBM uses 350 trees and 31 leaves.

## Model configuration and validation
See leaderboard.csv for measured model, imbalance, recall, precision, AP, latency and training time. The leading candidate in each group is shown below.

- A: logistic, original, validation recall 0.2433, AP 0.2413.
- B: xgboost, original, validation recall 0.3679, AP 0.3668.
- C: forest, weights, validation recall 0.3643, AP 0.3673.

### Imbalance comparisons
The leaderboard records each executed method. The best method below is based on validation recall at the review budget, then AP.
- A / forest: original (recall 0.2373, AP 0.2376).
- A / isolation: original (recall 0.0161, AP 0.0137).
- A / logistic: original (recall 0.2433, AP 0.2413).
- A / xgboost: original (recall 0.2397, AP 0.1316).
- B / forest: weights (recall 0.3620, AP 0.3654).
- B / isolation: original (recall 0.0262, AP 0.0174).
- B / logistic: original (recall 0.3345, AP 0.3278).
- B / xgboost: original (recall 0.3679, AP 0.3668).
- C / forest: weights (recall 0.3643, AP 0.3673).
- C / isolation: original (recall 0.0239, AP 0.0152).
- C / logistic: original (recall 0.3351, AP 0.3274).
- C / xgboost: original (recall 0.3643, AP 0.3660).

## Frozen test results
Selected behavioural group: B.

- A: precision 0.2279, recall 0.2455, F1 0.2364, AP 0.2454, alerts/1,000 9.65, Brier 0.008725, log loss 0.048873, single-row inference 5.628 ms. Calibration accepted: True.
- B: precision 0.3338, recall 0.3418, F1 0.3378, AP 0.3444, alerts/1,000 9.17, Brier 0.006330, log loss 0.038435, single-row inference 11.727 ms. Calibration accepted: True.
- C: precision 0.2943, recall 0.3409, F1 0.3159, AP 0.3441, alerts/1,000 10.38, Brier 0.006205, log loss 0.037906, single-row inference 62.958 ms. Calibration accepted: True.

Behavioural change versus A: recall +0.0963, AP +0.0990, legitimate hold rate -0.0014.

## Risk policy
Policy bands were fitted on the policy period. Counts below are from the frozen test period.
```json
{
  "policy": {
    "verify": 0.022155487863565845,
    "hold": 0.3433988690949474,
    "reject": 0.992033976444467
  },
  "budget_per_1000": 10,
  "hold_fraction": 0.3,
  "reject_fraction": 0.05,
  "test": {
    "APPROVED": {
      "count": 351390,
      "legitimate": 349299,
      "fraud": 2091
    },
    "VERIFY": {
      "count": 2228,
      "legitimate": 2094,
      "fraud": 134
    },
    "ON_HOLD": {
      "count": 865,
      "legitimate": 73,
      "fraud": 792
    },
    "REJECTED": {
      "count": 160,
      "legitimate": 0,
      "fraud": 160
    }
  },
  "rates": {
    "legitimate_hold_rate": 0.00020770145618637364,
    "legitimate_reject_rate": 0.0,
    "legitimate_review_rate": 0.006165603500765365
  }
}
```

## Selected deployment candidate
Model version: `securepay-behaviour-v2-handbook-B-xgboost-original-ef3de0bf9a-891a6495`.
Calibration accepted: True.
The selection file records the validation-based ranking across executed comparisons.
```json
{
  "precision": 0.3338456809099293,
  "recall": 0.34183191690273845,
  "f1": 0.33779160186625196,
  "confusion_matrix": [
    [
      349299,
      2167
    ],
    [
      2091,
      1086
    ]
  ],
  "average_precision": 0.34441426503893974,
  "pr_auc": 0.3444054889341212,
  "roc_auc": 0.6719260887058967,
  "false_positive_rate": 0.006165603500765365,
  "false_negative_rate": 0.6581680830972616,
  "alerts_per_1000": 9.172604562898465,
  "fraud_amount_missed": 109736.69,
  "brier": 0.0063298563295443085,
  "log_loss": 0.038434562383503866,
  "legitimate_alert_rate": 0.006165603500765365,
  "legitimate_hold_rate": 0.00020770145618637364,
  "cold_start": {
    "precision": 0.0,
    "recall": 0.0,
    "f1": 0.0,
    "confusion_matrix": [
      [
        3,
        0
      ],
      [
        0,
        0
      ]
    ],
    "average_precision": null,
    "pr_auc": null,
    "roc_auc": null,
    "false_positive_rate": 0.0,
    "false_negative_rate": 0.0,
    "alerts_per_1000": 0.0,
    "legitimate_hold_rate": 0.0,
    "fraud_amount_missed": null,
    "brier": 0.00018825331483816486,
    "log_loss": 0.01273226673417826
  },
  "scenario": {
    "0": {
      "precision": 0.0,
      "recall": 0.0,
      "f1": 0.0,
      "confusion_matrix": [
        [
          349299,
          2167
        ],
        [
          0,
          0
        ]
      ],
      "average_precision": null,
      "pr_auc": null,
      "roc_auc": null,
      "false_positive_rate": 0.006165603500765365,
      "false_negative_rate": 0.0,
      "alerts_per_1000": 6.165603500765365,
      "legitimate_hold_rate": 0.006165603500765365,
      "fraud_amount_missed": null,
      "brier": 0.00012454001982038432,
      "log_loss": 0.005896177286702218
    },
    "1": {
      "precision": 1.0,
      "recall": 1.0,
      "f1": 1.0,
      "confusion_matrix": [
        [
          0,
          0
        ],
        [
          0,
          186
        ]
      ],
      "average_precision": null,
      "pr_auc": null,
      "roc_auc": null,
      "false_positive_rate": 0.0,
      "false_negative_rate": 0.0,
      "alerts_per_1000": 1000.0,
      "legitimate_hold_rate": 0.0,
      "fraud_amount_missed": null,
      "brier": 0.13732222493610002,
      "log_loss": 0.4149144032777189
    },
    "2": {
      "precision": 1.0,
      "recall": 0.007389162561576354,
      "f1": 0.014669926650366748,
      "confusion_matrix": [
        [
          0,
          0
        ],
        [
          2015,
          15
        ]
      ],
      "average_precision": null,
      "pr_auc": null,
      "roc_auc": null,
      "false_positive_rate": 0.0,
      "false_negative_rate": 0.9926108374384236,
      "alerts_per_1000": 7.389162561576354,
      "legitimate_hold_rate": 0.0,
      "fraud_amount_missed": null,
      "brier": 0.9881967681059526,
      "log_loss": 5.324264133479594
    },
    "3": {
      "precision": 1.0,
      "recall": 0.9209157127991675,
      "f1": 0.9588299024918743,
      "confusion_matrix": [
        [
          0,
          0
        ],
        [
          76,
          885
        ]
      ],
      "average_precision": null,
      "pr_auc": null,
      "roc_auc": null,
      "false_positive_rate": 0.0,
      "false_negative_rate": 0.07908428720083246,
      "alerts_per_1000": 920.9157127991675,
      "legitimate_hold_rate": 0.0,
      "fraud_amount_missed": null,
      "brier": 0.17636449800124093,
      "log_loss": 0.7001169522909987
    }
  },
  "inference_ms_per_row": 13.270995000002586
}
```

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

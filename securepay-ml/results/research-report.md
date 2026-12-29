# SecurePay research summary

All transaction benchmarks are synthetic. Handbook terminals and BankSim merchants serve as recipient proxies. History contains earlier observed events, including fraudulent events. The wallet uses settled events. These differences limit transfer to real payments.

## Method
A uses transaction amount and time. B adds individual history. C adds recipient context. D applies risk bands to a selected behavioural candidate. Equal timestamps share the same prior history. Raw IDs, fraud labels and scenario identifiers are excluded from predictors.
The fixed chronological periods separate training, model selection, calibration, policy selection and testing. Resampling occurs on training vectors only. SMOTE can produce implausible combinations of features.
The budget is 10 alerts per 1,000. Selection prefers a passed calibration gate, then validation recall at budget, average precision and latency. Policy bands use the full, 30% and 5% shares of the review budget.

## Executed imbalance comparisons
- banksim / A / logistic (original, weights): best validation method weights, recall 0.6362, AP 0.7088.
- banksim / A / xgboost (original, weights): best validation method original, recall 0.5212, AP 0.6649.
- banksim / B / logistic (original, weights): best validation method original, recall 0.6900, AP 0.7859.
- banksim / B / xgboost (original, weights): best validation method original, recall 0.7037, AP 0.7985.
- banksim / C / logistic (original, weights): best validation method original, recall 0.7050, AP 0.7981.
- banksim / C / xgboost (original, weights): best validation method original, recall 0.7075, AP 0.8110.
- handbook / A / forest (original, weights): best validation method original, recall 0.2373, AP 0.2376.
- handbook / A / isolation (original): best validation method original, recall 0.0161, AP 0.0137.
- handbook / A / logistic (original, weights, ros, smote): best validation method original, recall 0.2433, AP 0.2413.
- handbook / A / xgboost (original, weights, ros, smote): best validation method original, recall 0.2397, AP 0.1316.
- handbook / B / forest (original, weights): best validation method weights, recall 0.3620, AP 0.3654.
- handbook / B / isolation (original): best validation method original, recall 0.0262, AP 0.0174.
- handbook / B / logistic (original, weights, ros, smote, smotenc): best validation method original, recall 0.3345, AP 0.3278.
- handbook / B / xgboost (original, weights, ros, smote, smotenc): best validation method original, recall 0.3679, AP 0.3668.
- handbook / C / forest (original, weights): best validation method weights, recall 0.3643, AP 0.3673.
- handbook / C / hybrid (original): best validation method original, recall 0.3620, AP 0.3650.
- handbook / C / isolation (original): best validation method original, recall 0.0239, AP 0.0152.
- handbook / C / lightgbm (original): best validation method original, recall 0.3500, AP 0.3468.
- handbook / C / logistic (original, weights, ros, smote, smotenc): best validation method original, recall 0.3351, AP 0.3274.
- handbook / C / xgboost (original, weights, ros, smote, smotenc): best validation method ros, recall 0.3661, AP 0.3676.

## Selected candidate
```json
{
  "candidate": "handbook-B-xgboost-original-ef3de0bf9a-891a6495",
  "source": "securepay-ml\\results\\handbook",
  "group": "B",
  "calibration_accepted": true,
  "validation_recall": 0.36791890280262374,
  "validation_ap": 0.36680894726046587,
  "validation_latency_ms_per_row": 0.005412904609683058,
  "rule": "calibration gate, validation recall at budget, AP, latency"
}
```

## Frozen selected test results
```json
{
  "model_version": "securepay-behaviour-v2-handbook-B-xgboost-original-ef3de0bf9a-891a6495",
  "calibration_accepted": true,
  "test": {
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
}
```

## Risk policy test counts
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

## Independent benchmarks
- handbook: core behavioural group B versus A, AP 0.3444 versus 0.2454, recall 0.3418 versus 0.2455, legitimate alert rate 0.0062 versus 0.0075.
- banksim: core behavioural group C versus A, AP 0.8062 versus 0.7029, recall 0.7035 versus 0.6174, legitimate alert rate 0.0021 versus 0.0027.

## Neural pilots
Pilot results use the recorded training-row limits and epochs. They are excluded from deployment selection. CNN-LSTM was not run because the simpler sequence pilots did not justify added complexity.
- autoencoder / length 10: 19803 training rows, 1 epochs, validation AP 0.0367, test AP 0.0357.
- cnn / length 10: 20000 training rows, 1 epochs, validation AP 0.0063, test AP 0.0203.
- cnn / length 30: 20000 training rows, 1 epochs, validation AP 0.0064, test AP 0.0210.
- dense / length 10: 20000 training rows, 1 epochs, validation AP 0.0063, test AP 0.0321.
- gru / length 10: 20000 training rows, 1 epochs, validation AP 0.0067, test AP 0.0158.
- gru / length 30: 20000 training rows, 1 epochs, validation AP 0.0067, test AP 0.0156.
- lstm / length 10: 20000 training rows, 1 epochs, validation AP 0.0065, test AP 0.0210.
- lstm / length 30: 20000 training rows, 1 epochs, validation AP 0.0065, test AP 0.0209.

## Separate URL experiment
PhiUSIIL hostname-grouped test AP 0.9971, recall 0.9865. Prasad and Chandra, UCI PhiUSIIL, CC BY 4.0. No URLs were visited.
QR image classification was not evaluated because no labelled QR image dataset was supplied. The separate image experiment accepts labelled image folders.

## Service latency
```json
{
  "model": "securepay-behaviour-v2-handbook-B-xgboost-original-ef3de0bf9a-891a6495",
  "requests": 100,
  "p50_ms": 57.34095,
  "p95_ms": 68.57458,
  "mean_ms": 57.639616,
  "scope": "In-process FastAPI HTTP stack, validation, scoring and explanations. Excludes network and Java."
}
```

## Architecture and limitations
Logistic regression uses standardized inputs. Random forest uses bounded-depth trees. XGBoost and LightGBM use boosted trees. Isolation Forest ranks anomalies and the hybrid adds its score to XGBoost. Neural pilots use dense networks, an autoencoder or masked customer event sequences. SHAP contributions describe associations. Calibration on a synthetic benchmark does not establish real wallet probability calibration. Timing reflects the local machine and concurrent workloads.
Benchmark amounts use their original units. Wallet inputs use INR without conversion, so amount-based features can shift substantially in deployment.

## Reproduction and viva
See README.md for commands and each dataset's research-report.md for detailed metrics and viva questions. The Java ledger retains settlement authority. Held and rejected payments do not move balances.

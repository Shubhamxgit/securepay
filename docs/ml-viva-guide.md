# SecurePay ML viva guide

## 1. What the project does

SecurePay is an academic wallet simulation. A customer selects a recipient and amount. The Java API obtains strictly prior completed-payment history, constructs aggregate features, and asks the FastAPI risk service for an assessment. The wallet applies its decision policy, records the result and, when permitted, posts the debit and credit. PostgreSQL stores users, accounts, recipients, transfers, OTP hashes and audit events. The browser displays receipts and payment history. Email codes go through SMTP, with Mailpit as the default local inbox.

The application uses Java/Spring Boot, PostgreSQL, Flyway, JWT authentication, a JavaScript frontend, Python/FastAPI and Docker Compose. Model scoring has no settlement authority.

## 2. Which model is actually deployed?

The deployed model is **XGBoost, behavioural group B, trained on the synthetic Handbook benchmark**, with no resampling for the selected candidate. Its version is `securepay-behaviour-v2-handbook-B-xgboost-original-ef3de0bf9a-891a6495`. It uses 26 features. The saved model has 350 trees, maximum depth 5, learning rate 0.06, subsample 0.8, column subsample 0.8, histogram tree method and seed 42. A logistic sigmoid calibrator is fitted on a separate period.

XGBoost adds decision trees sequentially to reduce prediction error. The score reflects patterns learned from the training data. Calibration adjusts the score using a separate time period. Its probability interpretation is supported only for the benchmark population.

The **BankSim 88.08% F1** result is a separate offline XGBoost experiment. It is not the deployed wallet model. The deployed Handbook candidate achieved **33.78% F1** at the saved benchmark alert threshold.

## 3. Data and chronological splits

Handbook contains 1,754,155 synthetic transactions, including 14,681 fraud labels (0.837%). Days are relative to the benchmark origin. Percentages below are fractions of all rows, rounded.

| Stage | Days | Rows | Share |
| --- | --- | ---: | ---: |
| History warm-up | 0–13 | 134,288 | 7.66% |
| Train | 14–99 | 824,941 | 47.03% |
| Candidate selection | 100–119 | 191,141 | 10.90% |
| Calibration | 120–132 | 124,659 | 7.11% |
| Policy selection | 133–145 | 124,483 | 7.10% |
| Final test | 146–182 | 354,643 | 20.22% |

Warm-up events build history. Time splits preserve the order in which payments arrive. Features use strictly earlier events, and tied timestamps share the same prior history. Labels and scenario IDs are excluded from predictors. The benchmark history includes earlier observed fraud, while the wallet uses completed payments, which can cause distribution shift.

The main BankSim benchmark has 594,643 rows and 7,200 fraud labels. Its main chronological split uses days 0–13 for warm-up, 14–99 for training, 100–119 for selection, 120–132 for calibration, 133–143 for policy and 144–179 for testing. BankSim has daily steps and lacks intraday timestamps.

The separate BankSim F1-focused experiment used 201,052 training rows on steps 14–79 (33.81% of all rows), 67,893 validation rows on steps 80–99 (11.42%), and 133,231 later test rows on steps 144–179 (22.41%). It also reported steps 100–119 as a separate holdout. Earlier experiments had explored these periods, so a fresh independent test remains necessary.

## 4. Features

Experiment A uses amount and time. B adds historical spending statistics, amount ratios, time gaps, recent counts and time-of-day patterns. C adds recipient context and, where available, category preference. The deployed B model uses aggregate features and excludes raw customer IDs, recipient IDs and labels. The Java context policy separately checks the recipient for recurring payments.

Examples include log amount, historical mean and median, standard deviation, median absolute deviation, current-to-historical amount ratios, counts over time windows, and cold-start indicators. A new customer has little personal history, which limits confidence.

## 5. Models and experiments

| Model | Role |
| --- | --- |
| Logistic regression | Simple supervised baseline and sigmoid calibration |
| Random Forest | Ensemble of independently trained trees |
| XGBoost | Boosted trees, selected for the live model |
| LightGBM | Alternative boosted-tree candidate |
| Isolation Forest | Unsupervised anomaly ranking |
| Hybrid | Isolation Forest score added to XGBoost inputs |
| Dense, autoencoder, LSTM, GRU, CNN | Optional neural research pilots, not deployed |

The neural pilots used 20,000 training rows and one epoch. Sequence experiments used up to 10 or 30 prior events. A CNN–LSTM implementation is also available in the research code.

The experiments compared original class distribution, class weights, random oversampling, SMOTE and SMOTENC where applicable. Resampling was restricted to training features. The deployed XGBoost candidate used the original distribution.

Selection prioritized an independent calibration gate, then validation recall at an alert budget of 10 per 1,000, average precision and latency. The final test was evaluated after freezing the selected candidate and threshold.

## 6. Results and confusion matrices

### Deployed Handbook candidate, offline test

| Metric | Value |
| --- | ---: |
| Precision | 33.38% |
| Recall | 34.18% |
| F1 | 33.78% |
| ROC AUC | 0.672 |
| Average precision | 0.344 |
| False-positive rate | 0.617% |
| Alerts per 1,000 | 9.17 |

| Actual / predicted | Legitimate | Fraud |
| --- | ---: | ---: |
| Legitimate | 349,299 TN | 2,167 FP |
| Fraud | 2,091 FN | 1,086 TP |

These numbers use the saved offline budget threshold. The live application uses its own contextual decision policy, so its action counts differ. Accuracy is about 98.80%, largely because fraud is rare. Recall and F1 reveal substantial missed fraud.

### BankSim F1-focused XGBoost, offline later test

| Metric | Value |
| --- | ---: |
| Precision | 91.16% |
| Recall | 85.21% |
| F1 | 88.08% |
| Average precision | 0.943 |

| Actual / predicted | Legitimate | Fraud |
| --- | ---: | ---: |
| Legitimate | 131,672 TN | 119 FP |
| Fraud | 213 FN | 1,227 TP |

This experiment added past-only customer extremes and merchant activity features. It selected the threshold on steps 80–99. The 100–119 holdout F1 was 87.13%. The BankSim feature schema differs from the wallet schema.

### Explain the metrics

Precision = TP / (TP + FP). Recall = TP / (TP + FN). F1 = 2 × precision × recall / (precision + recall). A false positive flags a legitimate payment. A false negative misses fraud. ROC AUC measures ranking across thresholds. Average precision summarizes the precision–recall curve. Brier score and log loss evaluate probability quality.

## 7. Live decision policy

The model returns a benchmark-calibrated score and explanatory signals. The Java policy uses score bands and payment history. Scores below 40% normally approve, 40% to below 60% normally warn, and 60% through 80% normally request email verification. Regular daily spending can reduce verification to a warning or approval. A similar payment to the same recipient 25–35 days earlier can receive a confirmation warning at high scores.

Above 80%, blocking requires rapid activity, a new recipient and an amount above three times the historical median. Without that corroboration, the policy requests verification or confirmation. A missing, invalid or stale score sends the payment to manual review. The receipt retains the raw score and explains the policy decision. These safeguards have unit and integration tests, but their real-world error rates remain unvalidated.

The offline model research used its own budget-selected thresholds. Its published confusion matrix does not measure the new contextual policy.

## 8. QR and URL checks

The optional URL phishing classifier uses a scaled, class-balanced logistic regression on lexical URL features from the PhiUSIIL dataset. Grouped splitting targets approximately 60% training, 20% validation and 20% testing by hostname groups. Its saved test precision is 99.90%, recall 98.65% and F1 99.27%. It runs separately from transaction scoring. A QR image is decoded locally and the resulting text can be inspected. No URL is visited. The URL score is uncalibrated.

## 9. Suggested viva explanation

“We compared several algorithms on time-ordered synthetic data. We selected a behavioural XGBoost model for the wallet and calibrated it on a separate period. Its offline F1 was 33.78% on Handbook. A separate BankSim experiment reached 88.08% F1. The wallet combines the model score with a history-aware policy, and Java controls settlement. We still need representative labelled wallet data and independent validation.”

## 10. Where to show evidence

- `securepay-ml/models/feature-schema.json` and `model-version.txt` identify the deployed model.
- `securepay-ml/results/handbook/selected-evaluation.json` contains its test metrics.
- `securepay-ml/results/banksim-f1-v2/evaluation.json` contains the separate BankSim results.
- `securepay-ml/results/handbook/plots/` contains confusion, ROC, precision–recall and calibration plots.
- `securepay-ml/src/train.py`, `data_loader.py`, `behaviour_features.py` and `calibrate.py` show the training pipeline.
- `src/main/java/com/securepay/wallet/PaymentContextPolicy.java` shows the current decision safeguards.
- `docs/email-risk-policy.md` describes verification and blocking.

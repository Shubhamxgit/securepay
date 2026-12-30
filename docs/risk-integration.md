# SecurePay risk integration

Run the wallet with Docker Compose from the repository root. The wallet listens on the configured loopback port. The risk service is available on the internal Compose network and has no database credentials or settlement authority.

## Model deployment

Train and finalize the Handbook candidate using [securepay-ml](../securepay-ml/README.md). Place the trusted `selected.joblib` and `feature-schema.json` in `securepay-ml/models/`, then rebuild the risk image. Only load artifacts from a trusted training run.

Both Compose stacks require the trained model by default. An absent or incompatible artifact makes `/ready` and assessment unavailable. The explicit `RISK_SCORER=mock` mode remains available for scorer tests and shadow diagnostics. Java rejects mock responses for required-mode payment decisions.

`GET /health` reports process status. `GET /ready` checks the requested scorer. `POST /v1/assess` accepts aggregate wallet-v2 features. See [OpenAPI](risk-openapi.json).

The request contains amount, prior completed-payment count, mean, median, standard deviation, median absolute deviation, total spending, recipient count, distinct recipients, counts and totals in time windows, gap, UTC timestamp and hour share. No customer or recipient identifiers are transmitted. Strictly earlier completed events contribute. Window starts are inclusive.

The response includes model and feature versions, a risk index, optional calibrated benchmark probability percentage, action, history count, model reasons and separate history observations. A probability is emitted only when the independent calibration gate passes. Synthetic benchmark calibration does not establish real wallet calibration. SHAP contributions describe model associations and are not causal explanations.

## Decisions and failure handling

`RISK_MODE=RULES` skips scoring. `SHADOW` records the assessment while Java rules decide. `REQUIRED` applies the [history-aware payment policy](email-risk-policy.md) to a current valid probability. Missing, stale or invalid probabilities require review. The original model score and the policy decision are retained separately. Keep benchmark models in shadow mode for evaluation.

Java calls the scorer before opening the settlement transaction. It locks and rechecks eligibility, balance, idempotency and relevant history before settlement. Held and rejected payments do not move balances. Timeouts are bounded by `RISK_TIMEOUT_MS`, which defaults to 1500. Review and confirmation remain Java operations.

## QR and URL checks

`POST /v1/scan` accepts a single base64 PNG/JPEG or text. Images are limited to 1 MiB and four million pixels. The scanner decodes one QR locally and checks supported payment payloads or URL syntax. It never visits URLs and has no payment authority. The lexical warnings are separate from transaction scores.

When the trusted `phishing-url.joblib` artifact is present, URL scans also return a separate PhiUSIIL benchmark assessment. Its score is uncalibrated and does not affect payment decisions. Payment payloads receive no URL assessment.

## Verification

Run Maven tests, Python tests in both `securepay-ml/tests` and `fraud-service`, and the Node tests. Compose integration and fault exercises are documented in the repository verification workflow. Use a separate QA stack for fault injection.

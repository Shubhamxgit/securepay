# SecurePay risk integration

Run Present.cmd with Docker Desktop running. The Java wallet listens on http://127.0.0.1:8082. Only the internal Compose network exposes risk:8000. The Python service has no database access, wallet token or authority to transfer funds.

## Try it

1. Sign in with a fictional customer. Open Insights for outgoing activity. Select Payments to check a link or QR without making a transfer.
2. Try http://192.0.2.1/ to show an HTTP and IP warning. The scanner never visits the address. For a simulated payment QR use securepay://pay?to=SP1234567890ABCDEF&amount=25.00 and replace the reference with a saved fictional recipient. Compare it with the selected payee and amount.
3. With a fresh user and one saved recipient, send 100, 200 and 300 INR within ten minutes. Then submit 1,000 INR. Its amount is five times the earlier average. Rules v1 requests confirmation while mock-v1 suggests a hold. The receipt records both. The unchanged mean of 200 excludes pending payments.
4. Refresh Insights to see current counts, spending windows and reasons. Customers see their own evidence. Reviewers see evidence for held cases. Incoming receipts hide the sender profile.

## Service contract

See [generated OpenAPI](risk-openapi.json). GET /health and /ready identify the mock. POST /v1/assess accepts JSON without customer IDs, email, account numbers or credentials.

~~~json
{
  "amount":1000,"historyCount":3,"meanAmount":200,"priorRecipient":3,
  "recent10m":3,"count24h":3,"total24h":600,"count7d":3,"total7d":600,
  "count30d":3,"total30d":600,"gapSeconds":30,"distinctRecipients":1
}
~~~

~~~json
{
  "modelVersion":"mock-v1","riskIndex":65,"fraudProbabilityPct":null,
  "recommendedAction":"ON_HOLD",
  "reasons":["Amount is 5.0 times your earlier average.","3 completed payments in ten minutes."]
}
~~~

The display shows a percentage of the 100-point scale. There is no calibrated probability. Illustrative points are 10 for a new recipient, 35 for over 3x average after at least three prior payments, 30 for three prior payments in ten minutes, and 30/60/90 at INR 5,000/20,000/50,000. Cap at 100. Action boundaries are 30, 60 and 90. The mock differs deliberately from the ledger rules.

Java GET /api/behavior returns a live aggregate for the authenticated user. The general profile has no proposed amount or target. Per-payment features use the selected contact. Only settled debits strictly before scoring contribute, with inclusive window starts. V3 backfills settlement time from historical completion audits. Existing receipts can lack assessment data. New receipts store a serialized assessment envelope with wallet-v1 feature snapshot, status, mode, prediction and call duration in milliseconds. History is recalculated from PostgreSQL on request. No training or automatic model changes occur.

## Decision and failure handling

RISK_MODE defaults to SHADOW in Compose and RULES outside Compose. Set it before recreating the app. RISK_URL points to the internal service and RISK_TIMEOUT_MS defaults to 1500.

- RULES skips prediction.
- SHADOW records the mock comparison. Only Java rules decide. An unavailable score is explicitly marked.
- REQUIRED is a conservative test mode. Missing, stale or invalid predictions and recommendations other than APPROVED cause a hold unless Java already rejects. A reviewer must resolve a hold. The mock cannot weaken a rule.

The HTTP call precedes the settlement transaction. A duplicate may cause redundant stateless inference during a race. Java locks the sender, rechecks idempotency and eligibility, and checks the history and window counts before committing. No second settlement occurs. A stale comparison is discarded. The original Java rules use completion time for velocity.

The optional POST /api/scan forwards text or a single base64 image to /v1/scan. PNG/JPEG inputs are limited to 1 MiB and four million pixels. No automatic navigation, storage, payment initiation or use as a payment authorization signal. URL checks are lexical only. This is QR decoding, not phishing classification. Unreadable or ambiguous scans must be checked manually.

## Replacing the mock

Coordinate a new feature and model version with the Java team. Update the allowlist, response validation, model fixtures and presentation label together. The current client accepts mock-v1 only and requires null fraudProbabilityPct. Validate calibration on the target wallet population and keep a trained candidate in shadow mode until reviewed. Never relabel the index as a probability.

## Verification

Run Maven verify, Node currency tests and the Compose checks in .github/workflows/verify.yml. For the browser and fault exercises use a fresh project named securepay-qa with PostgreSQL on tmpfs, one loopback port 18083, generated DB_PASSWORD, DEMO_PASSWORD and REVIEW_PASSWORD, SECUREPAY_TEST_URL=http://127.0.0.1:18083 and Playwright with Chromium available. Use docker compose -p securepay-qa -f compose.yaml -f ui-tests/qa.yaml up -d --build --wait. Wait for /api/health. Run node ui-tests/browser.cjs before the seeded history changes, then node --test ui-tests/ledger.test.mjs. Set RISK_MODE=REQUIRED and recreate only the QA app before running node ui-tests/timeout.cjs and node ui-tests/outage.cjs. These last two scripts pause the QA scorer or temporarily block delivery in the QA database. Never use them against a shared stack.

# SecurePay project and API guide

SecurePay is an academic wallet that moves fictional funds, evaluates payment risk with a separate ML service, and gives customers or a reviewer a way to respond. Start the classroom app with `Classroom.cmd` and open [the wallet](http://127.0.0.1:8083). It uses disposable H2, a trained scorer and a [local email inbox](http://127.0.0.1:8026). The PostgreSQL wallet is available through `Present.cmd` on port 8082. The separate Prakhar checkout on port 8080 has its own API and database.

## Modules and boundaries

| Module | Responsibility |
| --- | --- |
| Browser wallet | Sign-in, accounts, recipients, payment form, history, receipts, insights, QR or URL checks, and reviewer screens. Uses JSON over the wallet API. |
| Identity and authorization | Registers a customer, stores a BCrypt password hash, issues signed short-lived JWTs, and enforces customer versus admin access. |
| Wallet API and ledger | Validates ownership, recipients and amounts. Handles idempotency keys, locks records, and writes the transfer, balance updates and audit trail. |
| Assessment and policy | Calculates past-only spending and activity aggregates. Calls FastAPI, validates the response and applies payment thresholds in required mode. |
| Email verification and inbox | Issues a six-digit code, stores a hash with expiry and attempt limits, and settles an eligible payment after verification. Wallet notifications are separate from OTP email. |
| Fraud and QR service | Loads the selected wallet model, returns an assessment with model reasons, and provides a separate local QR and URL scan. Scanning does not visit submitted URLs. |
| Storage and migrations | Flyway V1–V4 creates users, accounts, contacts, transfers, audit, notices and OTP records. Assessment evidence is stored with the transfer. |
| Offline ML | Loads datasets, builds features, trains and evaluates candidates, calibrates the serving model and records benchmark results. |

## What happens when you submit a payment

1. The browser sends the sender account reference, saved recipient reference, amount, JWT and idempotency key to Java.
2. Java checks ownership, validates the request and builds features from earlier completed payments. Features include prior spending, transaction counts, time since the last payment and recipient familiarity. The scorer receives numeric aggregates and the assessment timestamp.
3. FastAPI runs the selected wallet model. Its response includes an estimate where calibration is available, model version, contributing signals and an advisory recommendation.
4. In **required mode**, Java applies the [history-aware policy](email-risk-policy.md) to the model estimate. Regular spending can receive reduced verification, and blocking requires a high score with rapid activity, a new recipient and an unusually large amount. A missing, invalid or stale estimate sends the payment to manual review.
5. On approval Java settles the transfer atomically. Pending, blocked and rejected payments do not debit the wallet. A retry with the same idempotency key returns the existing payment if its payload matches.
6. The customer opens the receipt to view the status and assessment. A reviewer can resolve held cases and inspect the audit trail.

Both Compose stacks default to required mode. The standard wallet can switch to `RISK_MODE=SHADOW` to record assessment while the wallet rules determine the decision, or to `RISK_MODE=RULES` to disable payment assessment calls. The required-mode policy and the scorer’s advisory recommendation may differ because they apply different thresholds. Present the wallet decision as the authoritative outcome.

## Wallet API reference

All paths below are relative to the browser’s wallet host. Send `Authorization: Bearer <token>` on authenticated calls and `Content-Type: application/json` with JSON requests.

| Method and path | Access | What it does |
| --- | --- | --- |
| `GET /api/health` | Public | Checks Java and database readiness. |
| `POST /api/auth/register` | Public | Accepts `name`, `email`, `password`; creates a wallet with a starter Savings account. |
| `POST /api/auth/login` | Public | Accepts `email`, `password`; returns the JWT. |
| `GET /api/users/me` | Signed in | Returns identity, role and active policy display configuration. |
| `GET /api/accounts` | Customer | Lists owned accounts and balances. |
| `POST /api/accounts` | Customer | Creates an empty account using `name`. |
| `GET /api/beneficiaries` | Customer | Lists saved recipients. |
| `POST /api/beneficiaries` | Customer | Saves another customer’s active account using `name` and `reference`. |
| `POST /api/payments` | Customer | Submits `accountReference`, `beneficiaryReference` and `amount`. Requires the `Idempotency-Key` header. |
| `POST /api/payments/{id}/verify` | Customer | Resolves a confirmation using `action` of `APPROVE` or `REJECT`. It cannot approve an OTP-required payment. |
| `POST /api/payments/{id}/otp` | Customer | Requests another code when allowed. |
| `POST /api/payments/{id}/otp/verify` | Customer | Verifies the six-digit `code` for an eligible payment. |
| `GET /api/transactions` | Customer | Lists owned transfers and completed incoming transfers. |
| `GET /api/transactions/{id}` | Customer | Reads one participant-visible receipt. Sender assessment evidence is private to the sender and reviewer. |
| `GET /api/behavior` | Customer | Returns the history aggregates shown in Insights. |
| `GET /api/notifications` | Customer | Lists wallet notices delivered to the current user. |
| `POST /api/scan` | Customer | Sends text, a URL or a base64 image with optional expected recipient and amount for local analysis. |
| `GET /api/admin/fraud-cases` | Admin | Lists held transfers and available evidence. |
| `PATCH /api/admin/fraud-cases/{id}` | Admin | Approves or rejects a held transfer using `action` and a `reason`. |
| `GET /api/admin/audit` | Admin | Shows recent audit records with actor, event, transfer and timestamp. |

### Internal FastAPI calls

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Reports scorer mode and health. |
| `GET /ready` | Fails if the requested model cannot be loaded. |
| `POST /v1/assess` | Receives the versioned `wallet-v2` aggregate payload and returns the model assessment. |
| `POST /v1/scan` | Decodes a QR locally or checks a URL’s lexical features. Returns warnings and a URL model score when available. |

Other outbound calls are SMTP for verification email and database connections for wallet state. The browser talks to Java. The scorer is an internal service in Compose.

## Demo walkthrough

1. Sign in as `ananya@securepay.invalid` with the Customer password in `Access.local.txt`. Show balances, saved recipients, history and Insights. Ananya can pay Rohan, Meera, Kabir or Diya. Each recipient can sign in with the same Customer password and a `@securepay.invalid` email using their first name.
2. Submit a low-value payment to Rohan. Open the receipt and point to the actual model estimate, model reasons, prior-payment count and outcome. If the wallet requests confirmation or email verification, follow the prompt and use Mailpit for the code. Use the score the model produced during the demo.
3. Open a previously completed transfer in History. Show how the sender can see assessment evidence for a newly scored transfer. Imported history and the example review case are marked as demo records with no ML score.
4. Sign in as `reviewer@securepay.invalid` with the Reviewer password. Open the seeded held case, show its amount and pending status, then enter a reason and approve or reject. Open Audit log to show the recorded event. Save the seeded case for the live presentation.
5. Close with the benchmark result and explain the scope. **88.08% F1, 91.16% precision and 85.21% recall** are from the separate offline BankSim model on the later synthetic evaluation period. The live wallet scorer uses a different model and feature schema. Its percentage is a synthetic-data estimate, and both demo balances and transactions are fictional.

The classroom starts with 27 completed transfers and one pending review case. The seeded transfers update balances and provide dated behaviour history without fabricated fraud probabilities. The extra recipients start with their own fictional balances and three prior outgoing transfers each. The old fixed-percentage walkthrough predates the live scorer. Use this guide for the current flow.

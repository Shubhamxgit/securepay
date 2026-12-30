# Email risk policy

When RISK_MODE is REQUIRED and the validated model supplies a calibrated fraudProbabilityPct, the wallet applies the following starting bands and history safeguards.

| Probability | Action |
| --- | --- |
| 0 to below 40% | Continue |
| 40% to below 60% | Warn and ask the sender to confirm |
| 60% through 80% | Require email verification, or warn for a regular daily pattern |
| Above 80% | Apply the safeguards below |

The context policy retains the model score and records its decision reason. A matching monthly payment to the same recipient, or a regular daily pattern without rapid activity, receives a confirmation warning at high scores. A high score alone requires email verification. Blocking also requires at least three completed payments in ten minutes, a new recipient and an amount above three times the historical median. Daily patterns require similar amounts on at least three distinct days in the last week, a recent daily cadence and at least 70% matching payments in that week. Monthly matches use a 25–35 day interval and amounts within 20%. These safeguards are illustrative policy choices and require validation with labeled data.

Both Compose stacks default to REQUIRED. Mock responses and unavailable, invalid or stale model estimates send a required-mode payment to manual review. A held payment reserves no funds. The balance is checked again on approval. SHADOW is available for recording model assessments while the wallet rules determine payment outcomes.

Codes expire after five minutes, allow five incorrect attempts and are single-use. Resending is limited to once per minute. Codes are hashed in PostgreSQL. The ordinary confirmation endpoint cannot approve an OTP payment.

Docker Compose defaults to local Mailpit. The standard wallet’s inbox is at http://127.0.0.1:8025 and the classroom inbox is at http://127.0.0.1:8026. To send to real email inboxes from the standard wallet, configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_AUTH, SMTP_STARTTLS and SMTP_FROM in the private .env.wallet file. Use a provider-approved sender and TLS. Keep credentials out of Git. The account email is used as registered. Email address ownership verification at registration remains outside this change.

If SMTP delivery fails, the payment stays uncompleted and the user can request another code. No code is returned by the wallet API.

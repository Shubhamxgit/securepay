# Email risk policy

When RISK_MODE is REQUIRED and the validated model supplies a calibrated fraudProbabilityPct, the wallet applies these bands.

| Probability | Action |
| --- | --- |
| 0 to below 40% | Continue |
| 40% to below 60% | Warn and ask the sender to confirm |
| 60% through 80% | Send a six-digit email code and require verification |
| Above 80% | Reject immediately |

SHADOW remains the default. Mock scores and missing probabilities do not activate these bands. Set RISK_MODE=REQUIRED when running the calibrated model. Existing rules and review handling remain the fallback for unavailable or stale assessments. A held payment reserves no funds. The balance is checked again on approval.

Codes expire after five minutes, allow five incorrect attempts and are single-use. Resending is limited to once per minute. Codes are hashed in PostgreSQL. The ordinary confirmation endpoint cannot approve an OTP payment.

Docker Compose defaults to local Mailpit. Open http://127.0.0.1:8025 to view demo messages. To send to real email inboxes, configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_AUTH, SMTP_STARTTLS and SMTP_FROM in the private .env.wallet file. Use a provider-approved sender and TLS. Keep credentials out of Git. The account email is used as registered. Email address ownership verification at registration remains outside this change.

If SMTP delivery fails, the payment stays uncompleted and the user can request another code. No code is returned by the wallet API.

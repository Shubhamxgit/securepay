# HTTP contract

See [the risk integration update](risk-integration.md) for Flyway V3, the internal mock scorer, customer insights, scan endpoints and assessment modes.

JSON under /api. Except for health, registration and login, send Authorization with Bearer followed by the token. Account ownership comes from the token subject. Only USER may use customer routes. Only ADMIN may review cases and inspect the audit log.

| Method | Path relative to /api | Input or response |
| --- | --- | --- |
| GET | /health | UP and database check |
| POST | /auth/register | name, email, password. Returns 201 and a new reference with ₹100,000 fictional funds |
| POST | /auth/login | email and password. Returns token |
| GET | /users/me | name, email and role |
| GET, POST | /accounts | List owned accounts or create with name. Additional accounts start at zero |
| GET, POST | /beneficiaries | List saved contacts or add name and reference for another user |
| POST | /payments | See below |
| POST | /payments/{id}/verify | Sender chooses APPROVE or REJECT in action |
| GET | /transactions | Owned transfers and completed incoming payments |
| GET | /transactions/{id} | Receipt for a participant. Incoming receipts hide sender risk fields |
| GET | /notifications | Delivered notices for this user |
| GET | /admin/fraud-cases | Pending holds |
| PATCH | /admin/fraud-cases/{id} | action APPROVE or REJECT and required reason, up to 80 characters |
| GET | /admin/audit | Latest 100 audit entries |

Passwords require at least 10 characters and at most 72 UTF-8 bytes. Names are 1–80 characters. The securepay.invalid domain is reserved for bootstrap identities.

### Payment example

Send a unique Idempotency-Key header, 8–80 ASCII letters, digits, hyphens or underscores. Replace both example references with actual simulated references from the account and beneficiary lists.

~~~json
{"accountReference":"SP0123456789ABCDEF","beneficiaryReference":"SPFEDCBA9876543210","amount":"250.50"}
~~~

A successful request returns id, both references, amount, createdAt, status, score, reasons, policy and decision. A pending or rejected decision is a recorded outcome with HTTP 200. A matching retry returns the same transfer ID with its current state. Reusing a key with a different payload returns 409. Save the same key for network retries.

### Review example

~~~json
{"action":"APPROVE","reason":"Confirmed fictional test scenario"}
~~~

Invalid input returns 400. Invalid or expired authentication returns 401. Wrong role returns 403. Unknown or inaccessible resources return 404. Duplicate records, insufficient funds, invalid transitions and key conflicts return 409. Security filters can return an empty response. Application errors use a message field. A failed request that rolled back has no saved key.

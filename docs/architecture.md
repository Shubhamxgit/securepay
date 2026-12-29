# Architecture and decision policy

See [the risk integration update](risk-integration.md) for Flyway V3, the internal mock scorer, customer insights, scan endpoints and assessment modes.

~~~mermaid
flowchart LR
  C[Customer browser] --> S[Spring Security]
  A[Reviewer browser] --> S
  S --> W[Wallet API]
  W --> L[Ledger and rules]
  L --> P[(PostgreSQL)]
  P --> N[Inbox delivery]
  N --> P
~~~

The modular Spring Boot application keeps settlement and review in a single transaction boundary. Identity uses BCrypt and signs 30-minute HS256 bearer tokens. The resource server checks the signature, issuer and time window. The database supplies the current role. The signed subject determines ownership. Login uses no payment credentials. Each browser tab keeps a token in session storage. Signing keys are generated at startup unless SECUREPAY_JWT_KEY provides at least 32 random bytes in Base64. A restart with a generated key requires sign-in again. Signing out clears the browser token. A copied token remains valid until expiry or key replacement.

~~~mermaid
sequenceDiagram
  participant U as Customer
  participant J as Java ledger
  participant D as PostgreSQL
  U->>J: Payment and Idempotency-Key
  J->>D: Lock sender identity and check previous request
  alt Matching retry
    D-->>J: Existing transaction
  else New payment
    J->>D: Lock accounts and validate contact and funds
    J->>D: Read prior completed sender payments
    J->>J: Apply rules-v1
    alt Approved
      J->>D: Debit, credit and complete
    else Confirm, hold or reject
      J->>D: Record status without settlement
    end
    J->>D: Save evidence, audit and pending notices
  end
  J-->>U: Return transaction after commit
~~~

## Rules v1

Only the highest applicable amount band contributes. First payment means no previous completed payment to that reference. These thresholds are classroom examples.

| Signal | Points |
| --- | ---: |
| ₹5,000 to below ₹20,000 | 35 |
| ₹20,000 to below ₹50,000 | 65 |
| ₹50,000 or higher | 95 |
| First recipient payment | 10 |
| At least three prior completed payments in ten minutes | 30 |
| Over three times the average of at least three previous completed payments | 25 |

Cap the sum at 100. Scores 0–29 approve, 30–59 request confirmation, 60–89 hold and 90–100 reject. The service records the initial decision, reasons and policy version even after resolution. A rejection is a simulation outcome. It proves nothing about the customer.

INITIATED → FRAUD_CHECK → APPROVED → COMPLETED is the direct path. VERIFY permits only the sender to confirm or reject. ON_HOLD permits only a reviewer to act with a reason. APPROVED rechecks available funds under lock. A failed approval rolls back and leaves the pending status intact. REJECTED and COMPLETED are terminal. Pending payments reserve no funds.

Pending notices commit with settlement. The inbox worker marks up to 100 as delivered every 1.5 seconds after each run. Delivery failures leave pending rows for the next poll. The worker cannot roll back committed payments.

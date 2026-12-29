# PostgreSQL schema

Flyway applies V1 and V2 in src/main/resources/db/migration. V1 defines the relational wallet. V2 adds inbox delivery status and its pending index. Hibernate schema generation is off during normal startup. New wallet queries use parameterized Spring JDBC within Spring transactions. Legacy JPA repositories support the older test fixtures.

~~~mermaid
erDiagram
  SP_USER ||--o{ SP_ACCOUNT : owns
  SP_USER ||--o{ SP_CONTACT : saves
  SP_ACCOUNT ||--o{ SP_CONTACT : identifies
  SP_CONTACT ||--o{ SP_TRANSFER : receives
  SP_ACCOUNT ||--o{ SP_TRANSFER : funds
  SP_USER ||--o{ SP_AUDIT : acts
  SP_TRANSFER o|--o{ SP_AUDIT : records
  SP_TRANSFER ||--o{ SP_NOTICE : produces
  SP_USER ||--o{ SP_NOTICE : receives
~~~

Accounts use unique simulated SP references. Each contact is keyed by owner and recipient reference. Multiple users may independently save the same recipient. A composite foreign key links a transfer to the sender's saved contact. The service checks active flags and sender ownership. Monetary columns use NUMERIC(19,2) in INR, with nonnegative balances and strictly positive transfers.

PostgreSQL uses its default READ COMMITTED isolation. The service locks the sender's user row to serialize duplicate checks and behavioural history, then locks both accounts in stable reference order. Resolution also locks the transfer. A guarded debit prevents a negative balance. A single transaction covers debit, credit, state, audit and outbox. The database uniquely constrains owner and request key. Canonical sender, recipient and exact decimal amount are stored for retry comparisons for the lifetime of the transfer.

Indexes support owner lists, incoming activity, pending cases and notification delivery. The score, reasons, policy and original decision are stored directly on each transfer. Audit events preserve actor, time and review explanation. Access denials can have a null transfer ID. PostgreSQL runs on the internal Compose network. The named ledger volume survives container recreation.

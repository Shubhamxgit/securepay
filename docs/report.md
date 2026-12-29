# SecurePay project report

## Abstract

SecurePay is an educational digital wallet that makes simulated payment decisions visible to the customer and an authorized reviewer. The central engineering question is whether retries, concurrent approvals and delayed notifications can change balances incorrectly. The implementation combines a Java 21 Spring Boot application, a PostgreSQL ledger and a browser interface. All funds, accounts and transactions are fictional.

## Problem and scope

A simple transfer form can accept two clicks, lose the response to a successful submission or display a balance that changes before approval. A general warning also gives a reviewer little basis for action. SecurePay records a stable transaction identity and a reason for each initial decision. It allows confirmation and review without immediately moving funds.

## Implementation

Spring Security authenticates signed bearer tokens. A server-side role check separates customers and reviewers. The customer never supplies an owner ID. A registered user receives an initial simulated account and can add other users' references to a personal contact list. The account and contact tables store active status.

Each sender supplies an idempotency key. The payment service serializes same-sender submissions, compares canonical fields on retries and locks accounts in reference order. Exact decimal arithmetic avoids binary rounding in the ledger. A successful transfer commits debit, credit, final status, audit events and a pending notification together. The independent delivery worker makes committed notifications visible.

Rules consider the amount, whether the recipient is new, recent activity and deviation from historical amounts. Only prior completed transfers inform behavioural calculations. The original score and evidence remain available after a later review. The service reevaluates available funds at settlement because a hold reserves no money.

## Evaluation

The [test log](test-evidence.md) records the test environment and procedures. Six concurrent identical payment requests produced one transfer. For three pending ₹40,000 payments competing for ₹100,000, two approvals settled and one remained on hold. The resulting balances reconciled. An induced delivery failure delayed the notice while the transfer remained committed. Browser tests covered four decisions and a reviewer action.

These results evaluate specific software invariants. They do not establish fraud detection accuracy, system throughput or suitability for financial operations. There was no dataset, training, statistical comparison or ML service in this scope.

## Limitations

The demonstration uses illustrative thresholds, simulated customer verification and local bootstrap identities. It has no external payment rails, production identity checks, central token revocation, abuse throttling, scalable pagination or tamper-proof audit archive. Local Docker access is intended for supervised demonstrations. Real deployment would require separate operational and security review.

## Viva questions

**Why PostgreSQL?** It provides durable relational constraints and transactional locks. H2 is convenient for selected tests but cannot establish PostgreSQL concurrency behaviour.

**Why use an idempotency key and a database transaction?** A transaction makes one attempt atomic. A key links multiple attempts to one logical transfer.

**Why lock both accounts in reference order?** Opposite-direction transfers need the same rows. A consistent ordering reduces deadlock risk.

**What does the token prove?** It identifies the authenticated subject. The server must still check resource ownership and reviewer privileges.

**Why keep evidence and status separate?** A held payment may later complete. The original decision and reviewer action answer different questions.

**What does Docker contribute?** Compose starts the app and PostgreSQL on a private network with a persistent volume. It does not publish the wallet on the internet.

**Can you claim the rules detect fraud?** The examples demonstrate decision behaviour. Measuring detection would require labeled data and independent evaluation.

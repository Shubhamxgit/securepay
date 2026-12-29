# SecurePay

SecurePay is an academic simulation of a digital wallet. It uses Spring Boot, Java 21, Spring Data JPA and PostgreSQL. The browser interface is served by Spring Boot from static resources. All references and balances are fictional.

![SecurePay dashboard after a simulated transfer](docs/overview.png)

## Present in two minutes

With Java 21 installed, double-click **Present.cmd** on Windows or run `sh mvnw spring-boot:run -Dspring-boot.run.profiles=presentation` on Linux or macOS. The first build needs internet access. Open http://127.0.0.1:8080 after startup. Restart to reset the in-memory wallet. Use a clean environment without external Spring datasource overrides.

1. Open Accounts and choose **Make a payment** under Everyday account. Point out its ₹12,400.00 balance.
2. Choose Rohan Mehta. Try ₹99,999 to show how insufficient funds are handled.
3. Submit ₹250.50. Open **Details** in history and show the recipient, amount and transaction ID.
4. Return to Overview. Everyday now holds ₹12,149.50 and Savings is unchanged. Open the bell and Operations to reconcile the notice and the ledger.

The service locks the account and recipient rows and writes both balances, the payment and the notice in one database transaction. The browser blocks repeat submissions while saving. Retrying a completed API request can still create another payment.

## Private Docker deployment

```sh
docker build -t securepay .
docker run --rm -p 127.0.0.1:8080:8080 securepay
```

The container runs as a non-root user. It defaults to a disposable presentation database. For a private host, set `PORT` to the internal listening port and check `/api/demo/accounts` for HTTP 200 and seeded data. Use one replica. Keep access private or require authentication at the hosting gateway. Everyone who reaches this API shares the same wallet and can modify it. Use fictional data only.

GitHub Actions runs Java and Node checks, builds the image and checks startup on pushes and pull requests. Database credentials belong in environment variables. Rotate any credential previously committed before sharing the repository.

## Current scope

The implementation includes a customer dashboard, account creation and views, beneficiary creation, simulated payments, transaction history with filters and receipts, notifications and a read-only operations summary. The API is a local demonstration API. It does not implement user accounts, role enforcement, fraud assessment, admin case resolution, ML, or production payment processing. Do not expose it as a real banking service. The operations view is illustrative.

## Persistent local demo

Requires Java 21 and the Maven wrapper included in the project.

```powershell
.\mvnw.cmd spring-boot:run "-Dspring-boot.run.profiles=demo"
```

Open http://127.0.0.1:8080. The demo profile uses a local H2 file under `data/` and requires no PostgreSQL service. All data is fictional. Stop the app with Ctrl+C. The demo database persists between runs.

## Run locally with PostgreSQL

1. Start your local PostgreSQL instance and create a database named `securepay`.
2. Set the Spring datasource environment variables to match your local database. The default URL is `jdbc:postgresql://localhost:5432/securepay`.

   ```powershell
   $env:SPRING_DATASOURCE_URL = "jdbc:postgresql://localhost:5432/securepay"
   $env:SPRING_DATASOURCE_USERNAME = "<local database user>"
   $env:SPRING_DATASOURCE_PASSWORD = "<local database password>"
   .\mvnw.cmd spring-boot:run
   ```

3. Open http://127.0.0.1:8080. On an empty database the application inserts fictional accounts and recipients. The starter currently uses Hibernate schema update for local development. Use a dedicated development database.

## Tests

```powershell
# Unit tests, no database required
.\mvnw.cmd "-Dtest=PaymentAmountsTest,DemoWalletServiceTest" test

# Browser utility tests, requires Node.js
node --test ui-tests/wallet.test.mjs

# Full suite, uses isolated in-memory H2
.\mvnw.cmd test
```

The persistence test rolls back its test records. HTTP integration tests also run against an isolated H2 database. H2 does not verify PostgreSQL-specific behavior.

To run the tests against a dedicated disposable PostgreSQL database, set `SECUREPAY_TEST_DB_URL`, `SECUREPAY_TEST_DB_DRIVER` (org.postgresql.Driver), `SECUREPAY_TEST_DB_USER` and `SECUREPAY_TEST_DB_PASSWORD` before running Maven. The HTTP test always uses H2. The test profile uses create-drop and will remove its schema on shutdown. Never point it at a database containing data you need.

## Demo walkthrough

Open Overview, add a fictional beneficiary, submit a payment, then inspect history and account balances. The notification button opens the notice list. Use Details in the transaction table to view a receipt. Operations displays account and payment totals and the ledger read-only.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| GET, POST | /api/demo/accounts | List or create simulated accounts |
| GET, POST | /api/demo/beneficiaries | List or add fictional recipients |
| GET, POST | /api/demo/payments | List or record simulated payments |
| GET | /api/demo/payments/{id} | View a payment receipt |
| GET | /api/demo/notifications | List recorded notices |

An account body contains `name` and starts with a zero balance. A payment body contains `accountReference`, `beneficiaryReference` and `amount`. A beneficiary body contains `name` and `reference`.

See `docs/decision-log.md` for decisions and alternatives, and `docs/test-evidence.md` for verification status.

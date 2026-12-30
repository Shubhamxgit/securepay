# SecurePay

A Java 21 wallet simulation for studying payment correctness and review decisions. Customers send fictional INR between demo accounts. An explainable set of rules selects automatic settlement, customer confirmation, reviewer approval or rejection.

![SecurePay dashboard](docs/overview.png)

## Payment insights and risk scoring

Open **Insights** for live spending windows and assessment reasons. The Payments page can check a fictional URL or QR image offline. By default Java rules control settlement and FastAPI supplies a shadow comparison. The service loads the trusted benchmark model when available and otherwise uses the demo scorer. The display distinguishes a calibrated benchmark estimate from a risk index.

See [risk integration and test instructions](docs/risk-integration.md) and [the FastAPI contract](docs/risk-openapi.json).

## Start on Windows

1. Install Docker Desktop with Linux containers and start its engine.
2. Double-click **Present.cmd**. The first build downloads Java and PostgreSQL images and Maven dependencies. Wait for the local address to appear.
3. Open http://127.0.0.1:8082. Use **Access.local.txt** in the project folder for the two generated demo logins. Open the reviewer in a private window to keep sessions separate.
4. Follow the [demo script](docs/demo-script.md). The PostgreSQL volume keeps balances after restart.

Use fictional details only. The app binds its published port to localhost. Keep .env.wallet and Access.local.txt private. The first file holds local database and bootstrap settings. The second contains disposable demo logins. Preserve both with the database. Changing the bootstrap values does not rotate existing passwords. If startup fails, check Docker Desktop, available disk space, port 8082 and the following commands from the repository directory.

### Classroom payment walkthrough

Run `Present.cmd` once to generate `Access.local.txt`, then run `Classroom.cmd` and open [the classroom app](http://127.0.0.1:8083). Ananya (`ananya@securepay.invalid`) and Rohan (`rohan@securepay.invalid`) use the Customer password from the local file. The admin (`reviewer@securepay.invalid`) uses the Reviewer password. Both customers have starting balances, each other as saved recipients, and sample transfer history. The admin queue starts with one payment awaiting review. Restarting the disposable classroom container resets the data.

Sign in as Ananya, open Payments, and send a simulated payment to Rohan. Open the receipt to show the trained wallet model’s estimate and reasons. The [history-aware payment policy](docs/email-risk-policy.md) uses the model estimate with safeguards for regular spending and rapid anomalous activity. The same amount can receive different decisions as history changes. The [local demo inbox](http://127.0.0.1:8026) receives any verification codes.

The scorer is calibrated on synthetic wallet benchmark data. BankSim is an offline evaluation with its own feature schema.

### Send demo OTPs to Gmail

The default wallet uses local Mailpit. To deliver codes to the registered user's real email, enable 2-Step Verification on the Gmail sender account and create a [Google app password](https://myaccount.google.com/apppasswords). Google may restrict app passwords for some accounts. See [Google's app password help](https://support.google.com/accounts/answer/185833).

From PowerShell in the project directory, run ` .\configure-gmail.ps1 ` (without the surrounding spaces). Enter the Gmail sender address and the app password at the private prompt. Use the generated app password, never your normal Google password. The script recreates the app container and preserves the database. SMTP credentials remain accessible to anyone with Docker access. Revoke the app password when finished.

Open http://127.0.0.1:8082 and register a new wallet using your actual Gmail address. Add another demo user's account reference as a recipient. When the model selects email verification, check Gmail (including Spam), then enter the code in SecurePay. Existing `@securepay.invalid` demo users cannot receive real email. The sender and recipient may be the same Gmail address. To return to Mailpit, recreate the app with the usual Compose configuration and without `compose.gmail.yaml`.

~~~powershell
docker compose --env-file .env.wallet ps
docker compose --env-file .env.wallet logs --tail 60 app
docker compose --env-file .env.wallet stop
docker compose --env-file .env.wallet start
~~~

For manual Compose setup, create .env.wallet with separate long random DB_PASSWORD, DEMO_PASSWORD and REVIEW_PASSWORD values, one per line. Run `docker compose --env-file .env.wallet up -d --build`. Use an empty database dedicated to this version. Older shared demo data has no account ownership and is intentionally separate.

## Development and verification

Run Java 21 and Node 22 locally for tests. Maven downloads dependencies on first use.

~~~powershell
.\mvnw.cmd verify
node --test ui-tests/wallet.test.mjs
node --check src/main/resources/static/banking.js
~~~

For direct Java startup, supply SPRING_DATASOURCE_URL, SPRING_DATASOURCE_USERNAME and SPRING_DATASOURCE_PASSWORD for an empty PostgreSQL database. Set SECUREPAY_ADMIN_PASSWORD and SECUREPAY_DEMO_PASSWORD for optional bootstrap users. Run `.\mvnw.cmd spring-boot:run`. Direct startup defaults to port 8080. The Docker Compose launcher uses PostgreSQL. The standalone Dockerfile's presentation profile uses disposable H2. Legacy demo routes are restricted to the old regression test profile on a test classpath.

## Project guide

- [Report and viva](docs/report.md)
- [ML notebook, experiments and deployment](securepay-ml/README.md)
- [Measured research summary](securepay-ml/results/research-report.md)
- [Architecture and policy](docs/architecture.md)
- [Database design](docs/database-design.md)
- [API contract](docs/api-contract.md)
- [Test evidence](docs/test-evidence.md)
- [Decisions](docs/decision-log.md) and [handover](docs/status.md)

![Reviewer queue](docs/review.png)

The trained model and its measured results use synthetic benchmarks. Real payment integration and production security certification are outside this academic project. Use it locally. Before sharing historical Git commits, rotate any previously committed database password still in use.

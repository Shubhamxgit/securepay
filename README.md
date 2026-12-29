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

Sign in as Ananya, open Make a payment, and send one of these amounts to Rohan. The percentage is a fixed classroom test value. The [local demo inbox](http://127.0.0.1:8026) receives the verification codes.

| Amount | Classroom fraud chance | Result |
| --- | ---: | --- |
| ₹350 | 35% | Approved |
| ₹550 | 55% | Warning and confirmation |
| ₹650 | 65% | Email verification code |
| ₹750 | 75% | Email verification code |
| ₹850 | 85% | Blocked |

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

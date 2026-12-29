# Verification · 29 December 2026

See [the risk integration update](risk-integration.md) for Flyway V3, the internal mock scorer, customer insights, scan endpoints and assessment modes. The updated local suite passed 16 Java tests, 6 Python tests, 2 formatting tests, 3 PostgreSQL HTTP scenarios, Chromium desktop and mobile checks, scoring timeout recovery and inbox fault recovery. The original milestone follows.

| Environment and check | Observed result |
| --- | --- |
| Java 21, Maven wrapper 3.9.16, Spring Boot 4.1.1 | Offline verify and executable JAR build passed. 13 tests, zero failures, errors or skips. Includes legacy tests plus registration hash storage, anonymous legacy denial and signed expired JWT rejection. |
| Node 22 | Two currency tests and JavaScript syntax passed. |
| PostgreSQL 17, Flyway, isolated Compose stack | Two HTTP integration scenarios passed. Covered invalid auth, role escalation, cross-user denial, amount validation, six duplicate requests, key conflict, four decisions, audit, private receipts, duplicate review, notices and concurrent overspending. |
| Chromium | Signed in, submitted ₹250, ₹5,000, ₹20,000 and ₹50,000, confirmed, approved as reviewer, checked audit and registered on mobile. Six customer pages fit a 360 px viewport. |
| Notification fault injection | Temporary PostgreSQL trigger in disposable QA blocked delivery updates. ₹30 remained settled at ₹99,970 sender balance. Zero visible notices during failure became one after recovery. |
| Persistent Compose | Dashboard returned 200. Verified both local roles, Savings ₹100,000 and Everyday ₹12,400, empty history and review queue, V1 and V2 successful. |

## Reproduce

Run from the project directory. The first build needs network access. The automated PostgreSQL test writes synthetic records. Use only a disposable database. Stop the presentation stack first if using the same host port, then use an independent project with a new volume. Keep its generated credentials until done. Do not point the tests at shared data.

~~~powershell
.\mvnw.cmd verify
node --check src/main/resources/static/banking.js
node --test ui-tests/wallet.test.mjs
$env:DB_PASSWORD = [guid]::NewGuid().ToString()
$env:REVIEW_PASSWORD = [guid]::NewGuid().ToString()
$env:DEMO_PASSWORD = [guid]::NewGuid().ToString()
$env:SECUREPAY_TEST_URL = "http://127.0.0.1:8082"
docker compose -p securepay-check up -d --build
# Wait for /api/health to report UP
node --test ui-tests/ledger.test.mjs
docker compose -p securepay-check stop
~~~

Browser and fault checks were separate local exercises. The hosted workflow is configured but has no verified remote result for this milestone. No real payment, penetration, performance or model evaluation was conducted.

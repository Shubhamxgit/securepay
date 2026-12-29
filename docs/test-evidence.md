# Test evidence

## 29 December 2026

| Check | Result |
| --- | --- |
| Java compilation and package | Passed |
| Maven test suite | 11 passed, 0 failures, 0 errors |
| Node formatting tests | 2 passed |
| JavaScript syntax check | Passed |
| Persistence integration | Passed on H2 |
| HTTP integration | Passed on H2, including dashboard, account and beneficiary creation, duplicate beneficiary handling, payment, receipt, history and notification |
| Browser check | Chromium verified account selection, insufficient funds, double submit, receipt and 360 px viewport widths across seven views |
| Standalone demo profile | Started successfully with file-backed H2 |
| PostgreSQL integration | Unverified, local test connections failed |

## Commands

```powershell
.\mvnw.cmd test
.\mvnw.cmd package
node --test ui-tests/wallet.test.mjs
node --check src/main/resources/static/banking.js
.\mvnw.cmd spring-boot:run "-Dspring-boot.run.profiles=demo"
```

The packaged presentation JAR ran on Java 21 with in-memory H2. Two rapid form submissions created one payment. The declined-payment regression test checks that accounts, notices and ledger remain unchanged. The browser check measured horizontal overflow at 360 px. It did not exercise every mobile interaction.

Docker Desktop was offline. The image build and startup check are configured in CI and remain unverified, as do PostgreSQL-specific behavior and concurrent requests.

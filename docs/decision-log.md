# Implementation decisions

## 1. Repository baseline

Inspected the existing Maven project, package structure, application class, controller, datasource settings and starter test. The repository contained a Spring Boot starter under `com.securepay`. Keeping this structure preserves the existing build. Recreating the project would add migration work without a demonstrated benefit.

## 2. Frontend technology

Added HTML, CSS and JavaScript under `src/main/resources/static`. Spring serves these files directly. This avoids a separate frontend build for the academic demo. React with TypeScript would offer stronger component tooling at the cost of another build and dependency set. The PDF does not prescribe a frontend framework.

## 3. Visual design

Used a navy navigation bar, blue accents, clear account summaries, compact tables and responsive layouts inspired by modern Indian internet banking. The interface uses SecurePay branding and fictional customer details. A literal SBI copy could confuse the identity of the application. Focus styles and responsive layouts support keyboard use and smaller screens.

## 4. Account and beneficiary modules

Added JPA entities and repositories for simulated accounts and beneficiaries. References use fictional SP identifiers. PostgreSQL matches the starter and project plan. An in-memory store would simplify setup but lose records on restart. A demo seed supplies initial records when the relevant tables are empty.

## 5. Payment module

Added exact decimal amount handling, a transactional service, account and recipient balance updates, a payment record and a notification record. Database row locks serialize updates to the selected records. Separate independent saves could leave partial updates. Optimistic versioning was another option, but would require conflict handling and retries. These measures have not yet been verified against a running database.

## 6. API and interface integration

Added demo DTOs and routes under `/api/demo`. The browser fetches data from these routes and refreshes after changes. This keeps the database authoritative for the demo. Browser-only storage was initially used for a UI prototype and was replaced because it could diverge from persisted balances. The public demo routes are intentionally limited to a local simulation.

## 7. Operations and notifications

Added a read-only ledger view and persisted payment notices. This provides a useful operational overview without inventing fraud scores. A full review workflow depends on functionality outside the current implementation. A message broker would add infrastructure without a demonstrated need.

## 8. Testing

Added decimal and wallet-service unit tests, browser formatting tests, and a PostgreSQL persistence integration test. Lightweight Java repository proxies replaced a test-double approach that stalled during runtime initialization on this machine. Unit tests check business logic without requiring a database. The integration test needs PostgreSQL to verify actual persistence.

## 9. Current limits

The initial PostgreSQL connection failed. Separate temporary PostgreSQL processes could not be reached by the test runner. The H2 test profile now passes persistence and HTTP integration tests. Edge displayed the overview, beneficiary and payment screens. PostgreSQL integration remains unverified. Authentication, authorization, fraud controls, ML, admin case resolution, durable retry deduplication and production deployment remain outside this implementation. The project must not be presented as a completed secure payment system.

## 10. Repeatable testing

Added a test-only Spring profile using in-memory H2 and a test-scoped HTTP integration flow. H2 allows repeatable tests without requiring a running database service. A dedicated PostgreSQL test database remains available through the documented test environment variables. The test configuration uses create-drop, so that database must be disposable.

## 11. Standalone demo

Added a separate demo profile with file-backed H2. It starts without PostgreSQL and retains fictional data between runs. PostgreSQL remains the default runtime. A memory-only demo would lose changes on restart. The demo profile is for local academic use only.

## 12. Test execution

Restricted Spring test execution listeners to dependency injection and transactions after the default Mockito initialization stalled on this machine. The tests do not use Mockito. This avoids a runtime agent dependency for these tests. The final package build passed all Java tests.

## 13. Account creation and receipts

Added zero-balance demo account creation and a receipt endpoint for recorded payments. A fixed seed-only account list would be simpler but would not support the account-creation flow. Receipts use the stored payment record.

## 14. History and operations

Added client-side history filtering, a notification list and read-only operations totals. Client-side filtering suits the small demo dataset. Server-side pagination would be preferable for large datasets. The operations totals are calculated from the loaded demo records.

## 15. Verification

Extended HTTP integration coverage for account and beneficiary creation, duplicate recipients and receipt retrieval. The packaged build passed ten Java tests. PostgreSQL-specific behavior remains unverified.

## Secure wallet milestone · 29 December 2026

This entry supersedes the anonymous demo limitations above. Keep the old JPA wallet as a regression fixture. Use a separate Flyway schema with parameterized JDBC for the authenticated workflow. Explicit SQL makes row ordering, ownership and conditional debits visible. Use Spring Security and signed tokens with database role checks. Keep the optional seeded users behind local configuration. Use a versioned rule table with explanations while excluding ML. PostgreSQL Compose is the preferred demonstration setup. The isolated demo database has no trustworthy user mapping, so the new app does not import old balances.

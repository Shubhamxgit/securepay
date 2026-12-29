# Five-minute demonstration

## Before the viva

Start Docker Desktop and double-click Present.cmd. Open http://127.0.0.1:8082. Keep Access.local.txt off the projector. Sign in as Ananya in one browser and the reviewer in a private window. Use only fictional information. The seeded customer begins with ₹100,000 in Savings and ₹12,400 in Everyday. Rohan is a saved recipient.

These outcomes assume a fresh customer history. Docker preserves state. For a second rehearsal, register a new fictional customer, then add a different user's account reference in Recipients. A new user gets ₹100,000 in Savings. Never delete a database for rehearsal.

## Customer and reviewer walkthrough

1. Show Overview, both references and the combined balance. Explain that each customer sees only their own resources.
2. Select Savings, choose Rohan and attempt ₹150,000. Expect insufficient funds and no new transaction.
3. Submit ₹250. The first-recipient rule adds 10 points. Show COMPLETED, the receipt and ₹99,750 remaining in Savings.
4. Submit ₹5,000. Show VERIFY and the amount rule. Confirm the simulated payment. Savings is now ₹94,750.
5. Send ₹20,000. Show ON_HOLD and the unchanged balance. The previous two completed transfers do not yet trigger the three-payment rules.
6. Try ₹50,000. Show REJECTED and the unchanged balance. No reviewer action can convert that rejection into approval.
7. In the reviewer window, click Review queue again to refresh. Open the held payment, explain its reasons, type a short review reason and approve. Open Audit log to show who acted and when.
8. In the customer window, click Overview again. Savings should show ₹74,750 and the combined balance ₹87,150. Open History and Notifications. Inbox delivery can take a few seconds.

## Fallback

Check /api/health and Docker Desktop if the UI fails. Use the saved dashboard and reviewer screenshots in docs to explain the workflow if Docker is unavailable. Identify screenshots as prior test evidence. Do not claim live execution if the service is down.

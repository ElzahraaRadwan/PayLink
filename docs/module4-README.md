# Payment Processing + Notifications (module 4) - Sarah

## Where the files go in the repo

| This delivery | In the repo |
|---|---|
| `src/payment_processing/`, `src/notifications/` | `src/` (the Dockerfile copies `src/` only, so the rules file lives inside it) |
| `tests/test_payment_processing.py`, `tests/test_notifications.py`, `tests/fakes.py` | `tests/` |
| `migrations/V002__payment_processing_additions.sql` | `migrations/` (after the base schema of the ER) |
| `pytest.ini`, `ruff.toml`, `requirements.txt` | repo root (`requirements.txt` = yours + `pytest-cov`, `httpx`, `ruff`) |
| `docs/` | `docs/` |

Run: `pip install -r requirements.txt && python -m pytest -q --cov=src`
Result: 116 tests pass, 99% line coverage, `ruff check .` clean.

## Names: my code vs the team's Phase 1 design

| Concept | My code | Team design (class / sequence / ER) |
|---|---|---|
| Customer | `customer_id` | `User.id` / `payments.user_id` |
| Readable payment id | `reference` | `paymentRef` (sequence) -> new column `payments.reference` |
| Bill amount, fee, total | `amount`, `fee`, `total` | `billAmount`, `feeAmount`, `totalAmount` |
| Commission | `commission_amount` | `commissionAmount` / `payments.commission_amount` |
| Idempotency key | `idempotency_key` (kept on the payment) | `idempotencyKey` / `payments.idempotency_key` |
| Wallet calls | `hold_funds`, `release_hold`, `commit_hold` | `holdFunds`, `releaseHold`, `commitHold` |
| Biller call | `send_payment`, `query_status` | `sendPayment` |
| States | `Initiated ... Refunded` | same 8 states as `state-diagram.puml` |
| Notification retries | `retry_count` | `notifications.retry_count` |
| Block | `blocked_until` on the user | `users.is_blocked` + new `users.blocked_until` |

Names in my code are snake_case (Python); the design uses camelCase. That is only style.

## What the other modules must provide (`ports.py`)

| Module | Must provide |
|---|---|
| Accounts and Wallet | `hold_funds` (atomic: returns False if the balance is not enough), `release_hold`, `commit_hold(customer, amount, ref, fee)`, `credit_commission`, `verification_level`, `contact` |
| Fees and Commissions | `calculate(biller_id, amount, date)`, `commission(fee)` |
| Biller Integration | `send_payment(...)` (raises `BillerTimeout`), `query_status(...)`; callbacks and reconciliation call `PaymentService.apply_biller_result(reference, result)` |
| Audit | `record(actor, action, target, reason, at)` |

## Team decisions already followed (Ambiguities table in requirements.md)

| Decision | What the code does |
|---|---|
| A1 TopUpNet accepted | stays `SentToBiller`; no callback within 10 s -> `Unknown` and the normal re-queries |
| A2 commission | calls `credit_commission` when the payment is Completed (the Wallet credits availableBalance) |
| A5 blocking | blocks payments only |
| A6 notification retries | after 1, 5 and 15 minutes (waits counted after each failed try), then `undelivered`; push follows the same rule |
| A7 Unknown | the customer gets a "being processed" message; failure message includes the biller's reason |
| A8 config | read for every new payment; in-flight payments keep their quoted fee |

## New decisions I had to make: add them to the Ambiguities table (see `ambiguities-to-add.md`)

## Still to do outside this module

- Database repositories for payments, status history and blocks (the module has in-memory ones).
- Replace `EventBus` with the message broker (architecture task).
- A timer or worker that calls `service.retries.run_due()` and `notifications.run_due()` every few seconds.
- Register the router in `src/main.py`: `app.include_router(create_router(payment_service, block_service))`.

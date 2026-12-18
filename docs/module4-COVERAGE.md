# Coverage of the requirements (module 4)

| Story | FR | Implemented in | Tests |
|---|---|---|---|
| US-09 | FR-9 | `payment_service.py` | steps in order, insufficient balance |
| US-10 | FR-10 | `idempotency.py` | same key twice, same key at the same moment, different keys |
| US-11 | FR-11 | `payment.py` (State) | 9 allowed transitions, 47 not-allowed pairs, final states, history |
| US-12 | FR-12 | `payment_service.py` | hold before the biller, release on refusal, Unknown stays held |
| US-13 | FR-13 | `payment_service.py`, `retry.py` (Command) | timeout, 1/5/15 min re-queries, never auto-refunded, confirm/refuse on re-query |
| US-14 | FR-14 | `apply_biller_result` | duplicate callbacks (sequential and at the same moment), A1 deadline |
| US-17 | FR-17 | `payment_service.py` | commission on completion, none otherwise |
| US-18 | FR-18 | `fraud_rules.py`, `config.py` | min, max, basic and verified daily limit, from configuration |
| US-19 | FR-19 | `fraud_rules.py` | 6th payment blocks, block ends after 10 minutes |
| US-20 | FR-20 | `find`, `routes.py` | search with history, 404 |
| US-21 | FR-21 | `account_blocks.py` | block / unblock with audit |
| US-22 | FR-22 | `notifications/` | completed, failed (with reason), Unknown message |
| US-23 | FR-23 | `notification_service.py` | retries after 1, 5, 15 minutes, then undelivered |

Hard cases of section 2.7 in this module: **1** (same payment twice), **2** (12 seconds), **5** (SMS down) are fully
covered. **3, 4, 6** are covered on my side with fakes (the AquaCo adapter, the real wallet lock and the callback
endpoint belong to other modules). **7** belongs to Reconciliation (decision A4).

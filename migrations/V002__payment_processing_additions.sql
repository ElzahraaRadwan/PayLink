-- Additions that Payment Processing and Notifications need on top of the ER diagram (er-diagram.puml).
-- Run AFTER the base schema of the 10 tables. Names follow the ER: users, payments, notifications.
-- Money is exact decimals (NUMERIC), never floating point.

-- payments: the code keeps a readable reference (PL-...), the failure reason and a reconciliation flag
ALTER TABLE payments ADD COLUMN reference                 VARCHAR(32);
ALTER TABLE payments ADD COLUMN failure_reason            TEXT;
ALTER TABLE payments ADD COLUMN awaiting_reconciliation   BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE payments ADD COLUMN biller_fields             JSON;      -- meter number, phone number...
ALTER TABLE payments ADD COLUMN updated_at                TIMESTAMP;
CREATE UNIQUE INDEX ux_payments_reference ON payments (reference);
CREATE INDEX ix_payments_user_day ON payments (user_id, created_at);  -- daily limit + velocity rule

-- notifications: the text, the last error and the time of the next retry (1, 5, 15 minutes)
ALTER TABLE notifications ADD COLUMN message        TEXT;
ALTER TABLE notifications ADD COLUMN last_error     TEXT;
ALTER TABLE notifications ADD COLUMN next_retry_at  TIMESTAMP;
-- notifications.status values: 'pending', 'sent', 'undelivered'; retry_count counts retries only

-- users: a timed block (velocity rule, 10 minutes). NULL with is_blocked = TRUE = until support unblocks
ALTER TABLE users ADD COLUMN blocked_until TIMESTAMP;

-- FR-20: every state change of a payment, so support sees the full history (11th table)
CREATE TABLE payment_status_history (
    id           UUID        PRIMARY KEY,
    payment_id   UUID        NOT NULL REFERENCES payments (id),
    from_status  VARCHAR(16),
    to_status    VARCHAR(16) NOT NULL,
    reason       TEXT,
    changed_at   TIMESTAMP   NOT NULL
);
CREATE INDEX ix_status_history_payment ON payment_status_history (payment_id, changed_at);

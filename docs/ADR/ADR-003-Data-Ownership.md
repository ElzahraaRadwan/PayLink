# ADR-003: Strict Module Data Ownership and Ledger-Based Wallet Balances

## Status

Accepted

## Context

PayLink contains multiple modules that interact with financial operations, including top-ups, wallet holds, payments, commissions, and refunds.

Allowing every module to directly modify wallet data can lead to inconsistent balances, duplicate transactions, race conditions, and missing audit records.

We need a clear data ownership strategy that protects financial correctness and ensures that wallet balance changes are properly recorded.

## Options Considered

### Option 1: Shared Database Tables

All modules can directly read and modify shared database tables.

**Pros:**
- Fewer service calls between modules.
- Simple database access.
- Less initial implementation effort.

**Cons:**
- Modules become tightly coupled to database structures.
- Multiple modules may modify wallet balances incorrectly.
- Higher risk of race conditions and negative balances.
- Makes auditing and tracking financial changes more difficult.

### Option 2: Strict Data Ownership with Append-Only Ledger

Each module owns its data and is responsible for modifying its own tables.

The Accounts and Wallet module owns wallet-related data and ledger entries. Other modules must request wallet operations through the WalletService or WalletPort instead of directly modifying wallet tables.

**Pros:**
- Clear responsibility for each module's data.
- Better financial auditability through ledger entries.
- Reduces unauthorized direct database modifications.
- Centralizes wallet balance validation and updates.
- Makes wallet operations easier to test and maintain.

**Cons:**
- Requires explicit interface calls between modules.
- Adds some implementation complexity.
- Balance calculations may require processing ledger entries.

## Decision

We chose Strict Module Data Ownership with an Append-Only Ledger.

The Accounts and Wallet module is responsible for wallet-related data and ledger entries.

Payment Processing owns payment records and idempotency-related data.

All wallet balance changes must be performed through the WalletService or an explicitly defined wallet interface.

Other modules must not directly modify wallet tables or ledger entries.

Wallet balances are calculated from the recorded ledger entries rather than being independently modified by multiple modules.

## Trade-offs

We traded the convenience of direct database access for stronger data ownership, improved auditability, and better control over financial operations.

This design reduces the risk of inconsistent wallet balances and provides a central place to enforce balance validation and concurrency control.

# Architecture and design patterns: Accounts & Wallet

Module folder: `src/accountswallet/`

## Architecture

### 1. System level: Modular Monolith (ADR-001)

The system is designed as one application divided into domain modules. Accounts & Wallet is one of them.

| Why | Trade-off |
|---|---|
| One deployment and simpler operations than microservices | A module cannot be deployed or scaled on its own |
| In-process calls and simpler transactions | Module boundaries must be kept by discipline |

### 2. Module level: Layered Architecture

| Layer | Files | Responsibility |
|---|---|---|
| Presentation | `router.py`, `schemas.py`, `auth.py` | HTTP endpoints, input validation, access control |
| Business | `account_service.py`, `auth_service.py`, `wallet_service.py` | Registration, login, verification, blocking, wallet rules |
| Data access | `repository.py` | Database queries and saving |
| Domain / data | `models.py` | `User`, `Wallet`, `LedgerEntry` |

`security.py` is a shared helper for password hashing and JWT tokens.

```mermaid
flowchart TD
    C[Client] --> P[Presentation: router, schemas, auth]
    P --> B[Business: services]
    B --> R[Data access: repository]
    R --> D[(Database)]
```

Example, a top-up request: `router.py` checks the token and the input, `wallet_service.top_up` applies the rule and builds a `TOP_UP` entry, and `repository.add_ledger_entry` saves it.

The layering is not strict: some code skips or mixes layers (see the Service Layer limitation below).

### 3. Data architecture: ownership and ledger (ADR-003)

- Only this module should change wallet tables. Other modules are meant to go through `WalletService` or `WalletPort`.
- Balances are not stored. They are calculated from ledger entries (`TOP_UP`, `HOLD`, `RELEASE`, `CHARGE`, `COMMISSION`).
- Every money movement adds a new entry, so there is a history to audit.
- Trade-off: calculating a balance gets slower as the number of entries grows.

---

## Where each pattern lives

| Pattern | File | Used for | Tests |
|---|---|---|---|
| Repository | `repository.py` | Reading and writing users, wallets and ledger entries | Indirectly, through `tests/test_accountswallet.py` |
| Service Layer | `*_service.py` | Business rules outside the API | `tests/test_accountswallet.py` (account and wallet services) |
| Data Transfer Object | `schemas.py` | API input and output shapes | No dedicated tests |
| Dependency Injection | `router.py`, `auth.py` | Database session and current user | No dedicated tests |
| Unit of Work | SQLAlchemy `Session` | Saving related changes together | Indirectly (registration creates user and wallet) |

The "code before" examples below are simplified illustrations of the problem, not earlier versions of the project.

---

## 1. Repository

**Problem.** If every function writes its own queries, the same query is repeated and business rules get mixed with database details.

**Code before.**
```python
wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
# repeated wherever a wallet is needed
```

**Final code** (`repository.py`).
```python
def get_wallet_by_user_id(db: Session, user_id: str):
    statement = select(Wallet).where(
        Wallet.user_id == user_id
    )

    return db.scalar(statement)
```

**Why this pattern.** Most queries live in one place.

**Limitation.** It is a module of functions, not an interface, so swapping the storage is not automatic.

---

## 2. Service Layer

**Problem.** Rules written inside endpoints cannot be reused or tested without HTTP.

**Code before.**
```python
@router.post("/top-up")
def top_up_wallet(amount, db):
    if amount <= 0:
        raise HTTPException(400)
    db.add(LedgerEntry(...))
    db.commit()
```

**Final code** (`router.py` calls the service).
```python
return wallet_service.top_up(
    db,
    user_id,
    data.amount
)
```

**Why this pattern.** The tests call the services directly, and the router only deals with HTTP.

**Limitation.** The transactions endpoint calls `repository` directly, and `account_service` calls `db.commit()` itself.

---

## 3. Data Transfer Object (DTO)

**Problem.** Returning database objects as they are could expose fields such as `hashed_password`.

**Code before.**
```python
return user.__dict__  # includes hashed_password
```

**Final code** (`schemas.py`).
```python
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    phone: str
    role: str
    verification_level: str
    is_blocked: bool
    created_at: datetime
```

**Why this pattern.** The API returns only the listed fields, and request schemas reject invalid input.

---

## 4. Dependency Injection

**Problem.** Each endpoint would have to open and close its own database session and check the token itself.

**Code before.**
```python
def get_balance(user_id):
    db = SessionLocal()
    try:
        ...
    finally:
        db.close()
```

**Final code** (`router.py`).
```python
def get_balance(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
```

**Why this pattern.** Setup is written once, and dependencies can be replaced in tests.

---

## 5. Unit of Work (provided by SQLAlchemy)

**Problem.** A user saved without a wallet would leave inconsistent data.

**Code before.**
```python
db.add(user)
db.commit()
db.add(wallet)   # if this fails, the user has no wallet
db.commit()
```

**Final code** (`repository.py`).
```python
db.add(user)
db.add(wallet)

db.commit()
```

**Why this pattern.** Both rows are saved in one transaction, or neither is.

**Note.** The pattern comes from the SQLAlchemy `Session`; the module uses it rather than implementing it.

---

## Known limitations

- The module's router is not yet included in `src/main.py`, which uses `FakeWallet` and `FakeAccounts`.
- `wallet_service` does not match the `WalletPort` interface used by Payment Processing.
- `release_hold` and `commit_hold` check the total held amount, not the amount held for that `payment_id`, and take no lock.
- The wallet lock in `hold_funds` works inside a single process only.

# import pytest
# from decimal import Decimal
# from concurrent.futures import ThreadPoolExecutor
# from threading import Barrier

# from sqlalchemy import create_engine
# from sqlalchemy.orm import sessionmaker
# from sqlalchemy.pool import StaticPool

# from src.database import Base
# from src.accountswallet.models import User, Wallet
# from src.accountswallet.account_service import register_user
# from src.accountswallet.wallet_service import (
#     get_wallet_balance,
#     top_up,
#     hold_funds,
#     release_hold,
#     commit_hold,
#     credit_commission,
# )


# # =========================================================
# # Test Database Setup
# # =========================================================

# @pytest.fixture
# def db_session():
#     engine = create_engine(
#         "sqlite://",
#         connect_args={"check_same_thread": False},
#         poolclass=StaticPool,
#     )

#     TestingSessionLocal = sessionmaker(
#         autocommit=False,
#         autoflush=False,
#         bind=engine,
#     )

#     Base.metadata.create_all(bind=engine)

#     db = TestingSessionLocal()

#     try:
#         yield db
#     finally:
#         db.close()
#         Base.metadata.drop_all(bind=engine)
#         engine.dispose()


# # =========================================================
# # Helper Functions
# # =========================================================

# def create_test_user(db):
#     return register_user(
#         db=db,
#         full_name="Test User",
#         phone="01000000001",
#         password="TestPassword123",
#     )


# def get_available_balance(db, user_id):
#     balance = get_wallet_balance(db, user_id)

#     if isinstance(balance, dict):
#         return Decimal(str(balance["available_balance"]))

#     return Decimal(str(balance.available_balance))


# # =========================================================
# # Account Tests
# # =========================================================

# def test_register_user_success(db_session):
#     user = create_test_user(db_session)

#     assert user is not None
#     assert user.full_name == "Test User"
#     assert user.phone == "01000000001"


# def test_register_user_duplicate_phone(db_session):
#     create_test_user(db_session)

#     with pytest.raises(ValueError):
#         register_user(
#             db=db_session,
#             full_name="Another User",
#             phone="01000000001",
#             password="AnotherPassword123",
#         )


# # =========================================================
# # Wallet Tests
# # =========================================================

# def test_wallet_created_with_user(db_session):
#     user = create_test_user(db_session)

#     wallet = db_session.query(Wallet).filter_by(
#         user_id=user.id
#     ).first()

#     assert wallet is not None
#     assert wallet.user_id == user.id


# def test_top_up_increases_balance(db_session):
#     user = create_test_user(db_session)

#     top_up(db_session, user.id, Decimal("500"))

#     balance = get_available_balance(db_session, user.id)

#     assert balance == Decimal("500")


# def test_hold_funds_decreases_available_balance(db_session):
#     user = create_test_user(db_session)

#     top_up(db_session, user.id, Decimal("500"))

#     hold_funds(
#         db_session,
#         user.id,
#         Decimal("200"),
#         "PAY-001",
#     )

#     balance = get_available_balance(db_session, user.id)

#     assert balance == Decimal("300")


# def test_release_hold_restores_available_balance(db_session):
#     user = create_test_user(db_session)

#     top_up(db_session, user.id, Decimal("500"))

#     hold_funds(
#         db_session,
#         user.id,
#         Decimal("200"),
#         "PAY-002",
#     )

#     release_hold(
#         db_session,
#         user.id,
#         Decimal("200"),
#         "PAY-002",
#     )

#     balance = get_available_balance(db_session, user.id)

#     assert balance == Decimal("500")


# def test_commit_hold_does_not_restore_balance(db_session):
#     user = create_test_user(db_session)

#     top_up(db_session, user.id, Decimal("500"))

#     hold_funds(
#         db_session,
#         user.id,
#         Decimal("200"),
#         "PAY-003",
#     )

#     commit_hold(
#         db_session,
#         user.id,
#         Decimal("200"),
#         "PAY-003",
#     )

#     balance = get_available_balance(db_session, user.id)

#     assert balance == Decimal("300")


# def test_credit_commission_increases_balance(db_session):
#     user = create_test_user(db_session)

#     credit_commission(
#         db_session,
#         user.id,
#         Decimal("50"),
#         "COM-001",
#     )

#     balance = get_available_balance(db_session, user.id)

#     assert balance == Decimal("50")


# # =========================================================
# # Hard Case 4 - Concurrent Payments
# # =========================================================

# def test_concurrent_holds_do_not_make_balance_negative(db_session):
#     user = create_test_user(db_session)

#     top_up(db_session, user.id, Decimal("100"))

#     user_id = user.id
#     barrier = Barrier(2)

#     def make_payment(payment_id):
#         barrier.wait()

#         try:
#             hold_funds(
#                 db_session,
#                 user_id,
#                 Decimal("100"),
#                 payment_id,
#             )
#             return "success"

#         except Exception:
#             return "rejected"

#     with ThreadPoolExecutor(max_workers=2) as executor:
#         results = list(
#             executor.map(
#                 make_payment,
#                 ["PAY-004", "PAY-005"],
#             )
#         )

#     assert results.count("success") == 1
#     assert results.count("rejected") == 1

#     balance = get_available_balance(db_session, user_id)

#     assert balance >= Decimal("0")



import pytest
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database import Base
from src.accountswallet.models import Wallet
from src.accountswallet.account_service import register_user
from src.accountswallet.wallet_service import (
    get_wallet_balance,
    top_up,
    hold_funds,
    release_hold,
    commit_hold,
    credit_commission,
)


# =========================================================
# Test Database Setup
# =========================================================

@pytest.fixture
def db_session_factory(tmp_path):
    database_file = tmp_path / "test_paylink.db"

    engine = create_engine(
        f"sqlite:///{database_file}",
        connect_args={
            "check_same_thread": False,
            "timeout": 30,
        },
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    yield TestingSessionLocal

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(db_session_factory):
    db = db_session_factory()

    try:
        yield db
    finally:
        db.close()


# =========================================================
# Helper Functions
# =========================================================

def create_test_user(db):
    return register_user(
        db=db,
        full_name="Test User",
        phone="01000000001",
        password="TestPassword123",
    )


def get_available_balance(db, user_id):
    balance = get_wallet_balance(db, user_id)

    if isinstance(balance, dict):
        return Decimal(str(balance["available_balance"]))

    return Decimal(str(balance.available_balance))


# =========================================================
# Account Tests
# =========================================================

def test_register_user_success(db_session):
    user = create_test_user(db_session)

    assert user is not None
    assert user.full_name == "Test User"
    assert user.phone == "01000000001"


def test_register_user_duplicate_phone(db_session):
    create_test_user(db_session)

    with pytest.raises(ValueError):
        register_user(
            db=db_session,
            full_name="Another User",
            phone="01000000001",
            password="AnotherPassword123",
        )


# =========================================================
# Wallet Tests
# =========================================================

def test_wallet_created_with_user(db_session):
    user = create_test_user(db_session)

    wallet = db_session.query(Wallet).filter_by(
        user_id=user.id
    ).first()

    assert wallet is not None
    assert wallet.user_id == user.id


def test_top_up_increases_balance(db_session):
    user = create_test_user(db_session)

    top_up(db_session, user.id, Decimal("500"))

    balance = get_available_balance(db_session, user.id)

    assert balance == Decimal("500")


def test_hold_funds_decreases_available_balance(db_session):
    user = create_test_user(db_session)

    top_up(db_session, user.id, Decimal("500"))

    hold_funds(
        db_session,
        user.id,
        Decimal("200"),
        "PAY-001",
    )

    balance = get_available_balance(db_session, user.id)

    assert balance == Decimal("300")


def test_release_hold_restores_available_balance(db_session):
    user = create_test_user(db_session)

    top_up(db_session, user.id, Decimal("500"))

    hold_funds(
        db_session,
        user.id,
        Decimal("200"),
        "PAY-002",
    )

    release_hold(
        db_session,
        user.id,
        Decimal("200"),
        "PAY-002",
    )

    balance = get_available_balance(db_session, user.id)

    assert balance == Decimal("500")


def test_commit_hold_does_not_restore_balance(db_session):
    user = create_test_user(db_session)

    top_up(db_session, user.id, Decimal("500"))

    hold_funds(
        db_session,
        user.id,
        Decimal("200"),
        "PAY-003",
    )

    commit_hold(
        db_session,
        user.id,
        Decimal("200"),
        "PAY-003",
    )

    balance = get_available_balance(db_session, user.id)

    assert balance == Decimal("300")


def test_credit_commission_increases_balance(db_session):
    user = create_test_user(db_session)

    credit_commission(
        db_session,
        user.id,
        Decimal("50"),
        "COM-001",
    )

    balance = get_available_balance(db_session, user.id)

    assert balance == Decimal("50")


# =========================================================
# Hard Case 4 - Concurrent Payments
# =========================================================

def test_concurrent_holds_do_not_make_balance_negative(
    db_session_factory,
):

    # Arrange: Create user and add 100 EGP
    db = db_session_factory()

    user = create_test_user(db)

    top_up(
        db,
        user.id,
        Decimal("100"),
    )

    user_id = user.id

    db.close()

    # Both operations wait until they can start together
    barrier = Barrier(2)

    def make_payment(payment_id):

        # Each thread gets its own database session
        with db_session_factory() as worker_db:

            barrier.wait()

            try:
                hold_funds(
                    worker_db,
                    user_id,
                    Decimal("100"),
                    payment_id,
                )

                return "success"

            except ValueError:
                return "rejected"

    # Act: Run two payments concurrently
    with ThreadPoolExecutor(max_workers=2) as executor:

        results = list(
            executor.map(
                make_payment,
                ["PAY-004", "PAY-005"],
            )
        )

    # Assert: Only one payment should succeed
    assert results.count("success") == 1
    assert results.count("rejected") == 1

    # Check final wallet balance
    with db_session_factory() as verify_db:

        balance = get_available_balance(
            verify_db,
            user_id,
        )

        assert balance == Decimal("0")
        assert balance >= Decimal("0")
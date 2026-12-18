
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from . import account_service, auth_service, repository, wallet_service
from .auth import get_current_user, require_roles
from .models import User
from .schemas import (
    LedgerEntryResponse,
    LoginRequest,
    TokenResponse,
    TopUpRequest,
    UserCreate,
    UserResponse,
    WalletBalanceResponse,
)
from .security import create_access_token

router = APIRouter(
    tags=["Accounts, Wallets and Authentication"]
)


# -------------------------
# Authentication
# -------------------------

@router.post("/auth/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = auth_service.authenticate_user(
        db,
        data.phone,
        data.password
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect phone number or password."
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.get("/auth/me", response_model=UserResponse)
def get_logged_in_user(
    current_user: User = Depends(get_current_user)
):
    return current_user


# -------------------------
# Account Registration
# -------------------------

@router.post(
    "/accountswallet/accounts",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_account(
    data: UserCreate,
    db: Session = Depends(get_db)
):
    try:
        return account_service.register_user(
            db,
            data.full_name,
            data.phone,
            data.password
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error


# -------------------------
# Account Information
# -------------------------

@router.get(
    "/accountswallet/accounts/me",
    response_model=UserResponse
)
def get_my_account(
    current_user: User = Depends(get_current_user)
):
    return current_user


@router.get(
    "/accountswallet/accounts/{user_id}",
    response_model=UserResponse
)
def get_account(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if (
        current_user.id != user_id
        and current_user.role not in ("admin", "support")
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot access another user's account."
        )

    try:
        return account_service.get_account(db, user_id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


# -------------------------
# Account Management
# -------------------------

@router.post(
    "/accountswallet/accounts/{user_id}/verify",
    response_model=UserResponse
)
def verify_account(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "support")
    )
):
    try:
        return account_service.upgrade_verification(db, user_id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post(
    "/accountswallet/accounts/{user_id}/block",
    response_model=UserResponse
)
def block_account(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "support")
    )
):
    try:
        return account_service.block_account(db, user_id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post(
    "/accountswallet/accounts/{user_id}/unblock",
    response_model=UserResponse
)
def unblock_account(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "support")
    )
):
    try:
        return account_service.unblock_account(db, user_id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


# -------------------------
# Wallet
# -------------------------

@router.get(
    "/accountswallet/wallets/{user_id}/balance",
    response_model=WalletBalanceResponse
)
def get_balance(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if (
        current_user.id != user_id
        and current_user.role not in ("admin", "support")
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    try:
        return wallet_service.get_wallet_balance(db, user_id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get(
    "/accountswallet/wallets/{user_id}/transactions",
    response_model=list[LedgerEntryResponse]
)
def get_transactions(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if (
        current_user.id != user_id
        and current_user.role not in ("admin", "support")
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    try:
        wallet = wallet_service.get_wallet(db, user_id)

        return repository.get_wallet_entries(db, wallet.id)

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post(
    "/accountswallet/wallets/{user_id}/top-up",
    response_model=LedgerEntryResponse,
    status_code=status.HTTP_201_CREATED
)
def top_up_wallet(
    user_id: str,
    data: TopUpRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You can only top up your own wallet."
        )

    try:
        return wallet_service.top_up(
            db,
            user_id,
            data.amount
        )

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
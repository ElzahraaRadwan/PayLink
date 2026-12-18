from sqlalchemy.orm import Session

from . import repository
from .models import User
from .security import verify_password


def authenticate_user(
    db: Session,
    phone: str,
    password: str
) -> User | None:

    user = repository.get_user_by_phone(db, phone)

    if not user:
        return None

    if not user.hashed_password:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    if user.is_blocked:
        return None

    return user
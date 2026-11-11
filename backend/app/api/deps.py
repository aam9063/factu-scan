"""FastAPI dependencies: OAuth2 scheme and current-user resolution (S1)."""

import uuid

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import User
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired token") from None

    sub = payload.get("sub")
    if sub is None:
        raise UnauthorizedError("Invalid token")

    user = UserRepository(db).get_by_id(uuid.UUID(sub))
    if user is None or not user.is_active:
        raise UnauthorizedError("Invalid or inactive user")

    return user

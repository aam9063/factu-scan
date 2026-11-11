"""Authentication service — verifies credentials and issues tokens (S1)."""

from app.core.config import get_settings
from app.core.errors import UnauthorizedError
from app.core.security import create_access_token, verify_password
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse


class AuthService:
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository

    def authenticate(self, username: str, password: str) -> TokenResponse:
        user = self.user_repository.get_by_username(username)

        # Identical failure for unknown user and wrong password (S1).
        if user is None or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Incorrect username or password")

        if not user.is_active:
            raise UnauthorizedError("Inactive user")

        token = create_access_token(sub=str(user.id))
        expires_in = get_settings().access_token_expire_minutes * 60
        return TokenResponse(
            access_token=token, token_type="bearer", expires_in=expires_in
        )

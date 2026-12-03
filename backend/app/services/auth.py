"""Authentication business logic: registration, login, refresh rotation, logout."""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    password_needs_rehash,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.repositories.users import RefreshTokenRepository, UserRepository

logger = logging.getLogger(__name__)

# A rotated token presented again within this window is treated as a benign race
# (e.g. two tabs refreshing at once) rather than token theft.
REFRESH_REUSE_GRACE = timedelta(seconds=30)

INVALID_CREDENTIALS = "Invalid email or password."


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)

    async def register(self, email: str, password: str, display_name: str | None) -> User:
        email = normalize_email(email)
        if await self.users.get_by_email(email):
            raise ConflictError("An account with this email already exists.", code="email_taken")
        password_hash = await asyncio.to_thread(hash_password, password)
        user = User(
            email=email,
            password_hash=password_hash,
            display_name=display_name or email.split("@", 1)[0][:80],
            status="active",
        )
        try:
            await self.users.add(user)
        except IntegrityError as exc:  # concurrent registration with the same email
            raise ConflictError(
                "An account with this email already exists.", code="email_taken"
            ) from exc
        logger.info("user_registered", extra={"user_id": str(user.id)})
        return user

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(normalize_email(email))
        if user is None:
            await asyncio.to_thread(verify_password, DUMMY_PASSWORD_HASH, password)
            raise UnauthorizedError(INVALID_CREDENTIALS, code="invalid_credentials")
        if not await asyncio.to_thread(verify_password, user.password_hash, password):
            raise UnauthorizedError(INVALID_CREDENTIALS, code="invalid_credentials")
        if user.status != "active":
            raise UnauthorizedError(INVALID_CREDENTIALS, code="invalid_credentials")
        if password_needs_rehash(user.password_hash):
            user.password_hash = await asyncio.to_thread(hash_password, password)
        return user

    async def issue_tokens(self, user: User, family_id: uuid.UUID | None = None) -> IssuedTokens:
        refresh = new_opaque_token()
        await self.tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(refresh),
                family_id=family_id or uuid.uuid4(),
                expires_at=datetime.now(UTC)
                + timedelta(days=self.settings.refresh_token_expire_days),
            )
        )
        access = create_access_token(
            user.id,
            self.settings.jwt_secret_key.get_secret_value(),
            self.settings.access_token_expire_minutes,
        )
        return IssuedTokens(access_token=access, refresh_token=refresh)

    async def refresh(self, refresh_token: str) -> tuple[User, IssuedTokens]:
        now = datetime.now(UTC)
        stored = await self.tokens.get_by_hash(hash_token(refresh_token), for_update=True)
        if stored is None:
            raise UnauthorizedError("Your session has expired. Please sign in again.")
        if stored.revoked_at is not None:
            if now - stored.revoked_at > REFRESH_REUSE_GRACE:
                await self.tokens.revoke_family(stored.family_id, now)
                logger.warning(
                    "refresh_token_reuse_detected", extra={"user_id": str(stored.user_id)}
                )
            raise UnauthorizedError("Your session has expired. Please sign in again.")
        if stored.expires_at <= now:
            raise UnauthorizedError("Your session has expired. Please sign in again.")

        user = await self.users.get(stored.user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError("Your session has expired. Please sign in again.")

        stored.revoked_at = now
        tokens = await self.issue_tokens(user, family_id=stored.family_id)
        return user, tokens

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        stored = await self.tokens.get_by_hash(hash_token(refresh_token))
        if stored is not None:
            await self.tokens.revoke_family(stored.family_id, datetime.now(UTC))

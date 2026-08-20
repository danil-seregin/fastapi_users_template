import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi_users import exceptions
from fastapi_users.manager import BaseUserManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.tokens import AccessToken


TOKEN_PREFIX = "nca_"
TOKEN_RANDOM_BYTES = 48


def generate_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(TOKEN_RANDOM_BYTES)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def make_token_hint(token: str) -> str:
    if len(token) <= 18:
        return token
    return f"{token[:8]}...{token[-6:]}"


def get_token_status(token: AccessToken) -> str:
    if token.revoked_at is not None:
        return "revoked"

    if token.expires_at is not None:
        expires_at = token.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= datetime.now(timezone.utc):
            return "expired"

    return "active"


def resolve_expires_at(
    expires_at: datetime | None = None,
    expires_in_minutes: int | None = None,
) -> datetime | None:
    if expires_at is not None:
        if expires_at.tzinfo is None:
            return expires_at.replace(tzinfo=timezone.utc)
        return expires_at.astimezone(timezone.utc)

    if expires_in_minutes is not None:
        return datetime.now(timezone.utc) + timedelta(minutes=expires_in_minutes)

    return None


async def create_access_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    source: str,
    created_by_user_id: uuid.UUID | None,
    expires_at: datetime | None,
) -> tuple[str, AccessToken]:
    # Коллизия практически невозможна, но несколько попыток ничего не стоят.
    for _ in range(3):
        raw_token = generate_token()
        token_hash = hash_token(raw_token)

        existing = await session.scalar(
            select(AccessToken.id).where(AccessToken.token_hash == token_hash)
        )
        if existing is not None:
            continue

        db_token = AccessToken(
            user_id=user_id,
            created_by_user_id=created_by_user_id,
            name=name,
            source=source,
            token_hash=token_hash,
            token_hint=make_token_hint(raw_token),
            expires_at=expires_at,
        )

        session.add(db_token)
        await session.commit()
        await session.refresh(db_token)

        return raw_token, db_token

    raise RuntimeError("Не удалось сгенерировать уникальный access token")


async def revoke_access_token(
    session: AsyncSession,
    token: AccessToken,
) -> AccessToken:
    if token.revoked_at is None:
        token.revoked_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(token)

    return token


class ManagedTokenStrategy:
    """
    Стратегия FastAPI Users с opaque-токенами в PostgreSQL.

    - raw token существует только у клиента;
    - PostgreSQL хранит SHA-256;
    - revoked_at делает токен недействительным немедленно;
    - expires_at задается отдельно для каждой записи;
    - write_token используется стандартным /auth/jwt/login.
    """

    def __init__(
        self,
        session: AsyncSession,
        login_token_expire_minutes: int = 60,
    ):
        self.session = session
        self.login_token_expire_minutes = login_token_expire_minutes

    async def read_token(
        self,
        token: str | None,
        user_manager: BaseUserManager,
    ):
        if token is None:
            return None

        db_token = await self.session.scalar(
            select(AccessToken).where(
                AccessToken.token_hash == hash_token(token)
            )
        )

        if db_token is None:
            return None

        if get_token_status(db_token) != "active":
            return None

        try:
            parsed_id = user_manager.parse_id(db_token.user_id)
            return await user_manager.get(parsed_id)
        except (exceptions.UserNotExists, exceptions.InvalidID):
            return None

    async def write_token(self, user) -> str:
        if self.login_token_expire_minutes > 0:
            expires_at = datetime.now(timezone.utc) + timedelta(
                minutes=self.login_token_expire_minutes
            )
        else:
            # 0 = бессрочный login-токен.
            expires_at = None

        raw_token, _ = await create_access_token(
            self.session,
            user_id=user.id,
            name="Login",
            source="login",
            created_by_user_id=user.id,
            expires_at=expires_at,
        )

        return raw_token

    async def destroy_token(self, token: str, user) -> None:
        db_token = await self.session.scalar(
            select(AccessToken).where(
                AccessToken.token_hash == hash_token(token),
                AccessToken.user_id == user.id,
            )
        )

        if db_token is None:
            return

        await revoke_access_token(
            self.session,
            db_token,
        )

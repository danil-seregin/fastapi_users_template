import uuid

from fastapi import Depends
from fastapi_users import FastAPIUsers
from fastapi_users.authentication import AuthenticationBackend, BearerTransport
from sqlalchemy.ext.asyncio import AsyncSession

from core.settings import settings
from db.database import get_async_session
from managers.users import get_user_manager
from models.users import User
from services.tokens import ManagedTokenStrategy


# URL оставлен прежним, чтобы не ломать существующих клиентов.
# Внутри теперь используется не JWT, а управляемый opaque-токен из PostgreSQL.
bearer_transport = BearerTransport(
    tokenUrl="auth/token/login"
)


async def get_token_strategy(
    session: AsyncSession = Depends(get_async_session),
) -> ManagedTokenStrategy:
    return ManagedTokenStrategy(
        session=session,
        login_token_expire_minutes=settings.login_token_expire_minutes,
    )


auth_backend = AuthenticationBackend(
    name="token",
    transport=bearer_transport,
    get_strategy=get_token_strategy,
)

fastapi_users = FastAPIUsers[User, uuid.UUID](
    get_user_manager,
    [auth_backend],
)

current_active_user = fastapi_users.current_user(
    active=True
)

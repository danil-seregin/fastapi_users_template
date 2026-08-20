import uuid

from fastapi import Depends
from fastapi_users import BaseUserManager, UUIDIDMixin

from core.settings import settings
from db.users import get_users_async_db
from models.users import User


SECRET = settings.user_secret


class UserManager(
    UUIDIDMixin,
    BaseUserManager[User, uuid.UUID],
):
    reset_password_token_secret = SECRET
    verification_token_secret = SECRET


async def get_user_manager(
    user_db=Depends(get_users_async_db),
):
    yield UserManager(user_db)

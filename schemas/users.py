import uuid
from typing import Optional

from fastapi_users import schemas


class UserRead(schemas.BaseUser[uuid.UUID]):
    role: str


class UserCreate(schemas.BaseUserCreate):
    role: Optional[str] = "worker"


class UserUpdate(schemas.BaseUserUpdate):
    role: Optional[str] = None

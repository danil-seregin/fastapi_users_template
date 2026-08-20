import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class TokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    # Если не указан — токен создается текущему пользователю.
    # Выпускать токены другим пользователям может только admin.
    user_id: uuid.UUID | None = None

    # Можно задать либо точный момент окончания, либо срок в минутах.
    # Если оба поля пустые — токен бессрочный.
    expires_at: datetime | None = None
    expires_in_minutes: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_expiration(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Название токена не может быть пустым")

        if self.expires_at is not None and self.expires_in_minutes is not None:
            raise ValueError(
                "Укажите только expires_at или expires_in_minutes, но не оба поля"
            )

        if self.expires_at is not None:
            if self.expires_at.tzinfo is None:
                self.expires_at = self.expires_at.replace(tzinfo=timezone.utc)
            else:
                self.expires_at = self.expires_at.astimezone(timezone.utc)

            if self.expires_at <= datetime.now(timezone.utc):
                raise ValueError("expires_at должен быть в будущем")

        return self


class TokenRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    created_by_user_id: uuid.UUID | None
    name: str
    source: str
    token_hint: str
    created_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    status: Literal["active", "expired", "revoked"]


class TokenCreatedResponse(BaseModel):
    # Секрет показывается только один раз — в ответе создания.
    token: str
    token_info: TokenRead

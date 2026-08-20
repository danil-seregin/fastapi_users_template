import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SigningKeyRead(BaseModel):
    id: uuid.UUID
    name: str
    version: int
    key_alias: str | None

    valid_from: datetime
    valid_to: datetime

    actual_valid_from: datetime
    actual_valid_to: datetime

    certificate_info: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SigningKeyCreateResponse(BaseModel):
    status: str
    message: str
    data: SigningKeyRead


class SigningKeyDeleteResponse(BaseModel):
    status: str
    message: str
    id: uuid.UUID

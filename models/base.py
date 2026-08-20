from sqlalchemy import JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase


UUID_TYPE = Uuid(as_uuid=True)

JSON_TYPE = JSON().with_variant(
    JSONB(),
    "postgresql",
)


class Base(DeclarativeBase):
    pass
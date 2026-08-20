import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, JSON_TYPE, UUID_TYPE


class SigningKey(Base):
    __tablename__ = "signing_keys"

    __table_args__ = (
        UniqueConstraint(
            "name",
            "version",
            name="uq_signing_keys_name_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID_TYPE,
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    valid_to: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    actual_valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    actual_valid_to: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    certificate_info: Mapped[dict] = mapped_column(
        JSON_TYPE,
        nullable=False,
    )

    encrypted_key: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
    )

    encrypted_password: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
    )

    key_alias: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class SigningKeyVersionCounter(Base):
    __tablename__ = "signing_key_version_counters"

    name: Mapped[str] = mapped_column(
        String(100),
        primary_key=True,
    )

    last_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
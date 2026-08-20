import base64
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from models.keys import SigningKey, SigningKeyVersionCounter
from services.key_crypto import (
    decrypt_key,
    decrypt_password,
    encrypt_key,
    encrypt_password,
)
from services.ncanode import NCANodeClient, NCANodeError


class SigningKeyNotFoundError(Exception):
    pass


class SigningKeyValidationError(Exception):
    pass


class SigningKeyUnavailableError(Exception):
    pass


def normalize_key_name(name: str) -> str:
    value = (name or "").strip()

    if not value:
        raise SigningKeyValidationError("Название ключа не может быть пустым")

    if len(value) > 100:
        raise SigningKeyValidationError("Название ключа длиннее 100 символов")

    if "/" in value:
        raise SigningKeyValidationError("Название ключа не должно содержать '/'")

    return value


def _parse_ncanode_datetime(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise SigningKeyValidationError(
            f"NCANode не вернул поле сертификата {field_name}"
        )

    prepared = value.strip()

    if prepared.endswith("Z"):
        prepared = prepared[:-1] + "+00:00"

    try:
        result = datetime.fromisoformat(prepared)
    except ValueError as exc:
        raise SigningKeyValidationError(
            f"Не удалось разобрать {field_name}: {value}"
        ) from exc

    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)

    return result


def _normalize_input_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value


async def inspect_signing_key(
    ncanode: NCANodeClient,
    key_data: bytes,
    password: str,
    key_alias: str | None,
) -> tuple[dict[str, Any], datetime, datetime]:
    """
    Ключ не сохраняется на этом этапе.

    1. Подписываем одноразовый тестовый XML.
    2. Проверяем полученную XML-подпись через NCANode.
    3. Берем данные сертификата из signers[0].
    """

    nonce = uuid.uuid4().hex
    created_at = datetime.now(timezone.utc).isoformat()

    test_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<KeyValidation>"
        f"<nonce>{nonce}</nonce>"
        f"<createdAt>{created_at}</createdAt>"
        "</KeyValidation>"
    )

    key_base64 = base64.b64encode(key_data).decode("ascii")

    try:
        signed_xml = await ncanode.sign_xml(
            xml=test_xml,
            key_base64=key_base64,
            password=password,
            key_alias=key_alias,
        )

        verification = await ncanode.verify_xml(signed_xml)
    except NCANodeError as exc:
        raise SigningKeyValidationError(str(exc)) from exc

    if verification.get("valid") is not True:
        raise SigningKeyValidationError(
            str(
                verification.get("message")
                or "Тестовая XML-подпись созданным ключом не прошла проверку"
            )
        )

    signers = verification.get("signers")

    if not isinstance(signers, list) or not signers:
        raise SigningKeyValidationError(
            "NCANode не вернул информацию о сертификате подписанта"
        )

    signer = signers[0]

    if not isinstance(signer, dict):
        raise SigningKeyValidationError(
            "NCANode вернул информацию о сертификате неизвестного формата"
        )

    if signer.get("valid") is False:
        raise SigningKeyValidationError(
            "Сертификат ключа не прошел проверку NCANode"
        )

    actual_valid_from = _parse_ncanode_datetime(
        signer.get("notBefore"),
        "notBefore",
    )
    actual_valid_to = _parse_ncanode_datetime(
        signer.get("notAfter"),
        "notAfter",
    )

    if actual_valid_from >= actual_valid_to:
        raise SigningKeyValidationError(
            "NCANode вернул некорректный срок действия сертификата"
        )

    return signer, actual_valid_from, actual_valid_to


async def create_signing_key(
    session: AsyncSession,
    ncanode: NCANodeClient,
    *,
    name: str,
    key_data: bytes,
    password: str,
    key_alias: str | None = None,
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
) -> SigningKey:
    name = normalize_key_name(name)
    key_alias = (key_alias or "").strip() or None

    if not key_data:
        raise SigningKeyValidationError("Передан пустой файл ключа")

    if not password:
        raise SigningKeyValidationError("Пароль ключа не может быть пустым")

    certificate_info, actual_valid_from, actual_valid_to = await inspect_signing_key(
        ncanode=ncanode,
        key_data=key_data,
        password=password,
        key_alias=key_alias,
    )

    valid_from = _normalize_input_datetime(valid_from) or actual_valid_from
    valid_to = _normalize_input_datetime(valid_to) or actual_valid_to

    if valid_from >= valid_to:
        raise SigningKeyValidationError(
            "valid_from должен быть меньше valid_to"
        )

    if valid_from < actual_valid_from or valid_to > actual_valid_to:
        raise SigningKeyValidationError(
            "Логический срок использования ключа должен находиться "
            "внутри фактического срока сертификата"
        )

    now = datetime.now(timezone.utc)

    if not (actual_valid_from <= now <= actual_valid_to):
        raise SigningKeyValidationError(
            "Сертификат ключа сейчас не действует"
        )

    # Сериализуем выдачу версии для одного name на уровне PostgreSQL.
    # Так два параллельных запроса не получат одинаковую версию.
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:name))"),
        {"name": name},
    )

    counter_result = await session.execute(
        select(SigningKeyVersionCounter)
        .where(SigningKeyVersionCounter.name == name)
        .with_for_update()
    )
    counter = counter_result.scalar_one_or_none()

    if counter is None:
        counter = SigningKeyVersionCounter(
            name=name,
            last_version=1,
        )
        session.add(counter)
        version = 1
    else:
        counter.last_version += 1
        version = counter.last_version

    key = SigningKey(
        name=name,
        version=version,
        valid_from=valid_from,
        valid_to=valid_to,
        actual_valid_from=actual_valid_from,
        actual_valid_to=actual_valid_to,
        certificate_info=certificate_info,
        encrypted_key=encrypt_key(key_data),
        encrypted_password=encrypt_password(password),
        key_alias=key_alias,
    )

    session.add(key)
    await session.commit()
    await session.refresh(key)

    return key


async def get_signing_key(
    session: AsyncSession,
    name: str,
    version: int | None = None,
) -> SigningKey:
    name = normalize_key_name(name)

    query = select(SigningKey).where(SigningKey.name == name)

    if version is None:
        query = query.order_by(SigningKey.version.desc()).limit(1)
    else:
        query = query.where(SigningKey.version == version)

    result = await session.execute(query)
    key = result.scalar_one_or_none()

    if key is None:
        if version is None:
            raise SigningKeyNotFoundError(
                f"Ключ '{name}' не найден"
            )

        raise SigningKeyNotFoundError(
            f"Ключ '{name}' версии {version} не найден"
        )

    return key


async def get_latest_signing_keys(
    session: AsyncSession,
) -> list[SigningKey]:
    latest_versions = (
        select(
            SigningKey.name.label("name"),
            func.max(SigningKey.version).label("version"),
        )
        .group_by(SigningKey.name)
        .subquery()
    )

    result = await session.execute(
        select(SigningKey)
        .join(
            latest_versions,
            (SigningKey.name == latest_versions.c.name)
            & (SigningKey.version == latest_versions.c.version),
        )
        .order_by(SigningKey.name.asc())
    )

    return list(result.scalars().all())


async def delete_signing_key(
    session: AsyncSession,
    key_id: uuid.UUID,
) -> None:
    result = await session.execute(
        select(SigningKey).where(SigningKey.id == key_id)
    )
    key = result.scalar_one_or_none()

    if key is None:
        raise SigningKeyNotFoundError(
            f"Ключ с id '{key_id}' не найден"
        )

    await session.execute(
        delete(SigningKey).where(SigningKey.id == key_id)
    )
    await session.commit()


async def get_latest_key_secret(
    session: AsyncSession,
    name: str,
) -> tuple[SigningKey, bytes, str]:
    key = await get_signing_key(
        session=session,
        name=name,
        version=None,
    )

    now = datetime.now(timezone.utc)

    if now < key.valid_from:
        raise SigningKeyUnavailableError(
            f"Ключ '{key.name}' версии {key.version} еще не действует"
        )

    if now > key.valid_to:
        raise SigningKeyUnavailableError(
            f"Ключ '{key.name}' версии {key.version} больше не действует"
        )

    key_data = decrypt_key(key.encrypted_key)
    password = decrypt_password(key.encrypted_password)

    return key, key_data, password

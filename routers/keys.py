import uuid
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from core.settings import settings
from db.database import get_async_session
from dependencies.roles import is_admin
from schemas.keys import (
    SigningKeyCreateResponse,
    SigningKeyDeleteResponse,
    SigningKeyRead,
)
from services.keys import (
    SigningKeyNotFoundError,
    SigningKeyValidationError,
    create_signing_key,
    delete_signing_key,
    get_latest_signing_keys,
    get_signing_key,
)
from services.ncanode import NCANodeClient


router = APIRouter(
    prefix="/v1/keys",
    tags=["Ключи"],
)


@router.post(
    "",
    response_model=SigningKeyCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_key(
    request: Request,
    name: str = Form(...),
    password: str = Form(...),
    key_file: UploadFile = File(...),
    key_alias: str | None = Form(None),
    valid_from: datetime | None = Form(None),
    valid_to: datetime | None = Form(None),
    user=Depends(is_admin),
    session: AsyncSession = Depends(get_async_session),
):
    key_data = await key_file.read(settings.max_key_file_size_bytes + 1)

    if len(key_data) > settings.max_key_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                "Файл ключа слишком большой. "
                f"Максимум {settings.max_key_file_size_bytes} байт"
            ),
        )

    ncanode: NCANodeClient = request.app.state.ncanode

    try:
        key = await create_signing_key(
            session=session,
            ncanode=ncanode,
            name=name,
            key_data=key_data,
            password=password,
            key_alias=key_alias,
            valid_from=valid_from,
            valid_to=valid_to,
        )
    except SigningKeyValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return SigningKeyCreateResponse(
        status="success",
        message="Ключ успешно создан",
        data=SigningKeyRead.model_validate(key),
    )


@router.get(
    "",
    response_model=list[SigningKeyRead],
)
async def get_keys(
    user=Depends(is_admin),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Возвращает только последнюю существующую версию каждого логического ключа.
    """

    keys = await get_latest_signing_keys(session)

    return [
        SigningKeyRead.model_validate(key)
        for key in keys
    ]


@router.get(
    "/{name}",
    response_model=SigningKeyRead,
)
async def get_key(
    name: str,
    version: int | None = None,
    user=Depends(is_admin),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Без version возвращает последнюю версию ключа.
    ?version=N позволяет получить старую существующую версию.
    """

    if version is not None and version < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="version должен быть больше 0",
        )

    try:
        key = await get_signing_key(
            session=session,
            name=name,
            version=version,
        )
    except SigningKeyNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return SigningKeyRead.model_validate(key)


@router.delete(
    "/{key_id}",
    response_model=SigningKeyDeleteResponse,
)
async def delete_key(
    key_id: uuid.UUID,
    user=Depends(is_admin),
    session: AsyncSession = Depends(get_async_session),
):
    try:
        await delete_signing_key(
            session=session,
            key_id=key_id,
        )
    except SigningKeyNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return SigningKeyDeleteResponse(
        status="success",
        message="Ключ удален",
        id=key_id,
    )

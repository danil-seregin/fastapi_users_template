import base64

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_async_session
from dependencies.roles import is_signer
from schemas.signing import XMLSignRequest, XMLSignResponse
from services.key_crypto import KeyDecryptionError
from services.keys import (
    SigningKeyNotFoundError,
    SigningKeyUnavailableError,
    get_latest_key_secret,
)
from services.ncanode import NCANodeClient, NCANodeError


router = APIRouter(
    prefix="/v1/sign",
    tags=["Подписание"],
)


@router.post(
    "/xml",
    response_model=XMLSignResponse,
)
async def sign_xml(
    request: Request,
    payload: XMLSignRequest,
    user=Depends(is_signer),
    session: AsyncSession = Depends(get_async_session),
):
    try:
        key, key_data, password = await get_latest_key_secret(
            session=session,
            name=payload.key,
        )
    except SigningKeyNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SigningKeyUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except KeyDecryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    key_base64 = base64.b64encode(key_data).decode("ascii")
    ncanode: NCANodeClient = request.app.state.ncanode

    try:
        signed_xml = await ncanode.sign_xml(
            xml=payload.xml,
            key_base64=key_base64,
            password=password,
            key_alias=key.key_alias,
        )
    except NCANodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return XMLSignResponse(data=signed_xml)

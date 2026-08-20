from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from dependencies.roles import is_signer
from schemas.checks import XMLCheckRequest
from services.ncanode import NCANodeClient, NCANodeError


router = APIRouter(
    prefix="/v1/check",
    tags=["Проверка"],
)


@router.post(
    "/xml",
    response_model=dict[str, Any],
    dependencies=[Depends(is_signer)],
)
async def check_xml(request: Request, payload: XMLCheckRequest):
    ncanode: NCANodeClient = request.app.state.ncanode

    try:
        return await ncanode.verify_xml(
            xml=payload.xml,
            revocation_check=payload.revocation_check,
        )
    except NCANodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

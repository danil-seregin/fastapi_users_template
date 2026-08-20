from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

from db.database import engine
from services.ncanode import NCANodeClient


router = APIRouter(
    tags=["Сервис"]
)


@router.get("/")
async def root():
    return {
        "status": "ok",
    }


@router.get("/health")
async def health(
    request: Request,
    response: Response,
):
    ncanode: NCANodeClient = request.app.state.ncanode

    ncanode_ok = await ncanode.health()

    database_ok = True
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        database_ok = False

    service_ok = ncanode_ok and database_ok

    if not service_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if service_ok else "error",
        "ncanode": "up" if ncanode_ok else "down",
        "database": "up" if database_ok else "down",
    }

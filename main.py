from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from core.create_admin import ensure_admin_created
from core.settings import settings
from db.database import engine
from models.base import Base
from models import keys, tokens, users  # noqa: F401 - регистрация моделей в metadata
from routers import (
    checks,
    default,
    keys as keys_router,
    signing,
    tokens as tokens_router,
    users as users_router,
)
from services.ncanode import NCANodeClient


@asynccontextmanager
async def lifespan(app_api: FastAPI):
    # Пока сохраняем подход исходного шаблона: создаем недостающие таблицы при старте.
    # Для сложных будущих изменений схемы лучше перейти на Alembic.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await ensure_admin_created()

    http_client = httpx.AsyncClient(
        base_url=settings.ncanode_url.rstrip("/"),
        timeout=httpx.Timeout(settings.ncanode_timeout_seconds),
    )
    app_api.state.ncanode = NCANodeClient(http_client)

    try:
        yield
    finally:
        await http_client.aclose()
        await engine.dispose()


app = FastAPI(
    title="NCA Sign API",
    version="3.0.0",
    lifespan=lifespan,
)

app.include_router(users_router.router)
app.include_router(users_router.admin_router)
app.include_router(users_router.users_router)
app.include_router(tokens_router.router)
app.include_router(keys_router.router)
app.include_router(signing.router)
app.include_router(checks.router)
app.include_router(default.router)

from fastapi import FastAPI
from contextlib import asynccontextmanager


from models.users import UsersBase
from routers import users, default
from db.users import users_engine
from core.create_admin import ensure_admin_created


@asynccontextmanager
async def lifespan(app_api: FastAPI):
    # Создание таблиц USERS
    async with users_engine.begin() as conn:
        await conn.run_sync(UsersBase.metadata.create_all)

    # Создание администратора
    await ensure_admin_created()

    yield


app = FastAPI(lifespan=lifespan)

app.include_router(users.router)
app.include_router(users.admin_router)
app.include_router(users.users_router)
app.include_router(default.router)

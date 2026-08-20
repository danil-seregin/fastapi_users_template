from fastapi import APIRouter, Depends

from core.auth import auth_backend, current_active_user, fastapi_users
from dependencies.roles import is_admin
from schemas.users import UserCreate, UserRead, UserUpdate


router = APIRouter()

# Авторизация.
# URL сохранен /auth/jwt для обратной совместимости, но с версии 3
# здесь выдается управляемый opaque-токен из PostgreSQL, а не JWT.
router.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/token",
    tags=["Авторизация"],
)

# Регистрация — только админ.
admin_router = APIRouter()
admin_router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["Авторизация"],
    dependencies=[Depends(is_admin)],
)

# Управление пользователями — только авторизованным.
users_router = APIRouter()
users_router.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["Пользователи"],
    dependencies=[Depends(current_active_user)],
)

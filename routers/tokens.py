import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import current_active_user
from db.database import get_async_session
from models.tokens import AccessToken
from models.users import User
from schemas.tokens import TokenCreate, TokenCreatedResponse, TokenRead
from services.tokens import (
    create_access_token,
    get_token_status,
    resolve_expires_at,
    revoke_access_token,
)


router = APIRouter(
    prefix="/v1/tokens",
    tags=["Токены"],
)


def serialize_token(token: AccessToken) -> TokenRead:
    return TokenRead(
        id=token.id,
        user_id=token.user_id,
        created_by_user_id=token.created_by_user_id,
        name=token.name,
        source=token.source,
        token_hint=token.token_hint,
        created_at=token.created_at,
        expires_at=token.expires_at,
        revoked_at=token.revoked_at,
        status=get_token_status(token),
    )


def ensure_token_access(current_user: User, token: AccessToken) -> None:
    if current_user.role == "admin":
        return

    if token.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для работы с этим токеном",
        )


async def get_target_user(
    session: AsyncSession,
    current_user: User,
    requested_user_id: uuid.UUID | None,
) -> User:
    if requested_user_id is None or requested_user_id == current_user.id:
        return current_user

    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Создавать токены другим пользователям может только администратор",
        )

    target_user = await session.get(User, requested_user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден",
        )

    if not target_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя создать токен неактивному пользователю",
        )

    return target_user


@router.post(
    "",
    response_model=TokenCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_token(
    payload: TokenCreate,
    current_user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    target_user = await get_target_user(
        session,
        current_user,
        payload.user_id,
    )

    expires_at = resolve_expires_at(
        expires_at=payload.expires_at,
        expires_in_minutes=payload.expires_in_minutes,
    )

    raw_token, db_token = await create_access_token(
        session,
        user_id=target_user.id,
        name=payload.name,
        source="manual",
        created_by_user_id=current_user.id,
        expires_at=expires_at,
    )

    return TokenCreatedResponse(
        token=raw_token,
        token_info=serialize_token(db_token),
    )


@router.get(
    "",
    response_model=list[TokenRead],
)
async def list_tokens(
    user_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    statement = select(AccessToken)

    if current_user.role == "admin":
        if user_id is not None:
            statement = statement.where(
                AccessToken.user_id == user_id
            )
    else:
        if user_id is not None and user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав",
            )

        statement = statement.where(
            AccessToken.user_id == current_user.id
        )

    statement = statement.order_by(
        AccessToken.created_at.desc()
    )

    result = await session.scalars(statement)
    return [
        serialize_token(token)
        for token in result.all()
    ]


@router.get(
    "/{token_id}",
    response_model=TokenRead,
)
async def get_token(
    token_id: uuid.UUID,
    current_user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    token = await session.get(AccessToken, token_id)

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Токен не найден",
        )

    ensure_token_access(current_user, token)
    return serialize_token(token)


@router.post(
    "/{token_id}/revoke",
    response_model=TokenRead,
)
async def revoke_token(
    token_id: uuid.UUID,
    current_user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    token = await session.get(AccessToken, token_id)

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Токен не найден",
        )

    ensure_token_access(current_user, token)

    token = await revoke_access_token(
        session,
        token,
    )

    return serialize_token(token)

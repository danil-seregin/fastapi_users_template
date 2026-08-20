from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase

from db.database import AsyncSessionLocal
from models.users import User


async def get_users_async_db():
    async with AsyncSessionLocal() as session:
        yield SQLAlchemyUserDatabase(session, User)

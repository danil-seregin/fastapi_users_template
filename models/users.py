from sqlalchemy import Column, String
from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from sqlalchemy.orm import DeclarativeBase

class UsersBase(DeclarativeBase):
    pass

class User(SQLAlchemyBaseUserTableUUID, UsersBase):
    __tablename__ = "users"

    role = Column(String, default="user", nullable=False)

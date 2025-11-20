from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    jwt_secret: str
    user_secret: str

    access_token_expire_minutes: int = 60
    permanent_token: bool = False

    database_user_url: str

    admin_email: str
    admin_password: str

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()


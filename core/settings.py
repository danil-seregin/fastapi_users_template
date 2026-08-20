from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Используется FastAPI Users для reset/verify токенов пользователя.
    user_secret: str

    # Срок токена, который создается обычным /auth/jwt/login.
    # 0 = бессрочный. Все вручную созданные токены имеют собственный срок.
    login_token_expire_minutes: int = 60

    database_url: str

    admin_email: str
    admin_password: str

    ncanode_url: str = "http://ncanode:14579"
    ncanode_timeout_seconds: float = 30.0

    # Секрет используется для шифрования PKCS#12 и паролей перед записью в PostgreSQL.
    # Не менять после появления ключей в БД, иначе старые ключи нельзя будет расшифровать.
    key_encryption_secret: str
    max_key_file_size_bytes: int = 5 * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from core.settings import settings


class KeyDecryptionError(Exception):
    pass


def _get_fernet() -> Fernet:
    secret = settings.key_encryption_secret.strip()

    if len(secret) < 32:
        raise RuntimeError(
            "KEY_ENCRYPTION_SECRET должен содержать минимум 32 символа"
        )

    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)

    return Fernet(fernet_key)


def encrypt_key(key_data: bytes) -> bytes:
    return _get_fernet().encrypt(key_data)


def decrypt_key(encrypted_key: bytes) -> bytes:
    try:
        return _get_fernet().decrypt(encrypted_key)
    except InvalidToken as exc:
        raise KeyDecryptionError(
            "Не удалось расшифровать сохраненный PKCS#12. "
            "Проверьте KEY_ENCRYPTION_SECRET"
        ) from exc


def encrypt_password(password: str) -> bytes:
    return _get_fernet().encrypt(password.encode("utf-8"))


def decrypt_password(encrypted_password: bytes) -> str:
    try:
        data = _get_fernet().decrypt(encrypted_password)
    except InvalidToken as exc:
        raise KeyDecryptionError(
            "Не удалось расшифровать пароль ключа. "
            "Проверьте KEY_ENCRYPTION_SECRET"
        ) from exc

    return data.decode("utf-8")

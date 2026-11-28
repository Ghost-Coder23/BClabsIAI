import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


class AIKeyEncryptionError(Exception):
    pass


def _fernet():
    raw_key = os.environ.get("AI_ENCRYPTION_KEY", "").strip()
    if not raw_key:
        raise AIKeyEncryptionError("AI_ENCRYPTION_KEY is not configured on the backend.")
    try:
        return Fernet(raw_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise AIKeyEncryptionError("AI_ENCRYPTION_KEY must be a valid Fernet key.") from exc


def encrypt_api_key(value):
    if not value:
        return ""
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_api_key(value):
    if not value:
        return ""
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise AIKeyEncryptionError("The provider key cannot be decrypted. Check AI_ENCRYPTION_KEY.") from exc

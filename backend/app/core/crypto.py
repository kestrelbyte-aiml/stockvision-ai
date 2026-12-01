"""Fernet symmetric encryption vault for live broker credentials at rest."""

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _get_fernet() -> Fernet:
    settings = get_settings()
    raw_key = settings.encryption_key.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            # Derive valid 32-byte URL-safe key if user passed a passphrase
            digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))

    if settings.app_env == "production":
        raise RuntimeError(
            "ENCRYPTION_KEY must be explicitly configured in production."
        )

    digest = hashlib.sha256(
        f"vault:{settings.jwt_secret_key}".encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_credentials(payload: dict[str, Any]) -> str:
    """Encrypt a broker credentials dictionary into a Fernet token string."""
    serialized = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return _get_fernet().encrypt(serialized).decode("utf-8")


def decrypt_credentials(token: str) -> dict[str, Any]:
    """Decrypt a stored Fernet token back into broker credentials."""
    try:
        decrypted = _get_fernet().decrypt(token.encode("utf-8"))
        return json.loads(decrypted.decode("utf-8"))
    except (InvalidToken, json.JSONDecodeError) as exc:
        raise ValueError("Unable to decrypt stored broker credentials.") from exc

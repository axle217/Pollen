import hashlib
import secrets


def new_token(nbytes: int = 16) -> str:
    """URL-safe capability token. 16 bytes = 128 bits, unguessable."""
    return secrets.token_urlsafe(nbytes)


def new_api_key() -> str:
    return "plk_" + secrets.token_urlsafe(24)


def hash_key(key: str) -> str:
    """API keys are stored hashed; a leaked database does not leak keys."""
    return hashlib.sha256(key.encode()).hexdigest()

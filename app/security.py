from datetime import datetime, timedelta, timezone
import hashlib, hmac, secrets
from jose import jwt, JWTError
from app.config import settings

ALGORITHM = "HS256"
_PASSWORD_SCHEME = "pbkdf2_sha256"
_PASSWORD_ROUNDS = 240_000
_MIN_PASSWORD_ROUNDS = 100_000
_MAX_PASSWORD_ROUNDS = 1_000_000
_PASSWORD_SALT_BYTES = 16
_PASSWORD_DIGEST_BYTES = 32


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(_PASSWORD_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _PASSWORD_ROUNDS)
    return _PASSWORD_SCHEME + "$" + str(_PASSWORD_ROUNDS) + "$" + salt.hex() + "$" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds_text, salt_text, digest_text = stored.split("$")
        if scheme != _PASSWORD_SCHEME:
            return False
        rounds = int(rounds_text)
        if not _MIN_PASSWORD_ROUNDS <= rounds <= _MAX_PASSWORD_ROUNDS:
            return False
        salt = bytes.fromhex(salt_text)
        expected = bytes.fromhex(digest_text)
        if len(salt) != _PASSWORD_SALT_BYTES or len(expected) != _PASSWORD_DIGEST_BYTES:
            return False
        calculated = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
        return hmac.compare_digest(calculated, expected)
    except (AttributeError, TypeError, ValueError):
        return False


def create_token(user_id: int, token_version: int = 0):
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": str(user_id), "ver": int(token_version), "exp": exp}, settings.secret_key, algorithm=ALGORITHM)


def decode_session(token: str):
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        return int(claims["sub"]), int(claims.get("ver", 0))
    except (JWTError, ValueError, KeyError, TypeError):
        return None


def decode_token(token: str):
    session = decode_session(token)
    return session[0] if session else None


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

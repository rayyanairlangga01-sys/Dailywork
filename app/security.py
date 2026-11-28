from datetime import datetime, timedelta, timezone
import hashlib, hmac, secrets
from jose import jwt, JWTError
from app.config import settings

ALGORITHM = "HS256"
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
    return "pbkdf2_sha256$240000$" + salt.hex() + "$" + digest.hex()
def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
        calculated = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(calculated, digest)
    except Exception: return False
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

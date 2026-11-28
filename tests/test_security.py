from app.security import hash_password, verify_password


def test_password_hash():
    hashed = hash_password("verysecurepass")
    assert verify_password("verysecurepass", hashed)
    assert not verify_password("wrong", hashed)


def test_password_verification_rejects_malformed_or_unsafe_hashes():
    valid = hash_password("verysecurepass")
    _, _, salt, digest = valid.split("$")
    invalid_hashes = [
        "",
        "unknown$240000$" + salt + "$" + digest,
        "pbkdf2_sha256$999999999999$" + salt + "$" + digest,
        "pbkdf2_sha256$1$" + salt + "$" + digest,
        "pbkdf2_sha256$240000$00$" + digest,
        "pbkdf2_sha256$240000$" + salt + "$00",
        "pbkdf2_sha256$not-a-number$" + salt + "$" + digest,
        "pbkdf2_sha256$240000$" + salt + "$" + digest + "$extra",
    ]
    for stored in invalid_hashes:
        assert not verify_password("verysecurepass", stored)


from app.security import create_token, decode_session, decode_token


def test_token_contains_version_and_legacy_tokens_decode_as_version_zero():
    token = create_token(42, 3)
    assert decode_session(token) == (42, 3)
    assert decode_token(token) == 42
    assert decode_session(create_token(42)) == (42, 0)


def test_invalid_token_is_rejected():
    assert decode_session("not-a-token") is None


def test_rate_limiter_prunes_expired_buckets_and_preserves_active_hits():
    from collections import deque
    from app.main import _rate_hits, _prune_rate_hits

    _rate_hits.clear()
    _rate_hits[("/api/auth/login", "old-client")] = deque([1.0, 2.0])
    _rate_hits[("/api/auth/login", "active-client")] = deque([3595.0])
    _rate_hits[("/api/auth/register", "expired-client")] = deque([1.0])

    _prune_rate_hits(3602.0)

    assert ("/api/auth/login", "old-client") not in _rate_hits
    assert ("/api/auth/register", "expired-client") not in _rate_hits
    assert list(_rate_hits[("/api/auth/login", "active-client")]) == [3595.0]

def test_expired_session_token_is_rejected():
    from datetime import datetime, timedelta, timezone
    from jose import jwt
    from app.config import settings
    from app.security import ALGORITHM

    expired = jwt.encode(
        {"sub": "42", "ver": 0, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.secret_key,
        algorithm=ALGORITHM,
    )
    assert decode_session(expired) is None


def test_tampered_session_token_is_rejected():
    token = create_token(42, 1)
    header, payload, signature = token.split(".")
    replacement = ("A" if signature[0] != "A" else "B") + signature[1:]
    assert decode_session(header + "." + payload + "." + replacement) is None

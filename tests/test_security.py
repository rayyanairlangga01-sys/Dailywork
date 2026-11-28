from app.security import hash_password,verify_password
def test_password_hash():
    h=hash_password("verysecurepass")
    assert verify_password("verysecurepass",h)
    assert not verify_password("wrong",h)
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

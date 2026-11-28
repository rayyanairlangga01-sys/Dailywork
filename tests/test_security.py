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

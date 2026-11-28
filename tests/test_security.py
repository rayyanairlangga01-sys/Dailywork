from app.security import hash_password,verify_password
def test_password_hash():
    h=hash_password("verysecurepass")
    assert verify_password("verysecurepass",h)
    assert not verify_password("wrong",h)

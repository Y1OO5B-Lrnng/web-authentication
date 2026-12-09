# =====================================================================
#  [인증 01] 자동 채점 — pytest -v
# =====================================================================
from main import (b64_decode, b64_encode, basic_auth_header, hash_password,
                  safe_equals, sha256_hex, verify_password)


def test_base64_roundtrip():
    assert b64_encode("alice:password") == "YWxpY2U6cGFzc3dvcmQ="
    assert b64_decode("YWxpY2U6cGFzc3dvcmQ=") == "alice:password"


def test_base64_korean():
    assert b64_decode(b64_encode("홍길동:비밀")) == "홍길동:비밀"


def test_basic_auth_header():
    assert basic_auth_header("alice", "password") == "Basic YWxpY2U6cGFzc3dvcmQ="


def test_sha256_is_deterministic():
    assert sha256_hex("password") == sha256_hex("password")
    assert len(sha256_hex("password")) == 64
    assert sha256_hex("password") != sha256_hex("Password")


def test_bcrypt_hash_has_salt():
    h1, h2 = hash_password("password"), hash_password("password")
    assert h1 != h2                       # salt 때문에 매번 다름
    assert h1.startswith("$2b$")          # bcrypt 형식
    assert len(h1) == 60


def test_bcrypt_verify():
    h = hash_password("password")
    assert verify_password("password", h) is True
    assert verify_password("wrong", h) is False


def test_safe_equals():
    assert safe_equals("abc", "abc") is True
    assert safe_equals("abc", "abd") is False

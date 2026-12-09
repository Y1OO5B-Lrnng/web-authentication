# =====================================================================
#  [인증 03] 자동 채점 — pytest -v
# =====================================================================
from datetime import timedelta

import pytest
from jwt.exceptions import InvalidSubjectError   # jwt 최상위가 아니라 jwt.exceptions에 있음

from main import (check_token, create_token, decode_token, split_token,
                  tamper_payload)


def test_three_parts():
    assert create_token({"sub": "alice"}).count(".") == 2


def test_header_and_payload_readable_without_key():
    parts = split_token(create_token({"sub": "alice", "role": "user"}))
    assert parts["header"]["alg"] == "HS256"
    assert parts["payload"]["sub"] == "alice"
    assert parts["payload"]["role"] == "user"
    assert "exp" in parts["payload"] and "iat" in parts["payload"]


def test_create_does_not_modify_input():
    data = {"sub": "alice"}
    token = create_token(data)
    assert isinstance(token, str) and token.count(".") == 2
    assert data == {"sub": "alice"}          # exp, iat가 원본에 추가되면 안 됨


def test_decode_valid():
    assert decode_token(create_token({"sub": "alice"}))["sub"] == "alice"


def test_check_valid():
    assert check_token(create_token({"sub": "alice"})) == "valid"


def test_check_expired():
    assert check_token(create_token({"sub": "alice"}, timedelta(seconds=-1))) == "expired"


def test_check_tampered():
    token = create_token({"sub": "alice", "role": "user"})
    forged = tamper_payload(token, role="admin")
    assert split_token(forged)["payload"]["role"] == "admin"   # 내용은 바뀌었지만
    assert check_token(forged) == "invalid"                    # 서명이 맞지 않음


def test_check_wrong_key():
    other = create_token({"sub": "alice"}, key="another-secret-key-0123456789abcdef")
    assert check_token(other) == "invalid"


def test_check_garbage():
    assert check_token("not.a.token") == "invalid"


def test_sub_must_be_string():
    # PyJWT 2.10+ : sub가 문자열이 아니면 검증 실패
    with pytest.raises(InvalidSubjectError):
        decode_token(create_token({"sub": 1234}))

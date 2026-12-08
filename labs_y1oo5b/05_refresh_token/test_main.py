# =====================================================================
#  [인증 07] 자동 채점 — pytest -v
# =====================================================================
from datetime import timedelta

import jwt
from fastapi.testclient import TestClient

from main import ALGORITHM, REFRESH_STORE, SECRET_KEY, app, create_access_token, create_refresh_token

client = TestClient(app)


def login() -> dict:
    r = client.post("/token", data={"username": "alice", "password": "password"})
    assert r.status_code == 200
    return r.json()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def do_refresh(refresh_token: str):
    return client.post("/refresh", json={"refresh_token": refresh_token})


# ---------------------------------------------------------------- 발급
def test_login_returns_two_tokens():
    body = login()
    assert set(body) == {"access_token", "refresh_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900                       # 15분


def test_token_types_and_jti():
    body = login()
    access = jwt.decode(body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    refresh = jwt.decode(body["refresh_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert access["type"] == "access" and refresh["type"] == "refresh"
    assert refresh["jti"] in REFRESH_STORE                 # 서버 저장소에 기록됨


def test_login_wrong_password():
    assert client.post("/token", data={"username": "alice", "password": "x"}).status_code == 401


# ---------------------------------------------------------------- 사용
def test_me_with_access():
    assert client.get("/me", headers=bearer(login()["access_token"])).json() == {"username": "alice", "role": "user"}


def test_refresh_token_cannot_call_api():
    r = client.get("/me", headers=bearer(login()["refresh_token"]))
    assert r.status_code == 401 and r.json() == {"detail": "Invalid token type"}


def test_access_token_cannot_refresh():
    r = do_refresh(login()["access_token"])
    assert r.status_code == 401 and r.json() == {"detail": "Invalid token type"}


# ---------------------------------------------------------------- 핵심 시나리오
def test_expired_access_then_refresh():
    tokens = login()
    expired = create_access_token("alice", "user", timedelta(seconds=-1))
    r = client.get("/me", headers=bearer(expired))
    assert r.json() == {"detail": "Token has expired"}    # ① access 만료
    new = do_refresh(tokens["refresh_token"]).json()      # ② refresh로 재발급 (다시 로그인 X)
    assert client.get("/me", headers=bearer(new["access_token"])).status_code == 200


def test_rotation_gives_new_refresh_and_revokes_old():
    old = login()["refresh_token"]
    new = do_refresh(old).json()["refresh_token"]
    assert new != old
    old_jti = jwt.decode(old, SECRET_KEY, algorithms=[ALGORITHM])["jti"]
    assert REFRESH_STORE[old_jti]["reason"] == "rotated"
    assert do_refresh(new).status_code == 200             # 새 것은 사용 가능


def test_reuse_detection_revokes_family():
    first = login()["refresh_token"]
    second = do_refresh(first).json()["refresh_token"]    # 정상 사용자가 회전
    r = do_refresh(first)                                 # 공격자가 옛 토큰 재사용
    assert r.status_code == 401 and r.json() == {"detail": "Refresh token reuse detected"}
    r = do_refresh(second)                                # 정상 사용자의 최신 토큰도 폐기됨
    assert r.status_code == 401 and r.json() == {"detail": "Refresh token revoked"}


def test_other_login_not_affected():
    a = login()["refresh_token"]
    b = login()["refresh_token"]                          # 다른 기기에서 로그인 (다른 family)
    do_refresh(a)
    do_refresh(a)                                         # a family만 재사용 감지로 폐기
    assert do_refresh(b).status_code == 200


# ---------------------------------------------------------------- 로그아웃 · 만료 · 위조
def test_logout_revokes_refresh_but_access_lives():
    tokens = login()
    assert client.post("/logout", json={"refresh_token": tokens["refresh_token"]}).json() == {"message": "logged out"}
    r = do_refresh(tokens["refresh_token"])
    assert r.status_code == 401 and r.json() == {"detail": "Refresh token revoked"}
    # access token은 서버에 기록되지 않으므로 만료(15분) 전까지는 여전히 유효 — JWT의 한계
    assert client.get("/me", headers=bearer(tokens["access_token"])).status_code == 200


def test_expired_refresh():
    expired = create_refresh_token("alice", expires=timedelta(seconds=-1))
    r = do_refresh(expired)
    assert r.status_code == 401 and r.json() == {"detail": "Refresh token has expired"}


def test_unknown_jti_rejected():
    forged = jwt.encode({"sub": "alice", "type": "refresh", "jti": "not-issued", "family": "x",
                         "exp": 9999999999}, SECRET_KEY, algorithm=ALGORITHM)
    r = do_refresh(forged)
    assert r.status_code == 401 and r.json() == {"detail": "Invalid refresh token"}


def test_tampered_refresh():
    r = do_refresh(login()["refresh_token"] + "x")
    assert r.status_code == 401 and r.json() == {"detail": "Invalid token"}

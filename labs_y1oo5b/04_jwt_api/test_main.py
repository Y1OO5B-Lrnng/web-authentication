# =====================================================================
#  [인증 04] 자동 채점 — pytest -v
# =====================================================================
from datetime import timedelta

from fastapi.testclient import TestClient

from main import app, create_access_token

client = TestClient(app)


def login(username: str, password: str):
    return client.post("/token", data={"username": username, "password": password})


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def token_of(username: str, password: str) -> str:
    return login(username, password).json()["access_token"]


def test_login_success():
    r = login("alice", "password")
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"].count(".") == 2


def test_login_wrong_password():
    r = login("alice", "wrong")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"


def test_login_unknown_user():
    assert login("nobody", "password").status_code == 401


def test_me_without_token():
    r = client.get("/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated"}


def test_me_with_token():
    r = client.get("/me", headers=bearer(token_of("alice", "password")))
    assert r.status_code == 200
    assert r.json() == {"username": "alice", "role": "user"}


def test_me_does_not_leak_hash():
    body = client.get("/me", headers=bearer(token_of("alice", "password"))).json()
    assert "hashed_password" not in body


def test_admin_forbidden_for_user():
    r = client.get("/admin", headers=bearer(token_of("alice", "password")))
    assert r.status_code == 403
    assert r.json() == {"detail": "Admin only"}


def test_admin_ok_for_admin():
    r = client.get("/admin", headers=bearer(token_of("admin", "admin1234")))
    assert r.status_code == 200
    assert r.json() == {"message": "Welcome, admin"}


def test_expired_token():
    expired = create_access_token({"sub": "alice", "role": "user"}, timedelta(seconds=-1))
    r = client.get("/me", headers=bearer(expired))
    assert r.status_code == 401
    assert r.json() == {"detail": "Token has expired"}


def test_tampered_token():
    r = client.get("/me", headers=bearer(token_of("alice", "password") + "x"))
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid token"}


def test_token_for_unknown_user():
    ghost = create_access_token({"sub": "ghost", "role": "admin"})
    r = client.get("/me", headers=bearer(ghost))
    assert r.status_code == 401
    assert r.json() == {"detail": "User not found"}

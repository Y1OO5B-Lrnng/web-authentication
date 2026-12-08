# =====================================================================
#  [인증 02] 자동 채점 — pytest -v
# =====================================================================
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_public_without_auth():
    assert client.get("/public").status_code == 200


def test_no_credentials():
    r = client.get("/users/me")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Basic"


def test_alice_ok():
    r = client.get("/users/me", auth=("alice", "password"))
    assert r.status_code == 200
    assert r.json() == {"username": "alice"}


def test_bob_ok():
    assert client.get("/users/me", auth=("bob", "1234")).json() == {"username": "bob"}


def test_wrong_password_has_www_authenticate():
    r = client.get("/users/me", auth=("alice", "wrong"))
    assert r.status_code == 401
    assert r.json() == {"detail": "Unauthorized"}
    assert r.headers.get("www-authenticate") == "Basic"


def test_unknown_user():
    assert client.get("/users/me", auth=("nobody", "password")).status_code == 401


def test_manual_header():
    r = client.get("/users/me", headers={"Authorization": "Basic YWxpY2U6cGFzc3dvcmQ="})
    assert r.json() == {"username": "alice"}

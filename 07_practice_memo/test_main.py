# =====================================================================
#  [인증 06] 자동 채점 — pytest -v
# =====================================================================
import uuid

from fastapi.testclient import TestClient

from main import app, create_access_token

client = TestClient(app)


def new_user(password: str = "password123") -> tuple:
    """테스트마다 겹치지 않는 사용자 생성 → (username, 토큰 헤더)"""
    username = "u" + uuid.uuid4().hex[:8]
    assert client.post("/signup", json={"username": username, "password": password}).status_code == 201
    token = client.post("/token", data={"username": username, "password": password}).json()["access_token"]
    return username, {"Authorization": f"Bearer {token}"}


def test_signup_success():
    name = "u" + uuid.uuid4().hex[:8]
    r = client.post("/signup", json={"username": name, "password": "password123"})
    assert r.status_code == 201
    assert r.json() == {"username": name}


def test_signup_duplicate():
    name, _ = new_user()
    r = client.post("/signup", json={"username": name, "password": "password123"})
    assert r.status_code == 409


def test_signup_validation():
    assert client.post("/signup", json={"username": "ab", "password": "password123"}).status_code == 422
    assert client.post("/signup", json={"username": "abcde", "password": "short"}).status_code == 422


def test_login_wrong_password():
    name, _ = new_user()
    r = client.post("/token", data={"username": name, "password": "wrongpass"})
    assert r.status_code == 401


def test_memo_requires_login():
    assert client.post("/memos", json={"content": "hi"}).status_code == 401
    assert client.get("/memos").status_code == 401


def test_create_and_list_my_memos():
    name, auth = new_user()
    r = client.post("/memos", json={"content": "첫 메모"}, headers=auth)
    assert r.status_code == 201
    memo = r.json()
    assert memo["owner"] == name and memo["content"] == "첫 메모"
    assert client.get("/memos", headers=auth).json() == [memo]


def test_list_shows_only_my_memos():
    _, alice = new_user()
    _, bob = new_user()
    client.post("/memos", json={"content": "alice 메모"}, headers=alice)
    client.post("/memos", json={"content": "bob 메모"}, headers=bob)
    contents = [m["content"] for m in client.get("/memos", headers=alice).json()]
    assert contents == ["alice 메모"]


def test_delete_others_memo_forbidden():
    _, alice = new_user()
    _, bob = new_user()
    memo_id = client.post("/memos", json={"content": "alice 것"}, headers=alice).json()["id"]
    r = client.delete(f"/memos/{memo_id}", headers=bob)
    assert r.status_code == 403
    assert r.json() == {"detail": "Not your memo"}


def test_delete_my_memo():
    _, auth = new_user()
    memo_id = client.post("/memos", json={"content": "지울 메모"}, headers=auth).json()["id"]
    assert client.delete(f"/memos/{memo_id}", headers=auth).json() == {"message": "deleted"}
    assert client.get("/memos", headers=auth).json() == []


def test_delete_missing_memo():
    _, auth = new_user()
    assert client.delete("/memos/999999", headers=auth).status_code == 404


def test_expired_token():
    name, _ = new_user()
    expired = create_access_token(name, minutes=-1)
    r = client.get("/memos", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Token has expired"}


def test_password_is_hashed():
    from main import USERS
    name, _ = new_user("password123")
    assert USERS[name] != "password123"
    assert USERS[name].startswith("$2b$")

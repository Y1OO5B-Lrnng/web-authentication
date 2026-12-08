# =====================================================================
#  [인증 05] 자동 채점 — pytest -v
#  TestClient는 브라우저처럼 쿠키를 자동으로 저장하고 다시 보냅니다.
# =====================================================================
import base64
import json

from fastapi.testclient import TestClient

from main import app


def new_client() -> TestClient:
    return TestClient(app)          # 테스트마다 쿠키가 비어 있는 새 클라이언트


def login(c: TestClient, username="alice", password="password"):
    return c.post("/login", json={"username": username, "password": password})


def test_me_requires_login():
    r = new_client().get("/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "Login required"}


def test_login_wrong_password():
    c = new_client()
    assert login(c, password="wrong").status_code == 401
    assert "session" not in c.cookies


def test_login_sets_cookie():
    c = new_client()
    r = login(c)
    assert r.status_code == 200
    assert "session" in c.cookies
    assert "httponly" in r.headers["set-cookie"].lower()


def test_me_after_login():
    c = new_client()
    login(c)
    assert c.get("/me").json() == {"username": "alice"}


def test_visit_counter():
    c = new_client()
    login(c)
    assert [c.get("/visit").json()["visits"] for _ in range(3)] == [1, 2, 3]


def test_sessions_are_separate():
    a, b = new_client(), new_client()
    login(a, "alice", "password")
    login(b, "bob", "1234")
    assert a.get("/me").json() == {"username": "alice"}
    assert b.get("/me").json() == {"username": "bob"}


def test_logout():
    c = new_client()
    login(c)
    assert c.post("/logout").status_code == 200
    assert c.get("/me").status_code == 401


def test_cookie_is_readable_without_key():
    c = new_client()
    login(c)
    body = c.get("/peek").json()
    assert body["decoded_without_key"] == {"username": "alice"}


def test_forged_cookie_is_rejected():
    c = new_client()
    login(c)
    original = c.cookies["session"]
    signature = original.split(".", 1)[1]                      # 원래 서명 재사용
    forged_data = base64.b64encode(json.dumps({"username": "admin"}).encode()).decode()

    # 대조군: 원래 쿠키를 그대로 보내면 로그인 상태
    ok = new_client().get("/me", headers={"Cookie": f"session={original}"})
    assert ok.json() == {"username": "alice"}

    # 데이터만 admin으로 바꾼 쿠키 → 서명 불일치 → 세션 무시
    bad = new_client().get("/me", headers={"Cookie": f"session={forged_data}.{signature}"})
    assert bad.status_code == 401


def test_relogin_clears_old_data():
    c = new_client()
    login(c)
    c.get("/visit")
    login(c, "bob", "1234")
    assert c.get("/visit").json() == {"username": "bob", "visits": 1}

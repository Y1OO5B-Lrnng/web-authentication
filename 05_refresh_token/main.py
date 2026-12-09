import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt import ExpiredSignatureError, InvalidTokenError
from pydantic import BaseModel

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-secret-key-change-me-0123456789")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE = timedelta(minutes=15)     # 짧게: 탈취돼도 피해 시간이 짧음
REFRESH_TOKEN_EXPIRE = timedelta(days=7)        # 길게: 그동안 다시 로그인할 필요 없음

app = FastAPI(title="인증 07 - Refresh Token")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

USERS_DB = {    # 실습 계정: alice / password
    "alice": {"username": "alice", "hashed_password": hash_password("password"), "role": "user"},
}

# 서버 쪽 refresh token 저장소  (실무: DB 테이블 또는 Redis)
#   jti(토큰 고유 번호) → {"username", "family", "revoked", "reason"}
#   family : 같은 로그인에서 회전으로 이어진 토큰 묶음 (기기 하나)
#   reason : None / "rotated"(사용 후 교체됨) / "logout" / "reuse"(재사용 감지로 폐기)
REFRESH_STORE: dict[str, dict] = {}

class RefreshIn(BaseModel):
    refresh_token: str

def now() -> datetime:
    return datetime.now(timezone.utc)

def unauthorized(detail: str) -> HTTPException:
    """(완성본 제공) 401 + Bearer 헤더"""
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})

def create_access_token(username: str, role: str, expires: timedelta = ACCESS_TOKEN_EXPIRE) -> str:
    payload = {"sub": username, "role": role, "type": "access", "exp": now() + expires}    # "type"으로 access와 refresh를 구분
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(username: str, family: str | None = None,
                         expires: timedelta = REFRESH_TOKEN_EXPIRE) -> str:
    jti = uuid.uuid4().hex    # 토큰마다 고유 번호
    family = family or uuid.uuid4().hex    # 없으면(새 로그인) 새 family
    REFRESH_STORE[jti] = {"username": username,
                          "family": family,
                          "revoked": False,
                          "reason": None}
    payload = {
        "sub": username,
        "type": "refresh",
        "jti": jti,
        "family": family,
        "exp": now() + expires,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def issue_tokens(user: dict, family: str | None = None) -> dict:
    return {"access_token": create_access_token(user["username"], user["role"]),
            "refresh_token": create_refresh_token(user["username"], family),
            "token_type": "bearer",
            "expires_in": int(ACCESS_TOKEN_EXPIRE.total_seconds())}

def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        if expected_type == "access":
            raise unauthorized("Token has expired")
        raise unauthorized("Refresh token has expired")
    except InvalidTokenError:   # 위조, 형식 오류
        raise unauthorized("Invalid token")
    if payload.get("type") != expected_type:    # refresh로 /me를 부르거나 access로 재발급하면 막음
        raise unauthorized("Invalid token type")
    return payload

def revoke_family(family: str, reason: str) -> None:
    for record in REFRESH_STORE.values():    # 같은 family 중 아직 폐기 안 된 것을 모두 폐기
        if record["family"] == family and not record["revoked"]:
            record["revoked"] = True
            record["reason"] = reason

def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """(완성본 제공) access token → 사용자"""
    payload = decode_token(token, "access")
    user = USERS_DB.get(payload["sub"])
    if user is None:
        raise unauthorized("User not found")
    return user

@app.post("/token")
def login(form: OAuth2PasswordRequestForm = Depends()):
    """(완성본 제공) 04와 같음 — 마지막에 issue_tokens로 두 토큰을 함께 발급"""
    user = USERS_DB.get(form.username)
    if user is None or not bcrypt.checkpw(form.password.encode(), user["hashed_password"].encode()):
        raise unauthorized("Incorrect username or password")
    return issue_tokens(user)

@app.post("/refresh")    # 이 실습의 핵심: 회전 + 재사용 감지
def refresh(body: RefreshIn):
    payload = decode_token(body.refresh_token, "refresh")
    record = REFRESH_STORE.get(payload["jti"])
    if record is None:
        raise unauthorized("Invalid refresh token")
    if record["revoked"]:
        if record["reason"] == "rotated":    # 이미 쓴 토큰이 또 옴 = 탈취 의심 → family 통째로 폐기
            revoke_family(record["family"], "reuse")
            raise unauthorized("Refresh token reuse detected")
        raise unauthorized("Refresh token revoked")    # logout, reuse로 폐기된 토큰
    record["revoked"] = True    # 회전: 쓴 토큰은 폐기
    record["reason"] = "rotated"
    user = USERS_DB.get(payload["sub"])
    if user is None:
        raise unauthorized("User not found")
    return issue_tokens(user, family=record["family"])    # 같은 family 유지

@app.post("/logout")    # → {"message": "logged out"}
def logout(body: RefreshIn):
    payload = decode_token(body.refresh_token, "refresh")
    record = REFRESH_STORE.get(payload["jti"])
    if record is not None:
        revoke_family(record["family"], "logout")
    return {"message": "logged out"}

@app.get("/me")    # {"username": …, "role": …}, 해시는 응답에 넣지 않음
def read_me(user: dict = Depends(get_current_user)):
    return {"username": user["username"], "role": user["role"]}
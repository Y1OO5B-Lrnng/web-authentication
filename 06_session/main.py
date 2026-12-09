import base64
import json
import os
import secrets

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

SESSION_SECRET_KEY = os.environ.get("SESSION_SECRET_KEY") or secrets.token_hex(32)    # os.environ.get(...)만 쓰면 값이 없을 때 None이 키("None")가 되어 누구나 위조 가능

app = FastAPI(title="인증 05 - Session")
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET_KEY, max_age=60 * 60)    # 세션 데이터를 서명한 쿠키로 주고받음. 1시간 뒤 만료

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

USERS_DB = {"alice": hash_password("password"), "bob": hash_password("1234")}    # 실습 계정: alice / password, bob / 1234

class LoginIn(BaseModel):
    username: str
    password: str

def get_session_user(request: Request) -> str:
    username = request.session.get("username")
    if username is None:    # 로그인 안 했거나, 서명이 안 맞는 쿠키라 세션이 비어 있음
        raise HTTPException(status_code=401, detail="Login required")
    return username

@app.post("/login")
def login(body: LoginIn, request: Request):
    hashed = USERS_DB.get(body.username)
    if hashed is None or not bcrypt.checkpw(body.password.encode(), hashed.encode()):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    request.session.clear()    # 이전 사용자의 세션 데이터(visits 등) 정리
    request.session["username"] = body.username
    return {"message": f"{body.username} logged in"}

@app.get("/me")
def read_me(username: str = Depends(get_session_user)):
    return {"username": username}

@app.get("/visit")    # 로그인 필요. 세션에 방문 횟수를 쌓음
def visit(request: Request, username: str = Depends(get_session_user)):
    request.session["visits"] = request.session.get("visits", 0) + 1
    return {"username": username, "visits": request.session["visits"]}

@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "logged out"}

@app.get("/peek")
def peek(request: Request):
    """(완성본 제공) 세션 쿠키 데이터 부분을 서버 키 없이 Base64로만 디코딩"""
    raw = request.cookies.get("session")
    if raw is None:
        return {"cookie": None}
    return {"cookie": raw, "decoded_without_key": json.loads(base64.b64decode(raw.split(".")[0]))}

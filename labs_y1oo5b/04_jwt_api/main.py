import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt import ExpiredSignatureError, InvalidTokenError

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-secret-key-change-me-0123456789")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

app = FastAPI(title="인증 04 - JWT")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")   # Authorization: Bearer <토큰> 을 꺼내 줌

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())

USERS_DB = {    # 실습 계정: alice / password (user), admin / admin1234 (admin)
    "alice": {"username": "alice", "hashed_password": hash_password("password"), "role": "user"},
    "admin": {"username": "admin", "hashed_password": hash_password("admin1234"), "role": "admin"},
}

def create_access_token(data: dict, expires_delta: timedelta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)) -> str:
    payload = data.copy()    # 원본 dict를 바꾸지 않으려고 복사
    payload["exp"] = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def credentials_error(detail: str) -> HTTPException:
    """(완성본 제공) 401 + Bearer 헤더"""
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})

def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:    # 하위 예외를 먼저 잡아야 만료와 위조를 나눔
        raise credentials_error("Token has expired")
    except InvalidTokenError:
        raise credentials_error("Invalid token")
    user = USERS_DB.get(payload.get("sub"))    # 토큰에 role이 있어도 DB에서 다시 찾음 (권한이 바뀌었을 수 있어서)
    if user is None:
        raise credentials_error("User not found")
    return user

def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":    # 401 = 누구인지 모름, 403 = 누구인지 알지만 권한 없음
        raise HTTPException(status_code=403, detail="Admin only")
    return user

@app.post("/token")    # 로그인 → {"access_token": …, "token_type": "bearer"}
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = USERS_DB.get(form.username)
    if user is None or not verify_password(form.password, user["hashed_password"]):
        raise credentials_error("Incorrect username or password")
    token = create_access_token({"sub": user["username"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer"}

@app.get("/me")    # {"username": …, "role": …}, hashed_password는 응답에 넣지 않음
def me(user: dict = Depends(get_current_user)):
    return {"username": user["username"], "role": user["role"]}

@app.get("/admin")    # admin만 {"message": "Welcome, …"}, 아니면 403
def admin(user: dict = Depends(require_admin)):
    return {"message": f"Welcome, {user['username']}"}

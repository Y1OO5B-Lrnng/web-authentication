import os
from datetime import datetime, timedelta, timezone
from itertools import count

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt import ExpiredSignatureError, InvalidTokenError
from pydantic import BaseModel, Field

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-secret-key-change-me-0123456789")
ALGORITHM = "HS256"

app = FastAPI(title="인증 06 - 메모 API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

USERS: dict[str, str] = {}          # username → bcrypt 해시   (채점에서 직접 확인함)
MEMOS: dict[int, dict] = {}         # id → {"id", "owner", "content"}
memo_ids = count(1)                 # next(memo_ids) → 1, 2, 3 …

class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=20)    # 길이가 벗어나면 FastAPI가 422로 막음
    password: str = Field(min_length=8, max_length=50)

class MemoIn(BaseModel):
    content: str = Field(min_length=1, max_length=200)

def create_access_token(username: str, minutes: int = 30) -> str:    # 채점에서 minutes=-1로 만료 토큰을 만듦
    payload = {"sub": username, "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def get_current_username(token: str = Depends(oauth2_scheme)) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:    # 하위 예외를 먼저 잡아야 만료와 위조를 나눔
        raise HTTPException(status_code=401, detail="Token has expired", headers={"WWW-Authenticate": "Bearer"})
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    username = payload.get("sub")
    if username not in USERS:    # 서명은 맞아도 없는 사용자면 막음
        raise HTTPException(status_code=401, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    return username

@app.post("/signup", status_code=201)
def signup(body: SignupIn):
    if body.username in USERS:
        raise HTTPException(status_code=409, detail="Username already exists")
    USERS[body.username] = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()    # 비밀번호는 bcrypt 해시로만 저장
    return {"username": body.username}

@app.post("/token")    # 04와 같은 form 로그인
def login(form: OAuth2PasswordRequestForm = Depends()):
    hashed = USERS.get(form.username)
    if hashed is None or not bcrypt.checkpw(form.password.encode(), hashed.encode()):
        raise HTTPException(status_code=401, detail="Incorrect username or password",
                            headers={"WWW-Authenticate": "Bearer"})
    return {"access_token": create_access_token(form.username), "token_type": "bearer"}

@app.post("/memos", status_code=201)
def create_memo(body: MemoIn, username: str = Depends(get_current_username)):
    memo = {"id": next(memo_ids), "owner": username, "content": body.content}    # 주인은 토큰에서 꺼낸 username. 요청 body로 받지 않음
    MEMOS[memo["id"]] = memo
    return memo

@app.get("/memos")
def list_memos(username: str = Depends(get_current_username)):
    return [memo for memo in MEMOS.values() if memo["owner"] == username]    # 내 메모만

@app.delete("/memos/{memo_id}")
def delete_memo(memo_id: int, username: str = Depends(get_current_username)):
    memo = MEMOS.get(memo_id)
    if memo is None:    # 먼저 있는지(404) → 그다음 내 것인지(403)
        raise HTTPException(status_code=404, detail="Memo not found")
    if memo["owner"] != username:
        raise HTTPException(status_code=403, detail="Not your memo")
    del MEMOS[memo_id]
    return {"message": "deleted"}

import secrets

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials

app = FastAPI(title="인증 02 - Basic")
security = HTTPBasic()          # Authorization 헤더에서 아이디·비밀번호를 꺼내 줌

USERS = {"alice": "password", "bob": "1234"}

def get_current_username(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    saved = USERS.get(credentials.username)    # 없는 아이디여도 비교를 한 번 해서, 응답 시간으로 아이디 존재 여부가 드러나지 않게
    ok = secrets.compare_digest(credentials.password.encode("utf-8"),
                                 (saved or "x" * 16).encode("utf-8"))
    if saved is None or not ok:    # saved가 None이거나 ok가 False면 아래 수행
        raise HTTPException(status_code=401, detail="Unauthorized",
                            headers={"WWW-Authenticate": "Basic"})
    return credentials.username

@app.get("/public")    # {"message": "누구나 볼 수 있음"}  (인증 없음)
def read_public():
    return {"message": "누구나 볼 수 있음"}

@app.get("/users/me", tags=["users"])    # 매개변수: username: str = Depends(get_current_username), 이 함수가 실행되기 "전에" 인증 검사가 먼저 실행됨
def read_current_user(username: str = Depends(get_current_username)):
    return {"username": username}

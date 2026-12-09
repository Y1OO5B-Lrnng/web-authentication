# =====================================================================
#  [인증 03] Postman 확인용 서버 — main.py의 함수를 API로 감싸서 보여 줌
# =====================================================================
#  ※ main.py의 TODO 1~4를 완성한 뒤 사용하세요. (이 파일은 수정하지 않아도 됩니다)
#
#  ▶ 실행 : uvicorn postman_server:app --reload        (03_jwt_basics 폴더에서)
#  ▶ Postman
#     1) GET /token?sub=alice&role=user          토큰 발급        ← create_token
#     2) GET /split?token={{token}}              세 부분 쪼개기   ← split_token
#     3) GET /check?token={{token}}              검증            ← check_token  → valid
#     4) GET /token?sub=alice&role=user&seconds=-1  만료 토큰 → /check → expired
#     5) GET /tamper?token={{token}}&role=admin  위조 토큰        ← tamper_payload
#        → /check?token={{forged}}                                          → invalid
# =====================================================================
from datetime import timedelta

from fastapi import FastAPI, HTTPException

from main import check_token, create_token, split_token, tamper_payload

app = FastAPI(title="인증 03 - JWT 확인용")


@app.get("/token")
def make_token(sub: str = "alice", role: str = "user", seconds: int = 1800):
    """create_token — seconds를 음수로 주면 이미 만료된 토큰"""
    return {"token": create_token({"sub": sub, "role": role}, timedelta(seconds=seconds))}


@app.get("/split")
def split(token: str):
    """split_token — 비밀 키 없이 header · payload가 읽히는지 확인"""
    try:
        return split_token(token)
    except ValueError:            # 점이 2개가 아니거나 Base64/JSON이 아님 (json 에러도 ValueError의 하위)
        raise HTTPException(status_code=400, detail="JWT 형식이 아닙니다 (header.payload.signature)")


@app.get("/check")
def check(token: str):
    """check_token — valid / expired / invalid"""
    return {"result": check_token(token)}


@app.get("/tamper")
def tamper(token: str, role: str = "admin"):
    """tamper_payload — 서명은 그대로 두고 payload의 role만 바꾼 위조 토큰"""
    return {"forged": tamper_payload(token, role=role)}

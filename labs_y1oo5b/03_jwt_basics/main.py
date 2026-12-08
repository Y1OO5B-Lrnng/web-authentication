import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
from jwt import ExpiredSignatureError, InvalidTokenError

SECRET_KEY = "practice-secret-key-0123456789abcdef"   # 32바이트 이상. 실습용 값 (04, 05는 환경변수에서 읽음)
ALGORITHM = "HS256"

def create_token(data: dict, expires_delta: timedelta = timedelta(minutes=30), key: str = SECRET_KEY) -> str:
    payload = data.copy()    # 원본 dict를 바꾸지 않으려고 복사
    now = datetime.now(timezone.utc)
    payload.update({"iat": now, "exp": now + expires_delta})
    return jwt.encode(payload, key, algorithm=ALGORITHM)

def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])    # algorithms=[…]를 빼면 DecodeError

def b64url_decode(part: str) -> dict:
    """(완성본 제공) JWT 한 부분 디코딩 — base64url은 끝의 '='를 생략하므로 채워 줌"""
    padded = part + "=" * (-len(part) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))

def split_token(token: str) -> dict:
    header, payload, signature = token.split(".")    # 세 부분으로 나눠 header, payload는 디코딩, signature는 그대로
    return {"header": b64url_decode(header), "payload": b64url_decode(payload), "signature": signature}

def check_token(token: str) -> str:
    try:
        decode_token(token)
        return "valid"
    except ExpiredSignatureError:    # 하위 예외를 먼저 잡아야 만료와 위조를 나눔
        return "expired"
    except InvalidTokenError:
        return "invalid"

def tamper_payload(token: str, **changes) -> str:
    """(완성본 제공) 서명은 그대로 두고 payload만 바꾼 위조 토큰"""
    header, payload, signature = token.split(".")
    data = b64url_decode(payload)
    data.update(changes)
    new_payload = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{header}.{new_payload}.{signature}"

if __name__ == "__main__":    # python main.py로 실행해 결과 관찰
    token = create_token({"sub": "alice", "role": "user"})
    print(split_token(token))                               # 비밀 키 없이 읽힘!
    print(check_token(token))                               # valid
    print(check_token(create_token({"sub": "a"}, timedelta(seconds=-1))))   # expired
    print(check_token(tamper_payload(token, role="admin")))                  # invalid

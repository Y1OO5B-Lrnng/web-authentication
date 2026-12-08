import base64
import hashlib
import secrets

import bcrypt

def b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")    # 문자열 → bytes → base64 → 다시 문자열

def b64_decode(data: str) -> str:
    return base64.b64decode(data).decode("utf-8")

def basic_auth_header(username: str, password: str) -> str:
    return "Basic " + b64_encode(f"{username}:{password}")    # ("alice", "password") → "Basic YWxpY2U6cGFzc3dvcmQ="

def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()    # 64자리 16진수 문자열

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

def safe_equals(a: str, b: str) -> bool:
    return secrets.compare_digest(a.encode("utf-8"), b.encode("utf-8"))    # == 와 달리 앞 글자에서 바로 멈추지 않아 응답 시간으로 추측할 수 없음

if __name__ == "__main__":    # python main.py로 실행해 결과 관찰
    header = basic_auth_header("alice", "password")
    print("Basic 헤더 :", header)
    if header:
        print("디코딩     :", b64_decode(header.split()[1]))
    print("sha256 두 번:", sha256_hex("password"), sha256_hex("password"))
    print("bcrypt 두 번:", hash_password("password"), hash_password("password"))

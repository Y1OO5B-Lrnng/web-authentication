# web-authentication

> 7. AI 서비스 백엔드 개발 › 3-3 -2 authSession · 2026-12-02
> 실습 원본: [thatzcool/AIservice-fastapi_basic](https://github.com/thatzcool/AIservice-fastapi_basic) `step_auth/`

- FastAPI로 로그인 방식을 한 단계씩 바꿔 가며 만든 실습.
- 인코딩과 해시를 구분하는 데서 시작해 Basic 인증, JWT, refresh token까지 가는 것이 목표.

## 폴더 구조

| 폴더 | 실습 내용 |
|---|---|
| labs_y1oo5b/01_encoding_hashing | • Base64 인코딩과 디코딩, Basic 인증 헤더 만들기<br>• SHA-256 해시와 bcrypt 비밀번호 해시 비교<br>• `secrets.compare_digest`로 안전하게 비교 |
| labs_y1oo5b/02_basic_auth | • Basic 인증<br>• 요청마다 아이디와 비밀번호를 받아 확인<br>• 없는 아이디도 한 번 비교해서 응답 시간으로 아이디가 있는지 드러나지 않게 함 |
| labs_y1oo5b/03_jwt_basics | • 서버 없이 함수만으로 JWT 발급, 분해, 검증<br>• 만료 토큰과 payload만 바꾼 위조 토큰 거르기<br>• `postman_server.py`: 위 함수들을 API로 감싸 Postman으로 확인하는 서버 |
| labs_y1oo5b/04_jwt_api | • `/token` 로그인 후 Bearer 토큰으로 사용자와 권한 확인<br>• 401과 403 구분 |
| labs_y1oo5b/05_refresh_token | • access 15분, refresh 7일<br>• 재발급할 때마다 refresh 교체(회전)<br>• 이미 쓴 refresh가 다시 오면 그 묶음(family)을 통째로 폐기(재사용 감지) |
| labs_y1oo5b/06_session | • 로그인 상태를 서명한 쿠키(세션)에 담는 `SessionMiddleware`<br>• 세션에 방문 횟수 쌓기, 로그아웃은 세션 비우기<br>• 키 없이 쿠키 내용이 읽히는지(`/peek`), 내용만 바꾼 쿠키가 막히는지 확인 |
| labs_y1oo5b/07_practice_memo | • 종합 과제: 회원가입 + JWT 로그인 + 내 메모 API<br>• 내 메모만 조회, 남의 메모 삭제는 403, 없는 메모는 404 |

### 폴더 사이 관계

코드 의존 (실선: import, 굵은 선: 같은 코드 복사)

```mermaid
flowchart LR
    subgraph F1["01_encoding_hashing"]
        T1["test_main.py"] --> M1["main.py"]
    end
    subgraph F2["02_basic_auth"]
        T2["test_main.py"] --> M2["main.py"]
    end
    subgraph F3["03_jwt_basics"]
        T3["test_main.py"] --> M3["main.py"]
        PS["postman_server.py"] --> M3
    end
    subgraph F4["04_jwt_api"]
        T4["test_main.py"] --> M4["main.py"]
    end
    subgraph F5["05_refresh_token"]
        T5["test_main.py"] --> M5["main.py"]
    end
    subgraph F6["06_session"]
        T6["test_main.py"] --> M6["main.py"]
    end
    subgraph F7["07_practice_memo"]
        T7["test_main.py"] --> M7["main.py"]
    end
    M4 ==>|/token 로그인, 401 헤더 같음| M5
    M4 ==>|/token 로그인, 토큰 검증 같은 패턴| M7
```

실행할 때 접속 (점선 라벨: 포트)

```mermaid
flowchart LR
    U["Postman, 브라우저 /docs"] -.->|8000| S2["02 main:app"]
    U -.->|8000| S3["03 postman_server:app"]
    U -.->|8000| S4["04 main:app"]
    U -.->|8000| S5["05 main:app"]
    U -.->|8000| S6["06 main:app"]
    U -.->|8000| S7["07 main:app"]
    PT["pytest"] -->|TestClient, 서버 없이 호출| S2
    PT -->|TestClient| S4
    PT -->|TestClient| S5
    PT -->|TestClient| S6
    PT -->|TestClient| S7
    CLI["python main.py"] --> M1["01 main.py"]
    CLI --> M3["03 main.py"]
```

- 서버 여섯 개가 모두 8000 포트라 한 번에 하나만 켬.
- 채점(`pytest`)은 서버를 켜지 않아도 됨. TestClient가 앱을 바로 호출함.
- 04, 05, 07은 같은 환경변수 `JWT_SECRET_KEY`를 읽음. 04 토큰에는 `type`이 없어서 05에 보내면 `Invalid token type`으로 막힘.
- 06은 `SESSION_SECRET_KEY`를 따로 읽고, 없으면 켤 때마다 새 키를 만들어서 서버를 다시 켜면 모든 세션이 풀림.

## [이론 요약](https://claude.ai/artifact/NGH1hQfe4Hz85TfHEHD6Qg)

### 인코딩, 해시, 암호화

- 인코딩(encoding): 정해진 규칙으로 모양만 바꾸는 것
    - 규칙만 알면 누구나 되돌림(디코딩). 비밀이 아님
        - Base64는 바이트를 영문, 숫자, `+`, `/` 64글자로 적는 방식
            - Basic 인증 헤더의 `YWxpY2U6cGFzc3dvcmQ=`를 풀면 그대로 `alice:password`
- 해시(hash): 입력을 정해진 길이의 값으로 바꾸고 되돌릴 수 없게 하는 것
    - SHA-256은 어떤 입력이든 64자리 16진수가 나옴
    - 같은 입력이면 늘 같은 출력, 한 글자만 달라도 완전히 다른 출력
        - 그래서 비밀번호를 SHA-256으로만 저장하면 같은 비밀번호는 같은 해시가 됨
            - 흔한 비밀번호의 해시를 미리 계산해 둔 표(rainbow table)로 바로 찾아낼 수 있음
- bcrypt: 비밀번호 저장용 해시
    - 랜덤 salt를 섞어서 같은 비밀번호도 매번 다른 해시가 나옴
        - salt는 해시 문자열 안에 같이 들어 있음 (`$2b$12$` 다음 22글자)
            - 그래서 검증할 때 그 salt를 꺼내 같은 방법으로 다시 계산해 비교함
    - 일부러 느리게 계산함
        - `$2b$12$`의 12는 2의 12제곱 번 반복하라는 비용 값
            - 로그인 한 번에는 티가 안 나지만, 수억 개를 대입해 보는 공격은 그만큼 느려짐
- 암호화(encryption): 키가 있어야 되돌릴 수 있는 것
    - 되돌려 써야 하는 데이터(카드번호 등)에 씀
    - 비밀번호는 되돌릴 필요가 없어서 암호화하지 않고 해시로 저장함
        - 서버는 원래 비밀번호를 몰라도, 입력을 다시 해시해 비교만 하면 됨
- 문자열 비교는 `==` 대신 `secrets.compare_digest`
    - 까닭은 아래 Basic 인증의 timing attack 설명과 같음

### Basic 인증

- 요청마다 아이디와 비밀번호를 헤더에 실어 보내는 가장 단순한 인증
    - 헤더 모양은 `Authorization: Basic base64(아이디:비밀번호)`
        - base64는 암호화가 아니라 누구나 풀 수 있음
            - 그래서 HTTPS 없이 쓰면 비밀번호가 그대로 드러남
- FastAPI에서는 `HTTPBasic`이 헤더를 풀어 줌
    - 풀린 값은 `HTTPBasicCredentials`(username, password)로 넘어옴
    - 경로 함수 매개변수에 `Depends()`로 걸면 경로 함수보다 인증 검사가 먼저 실행됨
- 비밀번호 비교는 `==` 대신 `secrets.compare_digest`
    - `==`는 다른 글자를 만나는 순간 멈춰서, 몇 번째 글자에서 틀렸는지에 따라 걸리는 시간이 달라짐
        - 이 시간 차이로 비밀번호를 한 글자씩 맞혀 가는 공격이 timing attack(시간 측정 공격)
    - 없는 아이디여도 비교를 한 번 해서, 응답 시간으로 아이디가 있는지 드러나지 않게 함
- 401 응답에는 `WWW-Authenticate: Basic` 헤더를 붙임
    - 이 헤더가 있어야 브라우저가 로그인 창을 띄움
- 한계: 비밀번호가 요청마다 오감
    - 그래서 04에서 로그인 한 번 뒤 토큰만 주고받는 JWT로 넘어감

### JWT 구조와 검증

- JWT(JSON Web Token): 서버가 서명해 준 로그인 증명서
    - `header.payload.signature` 세 부분을 점으로 이은 문자열
        - header: 서명 알고리즘(`HS256`)
        - payload: 누구(sub), 권한(role), 발급 시각(iat), 만료 시각(exp)
        - signature: 앞 두 부분이 바뀌지 않았다는 증거
- header와 payload는 base64url 인코딩일 뿐
    - 키 없이 누구나 읽음
        - 03의 `split_token`이 키 없이 내용을 꺼내는 것으로 확인함
            - 그래서 비밀번호, 주민번호 같은 민감 정보는 넣지 않음
- signature는 `header.payload`를 SECRET_KEY로 HMAC-SHA256 계산한 값
    - payload를 한 글자만 바꿔도 다시 계산한 서명과 안 맞음
        - 위조한 사람은 키를 몰라서 맞는 서명을 새로 못 만듦
            - 03의 `tamper_payload`로 role을 admin으로 바꾼 토큰이 `invalid`가 나오는 까닭
- 시간 클레임
    - iat는 발급 시각, exp는 만료 시각
        - 값은 1970-01-01부터 센 초(Unix time)
    - PyJWT는 decode할 때 exp를 알아서 검사함
        - 지났으면 `ExpiredSignatureError`
- 예외는 하위 클래스부터 잡음
    - `ExpiredSignatureError`가 `InvalidTokenError`의 하위 클래스
        - 상위를 먼저 쓰면 만료 토큰도 거기 걸려서 `expired`와 `invalid`를 구분 못 함

### JWT 로그인 API (OAuth2 Bearer)

- 흐름
    - `POST /token`에 아이디와 비밀번호를 form으로 보냄
        - 서버가 bcrypt 해시와 비교한 뒤 access token 발급
    - 이후 요청은 `Authorization: Bearer <토큰>` 헤더만 보냄
        - Basic 인증과 달리 비밀번호는 로그인할 때 한 번만 오감
- FastAPI 쪽 역할 나누기
    - `OAuth2PasswordBearer`: 헤더에서 토큰만 꺼냄
    - `get_current_user`: 토큰을 검증하고 사용자를 돌려줌
    - `require_admin`: `get_current_user` 위에 권한 검사를 한 겹 더 얹음
        - 의존성이 겹쳐 쌓이는 구조
- 401과 403
    - 401: 누구인지 모름 (토큰 없음, 만료, 위조)
    - 403: 누구인지는 알지만 권한이 없음
- 토큰에 role이 있어도 DB에서 사용자를 다시 찾음
    - 발급 뒤 권한이 바뀌었거나 탈퇴했을 수 있어서
- 비밀번호는 bcrypt 해시로만 저장함
    - `/me` 응답에도 hashed_password는 넣지 않고 username, role만 돌려줌

### Refresh Token

- access token 수명 정하기의 딜레마
    - 길게 하면 탈취됐을 때 그동안 계속 쓰임
    - 짧게 하면 자주 다시 로그인해야 함
        - 그래서 둘로 나눔
            - access는 짧게(15분)
            - 다시 발급받는 데만 쓰는 refresh는 길게(7일)
- 토큰에 type(access, refresh)을 넣어 용도를 나눔
    - refresh로 `/me`를 부르거나 access로 재발급하면 401 `Invalid token type`
- 서버는 refresh token만 기록함
    - jti(토큰 고유 번호)를 key로 주인, family, 폐기 여부를 적음
        - 실습은 메모리 속 dict(`REFRESH_STORE`), 실무는 DB나 Redis
    - access는 기록하지 않음
        - 요청마다 저장소를 찾으면 서명만으로 검증하는 JWT의 장점이 사라져서
- 회전(rotation)
    - `/refresh`를 부를 때마다 새 refresh를 주고 쓴 것은 폐기함
        - 로그인 한 번에서 회전으로 이어진 묶음 전체가 family
- 재사용 감지
    - 이미 폐기된 refresh가 다시 오면 탈취로 봄
        - 그 family를 통째로 폐기함
- 한계
    - 로그아웃은 refresh만 폐기함
        - access는 기록이 없어서 만료 전까지는 통과함

### 세션 (SessionMiddleware)

- 세션: 로그인 상태를 서버가 기억해 두고, 브라우저는 그걸 가리키는 쿠키만 들고 다니는 방식
    - 쿠키는 브라우저가 같은 서버에 요청할 때마다 자동으로 붙여 보내는 작은 값
        - 그래서 클라이언트 코드가 토큰을 헤더에 직접 넣을 필요가 없음
- Starlette `SessionMiddleware`는 세션 데이터를 서버에 두지 않고 쿠키 안에 넣음
    - 쿠키 모양은 `base64(데이터).서명`
        - 데이터는 base64라 키 없이 누구나 읽음 (06의 `/peek`)
        - 서명은 서버 키로 만들어서, 데이터를 바꾸면 서명이 안 맞아 세션이 비워짐
    - JWT와 같은 원리: 암호화가 아니라 서명. 그래서 비밀은 넣지 않음
- 쿠키 설정
    - `HttpOnly`가 붙어서 브라우저 JavaScript가 쿠키를 못 읽음
        - 페이지에 악성 스크립트가 끼어도(XSS) 쿠키를 훔쳐 가기 어려움
    - `max_age=60 * 60`이면 1시간 뒤 만료
- 비밀 키
    - 환경변수가 없을 때 `secrets.token_hex(32)`로 임시 키를 만듦
        - 서버를 다시 켜면 키가 바뀌어서 기존 쿠키가 모두 무효가 됨
        - 서버가 여러 대면 같은 키를 나눠 가져야 함
- 로그인할 때 `request.session.clear()` 먼저
    - 같은 브라우저에서 다른 사람으로 로그인하면 앞 사람의 `visits` 같은 데이터가 남아 섞이는 걸 막음

### 리소스 주인 확인 (07 메모 API)

- 로그인(401)과 권한(403) 다음 단계: 이 데이터가 이 사람 것인가
    - 메모 주인은 요청 body가 아니라 토큰에서 꺼낸 username으로 정함
        - body로 받으면 남의 이름으로 메모를 만들 수 있음
- 삭제 순서
    - 먼저 있는지(없으면 404), 그다음 내 것인지(아니면 403)
        - 순서를 바꾸면 없는 메모에도 주인 비교를 하다가 에러가 남
- 입력 검증은 Pydantic `Field(min_length=…, max_length=…)`
    - 길이가 벗어나면 내 함수까지 오기 전에 FastAPI가 422로 막음

## 생각해 본 것

**1. (/01_encoding_hashing) Basic 인증을 HTTPS 없이 쓰면 왜 위험할까?**

Basic 헤더는 `아이디:비밀번호`를 base64로 바꾼 것뿐이라 키 없이 누구나 되돌림. 실행해 보면 `Basic YWxpY2U6cGFzc3dvcmQ=`가 바로 `alice:password`로 풀림.
HTTPS 없이 보내면 같은 와이파이나 중간 장비에서 요청을 엿본 사람이 비밀번호를 그대로 얻음. 요청마다 보내서 엿볼 기회도 많음.

**2. (/01_encoding_hashing) 비밀번호를 SHA-256으로만 저장하면 무엇이 문제일까?**

같은 입력이면 늘 같은 해시라, 같은 비밀번호를 쓰는 사용자는 DB에서 해시가 똑같이 보임. 하나만 알아내면 나머지도 함께 뚫림.
흔한 비밀번호의 해시를 미리 계산해 둔 표(rainbow table)와 맞춰 보면 바로 찾아냄. SHA-256은 빨라서 하나씩 대입해 보는 공격도 빠름.
그래서 salt로 매번 다르게 만들고 일부러 느리게 계산하는 bcrypt를 씀.

**3. (/01_encoding_hashing) bcrypt 해시는 매번 다른데, verify는 어떻게 맞다고 판단할까?**

bcrypt 해시 문자열 안에 버전, 비용, salt가 같이 들어 있음. `$2b$12$` 다음 22글자가 salt이고 나머지가 해시 값.
`checkpw`는 저장된 해시에서 salt와 비용을 꺼내, 입력한 비밀번호를 같은 salt로 다시 해시해서 비교함. 같은 salt를 쓰니까 비밀번호가 맞으면 결과도 같음.

**4. (/02_basic_auth) 인증 정보 없이 요청했을 때와 비밀번호가 틀렸을 때, 401 응답의 detail이 다른 이유는?**

막는 곳이 다름. 인증 정보가 아예 없으면 내 함수까지 오지도 못하고 `HTTPBasic`이 먼저 막아서 FastAPI 기본 문구 `Not authenticated`가 나옴.
비밀번호가 틀리면 `HTTPBasic`은 통과하고 내 `get_current_username`이 막아서 내가 정한 `Unauthorized`가 나옴.
직접 돌려 보니 인증 정보 없음은 `Not authenticated`, 비밀번호 틀림과 없는 아이디는 둘 다 `Unauthorized`. 둘 다 401이고 `WWW-Authenticate: Basic` 헤더가 붙음.

**5. (/02_basic_auth) headers={"WWW-Authenticate": "Basic"}를 빼면 브라우저에서 어떤 차이가 생길까?**

브라우저는 401 응답에 이 헤더가 있어야 Basic 인증이 필요한 주소라는 걸 알고 로그인 창을 띄움.
빼면 비밀번호가 틀렸을 때 로그인 창이 다시 안 뜨고 `{"detail": "Unauthorized"}` 글자만 보임. 인증 정보가 아예 없을 때는 `HTTPBasic`이 이 헤더를 붙여 줘서 첫 로그인 창은 그대로 뜸.
HTTP 규칙에서도 401 응답에는 어떤 인증 방식을 쓰는지 이 헤더로 알려 주게 돼 있음.

**6. (/02_basic_auth) Basic 인증은 매 요청마다 비밀번호를 보낸다. 어떤 문제가 있을까?**

비밀번호 자체가 요청마다 오감. base64라 HTTPS가 아니면 중간에서 바로 읽히고, 로그나 프록시에 남을 기회도 요청 수만큼 늘어남.
만료가 없어서 한 번 새면 비밀번호를 바꾸기 전까지 계속 쓰임. 브라우저가 창을 닫을 때까지 인증 정보를 기억해 보내서 로그아웃도 어려움.
서버도 요청마다 비밀번호를 확인해야 함. 비밀번호를 bcrypt 해시로 저장하면 요청마다 느린 계산을 하게 됨.
그래서 04에서는 비밀번호를 로그인 때 한 번만 보내고, 그 뒤로는 만료되는 토큰만 주고받는 JWT로 넘어감.

**7. (/03_jwt_basics) payload가 누구에게나 보인다면, JWT에 넣으면 안 되는 정보는?**

비밀번호, 주민번호, 카드번호 같은 민감 정보는 넣으면 안 됨.
payload는 암호화가 아니라 base64url 인코딩이라 키 없이 누구나 디코딩 가능.
sub, role, exp처럼 보여도 괜찮은 것만 넣음.

**8. (/03_jwt_basics) role을 admin으로 바꾼 위조 토큰이 거부되는 이유는?**

서명은 header.payload를 SECRET_KEY로 HMAC 계산한 값이라 payload가 바뀌면 서명이 안 맞음.
위조한 사람은 SECRET_KEY를 몰라서 새 서명을 못 만듦. 그래서 decode에서 InvalidSignatureError → "invalid".

**9. (/03_jwt_basics) except InvalidTokenError를 ExpiredSignatureError보다 위에 쓰면 어떻게 될까?**

ExpiredSignatureError가 InvalidTokenError의 하위 클래스라 만료 토큰도 위 except에 먼저 걸림.
그래서 만료돼도 "expired"가 아니라 "invalid"가 나오고 아래 except는 실행 안 됨.

**10. (/04_jwt_api) Basic 인증(02)과 비교해 매 요청에 무엇이 오가는가? 왜 더 안전한가?**

Basic은 요청마다 아이디와 비밀번호가 오감. JWT는 비밀번호를 `/token` 로그인 때 한 번만 보내고, 그 뒤로는 `Authorization: Bearer <토큰>`만 오감.
토큰은 비밀번호가 아니고 30분 뒤 만료돼서, 새더라도 피해 시간과 범위가 좁음. 서버도 요청마다 bcrypt 비교 대신 서명만 검사함.

**11. (/04_jwt_api) 토큰 payload에 role이 있는데, 왜 DB에서 user를 다시 조회할까?**

토큰은 발급한 순간의 정보를 담아 둔 것이라, 그 뒤에 권한이 바뀌거나 계정이 지워져도 만료 전까지 옛 role이 그대로 남음.
DB에서 다시 찾으면 지금 상태로 판단할 수 있음. 04의 `require_admin`이 보는 role도 토큰이 아니라 DB에서 꺼낸 값임.

**12. (/04_jwt_api) 로그아웃하면 이미 발급된 토큰은 어떻게 될까?**

서버에 발급 기록이 없어서 로그아웃해도 그 토큰을 폐기할 방법이 없음. exp가 지나기 전까지는 서명만 맞으면 계속 통과함.
그래서 access 수명을 짧게 하고, 다시 발급받는 데 쓰는 refresh token을 따로 두게 됨. 이게 05.

**13. (/05_refresh_token) access를 15분이 아니라 7일로 하면 refresh token이 필요할까? 무엇이 위험할까?**

7일이면 15분마다 다시 로그인할 일이 없어서 refresh token 없이도 쓰는 데는 문제없음.
대신 access는 서버에 기록이 없어 중간에 폐기할 수 없음. 한 번 탈취되면 7일 동안 공격자가 API를 마음대로 씀.
refresh token은 access를 짧게 두면서 로그인을 오래 유지하려고 따로 두는 것.

**14. (/05_refresh_token) refresh token은 왜 서버에 저장할까? access token은 왜 저장하지 않을까?**

회전, 재사용 감지, 로그아웃 모두 "이 refresh token을 아직 써도 되나"를 서버 기록(`revoked`, `reason`)으로 판단해야 해서 jti를 key로 저장함.
access token은 요청마다 오므로 매번 저장소를 찾아보면 서명만 보고 검증하는 JWT의 장점이 사라짐. 그래서 저장하지 않고 수명을 짧게 둠.

**15. (/05_refresh_token) 로그아웃했는데 /me가 아직 200인 이유는? 어떻게 줄일 수 있을까?**

로그아웃은 `REFRESH_STORE`에서 그 refresh token의 family만 폐기함. access token은 기록이 없어 exp 전까지는 서명만 맞으면 통과함. 아래 결과 ⑧에서 200이 나온 게 이것.
줄이려면 access 수명을 더 짧게 하거나, 즉시 끊어야 하는 서비스는 access에도 jti를 넣고 로그아웃할 때 blacklist에 넣어 요청마다 확인함.

**16. (/05_refresh_token) 회전을 하지 않으면(같은 refresh를 7일 내내 쓰면) 탈취됐을 때 어떻게 될까?**

정상 사용자와 공격자가 같은 refresh token을 둘 다 계속 쓸 수 있고, 서버는 두 요청을 구별하지 못함. 월요일에 복사한 R1으로 목요일까지 공격자가 새 access를 계속 받는 식.
회전하면 token마다 한 번만 쓸 수 있어서, 이미 쓴 R1이 다시 오는 순간(⑤) 탈취로 보고 그 family를 통째로 끊음. 정상 사용자도 다시 로그인해야 하지만 공격자는 완전히 막힘.

```text
직접 돌려 본 결과 (실제 uvicorn 서버, 2026-12-06)
① 로그인                        200  access_token, refresh_token, token_type bearer, expires_in 900
② /me (access)                  200  {"username": "alice", "role": "user"}
③ /me (refresh)                 401  Invalid token type
④ 재발급                        200  새 access + 새 refresh (refresh 바뀜, family 그대로)
⑤ 옛 refresh 재사용             401  Refresh token reuse detected
⑥ 최신 refresh                  401  Refresh token revoked   (family 전체 폐기)
⑦ 다시 로그인 → 로그아웃        200  {"message": "logged out"}
⑧ 로그아웃 후 재발급            401  Refresh token revoked
⑧ 로그아웃 후 /me (옛 access)   200  {"username": "alice", "role": "user"}
+ 만료된 access로 /me           401  Token has expired
+ access로 재발급               401  Invalid token type
```

**17. (/06_session) /peek 결과를 보면 세션 쿠키는 "암호화"일까 "서명"일까?**

서명. `/peek`은 서버 키 없이 쿠키 앞부분을 base64로 풀기만 했는데 `{"username": "alice"}`가 그대로 나옴. 암호화였다면 키 없이는 못 읽음.
쿠키는 `base64(데이터).서명` 모양이라, 내용은 누구나 보지만 서버 키 없이는 맞는 서명을 못 만듦. JWT(03)와 같은 원리라 쿠키에도 비밀번호 같은 비밀은 넣으면 안 됨.

**18. (/06_session) 쿠키의 username을 admin으로 바꿔 보내면 어떻게 될까?**

데이터만 `{"username": "admin"}`으로 바꾸고 원래 서명을 붙여 보내면, 서버가 다시 계산한 서명과 안 맞아서 세션을 버림. 그래서 세션이 빈 상태로 들어오고 `/me`는 401 `Login required`.
`test_forged_cookie_is_rejected`가 이걸 확인함. 같은 테스트에서 원래 쿠키를 그대로 보내면 alice로 통과함.

**19. (/06_session) 세션 방식과 JWT 방식(04)을 저장 위치, 로그아웃, 서버 여러 대 관점에서 비교하면?**

저장 위치: 일반 세션은 서버(메모리, DB, Redis)에 저장하고 쿠키에는 세션 ID만 둠. 06의 `SessionMiddleware`는 데이터를 서명한 쿠키에 통째로 넣어서 이 점은 JWT와 비슷함. JWT는 클라이언트가 들고 `Authorization` 헤더로 보냄.
로그아웃: 서버 저장 세션은 서버에서 지우면 바로 끝남. JWT는 서버에 기록이 없어 만료 전까지 막을 수 없음(15번). 06처럼 쿠키에 담은 세션도 `clear()`는 내 브라우저 쿠키만 비우는 것이라, 예전 쿠키를 복사해 둔 사람은 만료(1시간) 전까지 그대로 쓸 수 있음.
서버 여러 대: 서버 저장 세션은 모든 서버가 같은 저장소(Redis 등)를 봐야 함. JWT와 06 방식은 서명 키만 같으면 어느 서버든 검증할 수 있음.

**20. (/07_practice_memo) 남의 메모 삭제를 404로 응답하는 서비스도 있다. 403과 비교해 장단점은?**

403은 "있지만 네 것이 아님"이라 정직하고 디버깅이 쉬움. 대신 남의 메모 id가 실제로 있다는 사실이 드러남. id를 1, 2, 3 차례로 넣어 보면 다른 사람 메모가 몇 개인지, 어느 번호가 있는지 알아낼 수 있음.
404로 답하면 남의 것과 없는 것이 똑같이 보여서 이런 정보가 안 샘. GitHub도 권한 없는 private 저장소를 404로 보여 줌. 대신 정상 사용자가 권한 문제인지 없는 건지 헷갈릴 수 있음.

**21. (/07_practice_memo) 서버를 재시작하면 회원과 메모가 사라진다. ORM으로 바꾸려면 무엇을 고쳐야 할까?**

`USERS`, `MEMOS` dict와 `count(1)`을 DB 테이블로 바꿈. User(username, hashed_password), Memo(id, owner, content) 모델을 만들고 Memo.owner는 User를 가리키는 외래 키로 둠. id는 DB의 자동 증가 기본 키가 대신함.
엔드포인트마다 `db: Session = Depends(get_db)`를 받아 `db.add()`, `db.commit()`, `db.query(Memo).filter(Memo.owner == username)`, `db.delete()`로 바꿈.
응답은 ORM 객체라 Pydantic 응답 모델(`from_attributes=True`)을 둠. 테스트도 테스트마다 새 DB(테스트용 SQLite 등)를 쓰게 고쳐야 함.

## 실행 방법

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd labs_y1oo5b\02_basic_auth          # 04, 05, 06, 07도 같은 방법
uvicorn main:app --reload             # http://127.0.0.1:8000/docs

cd labs_y1oo5b\01_encoding_hashing   # 03도 같은 방법
python main.py                        # 함수 결과를 터미널에 출력

cd labs_y1oo5b\03_jwt_basics
uvicorn postman_server:app --reload   # Postman 확인용 서버
```

- 실습 계정: 02는 alice/password, bob/1234. 04는 alice/password(user), admin/admin1234(admin). 05는 alice/password. 06은 alice/password, bob/1234. 07은 `/signup`으로 직접 가입.
- 04, 05는 환경변수 `JWT_SECRET_KEY`가 없으면 코드 안의 개발용 키를 씀.
- 채점: lab 폴더 안에서 `pytest -v`. 01은 7개, 02는 7개, 03은 10개, 04는 11개, 05는 14개, 06은 10개, 07은 12개 모두 통과.

## 헷갈렸던 개념

- **디코딩은 암호 해제가 아님!!!**
    - 인코딩으로 바꿔 둔 모양을 원래대로 되돌리는 것.
    - JWT에서는 base64url을 풀어 JSON을 꺼내는 것(키 필요 없음)과, `jwt.decode`로 서명까지 검증하며 꺼내는 것 두 가지가 있음.
        - JWT는 로그인 증명서를 문자열 한 줄로 주고받는 형식이고, 03, 04, 05 실습에서 썼음.
        - 그 밖에도 URL 디코딩(`%20` → 공백), 메일 첨부와 이미지의 base64 디코딩, 문자 디코딩(UTF-8 바이트 → 글자)이 있음. 모두 키 없이 규칙만 알면 되돌릴 수 있음.
- **base64url**
    - 일반 base64의 `+`, `/`를 `-`, `_`로 바꾸고 끝의 `=`를 뺀 것.
        - URL에서 `+`는 공백, `/`는 경로 구분, `=`는 key=value 구분이라 그대로 넣으면 뜻이 바뀜. 그래서 바꿈.
        - 빠진 `=`는 길이를 4의 배수로 맞추면 다시 채울 수 있음. 03의 `b64url_decode`에 있는 `"=" * (-len(part) % 4)`가 이 일을 함.
    - base64 자체는 바이트를 64글자(한 글자에 6비트)로 적는 방식.
        - 글자만 통과하는 통로(메일, JSON, HTTP 헤더)에 서명 같은 바이너리를 실으려고 씀.
- **키 없이 해시만 붙이면 안 되는 까닭**
    - 위조한 사람도 바꾼 payload로 해시를 다시 계산하면 그만임.
    - 서버만 아는 키를 섞어서 계산해야 "서버가 만들었고 안 바뀌었음"이 증명됨.
        - 키를 섞는 해시가 HMAC(Hash-based Message Authentication Code). JWT의 HS256이 HMAC-SHA256임.
        - 서명 키와 검증 키를 나누는 RS256도 있음. 개인 키로 서명하고 공개 키로 검증해서, 검증하는 서버가 여럿이어도 비밀 키를 나눠 줄 필요가 없음.
- **payload**
    - 통신에서 포장(헤더, 서명)을 뺀 실제 내용물.
        - 운송에서 돈 받고 실어 나르는 짐(유상 하중)에서 온 말.
    - JWT에서는 sub, role, exp가 든 가운데 부분. base64url이라 누구나 읽음.
- **의존성 주입(Dependency Injection)**
    - 함수가 필요한 값(DB 세션, 로그인 정보)을 직접 만들지 않고 FastAPI가 만들어 넣어 줌. `Depends()`로 선언함.
        - 02에서 `username: str = Depends(get_current_username)`으로 걸면 경로 함수보다 인증 함수가 먼저 실행됨.
        - 의존성은 겹쳐 쌓을 수 있음. 04의 `/admin`은 `require_admin` → `get_current_user` → `oauth2_scheme` 순서로 이어짐.
- **jti와 family**
    - jti(JWT ID)는 토큰마다 붙는 고유 번호 claim. 서버 저장소에서 그 토큰을 찾는 key로 씀.
    - family는 토큰 하나가 아니라, 로그인 한 번에서 회전으로 이어진 R1 → R2 → R3 묶음 전체.
        - 재사용이 감지되면 jti 하나가 아니라 family를 통째로 폐기함. 서버는 둘 중 누가 공격자인지 구별할 수 없어서.
- **REFRESH_STORE와 Redis**
    - 실습의 `REFRESH_STORE`는 서버 메모리 속 dict라 서버를 다시 켜면 비워지고, 서버 프로세스가 여럿이면 서로 공유가 안 됨.
        - 실무는 같은 key-value 구조를 따로 도는 메모리 DB인 Redis에 둠.
        - TTL(Time To Live, 유효 시간)을 7일로 걸면 만료된 기록이 알아서 지워짐.

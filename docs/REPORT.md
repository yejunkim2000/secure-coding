# Tiny Second-hand Shopping Platform — 개발 및 시큐어 코딩 보고서

- **과제**: WHS Secure Coding — 중고거래 플랫폼 구현
- **GitHub 저장소**: https://github.com/yejunkim2000/secure-coding
- **기술 스택**: Python 3.9 / Flask / Flask-SocketIO / SQLAlchemy(SQLite)
- **작성일**: 2026-07-22

---

## 1. 프로젝트 개요

본 프로젝트는 "중고거래가 가능한 플랫폼"이라는 목표를 소프트웨어 개발 5단계
(요구사항 도출 → 시스템 설계 → 구현 → 테스팅 → 유지보수)에 따라 개발한 결과물이다.
가장 중요한 원칙은 **개발 전 과정에 걸쳐 보안을 선제적으로 고려하는 시큐어 코딩**이며,
강의에서 제공한 스타터 코드(`ugonfor/secure-coding`)에 존재하던 보안 약점을 식별하고
모두 수정한 뒤, 누락된 요구 기능을 안전하게 추가 구현하였다.

스타터와 동일한 스택과 conda 환경명(`secure_coding`)을 유지하여 강의 환경과의
호환성을 확보하되, 애플리케이션 구조는 **애플리케이션 팩토리 + 블루프린트** 패턴으로
재설계하여 관심사를 분리하고 각 보안 통제를 명확한 위치에 배치하였다.

---

## 2. 요구사항 도출

### 2.1 기능 요구사항 (과제 최소 요구사항)

| # | 요구사항 | 세부 내용 |
|---|---|---|
| F1 | 회원 가입/로그인 | 아이디 중복 불가, 세션 기반 인증, 로그아웃 |
| F2 | 상품 등록/조회 | 상품명·설명·가격·사진, 목록/상세 분리, 누구나 조회 |
| F3 | 내 상품 관리 | 본인 상품 수정·삭제·판매완료 |
| F4 | 사용자 소통 | 실시간 전체 채팅 + 1:1 채팅 |
| F5 | 악성 유저/상품 차단 | 신고 기능, 임계치 초과 시 상품 차단·사용자 휴면 |
| F6 | 유저 간 송금 | 잔액 충전(시뮬레이션) 및 사용자 간 송금 |
| F7 | 상품 검색 | 상품명·설명 기반 검색 |
| F8 | 관리자 기능 | 사용자·상품·신고 전체 관리 |
| F9 | 마이페이지 | 소개글 및 비밀번호 변경 |

### 2.2 비기능 요구사항

- **보안(최우선)**: 인증·인가, 입력 검증, 저장 데이터 보호, 통신 보호, 오류 처리.
- **데이터 관리**: 사용자·상품·신고·메시지·거래 정보를 데이터베이스로 영속화.
- **사용성**: 반응형 UI, 명확한 오류 메시지(단, 내부정보 비노출).
- **이식성**: conda/venv 어디서나 동일 실행, ngrok 외부 공개 지원.

---

## 3. 시스템 설계

### 3.1 아키텍처

```
[Browser] --HTTP/HTTPS--> [Flask App (application factory)]
    |  ^                        |-- auth      (회원/세션)
    |  |                        |-- products  (상품/검색/업로드)
    |  |                        |-- transfer  (지갑/송금)
    |  |                        |-- reports   (신고/자동 제재)
    |  |                        |-- admin     (관리자)
    |  |                        |-- main      (홈/대시보드)
    |  +--WebSocket(Socket.IO)--|-- chat      (전체/1:1 채팅)
    |                           |
    +---------------------------+-- [SQLite DB (SQLAlchemy ORM)]

공통 계층: Flask-Login(인증) · Flask-WTF(CSRF+검증) · Flask-Limiter(속도제한)
          · 보안 응답 헤더(after_request) · 중앙 오류 처리기
```

### 3.2 데이터베이스 설계

과제 명세의 3개 테이블(user, product, report)을 기반으로, 송금·채팅 요구사항을 위해
`transaction`, `message` 테이블을 추가하였다. 모든 접근은 SQLAlchemy ORM으로 이루어져
쿼리가 항상 파라미터 바인딩된다.

- **user**(id, username[UNIQUE], password_hash, bio, balance, is_admin, is_active_account, failed_logins, locked_until, created_at)
- **product**(id, title, description, price, image_filename, seller_id[FK], is_blocked, is_sold, created_at)
- **report**(id, reporter_id[FK], target_type, target_id, reason, created_at, UNIQUE(reporter_id,target_type,target_id))
- **message**(id, sender_id[FK], recipient_id[FK, NULL=전체채팅], content, created_at)
- **transaction**(id, sender_id[FK], receiver_id[FK], amount, memo, created_at)

설계상의 보안 결정:
- 비밀번호는 원문 컬럼을 두지 않고 `password_hash`만 저장한다.
- 잔액은 부동소수점 오차를 피하기 위해 정수(원 단위)로 저장한다.
- 신고는 (신고자, 대상)당 1건으로 UNIQUE 제약을 걸어 신고 수 조작을 방지한다.

### 3.3 페이지 설계

기본/회원가입/로그인/대시보드(상품목록)/상품등록/상품상세/내상품/검색/마이페이지/
전체채팅/1:1채팅/지갑/신고/관리자(대시보드·사용자·상품·신고). 상품 목록은 이름·가격만
보여주고, 클릭 시 상세 페이지로 이동하도록 설계하였다.

---

## 4. 시스템 구현

애플리케이션은 블루프린트 단위로 구현하였다.

- **auth**: 회원가입·로그인·로그아웃·마이페이지(소개글/비밀번호 변경).
- **products**: 상품 CRUD, 이미지 업로드 검증, 검색, 판매완료 처리.
- **transfer**: 잔액 충전(시뮬레이션), 사용자 간 송금(원자적 트랜잭션).
- **reports**: 신고 접수, 임계치 초과 시 자동 제재(상품 차단/사용자 휴면).
- **admin**: 통계 대시보드, 사용자/상품/신고 관리.
- **chat**: Socket.IO 기반 전체 채팅과 1:1 채팅(개인 룸).

각 기능 구현 시 "기능 완성"과 동시에 대응하는 보안 통제를 함께 작성하여,
기능 이후에 보안을 덧붙이는 대신 처음부터 안전하게 만들었다.

---

## 5. 발견한 보안 약점과 조치 (핵심)

아래는 스타터 코드에서 확인된 약점과, 본 구현에서 적용한 조치이다. 각 항목은
공통 취약점 분류(CWE)와 함께 근거를 기술한다.

### 5.1 평문 비밀번호 저장 (CWE-256)
- **스타터**: `user` 테이블에 비밀번호를 평문으로 저장.
- **조치**: `werkzeug.security.generate_password_hash`(솔트 포함 PBKDF2-SHA256)로
  해시 저장하고 `check_password_hash`로 검증. DB 유출 시에도 원문 비밀번호가 노출되지 않음.
- **위치**: `app/models.py` `User.set_password/check_password`.

### 5.2 하드코딩된 SECRET_KEY (CWE-798)
- **스타터**: `app.config['SECRET_KEY'] = 'secret!'` — 세션 위조 가능.
- **조치**: `SECRET_KEY`를 환경변수에서 주입. 프로덕션에서 미설정 시 **기동 거부**.
- **위치**: `config.py`.

### 5.3 CSRF 미방어 (CWE-352)
- **스타터**: 폼에 CSRF 토큰 없음.
- **조치**: Flask-WTF `CSRFProtect` 전역 적용. 모든 상태변경 폼과 관리자 액션에
  CSRF 토큰을 포함·검증.
- **위치**: `app/extensions.py`, `app/forms.py`, 각 템플릿.

### 5.4 접근 통제 부재 / IDOR (CWE-639, CWE-862)
- **스타터**: 로그인·소유권 검사가 미흡하여 타인 리소스 조작 가능.
- **조치**: `login_required`로 인증 강제, 상품 수정·삭제·판매완료 시 `seller_id`와
  현재 사용자 일치(또는 관리자)를 검사. 불일치 시 403.
- **위치**: `app/products.py`, `app/admin.py`.

### 5.5 권한 상승 (CWE-269)
- **조치**: 관리자 권한(`is_admin`)은 공개 가입 경로로 획득 불가. 앱 팩토리의
  통제된 부트스트랩(환경변수)으로만 최초 1회 생성. 관리자 전용 화면은 `admin_required`로 보호.
- **위치**: `app/__init__.py` `_bootstrap_admin`, `app/security.py`.

### 5.6 세션 고정 / 취약한 쿠키 (CWE-384, CWE-1004, CWE-614)
- **조치**: 로그인 시 세션 재발급(Flask-Login), 세션 쿠키에 `HttpOnly`·`SameSite=Lax`
  적용, HTTPS 환경에서 `Secure` 플래그. `session_protection="strong"`.
- **위치**: `config.py`, `app/extensions.py`.

### 5.7 무차별 대입 / 사용자 열거 (CWE-307, CWE-203)
- **조치**: 로그인/회원가입에 Flask-Limiter 속도 제한, 실패 누적 시 계정 일시 잠금.
  로그인 실패 메시지를 "아이디 또는 비밀번호가 올바르지 않습니다"로 통일하여 계정 존재 여부 비노출.
- **위치**: `app/auth.py`.

### 5.8 XSS (CWE-79)
- **조치**: Jinja2 자동 이스케이프를 신뢰하되, 소개글·상품설명·채팅 등 자유 입력은
  `bleach`로 태그를 제거하여 저장(심층 방어). 채팅 실시간 렌더링은 클라이언트에서
  `textContent`만 사용해 마크업이 실행되지 않도록 함.
- **위치**: `app/security.py` `sanitize_text`, `app/static/js/chat.js`.

### 5.9 SQL 인젝션 (CWE-89)
- **조치**: 문자열로 SQL을 조립하지 않고 SQLAlchemy ORM만 사용. 검색의 `LIKE` 절도
  파라미터로 바인딩. 구조적으로 인젝션 불가.
- **위치**: `app/models.py`, `app/products.py` `search`.

### 5.10 파일 업로드 취약점 (CWE-434, CWE-22)
- **조치**: 확장자 화이트리스트 + **매직바이트 검사**로 위장 파일 차단, 업로드 파일명은
  서버가 UUID로 생성(경로 조작·덮어쓰기 방지), 요청 본문 크기 3MB 상한.
- **위치**: `app/products.py` `_sniff_image_type`, `_save_image`, `config.py`.

### 5.11 송금의 경쟁 조건/무결성 (CWE-362)
- **조치**: 송금을 단일 트랜잭션으로 처리하고 송금자·수취자 행을 `with_for_update`로
  잠근 뒤 잔액을 재확인. 동시 송금으로 인한 잔액 음수(이중 지불)를 방지. 자기 송금·
  휴면 계정 송금·음수 금액을 차단.
- **위치**: `app/transfer.py`.

### 5.12 오픈 리다이렉트 (CWE-601)
- **조치**: 로그인 후 `next` 파라미터는 내부 경로(`/`로 시작, `//` 아님)만 허용.
- **위치**: `app/auth.py`.

### 5.13 정보 노출 / 디버그 (CWE-209, CWE-489)
- **조치**: 403/404/413/429/500 커스텀 오류 페이지로 스택트레이스 비노출,
  프로덕션 설정에서 `DEBUG=False`.
- **위치**: `app/__init__.py`, `config.py`.

### 5.14 보안 응답 헤더 부재 (CWE-693)
- **조치**: 모든 응답에 `Content-Security-Policy`, `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` 부여.
  CSP `script-src 'self'`를 위해 Socket.IO 클라이언트를 CDN이 아닌 로컬 정적파일로 번들.
- **위치**: `app/security.py` `apply_security_headers`.

### 5.15 WebSocket 인증/남용 (CWE-306)
- **조치**: 소켓 연결·메시지 핸들러에서 인증을 확인(미인증 소켓 거부), 메시지 정제·
  길이 제한·서버측 속도 제한 적용. 1:1 메시지는 두 당사자의 개인 룸에만 전송하여 도청 방지.
- **위치**: `app/chat.py`.

### 5.16 비밀번호 정책/변경 (CWE-521, CWE-620)
- **조치**: 최소 10자 및 대/소문자·숫자 포함 정책 강제, 비밀번호 변경 시 현재 비밀번호 확인.
- **위치**: `app/security.py`, `app/auth.py`.

---

## 6. 체크리스트 작성 및 테스트

### 6.1 보안 체크리스트
`docs/secure_coding_checklist.csv`에 25개 항목(요구사항 충족·기능 정상 동작·보안 통제
구현 여부)을 작성하고 각 항목의 구현 위치와 충족 여부를 표기하였다.

### 6.2 자동화 테스트
`tests/test_security.py`에 16개의 보안 중심 테스트를 작성하여 회귀를 방지한다.

- 비밀번호 해시 저장 및 약한 비밀번호 거부
- 인증 필요 페이지 리다이렉트, 보안 헤더 존재
- 타인 상품 수정·삭제 차단(IDOR), 관리자 라우트 권한 검사
- 송금 잔액 부족 거부·정상 송금·자기 송금 차단
- 소개글 XSS 정제, 신고 임계치 상품 차단·중복 신고 차단
- 위장 파일 업로드 거부·정상 이미지 업로드, 오픈 리다이렉트 차단

실행 결과: **16 passed**. (재현: `pytest -q`)

### 6.3 수동 테스트
회원가입 → 로그인 → 상품 등록/검색 → 채팅 → 충전/송금 → 신고/자동차단 →
관리자 관리의 전체 흐름을 수동으로 점검하여 정상 동작을 확인하였다.

### 6.4 실제 동작 화면
아래는 로컬 서버(`http://127.0.0.1:5000`)에서 실제로 동작하는 주요 화면이다.

![로그인 화면 — CSRF 토큰이 포함된 폼](screenshots/01_login.png)

![대시보드 — 등록된 상품이 이름·가격만 표시되고, 클릭 시 상세로 이동](screenshots/02_dashboard.png)

![상품 상세 — 판매자 본인에게만 수정·판매완료·삭제 버튼 노출(소유권 기반 접근제어)](screenshots/03_product_detail.png)

![지갑 — 잔액·충전·송금 및 거래 내역. 송금 시 잔액이 원자적으로 반영됨](screenshots/04_wallet.png)

![실시간 전체 채팅 — Socket.IO로 새로고침 없이 메시지가 즉시 표시됨](screenshots/05_chat.png)

![관리자 대시보드 — 관리자 계정만 접근 가능(일반 계정은 403), 사용자·상품·신고 통계](screenshots/06_admin.png)

---

## 7. 유지보수

- **구성의 외부화**: 비밀키·관리자 계정·임계치·잠금 정책을 환경변수로 분리하여
  코드 수정 없이 운영 조정이 가능하다.
- **로깅**: 회원가입·로그인 성공·비밀번호 변경·자동 제재·서버 오류를 로깅하여 사후 추적을 지원.
- **확장성**: 블루프린트 구조로 기능 추가 시 영향 범위를 국소화. 배포 시 gunicorn+eventlet
  권장 구성을 문서화.
- **개선 여지(향후)**: 이메일 인증, 2단계 인증, 신고 사유 분류·관리자 알림, 이미지
  스토리지 외부화(S3 등), 감사 로그 영속화.

---

## 8. 결론

기능 요구사항(F1–F9)을 모두 충족하면서, 개발 각 단계에서 발생하기 쉬운 보안 약점을
사전에 제거하였다. 특히 스타터 코드의 평문 비밀번호·하드코딩 비밀키·CSRF 미적용 등
핵심 약점을 수정하고, 송금의 경쟁 조건과 파일 업로드·XSS·IDOR 등 실무에서 빈번한
취약점을 통제하였다. 본 과제를 통해 "기능 구현 이후에 보안을 덧붙이는 것"이 아니라
"처음부터 안전하게 설계·구현하는" 시큐어 코딩의 방식을 실천하였다.

# Tiny Second-hand Shopping Platform (Secure Coding)

중고거래 플랫폼을 **시큐어 코딩** 관점에서 처음부터 안전하게 구현한 프로젝트입니다.
Flask + Flask-SocketIO + SQLite 스택으로, 과제의 최소 요구사항을 모두 만족하며
개발 전 과정에서 흔히 발생하는 보안 약점을 선제적으로 제거했습니다.

> 강의에서 제공한 스타터(`ugonfor/secure-coding`)와 동일한 기술 스택·conda 환경명(`secure_coding`)을
> 유지하되, 스타터에 존재하던 보안 약점(평문 비밀번호, 하드코딩된 SECRET_KEY, CSRF 미적용 등)을
> 모두 수정하고 누락 기능(송금·검색·관리자·1:1 채팅·신고 임계치 처리)을 새로 구현했습니다.
> 자세한 내용은 [`docs/REPORT.md`](docs/REPORT.md) 참고.

## 주요 기능 (요구사항 충족)

| 요구사항 | 구현 |
|---|---|
| 회원가입/로그인 | `/register`, `/login`, 세션 기반 인증(Flask-Login) |
| 상품 등록/조회/상세 | `/product/new`, `/dashboard`, `/product/<id>` |
| 내 상품 관리 | `/my/products` (수정·삭제·판매완료) |
| 사용자 프로필/마이페이지 | `/user/<id>`, `/mypage` (소개글·비밀번호 변경) |
| 실시간 전체 채팅 | `/chat` (Socket.IO 글로벌 룸) |
| 1:1 채팅 | `/chat/<user_id>` (개인 룸) |
| 유저 간 송금 | `/wallet` (충전·송금, 원자적 트랜잭션) |
| 상품 검색 | `/search?q=` |
| 신고 및 자동 차단 | `/report` (상품 N회→차단, 사용자 N회→휴면) |
| 관리자 페이지 | `/admin` (사용자·상품·신고 관리) |

## 화면 스크린샷

| 로그인 | 대시보드(상품 목록) |
|---|---|
| ![로그인](docs/screenshots/01_login.png) | ![대시보드](docs/screenshots/02_dashboard.png) |

| 상품 상세 (소유자 전용 버튼) | 지갑 · 송금 · 거래내역 |
|---|---|
| ![상품 상세](docs/screenshots/03_product_detail.png) | ![지갑](docs/screenshots/04_wallet.png) |

| 실시간 채팅 (Socket.IO) | 관리자 대시보드 |
|---|---|
| ![채팅](docs/screenshots/05_chat.png) | ![관리자](docs/screenshots/06_admin.png) |

> 스크린샷은 `python docs/capture_screenshots.py`(Playwright)로 로컬 서버를 캡처해 생성합니다.

## 환경 설정 및 실행 방법

### 방법 A. conda (강의 환경과 동일)

```bash
git clone https://github.com/yejunkim2000/secure-coding.git
cd secure-coding
conda env create -f environment.yml
conda activate secure_coding

# 환경 변수 설정
cp .env.example .env
# .env 파일을 열어 SECRET_KEY, ADMIN_PASSWORD 등을 채웁니다.
python -c "import secrets; print(secrets.token_hex(32))"   # SECRET_KEY 생성용

python run.py
# http://127.0.0.1:5000 접속
```

### 방법 B. venv + pip

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # 값 채우기
python run.py
```

### 외부 공개 (ngrok)

```bash
ngrok http 5000
# 발급된 https 주소로 접속. 이때 .env 에 SESSION_COOKIE_SECURE=true 권장.
```

### 관리자 계정

`.env`의 `ADMIN_USERNAME` / `ADMIN_PASSWORD`를 설정하면 **최초 1회 실행 시** 관리자 계정이 생성됩니다.
관리자 권한은 일반 회원가입으로는 절대 얻을 수 없습니다.

## 테스트

```bash
pytest -q
```

16개의 보안 중심 테스트(비밀번호 해시, IDOR 차단, CSRF, 송금 원자성, XSS 정제,
신고 임계치, 파일 업로드 검증, 오픈 리다이렉트 차단 등)를 포함합니다.

## 프로덕션 배포 참고

개발 서버 대신 gunicorn + eventlet 워커 사용을 권장합니다.

```bash
pip install eventlet
FLASK_ENV=production SECRET_KEY=<...> \
  gunicorn -k eventlet -w 1 -b 0.0.0.0:5000 run:app
```

## 디렉터리 구조

```
secure-coding/
├── run.py                 # 실행 진입점 (socketio.run)
├── config.py              # 환경별 설정 (비밀키 환경변수화)
├── requirements.txt / environment.yml
├── .env.example           # 환경변수 템플릿 (.env 는 커밋 금지)
├── app/
│   ├── __init__.py        # 애플리케이션 팩토리
│   ├── extensions.py      # db, login, csrf, socketio, limiter
│   ├── models.py          # User/Product/Report/Message/Transaction
│   ├── security.py        # 인가 데코레이터·정제·보안 헤더
│   ├── forms.py           # WTForms (CSRF + 서버측 검증)
│   ├── auth.py products.py transfer.py reports.py admin.py chat.py main.py
│   ├── templates/         # Jinja2 (자동 이스케이프)
│   └── static/            # css, js(socket.io 로컬 번들)
├── docs/
│   ├── REPORT.md                    # 개발 전 과정 보고서
│   └── secure_coding_checklist.csv  # 보안 점검 체크리스트
└── tests/                 # pytest 보안 테스트
```

## 라이선스

교육용 과제 제출물입니다.

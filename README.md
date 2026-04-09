# 분실물 보관 및 신청 센터

공용 서버 API와 SQLite 데이터베이스를 사용하는 학교용 분실물 관리 사이트입니다.
관리자 로그인, 신청자 내역 조회, 사진 업로드, 분실 신고 등록 기능을 포함합니다.
일반 사용자가 등록한 분실물은 관리자 승인 후에만 공개 목록에 나타납니다.

## 실행 방법

```bash
python3 server.py
```

기본 주소는 `http://127.0.0.1:8000` 입니다.

## 구조

- `server.py`: 정적 파일 제공, API 처리, SQLite 초기화
- `index.html`: 화면 구조
- `styles.css`: 사무적인 흰색 UI 스타일
- `app.js`: API 호출 기반 프런트엔드 로직
- `data/lost_found.db`: 실행 시 자동 생성되는 데이터베이스
- `data/uploads/`: 업로드된 이미지 저장 폴더

## API

- `GET /api/summary`
- `GET /api/locations`
- `GET /api/items`
- `GET /api/items/:id`
- `POST /api/items`
- `POST /api/items/:id/status`
- `PUT /api/items/:id`
- `DELETE /api/items/:id`
- `POST /api/claims`
- `POST /api/lost-reports`
- `POST /api/admin/login`
- `GET /api/admin/dashboard`

## 관리자 비밀번호

기본 관리자 비밀번호는 `admin1234` 입니다.
운영 시에는 반드시 Render 환경변수 `ADMIN_PASSWORD` 로 변경하세요.
예: `ADMIN_PASSWORD=학교에서 정한 관리자 비밀번호`

## 배포 메모

`render.yaml` 이 포함되어 있어서 Render 같은 Python 웹 서비스에 바로 올릴 수 있습니다.
배포 시에는 영구 저장을 위해 디스크 볼륨이나 외부 데이터베이스를 연결하는 편이 안전합니다.

## Render 배포

1. Render에서 `New +` -> `Blueprint` 선택
2. GitHub 저장소 `echtzeit1/1` 연결
3. `render.yaml` 을 그대로 사용해 배포
4. 배포 후 제공된 URL로 접속

주의:
- 현재 앱은 SQLite와 업로드 이미지 폴더를 함께 사용합니다.
- Render에서는 persistent disk를 붙여야 데이터와 사진이 유지됩니다.
- disk mount path 예시는 `/opt/render/project/src/data` 입니다.

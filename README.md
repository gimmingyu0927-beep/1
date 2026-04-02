# 분실물 보관 및 신청 센터

공용 서버 API와 SQLite 데이터베이스를 사용하는 학교용 분실물 관리 사이트입니다.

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

## API

- `GET /api/locations`
- `GET /api/items`
- `GET /api/items/:id`
- `POST /api/items`
- `PUT /api/items/:id`
- `DELETE /api/items/:id`
- `POST /api/claims`

## 배포 메모

`render.yaml` 이 포함되어 있어서 Render 같은 Python 웹 서비스에 바로 올릴 수 있습니다.
배포 시에는 영구 저장을 위해 디스크 볼륨이나 외부 데이터베이스를 연결하는 편이 안전합니다.

## Render 배포

1. Render에서 `New +` -> `Blueprint` 선택
2. GitHub 저장소 `echtzeit1/1` 연결
3. `render.yaml` 을 그대로 사용해 배포
4. 배포 후 제공된 URL로 접속

주의:
- 현재 앱은 SQLite를 사용합니다.
- Render 무료 플랜에서는 파일 저장소가 영구 보관되지 않을 수 있어서 데이터가 유지되지 않을 수 있습니다.
- 실제 운영용이면 persistent disk가 가능한 플랜이나 외부 DB로 바꾸는 편이 맞습니다.

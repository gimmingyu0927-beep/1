import json
import mimetypes
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from email.parser import BytesParser
from email.policy import default
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.environ.get("DB_PATH", str(DATA_DIR / "lost_found.db")))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin1234")
ADMIN_SESSION_TTL = timedelta(hours=12)
ADMIN_SESSIONS = {}
STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
LOCATION_OPTIONS = list(
    dict.fromkeys(
        [
            *[f"1학년 {index}반" for index in range(1, 11)],
            *[f"2학년 {index}반" for index in range(1, 11)],
            *[f"3학년 {index}반" for index in range(1, 11)],
            "1학년 교무실",
            "2학년 교무실",
            "3학년 교무실",
            "1층 홈베이스",
            "2층 홈베이스",
            "3층 홈베이스",
            "4층 홈베이스",
            "과학실",
            "과학 준비실",
            "1층 학생 화장실",
            "2층 학생 화장실",
            "3층 학생 화장실",
            "4층 학생 화장실",
            "시청각실",
            "특수학급 1",
            "특수학급 2",
            "1층 탈의실",
            "2층 탈의실",
            "3층 탈의실",
            "4층 탈의실",
            "1층 소인수 학습실",
            "2층 소인수 학습실",
            "3층 소인수 학습실",
            "4층 소인수 학습실",
            "계단",
            "중앙로비",
            "1학년 상담실",
            "2학년 상담실",
            "3학년 상담실",
            "교과 준비실",
            "다목적 교과실",
            "매점",
            "체육관",
            "급식실",
            "보건실",
        ]
    )
)
SAMPLE_ITEMS = [
    {
        "id": str(uuid.uuid4()),
        "name": "검은색 반지갑",
        "category": "지갑",
        "location": "2학년 4반",
        "found_date": "2026-03-30",
        "description": "가죽 재질, 내부에 교통카드 1장과 영수증이 있습니다.",
        "image_path": None,
    },
    {
        "id": str(uuid.uuid4()),
        "name": "무선 이어폰 케이스",
        "category": "전자기기",
        "location": "체육관",
        "found_date": "2026-03-29",
        "description": "흰색 케이스, 뚜껑 부분에 작은 스크래치가 있습니다.",
        "image_path": None,
    },
]
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
CONTENT_TYPE_EXTENSION_MAP = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
}
ITEM_STATUSES = {"pending", "approved", "rejected"}


def now_utc():
    return datetime.now(timezone.utc)


def iso_now():
    return now_utc().isoformat()


def normalize_item_status(value):
    status = str(value or "").strip().lower()
    if status not in ITEM_STATUSES:
        raise ValueError("허용되지 않는 분실물 상태입니다.")
    return status


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def ensure_column(connection, table_name, column_name, definition):
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table_name})")}
    if column_name not in columns:
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def init_db():
    DATA_DIR.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_db_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS items (
              id TEXT PRIMARY KEY,
              name TEXT NOT NULL,
              category TEXT NOT NULL,
              location TEXT NOT NULL,
              found_date TEXT NOT NULL,
              description TEXT NOT NULL,
              image_path TEXT,
              status TEXT NOT NULL DEFAULT 'pending',
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS claims (
              id TEXT PRIMARY KEY,
              item_id TEXT NOT NULL,
              claimer TEXT NOT NULL,
              contact TEXT NOT NULL,
              proof TEXT NOT NULL,
              message TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'pending',
              created_at TEXT NOT NULL,
              FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lost_reports (
              id TEXT PRIMARY KEY,
              item_name TEXT NOT NULL,
              student_name TEXT NOT NULL,
              student_id TEXT NOT NULL,
              location TEXT NOT NULL,
              lost_date TEXT NOT NULL,
              description TEXT NOT NULL,
              image_path TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_claims_item_id ON claims(item_id);
            """
        )

        ensure_column(connection, "items", "image_path", "TEXT")
        ensure_column(connection, "items", "status", "TEXT NOT NULL DEFAULT 'approved'")
        connection.execute(
            "UPDATE items SET status = 'approved' WHERE status IS NULL OR TRIM(status) = ''"
        )

        item_count = connection.execute("SELECT COUNT(*) AS count FROM items").fetchone()["count"]
        if item_count == 0:
            created_at = iso_now()
            connection.executemany(
                """
                INSERT INTO items (
                  id, name, category, location, found_date, description, image_path, status, created_at
                )
                VALUES (
                  :id, :name, :category, :location, :found_date, :description, :image_path, :status, :created_at
                )
                """,
                [{**item, "status": "approved", "created_at": created_at} for item in SAMPLE_ITEMS],
            )


def get_summary():
    with get_db_connection() as connection:
        status_counts = {
            row["status"]: row["count"]
            for row in connection.execute(
                """
                SELECT status, COUNT(*) AS count
                FROM items
                GROUP BY status
                """
            ).fetchall()
        }
        approved_item_count = status_counts.get("approved", 0)
        pending_item_count = status_counts.get("pending", 0)
        rejected_item_count = status_counts.get("rejected", 0)
        claim_count = connection.execute("SELECT COUNT(*) AS count FROM claims").fetchone()["count"]
        lost_report_count = connection.execute(
            "SELECT COUNT(*) AS count FROM lost_reports"
        ).fetchone()["count"]

    return {
        "itemCount": approved_item_count,
        "approvedItemCount": approved_item_count,
        "pendingItemCount": pending_item_count,
        "rejectedItemCount": rejected_item_count,
        "totalItemCount": approved_item_count + pending_item_count + rejected_item_count,
        "claimCount": claim_count,
        "lostReportCount": lost_report_count,
    }


def fetch_items(include_hidden=False, statuses=None):
    where_clauses = []
    parameters = []

    if statuses:
        normalized_statuses = [normalize_item_status(status) for status in statuses]
        placeholders = ", ".join("?" for _ in normalized_statuses)
        where_clauses.append(f"items.status IN ({placeholders})")
        parameters.extend(normalized_statuses)
    elif not include_hidden:
        where_clauses.append("items.status = 'approved'")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    with get_db_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.image_path,
              items.status,
              items.created_at,
              COUNT(claims.id) AS claim_count
            FROM items
            LEFT JOIN claims ON claims.item_id = items.id
            {where_sql}
            GROUP BY
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.image_path,
              items.status,
              items.created_at
            ORDER BY items.found_date DESC, items.created_at DESC
            """,
            parameters,
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_item(item_id, include_hidden=False):
    where_sql = "WHERE items.id = ?"
    parameters = [item_id]

    if not include_hidden:
        where_sql += " AND items.status = 'approved'"

    with get_db_connection() as connection:
        row = connection.execute(
            f"""
            SELECT
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.image_path,
              items.status,
              items.created_at,
              COUNT(claims.id) AS claim_count
            FROM items
            LEFT JOIN claims ON claims.item_id = items.id
            {where_sql}
            GROUP BY
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.image_path,
              items.status,
              items.created_at
            """,
            parameters,
        ).fetchone()
    return dict(row) if row else None


def fetch_claims():
    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT
              claims.id,
              claims.claimer,
              claims.contact,
              claims.proof,
              claims.message,
              claims.status,
              claims.created_at,
              items.name AS item_name
            FROM claims
            JOIN items ON items.id = claims.item_id
            ORDER BY claims.created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_lost_reports():
    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT
              id,
              item_name,
              student_name,
              student_id,
              location,
              lost_date,
              description,
              image_path,
              created_at
            FROM lost_reports
            ORDER BY created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def validate_image(file_data, required=False):
    if not file_data or not file_data.get("content"):
        if required:
            raise ValueError("이미지 파일을 업로드하세요.")
        return None

    filename = file_data.get("filename", "")
    extension = Path(filename).suffix.lower()
    content_type = file_data.get("content_type")

    if not extension:
        extension = CONTENT_TYPE_EXTENSION_MAP.get(content_type, "")

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("허용되지 않는 이미지 형식입니다.")

    if len(file_data["content"]) > 8 * 1024 * 1024:
        raise ValueError("이미지 크기는 8MB 이하만 가능합니다.")

    return extension


def save_uploaded_image(file_data):
    extension = validate_image(file_data, required=True)
    file_name = f"{uuid.uuid4()}{extension}"
    file_path = UPLOAD_DIR / file_name
    file_path.write_bytes(file_data["content"])
    return f"/uploads/{file_name}"


def delete_uploaded_image(image_path):
    if not image_path:
        return

    file_path = UPLOAD_DIR / Path(image_path).name
    if file_path.exists():
        file_path.unlink()


def validate_item(payload):
    required_fields = {
        "name": "물품명을 입력하세요.",
        "category": "카테고리를 입력하세요.",
        "location": "분실 위치를 선택하세요.",
        "date": "습득 날짜를 입력하세요.",
        "description": "상세 설명을 입력하세요.",
    }
    cleaned = {}

    for field, message in required_fields.items():
        value = str(payload.get(field, "")).strip()
        if not value:
            raise ValueError(message)
        cleaned[field] = value

    if cleaned["location"] not in LOCATION_OPTIONS:
        raise ValueError("허용되지 않은 위치입니다.")

    try:
        datetime.strptime(cleaned["date"], "%Y-%m-%d")
    except ValueError as error:
        raise ValueError("날짜 형식이 올바르지 않습니다.") from error

    return cleaned


def validate_claim(payload):
    required_fields = {
        "itemId": "신청할 물품을 선택하세요.",
        "claimer": "신청자 이름을 입력하세요.",
        "contact": "연락처를 입력하세요.",
        "proof": "본인 확인 정보를 입력하세요.",
        "message": "추가 메모를 입력하세요.",
    }
    cleaned = {}

    for field, message in required_fields.items():
        value = str(payload.get(field, "")).strip()
        if not value:
            raise ValueError(message)
        cleaned[field] = value

    return cleaned


def validate_lost_report(payload):
    required_fields = {
        "itemName": "잃어버린 물건명을 입력하세요.",
        "studentName": "이름을 입력하세요.",
        "studentId": "학번을 입력하세요.",
        "location": "잃어버린 위치를 선택하세요.",
        "lostDate": "분실 날짜를 입력하세요.",
        "description": "상세 설명을 입력하세요.",
    }
    cleaned = {}

    for field, message in required_fields.items():
        value = str(payload.get(field, "")).strip()
        if not value:
            raise ValueError(message)
        cleaned[field] = value

    if cleaned["location"] not in LOCATION_OPTIONS:
        raise ValueError("허용되지 않은 위치입니다.")

    try:
        datetime.strptime(cleaned["lostDate"], "%Y-%m-%d")
    except ValueError as error:
        raise ValueError("날짜 형식이 올바르지 않습니다.") from error

    return cleaned


def create_item(payload, image_file):
    image_path = None
    if image_file and image_file.get("content"):
        validate_image(image_file, required=False)
        image_path = save_uploaded_image(image_file)

    record = {
        "id": str(uuid.uuid4()),
        "name": payload["name"],
        "category": payload["category"],
        "location": payload["location"],
        "found_date": payload["date"],
        "description": payload["description"],
        "image_path": image_path,
        "status": "pending",
        "created_at": iso_now(),
    }

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO items (
              id, name, category, location, found_date, description, image_path, status, created_at
            )
            VALUES (
              :id, :name, :category, :location, :found_date, :description, :image_path, :status, :created_at
            )
            """,
            record,
        )

    return fetch_item(record["id"], include_hidden=True)


def update_item(item_id, payload, image_file):
    existing = fetch_item(item_id, include_hidden=True)
    if existing is None:
        raise ValueError("분실물을 찾을 수 없습니다.")

    image_path = existing["image_path"]
    if image_file and image_file.get("content"):
        validate_image(image_file, required=False)
        new_image_path = save_uploaded_image(image_file)
        delete_uploaded_image(image_path)
        image_path = new_image_path

    with get_db_connection() as connection:
        connection.execute(
            """
            UPDATE items
            SET name = ?,
                category = ?,
                location = ?,
                found_date = ?,
                description = ?,
                image_path = ?
            WHERE id = ?
            """,
            (
                payload["name"],
                payload["category"],
                payload["location"],
                payload["date"],
                payload["description"],
                image_path,
                item_id,
            ),
        )

    return fetch_item(item_id, include_hidden=True)


def update_item_status(item_id, status):
    normalized_status = normalize_item_status(status)
    existing = fetch_item(item_id, include_hidden=True)
    if existing is None:
        raise ValueError("분실물을 찾을 수 없습니다.")

    with get_db_connection() as connection:
        connection.execute(
            "UPDATE items SET status = ? WHERE id = ?",
            (normalized_status, item_id),
        )

    return fetch_item(item_id, include_hidden=True)


def delete_item(item_id):
    existing = fetch_item(item_id, include_hidden=True)
    if existing is None:
        raise ValueError("분실물을 찾을 수 없습니다.")

    with get_db_connection() as connection:
        connection.execute("DELETE FROM items WHERE id = ?", (item_id,))

    delete_uploaded_image(existing["image_path"])


def create_claim(payload):
    with get_db_connection() as connection:
        item_exists = connection.execute(
            "SELECT 1 FROM items WHERE id = ? AND status = 'approved'",
            (payload["itemId"],),
        ).fetchone()

        if item_exists is None:
            raise ValueError("존재하지 않는 분실물입니다.")

        connection.execute(
            """
            INSERT INTO claims (
              id, item_id, claimer, contact, proof, message, status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                str(uuid.uuid4()),
                payload["itemId"],
                payload["claimer"],
                payload["contact"],
                payload["proof"],
                payload["message"],
                iso_now(),
            ),
        )


def create_lost_report(payload, image_file):
    image_path = save_uploaded_image(image_file)

    record = {
        "id": str(uuid.uuid4()),
        "item_name": payload["itemName"],
        "student_name": payload["studentName"],
        "student_id": payload["studentId"],
        "location": payload["location"],
        "lost_date": payload["lostDate"],
        "description": payload["description"],
        "image_path": image_path,
        "created_at": iso_now(),
    }

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO lost_reports (
              id, item_name, student_name, student_id, location, lost_date, description,
              image_path, created_at
            )
            VALUES (
              :id, :item_name, :student_name, :student_id, :location, :lost_date, :description,
              :image_path, :created_at
            )
            """,
            record,
        )


def issue_admin_token():
    token = secrets.token_urlsafe(32)
    ADMIN_SESSIONS[token] = now_utc() + ADMIN_SESSION_TTL
    return token


def validate_admin_token(token):
    if not token:
        return False

    expires_at = ADMIN_SESSIONS.get(token)
    if expires_at is None:
        return False

    if expires_at <= now_utc():
        ADMIN_SESSIONS.pop(token, None)
        return False

    return True


class LostFoundHandler(BaseHTTPRequestHandler):
    server_version = "LostFoundServer/2.0"

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        segments = [segment for segment in path.split("/") if segment]

        if path == "/api/health":
            return self.send_json({"status": "ok"})
        if path == "/api/locations":
            return self.send_json({"locations": LOCATION_OPTIONS})
        if path == "/api/summary":
            return self.send_json({"summary": get_summary()})
        if path == "/api/items":
            return self.send_json({"items": fetch_items()})
        if len(segments) == 3 and segments[0] == "api" and segments[1] == "items":
            item = fetch_item(segments[2], include_hidden=validate_admin_token(self.get_admin_token()))
            if item is None:
                return self.send_json({"error": "분실물을 찾을 수 없습니다."}, status=HTTPStatus.NOT_FOUND)
            return self.send_json({"item": item})
        if path == "/api/admin/dashboard":
            if not self.require_admin():
                return
            return self.send_json(
                {
                    "summary": get_summary(),
                    "claims": fetch_claims(),
                    "lostReports": fetch_lost_reports(),
                    "reviewItems": fetch_items(include_hidden=True, statuses=("pending", "rejected")),
                }
            )

        return self.serve_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        segments = [segment for segment in path.split("/") if segment]

        try:
            if path == "/api/admin/login":
                payload = self.read_json()
                password = str(payload.get("password", "")).strip()
                if password != ADMIN_PASSWORD:
                    return self.send_json(
                        {"error": "관리자 비밀번호가 올바르지 않습니다."},
                        status=HTTPStatus.UNAUTHORIZED,
                    )
                return self.send_json({"token": issue_admin_token()})

            if path == "/api/items":
                payload, files = self.read_request_data()
                item = create_item(validate_item(payload), files.get("image"))
                return self.send_json({"item": item}, status=HTTPStatus.CREATED)

            if (
                len(segments) == 4
                and segments[0] == "api"
                and segments[1] == "items"
                and segments[3] == "status"
            ):
                if not self.require_admin():
                    return
                payload = self.read_json()
                item = update_item_status(segments[2], payload.get("status"))
                return self.send_json({"item": item})

            if path == "/api/claims":
                payload = self.read_json()
                create_claim(validate_claim(payload))
                return self.send_json({"message": "신청이 접수되었습니다."}, status=HTTPStatus.CREATED)

            if path == "/api/lost-reports":
                payload, files = self.read_request_data()
                create_lost_report(validate_lost_report(payload), files.get("image"))
                return self.send_json({"message": "분실 신고가 등록되었습니다."}, status=HTTPStatus.CREATED)

            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)
        except ValueError as error:
            return self.send_json({"error": str(error)}, status=HTTPStatus.BAD_REQUEST)
        except json.JSONDecodeError:
            return self.send_json({"error": "JSON 형식이 올바르지 않습니다."}, status=HTTPStatus.BAD_REQUEST)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        segments = [segment for segment in path.split("/") if segment]

        if len(segments) != 3 or segments[0] != "api" or segments[1] != "items":
            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)

        if not self.require_admin():
            return

        try:
            payload, files = self.read_request_data()
            item = update_item(segments[2], validate_item(payload), files.get("image"))
            return self.send_json({"item": item})
        except ValueError as error:
            status = HTTPStatus.NOT_FOUND if str(error) == "분실물을 찾을 수 없습니다." else HTTPStatus.BAD_REQUEST
            return self.send_json({"error": str(error)}, status=status)
        except json.JSONDecodeError:
            return self.send_json({"error": "JSON 형식이 올바르지 않습니다."}, status=HTTPStatus.BAD_REQUEST)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        segments = [segment for segment in path.split("/") if segment]

        if len(segments) != 3 or segments[0] != "api" or segments[1] != "items":
            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)

        if not self.require_admin():
            return

        try:
            delete_item(segments[2])
            return self.send_json({"message": "분실물이 제거되었습니다."})
        except ValueError as error:
            return self.send_json({"error": str(error)}, status=HTTPStatus.NOT_FOUND)

    def get_admin_token(self):
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header.split(" ", 1)[1].strip()
        return ""

    def require_admin(self):
        if validate_admin_token(self.get_admin_token()):
            return True

        self.send_json({"error": "관리자 인증이 필요합니다."}, status=HTTPStatus.UNAUTHORIZED)
        return False

    def read_json(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)
        if not raw_body:
            return {}
        return json.loads(raw_body.decode("utf-8"))

    def read_request_data(self):
        content_type = self.headers.get("Content-Type", "")

        if content_type.startswith("multipart/form-data"):
            return self.read_multipart_form()
        if content_type.startswith("application/json") or not content_type:
            return self.read_json(), {}

        raise ValueError("지원하지 않는 요청 형식입니다.")

    def read_multipart_form(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)
        header_bytes = (
            f"Content-Type: {self.headers.get('Content-Type')}\r\n"
            f"MIME-Version: 1.0\r\n\r\n"
        ).encode("utf-8")
        message = BytesParser(policy=default).parsebytes(header_bytes + raw_body)

        fields = {}
        files = {}

        if not message.is_multipart():
            return fields, files

        for part in message.iter_parts():
            if part.get_content_disposition() != "form-data":
                continue

            field_name = part.get_param("name", header="content-disposition")
            file_name = part.get_filename()
            payload = part.get_payload(decode=True) or b""

            if file_name:
                files[field_name] = {
                    "filename": file_name,
                    "content": payload,
                    "content_type": part.get_content_type(),
                }
            else:
                fields[field_name] = payload.decode(part.get_content_charset() or "utf-8").strip()

        return fields, files

    def serve_static(self, path):
        if path.startswith("/uploads/"):
            upload_path = UPLOAD_DIR / Path(path).name
            return self.serve_file(upload_path)

        file_name = STATIC_FILES.get(path)
        if file_name is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        return self.serve_file(BASE_DIR / file_name)

    def serve_file(self, file_path):
        if not file_path.exists():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        data = file_path.read_bytes()

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload, status=HTTPStatus.OK):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format_string, *args):
        return


def run():
    init_db()
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), LostFoundHandler)
    print(f"Serving on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()

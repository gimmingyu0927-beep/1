import json
import os
import sqlite3
import uuid
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("DB_PATH", str(DATA_DIR / "lost_found.db")))
STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
LOCATION_OPTIONS = [
    *[f"1학년 {index}반" for index in range(1, 11)],
    *[f"2학년 {index}반" for index in range(1, 11)],
    *[f"3학년 {index}반" for index in range(1, 11)],
    "다목적 교과실",
    "매점",
    "체육관",
    "급식실",
    "보건실",
]
SAMPLE_ITEMS = [
    {
        "id": str(uuid.uuid4()),
        "name": "검은색 반지갑",
        "category": "지갑",
        "location": "2학년 4반",
        "found_date": "2026-03-30",
        "description": "가죽 재질, 내부에 교통카드 1장과 영수증이 있습니다.",
    },
    {
        "id": str(uuid.uuid4()),
        "name": "무선 이어폰 케이스",
        "category": "전자기기",
        "location": "체육관",
        "found_date": "2026-03-29",
        "description": "흰색 케이스, 뚜껑 부분에 작은 스크래치가 있습니다.",
    },
]


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    DATA_DIR.mkdir(exist_ok=True)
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

            CREATE INDEX IF NOT EXISTS idx_claims_item_id ON claims(item_id);
            """
        )

        item_count = connection.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        if item_count == 0:
            now = datetime.utcnow().isoformat()
            connection.executemany(
                """
                INSERT INTO items (id, name, category, location, found_date, description, created_at)
                VALUES (:id, :name, :category, :location, :found_date, :description, :created_at)
                """,
                [{**item, "created_at": now} for item in SAMPLE_ITEMS],
            )


def fetch_items():
    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.created_at,
              COUNT(claims.id) AS claim_count
            FROM items
            LEFT JOIN claims ON claims.item_id = items.id
            GROUP BY items.id
            ORDER BY items.found_date DESC, items.created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_item(item_id):
    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
              items.id,
              items.name,
              items.category,
              items.location,
              items.found_date,
              items.description,
              items.created_at,
              COUNT(claims.id) AS claim_count
            FROM items
            LEFT JOIN claims ON claims.item_id = items.id
            WHERE items.id = ?
            GROUP BY items.id
            """,
            (item_id,),
        ).fetchone()
    return dict(row) if row else None


def create_item(payload):
    now = datetime.utcnow().isoformat()
    record = {
        "id": str(uuid.uuid4()),
        "name": payload["name"],
        "category": payload["category"],
        "location": payload["location"],
        "found_date": payload["date"],
        "description": payload["description"],
        "created_at": now,
    }

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO items (id, name, category, location, found_date, description, created_at)
            VALUES (:id, :name, :category, :location, :found_date, :description, :created_at)
            """,
            record,
        )

    return fetch_item(record["id"])


def create_claim(payload):
    now = datetime.utcnow().isoformat()
    record = {
        "id": str(uuid.uuid4()),
        "item_id": payload["itemId"],
        "claimer": payload["claimer"],
        "contact": payload["contact"],
        "proof": payload["proof"],
        "message": payload["message"],
        "status": "pending",
        "created_at": now,
    }

    with get_db_connection() as connection:
        item_exists = connection.execute(
            "SELECT 1 FROM items WHERE id = ?",
            (record["item_id"],),
        ).fetchone()
        if item_exists is None:
            raise ValueError("존재하지 않는 분실물입니다.")

        connection.execute(
            """
            INSERT INTO claims (id, item_id, claimer, contact, proof, message, status, created_at)
            VALUES (:id, :item_id, :claimer, :contact, :proof, :message, :status, :created_at)
            """,
            record,
        )


def update_item(item_id, payload):
    record = {
        "id": item_id,
        "name": payload["name"],
        "category": payload["category"],
        "location": payload["location"],
        "found_date": payload["date"],
        "description": payload["description"],
    }

    with get_db_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE items
            SET name = :name,
                category = :category,
                location = :location,
                found_date = :found_date,
                description = :description
            WHERE id = :id
            """,
            record,
        )
        if cursor.rowcount == 0:
            raise ValueError("분실물을 찾을 수 없습니다.")

    return fetch_item(item_id)


def delete_item(item_id):
    with get_db_connection() as connection:
        cursor = connection.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if cursor.rowcount == 0:
            raise ValueError("분실물을 찾을 수 없습니다.")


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


class LostFoundHandler(BaseHTTPRequestHandler):
    server_version = "LostFoundServer/1.0"

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            return self.send_json({"status": "ok"})
        if path == "/api/locations":
            return self.send_json({"locations": LOCATION_OPTIONS})
        if path == "/api/items":
            return self.send_json({"items": fetch_items()})
        if path.startswith("/api/items/"):
            item_id = path.rsplit("/", 1)[-1]
            item = fetch_item(item_id)
            if item is None:
                return self.send_json({"error": "분실물을 찾을 수 없습니다."}, status=HTTPStatus.NOT_FOUND)
            return self.send_json({"item": item})

        return self.serve_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            payload = self.read_json()
            if path == "/api/items":
                item = create_item(validate_item(payload))
                return self.send_json({"item": item}, status=HTTPStatus.CREATED)
            if path == "/api/claims":
                create_claim(validate_claim(payload))
                return self.send_json({"message": "신청이 접수되었습니다."}, status=HTTPStatus.CREATED)
            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)
        except ValueError as error:
            return self.send_json({"error": str(error)}, status=HTTPStatus.BAD_REQUEST)
        except json.JSONDecodeError:
            return self.send_json({"error": "JSON 형식이 올바르지 않습니다."}, status=HTTPStatus.BAD_REQUEST)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/items/"):
            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)

        item_id = path.rsplit("/", 1)[-1]
        try:
            payload = self.read_json()
            item = update_item(item_id, validate_item(payload))
            return self.send_json({"item": item})
        except ValueError as error:
            status = HTTPStatus.NOT_FOUND if str(error) == "분실물을 찾을 수 없습니다." else HTTPStatus.BAD_REQUEST
            return self.send_json({"error": str(error)}, status=status)
        except json.JSONDecodeError:
            return self.send_json({"error": "JSON 형식이 올바르지 않습니다."}, status=HTTPStatus.BAD_REQUEST)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/items/"):
            return self.send_json({"error": "지원하지 않는 요청입니다."}, status=HTTPStatus.NOT_FOUND)

        item_id = path.rsplit("/", 1)[-1]
        try:
            delete_item(item_id)
            return self.send_json({"message": "분실물이 제거되었습니다."})
        except ValueError as error:
            return self.send_json({"error": str(error)}, status=HTTPStatus.NOT_FOUND)

    def serve_static(self, path):
        file_name = STATIC_FILES.get(path)
        if file_name is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        file_path = BASE_DIR / file_name
        if not file_path.exists():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
        }[file_path.suffix]

        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)
        return json.loads(raw_body.decode("utf-8"))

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

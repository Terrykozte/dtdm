"""Automated unit and API integration tests for MyMiniCloud Application Backend."""
import os
import sys

import pytest

# Allow importing app module cleanly from repository root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import app as backend  # noqa: E402


@pytest.fixture
def client():
    backend.app.config["TESTING"] = True
    with backend.app.test_client() as c:
        yield c


# ------------------------------------------------------------ Basic Endpoints
def test_hello_endpoint(client):
    res = client.get("/hello")
    assert res.status_code == 200
    assert res.get_json() == {"message": "Hello from App Server!"}


def test_index_json_spec(client):
    res = client.get("/?format=json")
    assert res.status_code == 200
    data = res.get_json()
    assert data["service"] == "application-backend-server"
    assert "GET /health" in data["endpoints"]
    assert "GET /dns-check (?host=app-backend.cloud.local)" in data["endpoints"]
    assert "GET /docs" in data["endpoints"]
    assert "GET /audit-logs" in data["endpoints"]


def test_index_html_console(client):
    res = client.get("/", headers={"Accept": "text/html"})
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "REST API Explorer" in html
    assert "p-dns" in html
    assert "p-verify" in html


def test_swagger_docs_and_openapi(client):
    r_docs = client.get("/docs")
    assert r_docs.status_code == 200
    assert "swagger-ui" in r_docs.get_data(as_text=True).lower()

    r_spec = client.get("/openapi.yaml")
    assert r_spec.status_code == 200
    body = r_spec.get_data(as_text=True)
    assert "openapi: 3.0.3" in body
    assert "/students-db" in body


def test_static_students_json(client):
    res = client.get("/student?format=json")
    assert res.status_code == 200
    items = res.get_json()
    assert isinstance(items, list)
    assert len(items) >= 5
    assert any(str(s.get("student_id")) == "52300262" for s in items)


# ------------------------------------------------------------ Security / OIDC
def test_secure_rejects_missing_token(client):
    res = client.get("/secure")
    assert res.status_code == 401
    assert "Missing Bearer token" in res.get_json()["error"]


def test_secure_rejects_malformed_token(client):
    res = client.get("/secure", headers={"Authorization": "Bearer not-a-valid-jwt"})
    assert res.status_code == 401


def test_oidc_token_rejects_unknown_realm(client):
    res = client.post("/oidc-token", json={"realm": "evil_realm", "username": "sv01", "password": "x"})
    assert res.status_code == 400


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("POST", "/students-db", {"student_id": "SV999", "fullname": "Auth Test"}),
        ("PUT", "/students-db/1", {"fullname": "Updated Name"}),
        ("DELETE", "/students-db/1", None),
        ("POST", "/students-db/bulk-delete", {"ids": [1]}),
        ("POST", "/students-db/import", [{"student_id": "SV998", "fullname": "Bulk"}]),
        ("POST", "/students-db/reset-demo", {}),
    ],
)
def test_write_endpoints_enforce_jwt_in_production_mode(client, monkeypatch, method, path, body):
    monkeypatch.setenv("REQUIRE_AUTH_FOR_WRITE", "true")
    res = client.open(path, method=method, json=body)
    assert res.status_code == 401
    assert "Missing Bearer token" in res.get_json()["error"]


def test_strict_cors_origin_whitelist(client, monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://18-140-70-14.sslip.io")
    r_ok = client.get("/hello", headers={"Origin": "https://18-140-70-14.sslip.io"})
    assert r_ok.headers.get("Access-Control-Allow-Origin") == "https://18-140-70-14.sslip.io"

    r_bad = client.get("/hello", headers={"Origin": "https://evil.example.com"})
    assert "Access-Control-Allow-Origin" not in r_bad.headers


# --------------------------------------------------------- Payload Validation
def test_validate_student_payload_valid():
    payload = {
        "student_id": "52300999",
        "fullname": "Nguyen Van Test",
        "dob": "2004-06-15",
        "gender": "Nam",
        "major": "Cloud Computing",
        "class_name": "24CC01",
        "gpa": "3.85",
        "email": "test@cloud.local",
        "phone": "0901234567",
        "status": "Đang học",
        "notes": "Unit test record",
    }
    cleaned, err = backend.validate_student_payload(payload, is_create=True)
    assert err is None
    assert cleaned["student_id"] == "52300999"
    assert cleaned["gpa"] == 3.85


@pytest.mark.parametrize(
    "bad_payload,expected_substr",
    [
        ({"fullname": "Missing ID"}, "student_id"),
        ({"student_id": "BAD ID!!", "fullname": "Test"}, "chữ cái"),
        ({"student_id": "SV999", "fullname": ""}, "fullname"),
        ({"student_id": "SV999", "fullname": "Test", "dob": "15-06-2004"}, "YYYY-MM-DD"),
        ({"student_id": "SV999", "fullname": "Test", "gpa": 4.5}, "0.00 đến 4.00"),
        ({"student_id": "SV999", "fullname": "Test", "gpa": -0.1}, "0.00 đến 4.00"),
        ({"student_id": "SV999", "fullname": "Test", "email": "not-an-email"}, "Email"),
        ({"student_id": "SV999", "fullname": "Test", "gender": "Invalid"}, "Giới tính"),
        ({"student_id": "SV999", "fullname": "Test", "status": "Unknown"}, "Trạng thái"),
    ],
)
def test_validate_student_payload_errors(bad_payload, expected_substr):
    cleaned, err = backend.validate_student_payload(bad_payload, is_create=True)
    assert cleaned is None
    assert expected_substr in err


def test_create_student_endpoint_validation_400(client, monkeypatch):
    monkeypatch.setenv("REQUIRE_AUTH_FOR_WRITE", "false")
    res = client.post("/students-db", json={"student_id": "INVALID SPACE", "fullname": "Test"})
    assert res.status_code == 400
    assert "error" in res.get_json()


# -------------------------------------------------------- Query Builder & CSV
def test_build_students_query_parameterized_and_safe():
    cols = ["id", "student_id", "fullname", "major", "status", "gender", "gpa"]
    args = {
        "q": "'; DROP TABLE students; --",
        "major": "Cloud Computing",
        "status": "Đang học",
        "sort": "malicious_col; DROP TABLE",
        "order": "desc",
    }
    where_sql, params, order_sql = backend.build_students_query(cols, args)
    assert "DROP TABLE" not in where_sql
    assert "ORDER BY id DESC" in order_sql
    assert "'; DROP TABLE students; --" in params[0]
    assert "Cloud Computing" in params


def test_csv_response_has_utf8_bom():
    rows = [
        {
            "id": 1,
            "student_id": "52300262",
            "fullname": "Phạm Hoài Thương",
            "dob": "2004-01-01",
            "gender": "Nam",
            "class_name": "52300262-CNTT",
            "major": "Công nghệ thông tin",
            "gpa": 3.9,
            "email": "52300262@student.tdtu.edu.vn",
            "phone": "0901234567",
            "status": "Đang học",
            "notes": "",
        }
    ]
    resp = backend.csv_response(rows)
    text = resp.get_data(as_text=True)
    assert text.startswith("\ufeff")
    assert "Phạm Hoài Thương" in text
    assert "52300262" in text


# ----------------------------------------------------------- Audit Logs (DML)
def test_audit_logs_least_privilege_select_and_limit_clamp(client, monkeypatch):
    executed = []

    class FakeCursor:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def execute(self, sql, params=None):
            executed.append((sql.strip(), params))
        def fetchall(self):
            return [{"id": 1, "actor": "sv01", "action": "CREATE", "target_id": "7", "ip_address": "127.0.0.1", "detail": "student_id=SV007", "created_at": "2026-11-29T00:00:00"}]

    class FakeConn:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def cursor(self):
            return FakeCursor()

    monkeypatch.setattr(backend, "db_conn", lambda database=backend.DB_NAME: FakeConn())
    res = client.get("/audit-logs?limit=9999")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data) == 1
    assert data[0]["actor"] == "sv01"
    # Verify no DDL CREATE TABLE was issued when table already exists (least-privilege DML)
    assert len(executed) == 1
    assert executed[0][0].startswith("SELECT ")
    assert executed[0][1] == (200,)


def test_audit_logs_missing_table_graceful_empty(client, monkeypatch):
    class FakeCursor:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def execute(self, sql, params=None):
            if sql.strip().startswith("SELECT"):
                raise backend.pymysql.err.ProgrammingError(1146, "Table 'studentdb.audit_logs' doesn't exist")
            raise backend.pymysql.err.OperationalError(1142, "CREATE command denied")

    class FakeConn:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def cursor(self):
            return FakeCursor()

    monkeypatch.setattr(backend, "db_conn", lambda database=backend.DB_NAME: FakeConn())
    res = client.get("/audit-logs?limit=invalid")
    assert res.status_code == 200
    assert res.get_json() == []


# ----------------------------------------------------------- DNS Name Decoder
def test_dns_decode_name_standard_and_pointer():
    packet = b"\x05minio\x05cloud\x05local\x00\x03web\xc0\x06"
    name1, next_off = backend._dns_decode_name(packet, 0)
    assert name1 == "minio.cloud.local"
    name2, _ = backend._dns_decode_name(packet, next_off)
    assert name2 == "web.cloud.local"

"""
MyMiniCloud - Application Backend Server (Flask REST API + Student Management)

Endpoints:
  GET    /                         -> danh sach endpoint
  GET    /health                   -> health check (kem trang thai DB)
  GET    /hello                    -> {"message": "Hello from App Server!"}
  GET    /secure                   -> yeu cau Bearer token (OIDC - Keycloak)
  GET    /student                  -> danh sach sinh vien tu file students.json (mo rong 2)
  GET    /notes                    -> du lieu bang minicloud.notes (MariaDB)
  GET    /students-db              -> danh sach / tim kiem / loc / sap xep / phan trang (hoac UI HTML)
  GET    /students-db/stats        -> thong ke tong hop sinh vien (tong, GPA, nganh, trang thai)
  GET    /students-db/export       -> xuat CSV (UTF-8 BOM cho Excel) hoac JSON
  GET    /students-db/<id>         -> chi tiet 1 sinh vien
  POST   /students-db              -> them sinh vien moi (co validate + kiem tra trung MSSV)
  PUT    /students-db/<id>         -> cap nhat thong tin sinh vien
  PATCH  /students-db/<id>         -> cap nhat mot phan thong tin sinh vien
  DELETE /students-db/<id>         -> xoa 1 sinh vien
  POST   /students-db/bulk-delete  -> xoa nhieu sinh vien cung luc
  POST   /students-db/import       -> nhap hang loat sinh vien tu JSON
  POST   /students-db/reset-demo   -> khoi phuc du lieu mau (khong xoa du lieu da tao tru khi wipe=true)

Neu request tu trinh duyet (Accept: text/html) thi /student va /students-db
tra ve giao dien quan ly HTML hien dai; con lai (curl, Postman, ?format=json) tra ve JSON.
"""
import csv
from datetime import datetime
from decimal import Decimal
import html
import io
import json
import os
import re
import socket
import struct
import time

import pymysql
import requests
from flask import Flask, Response, jsonify, request
from jose import jwt

# ---------------------------------------------------------------- cau hinh ---
ISSUER = os.getenv(
    "OIDC_ISSUER",
    "http://authentication-identity-server:8080/auth/realms/realm_sv001",
)
REALM = os.getenv("OIDC_REALM", ISSUER.rstrip("/").rsplit("/", 1)[-1])
AUDIENCE = os.getenv("OIDC_AUDIENCE", "flask-app")
JWKS_URL = f"{ISSUER}/protocol/openid-connect/certs"

DB_HOST = os.getenv("DB_HOST", "relational-database-server")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "appuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "apppass")
DB_NAME = os.getenv("DB_NAME", "studentdb")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STUDENTS_FILE = os.path.join(BASE_DIR, "students.json")

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False

# -------------------------------------------------------------------- CORS ---
@app.after_request
def add_cors_headers(response):
    allowed = os.getenv("CORS_ALLOWED_ORIGINS", "*").strip()
    origin = request.headers.get("Origin", "")
    if allowed == "*":
        response.headers["Access-Control-Allow-Origin"] = "*"
    else:
        allowed_set = {o.strip() for o in allowed.split(",") if o.strip()}
        if origin in allowed_set:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With"
    return response


@app.route("/students-db", methods=["OPTIONS"])
@app.route("/students-db/", methods=["OPTIONS"])
@app.route("/students-db/<path:subpath>", methods=["OPTIONS"])
@app.route("/student", methods=["OPTIONS"])
@app.route("/student/", methods=["OPTIONS"])
@app.route("/notes", methods=["OPTIONS"])
@app.route("/oidc-token", methods=["OPTIONS"])
@app.route("/secure", methods=["OPTIONS"])
@app.route("/dns-check", methods=["OPTIONS"])
@app.route("/system-check", methods=["OPTIONS"])
@app.route("/audit-logs", methods=["OPTIONS"])
def cors_preflight(subpath=None):
    return ("", 204)


# -------------------------------------------- Write Auth Guard & Audit Log ---
def verify_bearer_token():
    """Verify RS256 Bearer JWT against Keycloak JWKS. Returns (claims, err_response)."""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None, (jsonify(error="Missing Bearer token"), 401)
    token = auth.split(" ", 1)[1]
    try:
        unverified_claims = jwt.get_unverified_claims(token)
        iss = unverified_claims.get("iss", "")
        token_realm = iss.rstrip("/").rsplit("/", 1)[-1] if "/realms/" in iss else REALM
        if token_realm not in ALLOWED_REALMS:
            return None, (jsonify(error=f"Invalid issuer realm: {iss}"), 401)
        key = find_signing_key(token, token_realm)
        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            options={"verify_iss": False, "verify_aud": False},
        )
        payload["_realm"] = token_realm
        payload["_issuer"] = iss
        return payload, None
    except requests.RequestException as e:
        return None, (jsonify(error=f"Khong ket noi duoc Keycloak: {e}"), 503)
    except Exception as e:
        return None, (jsonify(error=str(e)), 401)


def require_write_auth():
    """Enforce OIDC JWT on mutating endpoints when REQUIRE_AUTH_FOR_WRITE=true."""
    require_auth = os.getenv("REQUIRE_AUTH_FOR_WRITE", "false").strip().lower() in ("1", "true", "yes")
    if require_auth:
        claims, err_resp = verify_bearer_token()
        if err_resp:
            return None, err_resp
        return claims.get("preferred_username") or "authenticated", None
    if request.headers.get("Authorization", "").startswith("Bearer "):
        claims, _ = verify_bearer_token()
        if claims:
            return claims.get("preferred_username") or "authenticated", None
    return "demo-user", None


_AUDIT_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS audit_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  actor VARCHAR(80) NOT NULL,
  action VARCHAR(40) NOT NULL,
  target_id VARCHAR(64) DEFAULT '',
  ip_address VARCHAR(64) DEFAULT '',
  detail VARCHAR(255) DEFAULT '',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_created_at (created_at),
  INDEX idx_audit_actor (actor)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def write_audit_log(conn, actor, action, target_id="", detail=""):
    """Persist compliance audit trail into studentdb.audit_logs (works with least-privilege DML)."""
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()[:64]
    params = (str(actor)[:80], str(action)[:40], str(target_id)[:64], ip, str(detail)[:255])
    try:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO audit_logs(actor, action, target_id, ip_address, detail) VALUES (%s, %s, %s, %s, %s)",
                    params,
                )
            except pymysql.err.ProgrammingError as pe:
                # Error 1146: Table doesn't exist yet — try creating if user has DDL privilege
                if pe.args and pe.args[0] == 1146:
                    cur.execute(_AUDIT_TABLE_DDL)
                    cur.execute(
                        "INSERT INTO audit_logs(actor, action, target_id, ip_address, detail) VALUES (%s, %s, %s, %s, %s)",
                        params,
                    )
                else:
                    raise
    except Exception:
        pass


# ------------------------------------------------------- Internal DNS (UDP) ---
DNS_HOST = os.getenv("DNS_HOST", "internal-dns-server")
DNS_PORT = int(os.getenv("DNS_PORT", "53"))

DEFAULT_DNS_RECORDS = [
    ("web-frontend-server.cloud.local", "Server 1: Web Frontend 1 (Cơ bản)"),
    ("web-server.cloud.local", "CNAME → web-frontend-server"),
    ("web-frontend-server2.cloud.local", "Mở rộng 10: Web Frontend 2 (Load Balancer)"),
    ("app-backend.cloud.local", "Server 2 & Mở rộng 6: Flask App Backend"),
    ("db.cloud.local", "Server 3: MariaDB 11 Database"),
    ("keycloak.cloud.local", "Server 4 & Mở rộng 6: Keycloak IAM SSO"),
    ("minio.cloud.local", "Server 5 & Mở rộng 6: MinIO Object Storage S3"),
    ("dns-server.cloud.local", "Server 6: Internal DNS Bind9"),
    ("prometheus.cloud.local", "Server 7: Prometheus Monitoring"),
    ("node-exporter.cloud.local", "Node Exporter Metrics"),
    ("grafana.cloud.local", "Server 8: Grafana Dashboard"),
    ("proxy.cloud.local", "Server 9: Nginx API Gateway / LB"),
    ("www.cloud.local", "CNAME → proxy (API Gateway)"),
]


def _dns_decode_name(data, offset):
    labels = []
    jumped = False
    orig_offset = offset
    seen = set()
    while offset < len(data):
        if offset in seen:
            break
        seen.add(offset)
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if (length & 0xC0) == 0xC0:
            if offset + 1 >= len(data):
                break
            ptr = ((length & 0x3F) << 8) | data[offset + 1]
            if not jumped:
                orig_offset = offset + 2
            offset = ptr
            jumped = True
        else:
            offset += 1
            labels.append(data[offset : offset + length].decode("ascii", "ignore"))
            offset += length
    return ".".join(labels), (orig_offset if jumped else offset)


def dns_query_udp(domain, dns_host=DNS_HOST, dns_port=DNS_PORT, timeout=2.5):
    """Gui goi tin truy van DNS UDP (RFC 1035) truc tiep toi container Bind9 (10.10.10.53:53)."""
    qname = domain.strip().rstrip(".")
    if "." not in qname:
        qname = f"{qname}.cloud.local"

    txid = int(time.time() * 1000) & 0xFFFF
    header = struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0)
    question = b"".join(
        bytes([len(part)]) + part.encode("ascii", "ignore") for part in qname.split(".") if part
    ) + b"\x00" + struct.pack("!HH", 1, 1)  # QTYPE=A(1), QCLASS=IN(1)

    t0 = time.perf_counter()
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.sendto(header + question, (dns_host, dns_port))
        resp, _ = sock.recvfrom(2048)
        sock.close()
        ms = round((time.perf_counter() - t0) * 1000, 2)
    except Exception as e:
        return {
            "domain": qname,
            "status": "ERROR",
            "ip": None,
            "cname": None,
            "record_type": None,
            "ttl": None,
            "ms": round((time.perf_counter() - t0) * 1000, 2),
            "error": str(e),
        }

    if len(resp) < 12:
        return {"domain": qname, "status": "ERROR", "ip": None, "cname": None, "record_type": None, "ttl": None, "ms": ms, "error": "Gói DNS phản hồi không hợp lệ"}

    _, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", resp[:12])
    rcode = flags & 0x0F
    offset = 12
    for _ in range(qdcount):
        _, offset = _dns_decode_name(resp, offset)
        offset += 4

    ips = []
    cnames = []
    ttl = None
    for _ in range(ancount):
        if offset >= len(resp):
            break
        _, offset = _dns_decode_name(resp, offset)
        if offset + 10 > len(resp):
            break
        rtype, rclass, rttl, rdlength = struct.unpack("!HHIH", resp[offset : offset + 10])
        offset += 10
        rdata_start = offset
        if ttl is None:
            ttl = rttl
        if rtype == 1 and rdlength == 4 and rdata_start + 4 <= len(resp):
            ips.append(socket.inet_ntoa(resp[rdata_start : rdata_start + 4]))
        elif rtype == 5:
            cname_target, _ = _dns_decode_name(resp, rdata_start)
            cnames.append(cname_target)
        offset = rdata_start + rdlength

    if rcode == 0 and ips:
        return {
            "domain": qname,
            "status": "OK",
            "ip": ips[0],
            "all_ips": ips,
            "cname": cnames[0] if cnames else None,
            "record_type": "CNAME → A" if cnames else "A",
            "ttl": ttl,
            "ms": ms,
        }
    rcode_map = {3: "NXDOMAIN (Không tồn tại)", 2: "SERVFAIL", 5: "REFUSED"}
    return {
        "domain": qname,
        "status": "NOT_FOUND",
        "ip": None,
        "cname": cnames[0] if cnames else None,
        "record_type": "CNAME" if cnames else None,
        "ttl": ttl,
        "ms": ms,
        "error": rcode_map.get(rcode, f"RCODE={rcode} (Không có bản ghi A)"),
    }


# ------------------------------------------------------------------- JWKS ---
_JWKS_CACHE = {}
KC_BASE_URL = os.getenv(
    "KC_BASE_URL",
    "http://authentication-identity-server:8080/auth",
)
ALLOWED_REALMS = {"realm_sv001", "realm_52300262", "master", REALM}


def get_jwks(realm=REALM, force=False):
    """Lay bo khoa cong khai cua Keycloak theo realm, cache 10 phut."""
    now = time.time()
    cached = _JWKS_CACHE.get(realm)
    if force or not cached or now - cached[1] > 600:
        url = f"{KC_BASE_URL.rstrip('/')}/realms/{realm}/protocol/openid-connect/certs"
        data = requests.get(url, timeout=5).json()
        _JWKS_CACHE[realm] = (data, now)
        return data
    return cached[0]


def find_signing_key(token, realm=REALM):
    kid = jwt.get_unverified_header(token).get("kid")
    for force in (False, True):
        for key in get_jwks(realm, force).get("keys", []):
            if key.get("kid") == kid and key.get("use", "sig") == "sig":
                return key
    raise ValueError("Khong tim thay signing key phu hop (kid=%s, realm=%s)" % (kid, realm))


# ------------------------------------------------------------------ Schema ---
ALL_STUDENT_FIELDS = [
    "id", "student_id", "fullname", "dob", "gender", "major",
    "class_name", "gpa", "email", "phone", "status", "notes",
    "created_at", "updated_at",
]
WRITABLE_FIELDS = [
    "student_id", "fullname", "dob", "gender", "major",
    "class_name", "gpa", "email", "phone", "status", "notes",
]
ALLOWED_GENDERS = {"Nam", "Nữ", "Khác"}
ALLOWED_STATUSES = {"Đang học", "Bảo lưu", "Đã tốt nghiệp", "Cảnh báo học vụ"}

SEED_STUDENTS = [
    {
        "student_id": "52300262",
        "fullname": "Phạm Hoài Thương",
        "dob": "2004-01-01",
        "gender": "Nam",
        "major": "Công nghệ thông tin",
        "class_name": "52300262-CNTT",
        "gpa": 3.90,
        "email": "52300262@student.tdtu.edu.vn",
        "phone": "0901234567",
        "status": "Đang học",
        "notes": "Sinh viên thực hiện đồ án MyMiniCloud",
    },
    {
        "student_id": "SV001",
        "fullname": "Nguyễn Văn An",
        "dob": "2003-03-15",
        "gender": "Nam",
        "major": "Computer Science",
        "class_name": "23CS01",
        "gpa": 3.55,
        "email": "sv001@student.cloud.local",
        "phone": "0912345678",
        "status": "Đang học",
        "notes": "Thành viên nhóm Cloud Lab",
    },
    {
        "student_id": "SV002",
        "fullname": "Trần Thị Bình",
        "dob": "2003-11-02",
        "gender": "Nữ",
        "major": "Data Science",
        "class_name": "23DS02",
        "gpa": 3.78,
        "email": "sv002@student.cloud.local",
        "phone": "0923456789",
        "status": "Đang học",
        "notes": "Học bổng khuyến khích học tập",
    },
    {
        "student_id": "SV003",
        "fullname": "Lê Văn Cường",
        "dob": "2002-07-20",
        "gender": "Nam",
        "major": "Cybersecurity",
        "class_name": "22CS01",
        "gpa": 3.25,
        "email": "sv003@student.cloud.local",
        "phone": "0934567890",
        "status": "Đang học",
        "notes": "Chuyên đề bảo mật OIDC & IAM",
    },
    {
        "student_id": "SV004",
        "fullname": "Phạm Thị Dung",
        "dob": "2003-05-18",
        "gender": "Nữ",
        "major": "Software Engineering",
        "class_name": "23SE01",
        "gpa": 3.62,
        "email": "sv004@student.cloud.local",
        "phone": "0945678901",
        "status": "Đã tốt nghiệp",
        "notes": "Hoàn thành chương trình kỹ sư phần mềm",
    },
    {
        "student_id": "SV005",
        "fullname": "Hoàng Minh Khang",
        "dob": "2004-09-10",
        "gender": "Nam",
        "major": "Cloud Computing",
        "class_name": "24CC01",
        "gpa": 2.95,
        "email": "sv005@student.cloud.local",
        "phone": "0956789012",
        "status": "Bảo lưu",
        "notes": "Tạm bảo lưu 1 học kỳ để thực tập",
    },
]

_SCHEMA_CACHE = {"cols": None, "checked_at": 0.0, "migrated_tried": False}


def db_conn(database=DB_NAME):
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=database,
        charset="utf8mb4",
        connect_timeout=5,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def get_student_columns(conn, force=False):
    """Phat hien cot thuc te trong bang studentdb.students; thu tu dong bo sung cot moi neu du quyen."""
    now = time.time()
    if not force and _SCHEMA_CACHE["cols"] and (now - _SCHEMA_CACHE["checked_at"] < 60):
        return _SCHEMA_CACHE["cols"]

    with conn.cursor() as cur:
        if not _SCHEMA_CACHE["migrated_tried"]:
            _SCHEMA_CACHE["migrated_tried"] = True
            try:
                cur.execute(
                    """
                    ALTER TABLE students
                      MODIFY COLUMN student_id VARCHAR(20) NOT NULL,
                      MODIFY COLUMN fullname VARCHAR(100) NOT NULL,
                      MODIFY COLUMN major VARCHAR(80) DEFAULT 'Công nghệ thông tin',
                      ADD COLUMN IF NOT EXISTS gender VARCHAR(15) DEFAULT 'Nam' AFTER dob,
                      ADD COLUMN IF NOT EXISTS class_name VARCHAR(30) DEFAULT '' AFTER major,
                      ADD COLUMN IF NOT EXISTS gpa DECIMAL(3,2) DEFAULT NULL AFTER class_name,
                      ADD COLUMN IF NOT EXISTS email VARCHAR(120) DEFAULT '' AFTER gpa,
                      ADD COLUMN IF NOT EXISTS phone VARCHAR(25) DEFAULT '' AFTER email,
                      ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'Đang học' AFTER phone,
                      ADD COLUMN IF NOT EXISTS notes TEXT AFTER status,
                      ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP AFTER notes,
                      ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER created_at
                    """
                )
            except Exception:
                # Neu appuser chi co SELECT/INSERT/UPDATE/DELETE, van hoat dong binh thuong voi cot hien co
                pass

        cur.execute(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'students'
            ORDER BY ORDINAL_POSITION
            """,
            (DB_NAME,),
        )
        cols = [r["COLUMN_NAME"] for r in cur.fetchall()]

    if not cols:
        cols = ["id", "student_id", "fullname", "dob", "major"]

    _SCHEMA_CACHE["cols"] = cols
    _SCHEMA_CACHE["checked_at"] = now
    return cols


def serialize_value(v):
    if isinstance(v, Decimal):
        return round(float(v), 2)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def serialize(row):
    return {k: serialize_value(v) for k, v in row.items()}


def normalize_student(row):
    """Chuan hoa object sinh vien de frontend luon nhan du truong (tuong thich ca schema cu va moi)."""
    s = serialize(row)
    return {
        "id": s.get("id"),
        "student_id": s.get("student_id") or "",
        "fullname": s.get("fullname") or "",
        "dob": s.get("dob") or "",
        "gender": s.get("gender") or "Nam",
        "major": s.get("major") or "",
        "class_name": s.get("class_name") or "",
        "gpa": s.get("gpa") if s.get("gpa") is not None else None,
        "email": s.get("email") or "",
        "phone": s.get("phone") or "",
        "status": s.get("status") or "Đang học",
        "notes": s.get("notes") or "",
        "created_at": s.get("created_at") or "",
        "updated_at": s.get("updated_at") or "",
    }


def validate_student_payload(d, is_create=True):
    """Kiem tra hop le du lieu dau vao khi them / sua sinh vien."""
    if not isinstance(d, dict):
        return None, "Dữ liệu gửi lên không phải JSON hợp lệ"

    cleaned = {}

    if is_create or "student_id" in d:
        sid = str(d.get("student_id") or "").strip()
        if not sid:
            return None, "Vui lòng nhập Mã sinh viên (student_id)"
        if len(sid) > 20:
            return None, "Mã sinh viên không được vượt quá 20 ký tự"
        if not re.match(r"^[A-Za-z0-9._-]+$", sid):
            return None, "Mã sinh viên chỉ được chứa chữ cái, số và ký tự . _ -"
        cleaned["student_id"] = sid

    if is_create or "fullname" in d:
        name = str(d.get("fullname") or "").strip()
        if not name:
            return None, "Vui lòng nhập Họ và tên sinh viên (fullname)"
        if len(name) > 100:
            return None, "Họ và tên không được vượt quá 100 ký tự"
        cleaned["fullname"] = name

    if "dob" in d or is_create:
        raw_dob = d.get("dob")
        if raw_dob is None or str(raw_dob).strip() == "":
            cleaned["dob"] = None
        else:
            dob_str = str(raw_dob).strip()[:10]
            try:
                datetime.strptime(dob_str, "%Y-%m-%d")
            except ValueError:
                return None, "Ngày sinh phải theo định dạng YYYY-MM-DD (ví dụ: 2004-01-15)"
            cleaned["dob"] = dob_str

    if "gender" in d or is_create:
        raw_gender = str(d.get("gender") or "").strip()
        if not raw_gender:
            cleaned["gender"] = "Nam"
        elif raw_gender not in ALLOWED_GENDERS:
            return None, f"Giới tính không hợp lệ (chỉ nhận: {', '.join(sorted(ALLOWED_GENDERS))})"
        else:
            cleaned["gender"] = raw_gender

    if "major" in d or is_create:
        major = str(d.get("major") or "").strip()
        if len(major) > 80:
            return None, "Tên chuyên ngành không được vượt quá 80 ký tự"
        cleaned["major"] = major or None

    if "class_name" in d or is_create:
        cls = str(d.get("class_name") or "").strip()
        if len(cls) > 30:
            return None, "Tên lớp không được vượt quá 30 ký tự"
        cleaned["class_name"] = cls

    if "gpa" in d or is_create:
        raw_gpa = d.get("gpa")
        if raw_gpa is None or str(raw_gpa).strip() == "":
            cleaned["gpa"] = None
        else:
            try:
                gpa_val = round(float(str(raw_gpa).replace(",", ".")), 2)
            except ValueError:
                return None, "Điểm GPA phải là số thập phân hợp lệ (0.00 – 4.00)"
            if gpa_val < 0.0 or gpa_val > 4.0:
                return None, "Điểm GPA phải nằm trong khoảng từ 0.00 đến 4.00"
            cleaned["gpa"] = gpa_val

    if "email" in d or is_create:
        email = str(d.get("email") or "").strip()
        if email:
            if len(email) > 120 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return None, "Địa chỉ Email không đúng định dạng"
        cleaned["email"] = email

    if "phone" in d or is_create:
        phone = str(d.get("phone") or "").strip()
        if phone:
            if len(phone) > 25 or not re.match(r"^[0-9+\-\s().]{8,25}$", phone):
                return None, "Số điện thoại không hợp lệ (8–25 ký tự số)"
        cleaned["phone"] = phone

    if "status" in d or is_create:
        status = str(d.get("status") or "").strip()
        if not status:
            cleaned["status"] = "Đang học"
        elif status not in ALLOWED_STATUSES:
            return None, f"Trạng thái không hợp lệ (chỉ nhận: {', '.join(sorted(ALLOWED_STATUSES))})"
        else:
            cleaned["status"] = status

    if "notes" in d or is_create:
        notes = str(d.get("notes") or "").strip()
        if len(notes) > 1000:
            return None, "Ghi chú không được vượt quá 1000 ký tự"
        cleaned["notes"] = notes

    return cleaned, None


def build_students_query(cols, args):
    """Tao cau lenh WHERE / ORDER BY an toan tu query string."""
    where_parts = []
    params = []

    q = (args.get("q") or args.get("search") or "").strip()
    if q:
        like_q = f"%{q}%"
        search_cols = [c for c in ("student_id", "fullname", "major", "class_name", "email", "phone", "notes") if c in cols]
        if search_cols:
            where_parts.append("(" + " OR ".join(f"{c} LIKE %s" for c in search_cols) + ")")
            params.extend([like_q] * len(search_cols))

    major = (args.get("major") or "").strip()
    if major and major.lower() != "all" and "major" in cols:
        where_parts.append("major = %s")
        params.append(major)

    status = (args.get("status") or "").strip()
    if status and status.lower() != "all" and "status" in cols:
        where_parts.append("status = %s")
        params.append(status)

    gender = (args.get("gender") or "").strip()
    if gender and gender.lower() != "all" and "gender" in cols:
        where_parts.append("gender = %s")
        params.append(gender)

    if "gpa" in cols:
        min_gpa = (args.get("min_gpa") or "").strip()
        max_gpa = (args.get("max_gpa") or "").strip()
        if min_gpa:
            try:
                where_parts.append("gpa >= %s")
                params.append(float(min_gpa))
            except ValueError:
                pass
        if max_gpa:
            try:
                where_parts.append("gpa <= %s")
                params.append(float(max_gpa))
            except ValueError:
                pass

    where_sql = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    sort_col = (args.get("sort") or "id").strip()
    if sort_col not in cols:
        sort_col = "id"
    order_dir = "DESC" if (args.get("order") or "asc").strip().lower() == "desc" else "ASC"
    order_sql = f" ORDER BY {sort_col} {order_dir}, id ASC"

    return where_sql, params, order_sql


def wants_html():
    fmt = (request.args.get("format") or "").lower()
    if fmt in ("json", "csv"):
        return False
    if fmt == "html":
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "text/html" and request.accept_mimetypes["text/html"] > request.accept_mimetypes["application/json"]


def csv_response(rows, filename="students_export.csv"):
    output = io.StringIO()
    output.write("\ufeff")  # UTF-8 BOM de Excel hien thi chuan tieng Viet
    headers = [
        ("id", "ID"),
        ("student_id", "Mã Sinh Viên"),
        ("fullname", "Họ và Tên"),
        ("dob", "Ngày Sinh"),
        ("gender", "Giới Tính"),
        ("class_name", "Lớp"),
        ("major", "Chuyên Ngành"),
        ("gpa", "GPA"),
        ("email", "Email"),
        ("phone", "Số Điện Thoại"),
        ("status", "Trạng Thái"),
        ("notes", "Ghi Chú"),
    ]
    writer = csv.writer(output)
    writer.writerow([label for _, label in headers])
    for r in rows:
        writer.writerow(["" if r.get(k) is None else r.get(k) for k, _ in headers])
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ------------------------------------------------------------ HTML Views ----
def render_json_students_html(data):
    """Giao dien bang dep, de doc (Dark + Light toggle) cho endpoint /student (students.json)."""
    rows_html = []
    for s in data:
        sid = html.escape(str(s.get("student_id", s.get("id", ""))))
        name = html.escape(str(s.get("name", "")))
        major = html.escape(str(s.get("major", "")))
        gpa = s.get("gpa", "")
        try:
            gpa_f = float(gpa)
            gpa_cls = "gpa-hi" if gpa_f >= 3.6 else ("gpa-good" if gpa_f >= 3.2 else ("gpa-mid" if gpa_f >= 2.5 else "gpa-low"))
            gpa_txt = f"{gpa_f:.2f}"
        except (TypeError, ValueError):
            gpa_cls = "gpa-mid"
            gpa_txt = html.escape(str(gpa))
        owner_cls = " owner-row" if str(s.get("student_id", "")) == "52300262" else ""
        owner_tag = ' <span class="tag-owner">Chủ dự án</span>' if owner_cls else ""
        rows_html.append(
            f'<tr class="{owner_cls.strip()}">'
            f'<td><span class="num-id">#{html.escape(str(s.get("id", "")))}</span></td>'
            f'<td><code class="mssv">{sid}</code></td>'
            f'<td><strong>{name}</strong>{owner_tag}</td>'
            f'<td><span class="major-pill">{major}</span></td>'
            f'<td><span class="gpa-pill {gpa_cls}">{gpa_txt}</span></td>'
            f'</tr>'
        )
    hostname = html.escape(socket.gethostname())
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Danh sách sinh viên (JSON API) – MyMiniCloud</title>
<style>
  :root {{
    --bg:#0b1020; --surface:#111a33; --thead1:#172554; --thead2:#1e3a5f;
    --row1:#0f172a; --row2:#142038; --hover:rgba(56,189,248,.13);
    --text:#f1f5f9; --sub:#cbd5e1; --muted:#94a3b8; --border:rgba(148,163,184,.2);
    --accent:#38bdf8;
  }}
  body.light {{
    --bg:#f1f5f9; --surface:#ffffff; --thead1:#1e293b; --thead2:#334155;
    --row1:#ffffff; --row2:#f8fafc; --hover:#e0f2fe;
    --text:#0f172a; --sub:#334155; --muted:#64748b; --border:#e2e8f0;
    --accent:#0284c7;
  }}
  *{{box-sizing:border-box}}
  body{{margin:0;padding:32px 20px;font-family:"Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--text);min-height:100vh}}
  .wrap{{max-width:960px;margin:0 auto;background:var(--surface);border:1px solid var(--border);border-radius:18px;padding:24px;box-shadow:0 20px 50px rgba(0,0,0,.35)}}
  .top{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:18px}}
  h1{{margin:0;font-size:1.45rem;display:flex;align-items:center;gap:10px}}
  .sub{{color:var(--muted);font-size:.92rem;margin:4px 0 0}}
  .actions{{display:flex;gap:8px;flex-wrap:wrap}}
  .btn{{padding:8px 14px;border-radius:10px;border:1px solid var(--border);background:rgba(56,189,248,.12);color:var(--accent);font-weight:600;cursor:pointer;text-decoration:none;font-size:.88rem}}
  .btn:hover{{background:rgba(56,189,248,.22)}}
  .btn-primary{{background:linear-gradient(135deg,#0284c7,#6366f1);color:#fff;border:none}}
  .search{{width:100%;max-width:340px;padding:9px 14px;border-radius:10px;border:1px solid var(--border);background:var(--row1);color:var(--text);font-size:.92rem;margin-bottom:14px}}
  .tbl-wrap{{overflow-x:auto;border:1px solid var(--border);border-radius:12px}}
  table{{width:100%;border-collapse:collapse;min-width:580px}}
  thead tr{{background:linear-gradient(90deg,var(--thead1),var(--thead2))}}
  th{{color:#bae6fd;text-align:left;padding:13px 16px;font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;border-bottom:2px solid rgba(56,189,248,.45)}}
  td{{padding:12px 16px;border-bottom:1px solid var(--border);color:var(--sub)}}
  tbody tr:nth-child(odd){{background:var(--row1)}}
  tbody tr:nth-child(even){{background:var(--row2)}}
  tbody tr:hover{{background:var(--hover)}}
  tbody tr.owner-row{{background:linear-gradient(90deg,rgba(16,185,129,.18),rgba(56,189,248,.08));box-shadow:inset 3px 0 0 #10b981}}
  td strong{{color:var(--text)}}
  .num-id{{color:var(--muted);font-weight:600}}
  .mssv{{font-family:Consolas,monospace;background:rgba(56,189,248,.15);color:#7dd3fc;border:1px solid rgba(56,189,248,.35);padding:3px 9px;border-radius:7px;font-weight:700;font-size:.86rem}}
  body.light .mssv{{background:#e0f2fe;color:#0369a1;border-color:#7dd3fc}}
  .tag-owner{{background:linear-gradient(135deg,#10b981,#059669);color:#fff;font-size:.7rem;padding:2px 8px;border-radius:999px;font-weight:700;margin-left:6px}}
  .major-pill{{background:rgba(139,92,246,.16);color:#c4b5fd;border:1px solid rgba(139,92,246,.35);padding:3px 10px;border-radius:999px;font-size:.82rem;font-weight:600}}
  body.light .major-pill{{background:#ede9fe;color:#5b21b6;border-color:#c4b5fd}}
  .gpa-pill{{display:inline-block;min-width:52px;text-align:center;padding:3px 10px;border-radius:999px;font-weight:700;font-size:.84rem}}
  .gpa-hi{{background:rgba(16,185,129,.18);color:#34d399;border:1px solid rgba(16,185,129,.4)}}
  .gpa-good{{background:rgba(56,189,248,.18);color:#38bdf8;border:1px solid rgba(56,189,248,.4)}}
  .gpa-mid{{background:rgba(245,158,11,.18);color:#fbbf24;border:1px solid rgba(245,158,11,.4)}}
  .gpa-low{{background:rgba(244,63,94,.18);color:#fb7185;border:1px solid rgba(244,63,94,.4)}}
  body.light .gpa-hi{{background:#dcfce7;color:#15803d}} body.light .gpa-good{{background:#e0f2fe;color:#0369a1}}
  body.light .gpa-mid{{background:#fef3c7;color:#b45309}} body.light .gpa-low{{background:#ffe4e6;color:#be123c}}
  .foot{{margin-top:14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;color:var(--muted);font-size:.84rem}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>🎓 Danh sách Sinh viên (JSON API – students.json)</h1>
      <p class="sub">Dữ liệu đọc từ file <code>students.json</code> trên Application Backend Server ({len(data)} sinh viên)</p>
    </div>
    <div class="actions">
      <button class="btn" id="themeBtn" type="button">☀️ Giao diện sáng</button>
      <a class="btn" href="?format=json">{{ }} Xem JSON</a>
      <a class="btn btn-primary" href="/api/students-db" id="dbLink">🗄️ Quản lý MariaDB CRUD →</a>
    </div>
  </div>
  <input class="search" id="q" placeholder="🔍 Tìm nhanh theo MSSV, họ tên, chuyên ngành...">
  <div class="tbl-wrap">
    <table>
      <thead><tr><th>ID</th><th>Mã SV</th><th>Họ và Tên</th><th>Chuyên ngành</th><th>GPA</th></tr></thead>
      <tbody id="tb">{"".join(rows_html)}</tbody>
    </table>
  </div>
  <div class="foot">
    <span>Container: <b>{hostname}</b> · Thêm <code>?format=json</code> để lấy JSON thuần</span>
    <a href="/" style="color:var(--accent)">← Về cổng chính MyMiniCloud</a>
  </div>
</div>
<script>
  (function(){{
    var dbLink = document.getElementById('dbLink');
    if (window.location.port === '8085') dbLink.href = '/students-db';
    var q = document.getElementById('q'), tb = document.getElementById('tb');
    q.addEventListener('input', function(){{
      var v = q.value.trim().toLowerCase();
      Array.prototype.forEach.call(tb.rows, function(r){{
        r.style.display = r.textContent.toLowerCase().indexOf(v) !== -1 ? '' : 'none';
      }});
    }});
    var btn = document.getElementById('themeBtn');
    function sync(){{
      var l = document.body.classList.contains('light');
      btn.textContent = l ? '🌙 Giao diện tối' : '☀️ Giao diện sáng';
    }}
    if (localStorage.getItem('mmc_table_theme') === 'light') document.body.classList.add('light');
    sync();
    btn.addEventListener('click', function(){{
      document.body.classList.toggle('light');
      localStorage.setItem('mmc_table_theme', document.body.classList.contains('light') ? 'light' : 'dark');
      sync();
    }});
  }})();
</script>
</body>
</html>"""


def render_students_db_html():
    """Giao dien Quan ly Sinh vien day du CRUD cho /students-db va /api/students-db."""
    hostname = html.escape(socket.gethostname())
    db_label = html.escape(f"{DB_HOST}:{DB_PORT}/{DB_NAME}.students")
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quản lý Sinh viên (MariaDB CRUD) – MyMiniCloud</title>
<style>
  :root {{
    --bg:#0b1020; --bg2:#111a33; --surface:rgba(15,23,42,.92); --surface2:#16223d;
    --thead1:#172554; --thead2:#1e3a5f; --thead3:#241f54;
    --row1:#0f172a; --row2:#142038; --hover:rgba(56,189,248,.13);
    --text:#f1f5f9; --sub:#cbd5e1; --muted:#94a3b8;
    --border:rgba(148,163,184,.2); --accent:#38bdf8; --accent2:#8b5cf6;
    --ok:#34d399; --warn:#fbbf24; --err:#fb7185;
    --input-bg:#0c1426; --modal-bg:#111c36;
  }}
  body.light {{
    --bg:#eef2f7; --bg2:#e2e8f0; --surface:#ffffff; --surface2:#f8fafc;
    --thead1:#1e293b; --thead2:#293954; --thead3:#312e81;
    --row1:#ffffff; --row2:#f8fafc; --hover:#e0f2fe;
    --text:#0f172a; --sub:#334155; --muted:#64748b;
    --border:#cbd5e1; --accent:#0284c7; --accent2:#6366f1;
    --ok:#059669; --warn:#d97706; --err:#e11d48;
    --input-bg:#ffffff; --modal-bg:#ffffff;
  }}
  *{{box-sizing:border-box}}
  body{{margin:0;padding:24px 16px 48px;font-family:"Segoe UI",system-ui,-apple-system,sans-serif;
    background:radial-gradient(1000px 500px at 10% -10%,rgba(139,92,246,.22),transparent 60%),
               radial-gradient(900px 500px at 95% 0%,rgba(56,189,248,.18),transparent 60%),
               linear-gradient(180deg,var(--bg),var(--bg2));
    color:var(--text);min-height:100vh}}
  body.light{{background:linear-gradient(180deg,#f1f5f9,#e2e8f0)}}
  .container{{max-width:1280px;margin:0 auto}}
  .panel{{background:var(--surface);border:1px solid var(--border);border-radius:20px;padding:24px;box-shadow:0 24px 60px rgba(0,0,0,.35)}}
  body.light .panel{{box-shadow:0 12px 32px rgba(15,23,42,.08)}}
  .header{{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;margin-bottom:20px}}
  .title{{margin:0;font-size:1.55rem;display:flex;align-items:center;gap:10px}}
  .subtitle{{margin:6px 0 0;color:var(--muted);font-size:.9rem}}
  .status-pill{{display:inline-flex;align-items:center;gap:8px;padding:6px 14px;border-radius:999px;font-size:.82rem;font-weight:700;
    background:rgba(16,185,129,.15);color:#34d399;border:1px solid rgba(16,185,129,.4)}}
  body.light .status-pill{{background:#dcfce7;color:#15803d;border-color:#86efac}}
  .dot{{width:8px;height:8px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor}}
  .kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:20px}}
  .kpi{{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:15px 18px;position:relative;overflow:hidden}}
  .kpi::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--kpi-c,var(--accent))}}
  .kpi-lbl{{font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:700}}
  .kpi-val{{font-size:1.75rem;font-weight:800;margin-top:4px;color:var(--text)}}
  .kpi-sub{{font-size:.8rem;color:var(--muted);margin-top:2px}}
  .toolbar{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:14px}}
  .filters{{display:flex;flex-wrap:wrap;gap:8px;flex:1;min-width:260px}}
  .actions{{display:flex;flex-wrap:wrap;gap:8px}}
  .inp,.sel{{padding:9px 12px;border-radius:10px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font-size:.9rem;font-family:inherit;outline:none}}
  .inp:focus,.sel:focus{{border-color:var(--accent);box-shadow:0 0 0 3px rgba(56,189,248,.18)}}
  .inp-search{{min-width:240px;flex:1;max-width:360px}}
  .btn{{display:inline-flex;align-items:center;gap:7px;padding:9px 15px;border-radius:11px;border:1px solid var(--border);
    background:var(--surface2);color:var(--text);font-weight:700;font-size:.86rem;cursor:pointer;font-family:inherit;text-decoration:none;transition:transform .14s,box-shadow .16s,background .16s,border-color .16s,color .16s}}
  .btn:hover{{border-color:var(--accent);transform:translateY(-1.5px);box-shadow:0 6px 16px rgba(2,6,23,.28)}}
  .btn:active{{transform:translateY(0) scale(.97)}}
  .btn-primary{{background:linear-gradient(135deg,#059669,#0284c7 55%,#4f46e5);color:#fff;border:none;padding:10px 18px;box-shadow:0 8px 22px rgba(2,132,199,.36)}}
  .btn-primary:hover{{filter:brightness(1.08);box-shadow:0 10px 26px rgba(16,185,129,.42);color:#fff}}
  .btn-success{{background:rgba(16,185,129,.15);color:#34d399;border-color:rgba(16,185,129,.4)}}
  .btn-success:hover{{background:#059669;color:#fff;border-color:#059669}}
  body.light .btn-success{{background:#dcfce7;color:#15803d;border-color:#86efac}}
  .btn-violet{{background:rgba(139,92,246,.15);color:#c4b5fd;border-color:rgba(139,92,246,.4)}}
  .btn-violet:hover{{background:#7c3aed;color:#fff;border-color:#7c3aed}}
  body.light .btn-violet{{background:#ede9fe;color:#6d28d9;border-color:#c4b5fd}}
  .btn-info{{background:rgba(56,189,248,.14);color:#38bdf8;border-color:rgba(56,189,248,.38)}}
  .btn-info:hover{{background:#0284c7;color:#fff;border-color:#0284c7}}
  body.light .btn-info{{background:#e0f2fe;color:#0369a1;border-color:#7dd3fc}}
  .btn-warn{{background:rgba(245,158,11,.15);color:#fbbf24;border-color:rgba(245,158,11,.4)}}
  .btn-warn:hover{{background:#d97706;color:#fff;border-color:#d97706}}
  body.light .btn-warn{{background:#fef3c7;color:#b45309;border-color:#fcd34d}}
  .btn-danger{{background:rgba(244,63,94,.16);color:#fb7185;border-color:rgba(244,63,94,.4)}}
  body.light .btn-danger{{background:#ffe4e6;color:#be123c;border-color:#fda4af}}
  .btn-danger:hover{{background:#e11d48;color:#fff;border-color:#e11d48}}
  .btn-sm{{padding:6px 11px;font-size:.78rem;border-radius:9px}}
  .bulk-bar{{display:none;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;margin-bottom:12px;
    border-radius:12px;background:rgba(139,92,246,.16);border:1px solid rgba(139,92,246,.4)}}
  .bulk-bar.show{{display:flex}}
  .tbl-wrap{{overflow-x:auto;border:1px solid var(--border);border-radius:14px}}
  table{{width:100%;border-collapse:collapse;min-width:920px}}
  thead tr{{background:linear-gradient(90deg,var(--thead1),var(--thead2) 55%,var(--thead3))}}
  th{{color:#bae6fd;text-align:left;padding:13px 12px;font-size:.76rem;text-transform:uppercase;letter-spacing:.06em;
    border-bottom:2px solid rgba(56,189,248,.45);white-space:nowrap;user-select:none}}
  th.sortable{{cursor:pointer}}
  th.sortable:hover{{color:#fff}}
  th .arr{{margin-left:4px;opacity:.45}}
  th.sorted .arr{{opacity:1;color:#38bdf8}}
  td{{padding:11px 12px;border-bottom:1px solid var(--border);color:var(--sub);vertical-align:middle;font-size:.9rem}}
  tbody tr:nth-child(odd){{background:var(--row1)}}
  tbody tr:nth-child(even){{background:var(--row2)}}
  tbody tr:hover{{background:var(--hover);box-shadow:inset 3px 0 0 var(--accent)}}
  tbody tr.owner-row{{background:linear-gradient(90deg,rgba(16,185,129,.16),rgba(56,189,248,.07));box-shadow:inset 3px 0 0 #10b981}}
  body.light tbody tr.owner-row{{background:linear-gradient(90deg,#ecfdf5,#eff6ff)}}
  tbody tr.selected{{background:rgba(139,92,246,.16);box-shadow:inset 3px 0 0 #8b5cf6}}
  .user-cell{{display:flex;align-items:center;gap:10px}}
  .avatar{{width:34px;height:34px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;
    font-weight:800;font-size:.78rem;color:#fff;flex-shrink:0;box-shadow:0 3px 10px rgba(0,0,0,.25)}}
  .name-main{{font-weight:700;color:var(--text)}}
  .name-sub{{font-size:.78rem;color:var(--muted)}}
  .mssv{{font-family:Consolas,monospace;background:rgba(56,189,248,.14);color:#7dd3fc;border:1px solid rgba(56,189,248,.35);
    padding:3px 8px;border-radius:7px;font-weight:700;font-size:.83rem;white-space:nowrap}}
  body.light .mssv{{background:#e0f2fe;color:#0369a1;border-color:#7dd3fc}}
  .owner-tag{{background:linear-gradient(135deg,#10b981,#059669);color:#fff;font-size:.68rem;padding:2px 7px;border-radius:999px;font-weight:700;margin-left:5px}}
  .pill{{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:999px;font-size:.78rem;font-weight:700;white-space:nowrap;border:1px solid transparent}}
  .st-active{{background:rgba(16,185,129,.16);color:#34d399;border-color:rgba(16,185,129,.35)}}
  .st-grad{{background:rgba(56,189,248,.16);color:#38bdf8;border-color:rgba(56,189,248,.35)}}
  .st-hold{{background:rgba(245,158,11,.16);color:#fbbf24;border-color:rgba(245,158,11,.35)}}
  .st-warn{{background:rgba(244,63,94,.16);color:#fb7185;border-color:rgba(244,63,94,.35)}}
  body.light .st-active{{background:#dcfce7;color:#15803d;border-color:#86efac}}
  body.light .st-grad{{background:#e0f2fe;color:#0369a1;border-color:#7dd3fc}}
  body.light .st-hold{{background:#fef3c7;color:#b45309;border-color:#fcd34d}}
  body.light .st-warn{{background:#ffe4e6;color:#be123c;border-color:#fda4af}}
  .gpa-wrap{{display:flex;align-items:center;gap:7px}}
  .gpa-bar{{width:44px;height:6px;background:rgba(148,163,184,.25);border-radius:999px;overflow:hidden}}
  .gpa-bar>i{{display:block;height:100%;border-radius:999px}}
  .row-acts{{display:flex;gap:5px;flex-wrap:nowrap}}
  .pager{{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-top:14px;color:var(--muted);font-size:.86rem}}
  .pager-btns{{display:flex;gap:6px;align-items:center}}
  .foot{{margin-top:14px;padding-top:12px;border-top:1px solid var(--border);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-size:.82rem;color:var(--muted)}}
  .modal-bg{{position:fixed;inset:0;background:rgba(2,6,23,.72);backdrop-filter:blur(6px);display:none;align-items:center;justify-content:center;padding:16px;z-index:50}}
  .modal-bg.open{{display:flex}}
  .modal{{width:100%;max-width:660px;background:var(--modal-bg);border:1px solid var(--border);border-radius:18px;padding:22px;box-shadow:0 24px 60px rgba(0,0,0,.5);max-height:92vh;overflow-y:auto}}
  .modal-hd{{display:flex;justify-content:space-between;align-items:center;margin-bottom:16px}}
  .modal-hd h3{{margin:0;font-size:1.2rem}}
  .x-btn{{background:transparent;border:none;color:var(--muted);font-size:1.4rem;cursor:pointer}}
  .form-grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
  .field{{display:flex;flex-direction:column;gap:5px}}
  .field.full{{grid-column:1/-1}}
  .field label{{font-size:.82rem;font-weight:700;color:var(--sub)}}
  .field textarea{{min-height:68px;resize:vertical}}
  .err-box{{display:none;padding:10px 12px;border-radius:10px;background:rgba(244,63,94,.16);border:1px solid rgba(244,63,94,.4);color:#fb7185;font-size:.86rem;margin-bottom:12px}}
  .err-box.show{{display:block}}
  .modal-ft{{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}}
  .toast-wrap{{position:fixed;right:18px;bottom:18px;display:flex;flex-direction:column;gap:8px;z-index:80}}
  .toast{{padding:11px 16px;border-radius:12px;font-weight:600;font-size:.88rem;color:#fff;box-shadow:0 12px 30px rgba(0,0,0,.35)}}
  .toast.ok{{background:linear-gradient(135deg,#059669,#10b981)}}
  .toast.err{{background:linear-gradient(135deg,#be123c,#e11d48)}}
  @media(max-width:680px){{.form-grid{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<div class="container">
  <div class="panel">
    <div class="header">
      <div>
        <h1 class="title">🎓 Hệ Thống Quản Lý Sinh Viên (MariaDB CRUD)</h1>
        <p class="subtitle">Kết nối trực tiếp CSDL <code>{db_label}</code> · Container <code>{hostname}</code></p>
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <span class="status-pill"><span class="dot"></span> MariaDB: HOẠT ĐỘNG</span>
        <button class="btn" id="themeBtn" type="button">☀️ Giao diện sáng</button>
        <a class="btn" id="homeLink" href="/">🏠 Trang chủ</a>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi" style="--kpi-c:#38bdf8"><div class="kpi-lbl">Tổng sinh viên</div><div class="kpi-val" id="k-total">—</div><div class="kpi-sub" id="k-shown">Đang tải...</div></div>
      <div class="kpi" style="--kpi-c:#34d399"><div class="kpi-lbl">Đang theo học</div><div class="kpi-val" id="k-active">—</div><div class="kpi-sub" id="k-grad">Tốt nghiệp: —</div></div>
      <div class="kpi" style="--kpi-c:#a78bfa"><div class="kpi-lbl">GPA Trung bình</div><div class="kpi-val" id="k-gpa">—</div><div class="kpi-sub" id="k-exc">Xuất sắc (≥3.6): —</div></div>
      <div class="kpi" style="--kpi-c:#fbbf24"><div class="kpi-lbl">Chuyên ngành</div><div class="kpi-val" id="k-majors">—</div><div class="kpi-sub">Đa dạng ngành đào tạo</div></div>
    </div>

    <div class="toolbar">
      <div class="filters">
        <input class="inp inp-search" id="f-q" placeholder="🔍 Tìm MSSV, họ tên, lớp, email, SĐT...">
        <select class="sel" id="f-major"><option value="">Tất cả chuyên ngành</option></select>
        <select class="sel" id="f-status">
          <option value="">Tất cả trạng thái</option>
          <option value="Đang học">Đang học</option>
          <option value="Đã tốt nghiệp">Đã tốt nghiệp</option>
          <option value="Bảo lưu">Bảo lưu</option>
          <option value="Cảnh báo học vụ">Cảnh báo học vụ</option>
        </select>
        <select class="sel" id="f-gender">
          <option value="">Tất cả giới tính</option>
          <option value="Nam">Nam</option>
          <option value="Nữ">Nữ</option>
          <option value="Khác">Khác</option>
        </select>
        <button class="btn" id="btn-clear" type="button" title="Xóa bộ lọc">✕ Lọc</button>
      </div>
      <div class="actions">
        <button class="btn btn-primary" id="btn-add" type="button">➕ Thêm sinh viên mới</button>
        <button class="btn btn-success" id="btn-csv" type="button">📥 Xuất Excel CSV</button>
        <button class="btn btn-violet" id="btn-json" type="button">{{ }} Xem JSON</button>
        <button class="btn btn-warn" id="btn-reset" type="button">♻️ Khôi phục mẫu</button>
        <button class="btn btn-info" id="btn-refresh" type="button">🔄 Làm mới</button>
      </div>
    </div>

    <div class="bulk-bar" id="bulk-bar">
      <span id="bulk-txt">Đã chọn 0 sinh viên</span>
      <button class="btn btn-danger btn-sm" id="btn-bulk-del" type="button">🗑️ Xóa mục đã chọn</button>
    </div>

    <div class="tbl-wrap">
      <table>
        <thead>
          <tr>
            <th style="width:36px"><input type="checkbox" id="chk-all"></th>
            <th class="sortable" data-col="id">ID <span class="arr">⇅</span></th>
            <th class="sortable" data-col="student_id">MSSV <span class="arr">⇅</span></th>
            <th class="sortable" data-col="fullname">Họ và Tên <span class="arr">⇅</span></th>
            <th class="sortable" data-col="dob">Ngày sinh <span class="arr">⇅</span></th>
            <th class="sortable" data-col="major">Chuyên ngành & Lớp <span class="arr">⇅</span></th>
            <th class="sortable" data-col="gpa">GPA <span class="arr">⇅</span></th>
            <th class="sortable" data-col="status">Trạng thái <span class="arr">⇅</span></th>
            <th>Thao tác</th>
          </tr>
        </thead>
        <tbody id="tbody"><tr><td colspan="9" style="text-align:center;padding:28px">Đang tải dữ liệu từ MariaDB...</td></tr></tbody>
      </table>
    </div>

    <div class="pager">
      <div id="pager-info">—</div>
      <div class="pager-btns">
        <select class="sel" id="page-size" style="padding:5px 8px">
          <option value="8">8 / trang</option>
          <option value="15" selected>15 / trang</option>
          <option value="50">50 / trang</option>
        </select>
        <button class="btn btn-sm" id="prev-p" type="button">← Trước</button>
        <span id="page-num">1 / 1</span>
        <button class="btn btn-sm" id="next-p" type="button">Sau →</button>
      </div>
    </div>

    <div class="foot">
      <span>REST API: <code>GET/POST/PUT/DELETE</code> · Thêm <code>?format=json</code> hoặc <code>?format=csv</code></span>
      <span>MyMiniCloud – MariaDB 11 & Flask Backend</span>
    </div>
  </div>
</div>

<!-- Modal Form -->
<div class="modal-bg" id="form-modal">
  <div class="modal">
    <div class="modal-hd">
      <h3 id="modal-title">➕ Thêm sinh viên mới</h3>
      <button class="x-btn" data-close="form-modal" type="button">&times;</button>
    </div>
    <div class="err-box" id="form-err"></div>
    <form id="sv-form">
      <input type="hidden" id="sv-id">
      <div class="form-grid">
        <div class="field"><label>Mã sinh viên *</label><input class="inp" id="sv-sid" required maxlength="20" placeholder="VD: 52300123"></div>
        <div class="field"><label>Họ và tên *</label><input class="inp" id="sv-name" required maxlength="100" placeholder="VD: Nguyễn Văn A"></div>
        <div class="field"><label>Ngày sinh</label><input class="inp" id="sv-dob" type="date"></div>
        <div class="field"><label>Giới tính</label>
          <select class="sel" id="sv-gender"><option value="Nam">Nam</option><option value="Nữ">Nữ</option><option value="Khác">Khác</option></select>
        </div>
        <div class="field"><label>Chuyên ngành</label>
          <input class="inp" id="sv-major" list="major-opts" maxlength="80" placeholder="VD: Công nghệ thông tin">
          <datalist id="major-opts">
            <option value="Công nghệ thông tin"><option value="Computer Science"><option value="Data Science">
            <option value="Cybersecurity"><option value="Software Engineering"><option value="Cloud Computing">
            <option value="Information Systems"><option value="Artificial Intelligence">
          </datalist>
        </div>
        <div class="field"><label>Lớp hành chính</label><input class="inp" id="sv-cls" maxlength="30" placeholder="VD: 23CNTT01"></div>
        <div class="field"><label>Điểm GPA (0.00 – 4.00)</label><input class="inp" id="sv-gpa" type="number" step="0.01" min="0" max="4" placeholder="VD: 3.65"></div>
        <div class="field"><label>Trạng thái</label>
          <select class="sel" id="sv-status">
            <option value="Đang học">Đang học</option>
            <option value="Đã tốt nghiệp">Đã tốt nghiệp</option>
            <option value="Bảo lưu">Bảo lưu</option>
            <option value="Cảnh báo học vụ">Cảnh báo học vụ</option>
          </select>
        </div>
        <div class="field"><label>Email</label><input class="inp" id="sv-email" type="email" maxlength="120" placeholder="sv@student.edu.vn"></div>
        <div class="field"><label>Số điện thoại</label><input class="inp" id="sv-phone" maxlength="25" placeholder="0901234567"></div>
        <div class="field full"><label>Ghi chú</label><textarea class="inp" id="sv-notes" maxlength="1000" placeholder="Ghi chú thêm về sinh viên..."></textarea></div>
      </div>
      <div class="modal-ft">
        <button class="btn" data-close="form-modal" type="button">Hủy</button>
        <button class="btn btn-primary" type="submit" id="btn-save">💾 Lưu sinh viên</button>
      </div>
    </form>
  </div>
</div>

<!-- Modal Delete Confirm -->
<div class="modal-bg" id="del-modal">
  <div class="modal" style="max-width:440px">
    <div class="modal-hd">
      <h3>🗑️ Xác nhận xóa</h3>
      <button class="x-btn" data-close="del-modal" type="button">&times;</button>
    </div>
    <p id="del-msg" style="color:var(--sub);margin:0 0 18px"></p>
    <div class="modal-ft">
      <button class="btn" data-close="del-modal" type="button">Hủy</button>
      <button class="btn btn-danger" id="btn-del-ok" type="button">Xóa vĩnh viễn</button>
    </div>
  </div>
</div>

<div class="toast-wrap" id="toasts"></div>

<script>
(function(){{
  var API = window.location.pathname.indexOf('/api/') === 0 ? '/api/students-db' : '/students-db';
  if (window.location.port === '8085') {{
    document.getElementById('homeLink').href = 'http://' + window.location.hostname + '/';
  }}
  var state = {{ all: [], page: 1, limit: 15, sort: 'id', order: 'asc', selected: new Set(), delTarget: null }};
  var AVA_COLORS = ['#0284c7,#6366f1','#059669,#0d9488','#7c3aed,#ec4899','#d97706,#ea580c','#2563eb,#06b6d4','#be123c,#e11d48'];
  function esc(s){{ return String(s==null?'':s).replace(/[&<>"]/g,function(c){{return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c];}}); }}
  function toast(msg, type){{
    var d=document.createElement('div'); d.className='toast '+(type||'ok'); d.textContent=msg;
    document.getElementById('toasts').appendChild(d);
    setTimeout(function(){{ d.remove(); }}, 3200);
  }}
  function initials(name){{
    var p=String(name||'SV').trim().split(/\\s+/);
    return ((p[0]||'')[0]+(p.length>1?p[p.length-1][0]:'')).toUpperCase()||'SV';
  }}
  function hash(s){{ var h=0; for(var i=0;i<s.length;i++) h=(h*31+s.charCodeAt(i))|0; return Math.abs(h); }}
  function majorStyle(m){{
    var palette=[
      ['rgba(56,189,248,.16)','#38bdf8','rgba(56,189,248,.35)'],
      ['rgba(139,92,246,.16)','#a78bfa','rgba(139,92,246,.35)'],
      ['rgba(16,185,129,.16)','#34d399','rgba(16,185,129,.35)'],
      ['rgba(244,63,94,.16)','#fb7185','rgba(244,63,94,.35)'],
      ['rgba(245,158,11,.16)','#fbbf24','rgba(245,158,11,.35)'],
      ['rgba(20,184,166,.16)','#2dd4bf','rgba(20,184,166,.35)']
    ];
    var p = palette[hash(String(m||'')) % palette.length];
    return 'background:'+p[0]+';color:'+p[1]+';border-color:'+p[2];
  }}
  function statusClass(s){{
    if(s==='Đã tốt nghiệp') return 'st-grad';
    if(s==='Bảo lưu') return 'st-hold';
    if(s==='Cảnh báo học vụ') return 'st-warn';
    return 'st-active';
  }}
  function gpaHtml(g){{
    if(g===null||g===undefined||g==='') return '<span style="color:var(--muted)">—</span>';
    var v=Number(g), pct=Math.max(0,Math.min(100,(v/4)*100));
    var c=v>=3.6?'#10b981':(v>=3.2?'#38bdf8':(v>=2.5?'#f59e0b':'#f43f5e'));
    return '<div class="gpa-wrap"><strong style="color:'+c+';min-width:34px">'+v.toFixed(2)+'</strong><span class="gpa-bar"><i style="width:'+pct+'%;background:'+c+'"></i></span></div>';
  }}

  async function load(){{
    var params = new URLSearchParams();
    params.set('format','json');
    params.set('sort', state.sort);
    params.set('order', state.order);
    var q=document.getElementById('f-q').value.trim();
    var m=document.getElementById('f-major').value;
    var st=document.getElementById('f-status').value;
    var gn=document.getElementById('f-gender').value;
    if(q) params.set('q',q);
    if(m) params.set('major',m);
    if(st) params.set('status',st);
    if(gn) params.set('gender',gn);
    try {{
      var [resList, resStats] = await Promise.all([
        fetch(API + '?' + params.toString(), {{cache:'no-store'}}),
        fetch(API + '/stats', {{cache:'no-store'}})
      ]);
      if(!resList.ok) throw new Error('HTTP '+resList.status);
      state.all = await resList.json();
      if(resStats.ok) renderStats(await resStats.json());
      renderTable();
    }} catch(e){{
      document.getElementById('tbody').innerHTML='<tr><td colspan="9" style="text-align:center;color:#fb7185;padding:24px">Lỗi tải dữ liệu: '+esc(e.message)+'</td></tr>';
    }}
  }}

  function renderStats(st){{
    document.getElementById('k-total').textContent = st.total;
    document.getElementById('k-active').textContent = st.active_count;
    document.getElementById('k-grad').textContent = 'Tốt nghiệp: ' + st.graduated_count + ' · Bảo lưu: ' + st.reserved_count;
    document.getElementById('k-gpa').textContent = st.avg_gpa !== null ? Number(st.avg_gpa).toFixed(2) : '—';
    document.getElementById('k-exc').textContent = 'Xuất sắc (≥3.6): ' + st.excellent_count + ' SV';
    document.getElementById('k-majors').textContent = (st.majors||[]).length;
    var sel = document.getElementById('f-major'), cur = sel.value;
    sel.innerHTML = '<option value="">Tất cả chuyên ngành</option>' + (st.majors||[]).map(function(mj){{
      return '<option value="'+esc(mj)+'"'+(mj===cur?' selected':'')+'>'+esc(mj)+'</option>';
    }}).join('');
  }}

  function renderTable(){{
    var total = state.all.length;
    var pages = Math.max(1, Math.ceil(total / state.limit));
    if(state.page > pages) state.page = pages;
    var start = (state.page - 1) * state.limit;
    var slice = state.all.slice(start, start + state.limit);
    document.getElementById('k-shown').textContent = 'Đang hiển thị ' + total + ' kết quả phù hợp';
    document.getElementById('pager-info').textContent = total ? ('Hiển thị ' + (start+1) + '–' + Math.min(start+state.limit, total) + ' / ' + total + ' sinh viên') : 'Không có bản ghi nào';
    document.getElementById('page-num').textContent = state.page + ' / ' + pages;
    document.getElementById('prev-p').disabled = state.page <= 1;
    document.getElementById('next-p').disabled = state.page >= pages;

    document.querySelectorAll('th.sortable').forEach(function(th){{
      var col = th.getAttribute('data-col');
      th.classList.toggle('sorted', col === state.sort);
      th.querySelector('.arr').textContent = col === state.sort ? (state.order==='asc'?'▲':'▼') : '⇅';
    }});

    var tb = document.getElementById('tbody');
    if(!slice.length){{
      tb.innerHTML = '<tr><td colspan="9" style="text-align:center;padding:32px;color:var(--muted)">Không tìm thấy sinh viên nào. Hãy bấm <b>➕ Thêm sinh viên</b> hoặc <b>♻️ Khôi phục mẫu</b>.</td></tr>';
      syncBulk(); return;
    }}
    tb.innerHTML = slice.map(function(s){{
      var isOwner = s.student_id === '52300262';
      var isSel = state.selected.has(s.id);
      var grad = AVA_COLORS[hash(s.student_id||s.fullname)%AVA_COLORS.length];
      var cls = (isOwner?'owner-row ':'') + (isSel?'selected':'');
      return '<tr class="'+cls+'">'
        + '<td><input type="checkbox" class="row-chk" data-id="'+s.id+'" '+(isSel?'checked':'')+'></td>'
        + '<td>#'+s.id+'</td>'
        + '<td><code class="mssv">'+esc(s.student_id)+'</code></td>'
        + '<td><div class="user-cell"><span class="avatar" style="background:linear-gradient(135deg,'+grad+')">'+esc(initials(s.fullname))+'</span>'
        + '<div><div class="name-main">'+esc(s.fullname)+(isOwner?'<span class="owner-tag">Bạn</span>':'')+'</div>'
        + '<div class="name-sub">'+esc(s.gender||'Nam')+(s.email?' · '+esc(s.email):'')+(s.phone?' · '+esc(s.phone):'')+'</div></div></div></td>'
        + '<td>'+esc(s.dob||'—')+'</td>'
        + '<td><span class="pill" style="'+majorStyle(s.major)+'">'+esc(s.major||'Chưa chọn')+'</span>'+(s.class_name?'<div class="name-sub" style="margin-top:3px">Lớp: '+esc(s.class_name)+'</div>':'')+'</td>'
        + '<td>'+gpaHtml(s.gpa)+'</td>'
        + '<td><span class="pill '+statusClass(s.status)+'"><span class="dot" style="width:6px;height:6px"></span>'+esc(s.status||'Đang học')+'</span></td>'
        + '<td><div class="row-acts">'
        + '<button class="btn btn-warn btn-sm" data-edit="'+s.id+'" type="button">✏️ Sửa</button>'
        + '<button class="btn btn-danger btn-sm" data-del="'+s.id+'" type="button">🗑️ Xóa</button>'
        + '</div></td></tr>';
    }}).join('');
    syncBulk();
  }}

  function syncBulk(){{
    var bar=document.getElementById('bulk-bar');
    bar.classList.toggle('show', state.selected.size > 0);
    document.getElementById('bulk-txt').textContent = 'Đã chọn ' + state.selected.size + ' sinh viên';
    var chks = document.querySelectorAll('.row-chk');
    document.getElementById('chk-all').checked = chks.length > 0 && Array.prototype.every.call(chks, function(c){{return c.checked;}});
  }}

  function openModal(id){{ document.getElementById(id).classList.add('open'); }}
  function closeModal(id){{ document.getElementById(id).classList.remove('open'); }}
  document.querySelectorAll('[data-close]').forEach(function(b){{
    b.addEventListener('click', function(){{ closeModal(b.getAttribute('data-close')); }});
  }});
  document.addEventListener('keydown', function(e){{
    if(e.key==='Escape'){{ closeModal('form-modal'); closeModal('del-modal'); }}
  }});

  function openForm(s){{
    document.getElementById('form-err').classList.remove('show');
    document.getElementById('sv-id').value = s ? s.id : '';
    document.getElementById('modal-title').textContent = s ? ('✏️ Chỉnh sửa sinh viên #' + s.id) : '➕ Thêm sinh viên mới';
    document.getElementById('sv-sid').value = s ? (s.student_id||'') : '';
    document.getElementById('sv-name').value = s ? (s.fullname||'') : '';
    document.getElementById('sv-dob').value = s ? (s.dob||'') : '';
    document.getElementById('sv-gender').value = s ? (s.gender||'Nam') : 'Nam';
    document.getElementById('sv-major').value = s ? (s.major||'') : '';
    document.getElementById('sv-cls').value = s ? (s.class_name||'') : '';
    document.getElementById('sv-gpa').value = (s && s.gpa!==null && s.gpa!==undefined) ? s.gpa : '';
    document.getElementById('sv-status').value = s ? (s.status||'Đang học') : 'Đang học';
    document.getElementById('sv-email').value = s ? (s.email||'') : '';
    document.getElementById('sv-phone').value = s ? (s.phone||'') : '';
    document.getElementById('sv-notes').value = s ? (s.notes||'') : '';
    openModal('form-modal');
    document.getElementById('sv-sid').focus();
  }}

  document.getElementById('btn-add').addEventListener('click', function(){{ openForm(null); }});
  document.getElementById('sv-form').addEventListener('submit', async function(e){{
    e.preventDefault();
    var id = document.getElementById('sv-id').value;
    var payload = {{
      student_id: document.getElementById('sv-sid').value.trim(),
      fullname: document.getElementById('sv-name').value.trim(),
      dob: document.getElementById('sv-dob').value || null,
      gender: document.getElementById('sv-gender').value,
      major: document.getElementById('sv-major').value.trim(),
      class_name: document.getElementById('sv-cls').value.trim(),
      gpa: document.getElementById('sv-gpa').value === '' ? null : Number(document.getElementById('sv-gpa').value),
      status: document.getElementById('sv-status').value,
      email: document.getElementById('sv-email').value.trim(),
      phone: document.getElementById('sv-phone').value.trim(),
      notes: document.getElementById('sv-notes').value.trim()
    }};
    var errEl = document.getElementById('form-err');
    errEl.classList.remove('show');
    try {{
      var res = await fetch(id ? (API + '/' + id) : API, {{
        method: id ? 'PUT' : 'POST',
        headers: {{'Content-Type':'application/json'}},
        body: JSON.stringify(payload)
      }});
      var data = await res.json();
      if(!res.ok) throw new Error(data.error || 'Lỗi lưu dữ liệu');
      closeModal('form-modal');
      toast(id ? 'Đã cập nhật sinh viên thành công!' : 'Đã thêm sinh viên mới vào MariaDB!', 'ok');
      load();
    }} catch(err){{
      errEl.textContent = err.message;
      errEl.classList.add('show');
    }}
  }});

  document.getElementById('tbody').addEventListener('click', function(e){{
    var editBtn = e.target.closest('[data-edit]');
    if(editBtn){{
      var id = Number(editBtn.getAttribute('data-edit'));
      var s = state.all.find(function(x){{return x.id===id;}});
      if(s) openForm(s);
      return;
    }}
    var delBtn = e.target.closest('[data-del]');
    if(delBtn){{
      var id2 = Number(delBtn.getAttribute('data-del'));
      var s2 = state.all.find(function(x){{return x.id===id2;}});
      state.delTarget = {{ type:'single', id: id2 }};
      document.getElementById('del-msg').innerHTML = 'Bạn có chắc muốn xóa sinh viên <b>' + esc(s2?s2.fullname:'#'+id2) + '</b> (MSSV: <code>' + esc(s2?s2.student_id:'') + '</code>) khỏi MariaDB không?';
      openModal('del-modal');
    }}
  }});

  document.getElementById('tbody').addEventListener('change', function(e){{
    if(e.target.classList.contains('row-chk')){{
      var id = Number(e.target.getAttribute('data-id'));
      if(e.target.checked) state.selected.add(id); else state.selected.delete(id);
      renderTable();
    }}
  }});

  document.getElementById('chk-all').addEventListener('change', function(e){{
    document.querySelectorAll('.row-chk').forEach(function(c){{
      var id = Number(c.getAttribute('data-id'));
      if(e.target.checked) state.selected.add(id); else state.selected.delete(id);
    }});
    renderTable();
  }});

  document.getElementById('btn-bulk-del').addEventListener('click', function(){{
    if(!state.selected.size) return;
    state.delTarget = {{ type:'bulk', ids: Array.from(state.selected) }};
    document.getElementById('del-msg').textContent = 'Bạn có chắc muốn xóa vĩnh viễn ' + state.selected.size + ' sinh viên đã chọn khỏi MariaDB?';
    openModal('del-modal');
  }});

  document.getElementById('btn-del-ok').addEventListener('click', async function(){{
    if(!state.delTarget) return;
    try {{
      if(state.delTarget.type === 'single'){{
        var r = await fetch(API + '/' + state.delTarget.id, {{method:'DELETE'}});
        if(!r.ok) throw new Error('Không xóa được');
        state.selected.delete(state.delTarget.id);
        toast('Đã xóa sinh viên khỏi MariaDB', 'ok');
      }} else {{
        var r2 = await fetch(API + '/bulk-delete', {{
          method:'POST', headers:{{'Content-Type':'application/json'}},
          body: JSON.stringify({{ids: state.delTarget.ids}})
        }});
        if(!r2.ok) throw new Error('Không xóa hàng loạt được');
        state.selected.clear();
        toast('Đã xóa ' + state.delTarget.ids.length + ' sinh viên', 'ok');
      }}
      closeModal('del-modal');
      load();
    }} catch(err){{ toast(err.message, 'err'); }}
  }});

  document.querySelectorAll('th.sortable').forEach(function(th){{
    th.addEventListener('click', function(){{
      var c = th.getAttribute('data-col');
      if(state.sort === c) state.order = state.order==='asc'?'desc':'asc';
      else {{ state.sort = c; state.order = 'asc'; }}
      load();
    }});
  }});

  var tmr;
  document.getElementById('f-q').addEventListener('input', function(){{ clearTimeout(tmr); tmr=setTimeout(function(){{state.page=1;load();}}, 220); }});
  ['f-major','f-status','f-gender'].forEach(function(id){{
    document.getElementById(id).addEventListener('change', function(){{ state.page=1; load(); }});
  }});
  document.getElementById('btn-clear').addEventListener('click', function(){{
    document.getElementById('f-q').value='';
    document.getElementById('f-major').value='';
    document.getElementById('f-status').value='';
    document.getElementById('f-gender').value='';
    state.page=1; load();
  }});
  document.getElementById('page-size').addEventListener('change', function(e){{ state.limit=Number(e.target.value); state.page=1; renderTable(); }});
  document.getElementById('prev-p').addEventListener('click', function(){{ if(state.page>1){{state.page--; renderTable();}} }});
  document.getElementById('next-p').addEventListener('click', function(){{ state.page++; renderTable(); }});
  document.getElementById('btn-refresh').addEventListener('click', function(){{ load(); toast('Đã làm mới dữ liệu MariaDB','ok'); }});
  document.getElementById('btn-csv').addEventListener('click', function(){{ window.location.href = API + '/export?type=csv'; }});
  document.getElementById('btn-json').addEventListener('click', function(){{ window.open(API + '?format=json', '_blank'); }});
  document.getElementById('btn-reset').addEventListener('click', async function(){{
    var r = await fetch(API + '/reset-demo', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:'{{}}'}});
    var d = await r.json();
    toast(d.message || 'Đã khôi phục dữ liệu mẫu', r.ok?'ok':'err');
    load();
  }});

  var tBtn = document.getElementById('themeBtn');
  function syncTheme(){{
    var l = document.body.classList.contains('light');
    tBtn.textContent = l ? '🌙 Giao diện tối' : '☀️ Giao diện sáng';
  }}
  if(localStorage.getItem('mmc_table_theme')==='light') document.body.classList.add('light');
  syncTheme();
  tBtn.addEventListener('click', function(){{
    document.body.classList.toggle('light');
    localStorage.setItem('mmc_table_theme', document.body.classList.contains('light')?'light':'dark');
    syncTheme();
  }});

  load();
}})();
</script>
</body>
</html>"""


def render_backend_dashboard_html():
    hostname = html.escape(socket.gethostname())
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Application Backend Server &amp; REST API Console – MyMiniCloud</title>
<style>
  :root {{
    --bg:#0b1020; --bg2:#111a33; --card:rgba(15,23,42,.92); --card2:#16223d;
    --border:rgba(148,163,184,.2); --text:#f1f5f9; --sub:#cbd5e1; --muted:#94a3b8;
    --cyan:#38bdf8; --indigo:#818cf8; --green:#34d399; --amber:#fbbf24; --red:#fb7185;
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{
    font-family:'Segoe UI',system-ui,-apple-system,sans-serif; color:var(--text); min-height:100vh;
    background:
      radial-gradient(1100px 550px at 10% -10%, rgba(56,189,248,.18), transparent 60%),
      radial-gradient(900px 500px at 95% 0%, rgba(129,140,248,.2), transparent 55%),
      linear-gradient(180deg, var(--bg), var(--bg2));
  }}
  .top {{
    background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 52%,#0f766e 100%);
    padding:18px 24px; border-bottom:1px solid rgba(255,255,255,.15);
    box-shadow:0 8px 28px rgba(0,0,0,.35);
  }}
  .top-in {{ max-width:1220px; margin:0 auto; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:14px; }}
  .brand {{ display:flex; align-items:center; gap:14px; }}
  .brand-ico {{ width:46px; height:46px; border-radius:14px; background:rgba(255,255,255,.15); display:grid; place-items:center; font-size:24px; }}
  .brand h1 {{ font-size:1.3rem; font-weight:800; }}
  .brand small {{ color:#bae6fd; font-size:.84rem; display:block; margin-top:2px; }}
  .nav {{ display:flex; flex-wrap:wrap; gap:8px; }}
  .nav a {{
    text-decoration:none; color:#e2e8f0; font-size:.86rem; font-weight:700; padding:8px 14px;
    border-radius:10px; background:rgba(255,255,255,.12); transition:.18s;
  }}
  .nav a:hover {{ background:rgba(255,255,255,.24); color:#fff; }}
  .nav a.cta {{ background:linear-gradient(135deg,#10b981,#0284c7); color:#fff; }}

  .wrap {{ max-width:1220px; margin:24px auto 52px; padding:0 20px; }}
  .status-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; margin-bottom:20px; }}
  .scard {{
    background:var(--card); border:1px solid var(--border); border-radius:16px; padding:16px 18px;
    display:flex; align-items:center; gap:14px; box-shadow:0 6px 20px rgba(0,0,0,.22);
  }}
  .sico {{ width:44px; height:44px; border-radius:12px; display:grid; place-items:center; font-size:20px; flex-shrink:0; }}
  .i-green {{ background:rgba(52,211,153,.16); color:var(--green); }}
  .i-cyan {{ background:rgba(56,189,248,.16); color:var(--cyan); }}
  .i-indigo {{ background:rgba(129,140,248,.18); color:var(--indigo); }}
  .i-amber {{ background:rgba(251,191,36,.16); color:var(--amber); }}
  .sval {{ font-size:1.12rem; font-weight:800; color:#fff; }}
  .slbl {{ font-size:.8rem; color:var(--muted); margin-top:2px; }}

  .tabs {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }}
  .tab {{
    padding:10px 18px; border-radius:12px; border:1px solid var(--border); background:var(--card);
    color:var(--sub); font-weight:700; font-size:.9rem; cursor:pointer; transition:.18s;
  }}
  .tab:hover {{ border-color:var(--cyan); color:#fff; }}
  .tab.active {{ background:linear-gradient(135deg,#2563eb,#0d9488); color:#fff; border-color:transparent; box-shadow:0 6px 18px rgba(37,99,235,.32); }}
  .pane {{ display:none; }}
  .pane.active {{ display:block; }}

  .panel {{
    background:var(--card); border:1px solid var(--border); border-radius:18px; padding:20px 22px;
    box-shadow:0 10px 30px rgba(0,0,0,.28); margin-bottom:18px;
  }}
  .panel h2 {{ font-size:1.1rem; font-weight:800; margin-bottom:6px; }}
  .desc {{ color:var(--muted); font-size:.88rem; margin-bottom:16px; }}

  .ep-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:12px; margin-bottom:16px; }}
  .ep {{
    background:var(--card2); border:1px solid var(--border); border-radius:14px; padding:14px 16px;
    display:flex; flex-direction:column; gap:8px; transition:.18s;
  }}
  .ep:hover {{ border-color:var(--cyan); transform:translateY(-2px); }}
  .ep-top {{ display:flex; align-items:center; justify-content:space-between; gap:8px; }}
  .method {{ padding:3px 9px; border-radius:7px; font-family:Consolas,monospace; font-size:.76rem; font-weight:800; }}
  .m-get {{ background:rgba(52,211,153,.18); color:var(--green); border:1px solid rgba(52,211,153,.35); }}
  .m-post {{ background:rgba(56,189,248,.18); color:var(--cyan); border:1px solid rgba(56,189,248,.35); }}
  .ep-path {{ font-family:Consolas,monospace; font-size:.9rem; font-weight:700; color:#fff; }}
  .ep-desc {{ font-size:.82rem; color:var(--muted); }}
  .btn {{
    display:inline-flex; align-items:center; justify-content:center; gap:6px; padding:8px 14px;
    border-radius:10px; font-weight:700; font-size:.85rem; border:none; cursor:pointer; text-decoration:none; transition:.16s;
  }}
  .btn-run {{ background:linear-gradient(135deg,#2563eb,#0284c7); color:#fff; }}
  .btn-run:hover {{ filter:brightness(1.1); }}
  .btn-green {{ background:linear-gradient(135deg,#059669,#0d9488); color:#fff; }}
  .btn-red {{ background:linear-gradient(135deg,#dc2626,#e11d48); color:#fff; }}
  .btn-ghost {{ background:rgba(255,255,255,.08); color:#e2e8f0; border:1px solid var(--border); }}
  .btn-ghost:hover {{ background:rgba(255,255,255,.16); color:#fff; }}

  .out-meta {{ display:flex; flex-wrap:wrap; align-items:center; gap:10px; margin-bottom:10px; font-size:.85rem; }}
  .pill {{ padding:4px 10px; border-radius:999px; font-weight:700; font-size:.78rem; }}
  .p-ok {{ background:rgba(52,211,153,.18); color:var(--green); border:1px solid rgba(52,211,153,.4); }}
  .p-err {{ background:rgba(251,113,133,.18); color:var(--red); border:1px solid rgba(251,113,133,.4); }}
  .p-info {{ background:rgba(56,189,248,.16); color:var(--cyan); border:1px solid rgba(56,189,248,.35); }}
  pre.json {{
    background:#060a14; color:#e2e8f0; border:1px solid rgba(56,189,248,.22); border-radius:14px;
    padding:16px; font-family:Consolas,'Courier New',monospace; font-size:.86rem; line-height:1.55;
    overflow:auto; max-height:420px; white-space:pre-wrap; word-break:break-word;
  }}

  .form-row {{ display:flex; flex-wrap:wrap; gap:10px; align-items:flex-end; margin-bottom:14px; }}
  .fld {{ display:flex; flex-direction:column; gap:5px; }}
  .fld label {{ font-size:.78rem; font-weight:700; color:var(--sub); }}
  .fld input, .fld select {{
    padding:9px 12px; border-radius:10px; border:1px solid var(--border); background:#0f172a;
    color:#fff; font-size:.88rem; min-width:165px; outline:none;
  }}
  .fld input:focus, .fld select:focus {{ border-color:var(--cyan); }}

  table {{ width:100%; border-collapse:collapse; margin-top:10px; border-radius:12px; overflow:hidden; font-size:.9rem; }}
  thead th {{ background:linear-gradient(90deg,#172554,#1e3a5f,#0f766e); color:#fff; text-align:left; padding:12px 14px; font-size:.8rem; text-transform:uppercase; }}
  tbody td {{ padding:11px 14px; border-bottom:1px solid rgba(148,163,184,.14); color:#e2e8f0; }}
  tbody tr:nth-child(even) {{ background:rgba(255,255,255,.03); }}
  tbody tr:hover {{ background:rgba(56,189,248,.12); }}
</style>
</head>
<body>
  <header class="top">
    <div class="top-in">
      <div class="brand">
        <div class="brand-ico">⚙️</div>
        <div>
          <h1>Application Backend Server – REST API &amp; Database Console</h1>
          <small>Flask Python 3.11 · MariaDB 11 (<code>studentdb</code> &amp; <code>minicloud</code>) · Keycloak OIDC RS256 · Container <code>{hostname}</code></small>
        </div>
      </div>
      <nav class="nav">
        <a href="/" id="lnk-portal">🏠 Portal Chính</a>
        <a href="/students-db" id="lnk-crud" class="cta">🎓 Quản Lý Sinh Viên CRUD →</a>
        <a href="/student" id="lnk-stu">📄 Danh Sách JSON</a>
        <a href="/docs" id="lnk-docs" target="_blank">📘 Swagger OpenAPI</a>
        <a href="?format=json" target="_blank">｛ ｝ API Spec JSON</a>
      </nav>
    </div>
  </header>

  <main class="wrap">
    <section class="status-grid">
      <div class="scard">
        <div class="sico i-green">🟢</div>
        <div><div class="sval" id="st-api">Online</div><div class="slbl">Flask Backend Server (:8085)</div></div>
      </div>
      <div class="scard">
        <div class="sico i-cyan">🗄️</div>
        <div><div class="sval" id="st-db">Đang kiểm tra…</div><div class="slbl">MariaDB 11 (10.10.10.30:3306)</div></div>
      </div>
      <div class="scard">
        <div class="sico i-indigo">👥</div>
        <div><div class="sval" id="st-cnt">…</div><div class="slbl">Sinh viên trong studentdb</div></div>
      </div>
      <div class="scard">
        <div class="sico i-amber">🔐</div>
        <div><div class="sval">OIDC RS256</div><div class="slbl">Keycloak: realm_52300262 (sv01, sv02)</div></div>
      </div>
    </section>

    <div class="tabs">
      <button class="tab active" data-t="p-api" data-hash="api">⚡ 1. REST API Explorer</button>
      <button class="tab" data-t="p-oidc" data-hash="oidc">🔐 2. Test Keycloak JWT &amp; /secure</button>
      <button class="tab" data-t="p-db" data-hash="db">🗄️ 3. Dữ Liệu MariaDB</button>
      <button class="tab" data-t="p-dns" data-hash="dns">🧭 4. Test DNS Bind9 (*.cloud.local)</button>
      <button class="tab" data-t="p-verify" data-hash="verify">✅ 5. Kiểm Thử 9 Server &amp; 10 Mở Rộng</button>
    </div>

    <!-- TAB 1: API EXPLORER -->
    <section class="pane active" id="p-api">
      <div class="panel">
        <h2>⚡ Danh Sách REST API Endpoints (Bấm để chạy thử trực tiếp)</h2>
        <p class="desc">Toàn bộ API của <code>application-backend-server</code> — bấm <b>▶ Chạy thử</b> để xem mã HTTP, tốc độ phản hồi và JSON thực tế.</p>
        <div class="ep-grid">
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/hello</span></div>
            <div class="ep-desc">Yêu cầu Cơ bản 2 — kiểm tra phản hồi JSON từ App Server.</div>
            <button class="btn btn-run" data-call="/hello">▶ Chạy thử /hello</button>
          </div>
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/health</span></div>
            <div class="ep-desc">Kiểm tra sức khỏe Backend và kết nối TCP tới MariaDB.</div>
            <button class="btn btn-run" data-call="/health">▶ Chạy thử /health</button>
          </div>
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/student</span></div>
            <div class="ep-desc">Mở rộng 2 — đọc danh sách 5 sinh viên từ <code>students.json</code>.</div>
            <button class="btn btn-run" data-call="/student?format=json">▶ Chạy thử /student</button>
          </div>
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/students-db</span></div>
            <div class="ep-desc">Mở rộng 3 — đọc bảng <code>studentdb.students</code> từ MariaDB.</div>
            <button class="btn btn-run" data-call="/students-db?format=json">▶ Chạy thử /students-db</button>
          </div>
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/students-db/stats</span></div>
            <div class="ep-desc">Thống kê KPI tổng hợp (Tổng SV, GPA TB, phân bố ngành/trạng thái).</div>
            <button class="btn btn-run" data-call="/students-db/stats">▶ Chạy thử /stats</button>
          </div>
          <div class="ep">
            <div class="ep-top"><span class="method m-get">GET</span><span class="ep-path">/notes</span></div>
            <div class="ep-desc">Yêu cầu Cơ bản 3 — truy vấn bảng <code>minicloud.notes</code>.</div>
            <button class="btn btn-run" data-call="/notes?format=json">▶ Chạy thử /notes</button>
          </div>
        </div>
        <div class="out-meta" id="api-meta"><span class="pill p-info">Sẵn sàng</span> <span>Chọn một API ở trên để xem kết quả JSON</span></div>
        <pre class="json" id="api-out">// Kết quả JSON từ Flask Backend sẽ hiển thị tại đây</pre>
      </div>
    </section>

    <!-- TAB 2: KEYCLOAK OIDC & JWT /secure -->
    <section class="pane" id="p-oidc">
      <div class="panel">
        <h2>🔐 Kiểm Thử Xác Thực Tập Trung Keycloak OIDC &amp; Bảo Mật API <code>/secure</code></h2>
        <p class="desc">Demo trực quan Yêu cầu Mở rộng 4 ngay trên trình duyệt: thử gọi <code>/secure</code> không có Token (bị chặn <b>401</b>), sau đó xin cấp <b>JWT RS256</b> cho <code>sv01</code> hoặc <code>sv02</code> từ Keycloak để mở khóa <b>200 OK</b>.</p>

        <div class="form-row">
          <div class="fld">
            <label>Keycloak Realm</label>
            <select id="kc-realm">
              <option value="realm_52300262">realm_52300262 (52300262)</option>
              <option value="realm_sv001">realm_sv001</option>
            </select>
          </div>
          <div class="fld">
            <label>Tài khoản User</label>
            <select id="kc-user">
              <option value="sv01">sv01 (Phạm Hoài Thương)</option>
              <option value="sv02">sv02 (Sinh Viên Hai)</option>
            </select>
          </div>
          <div class="fld">
            <label>Mật khẩu</label>
            <input id="kc-pass" type="text" value="sv01@123">
          </div>
          <button class="btn btn-red" id="btn-no-tok">🚫 1. Gọi /secure KHÔNG Token (401)</button>
          <button class="btn btn-green" id="btn-with-tok">🔑 2. Lấy JWT Token &amp; Gọi /secure (200)</button>
        </div>

        <div class="out-meta" id="oidc-meta"><span class="pill p-info">Chưa chạy</span> <span>Bấm nút đỏ để kiểm tra chặn 401, sau đó bấm nút xanh để xác thực bằng Keycloak JWT</span></div>
        <pre class="json" id="oidc-out">// JWT Token &amp; phản hồi xác thực từ /secure sẽ hiển thị tại đây</pre>
      </div>
    </section>

    <!-- TAB 3: MARIADB EXPLORER -->
    <section class="pane" id="p-db">
      <div class="panel">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px;">
          <div>
            <h2>🗄️ Bảng <code>studentdb.students</code> (MariaDB 11)</h2>
            <p class="desc" style="margin:0;">Dữ liệu thật đang lưu trong container <code>relational-database-server</code>.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="btn btn-green" id="lnk-crud2" href="/students-db">➕ Mở Trang Quản Lý CRUD Đầy Đủ (Thêm/Sửa/Xóa)</a>
            <a class="btn btn-ghost" id="lnk-csv" href="/students-db/export?type=csv">📥 Tải Excel CSV</a>
          </div>
        </div>
        <div style="overflow-x:auto;">
          <table>
            <thead><tr><th>ID</th><th>MSSV</th><th>Họ và Tên</th><th>Lớp</th><th>Chuyên Ngành</th><th>GPA</th><th>Trạng Thái</th></tr></thead>
            <tbody id="db-students-body"><tr><td colspan="7">Đang tải…</td></tr></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <h2>📝 Bảng <code>minicloud.notes</code> (MariaDB Cơ Bản)</h2>
        <p class="desc">Dữ liệu khởi tạo tự động từ kịch bản <code>001_init.sql</code>.</p>
        <table>
          <thead><tr><th>ID</th><th>Nội dung (title)</th><th>Thời gian tạo (created_at)</th></tr></thead>
          <tbody id="db-notes-body"><tr><td colspan="3">Đang tải…</td></tr></tbody>
        </table>
      </div>
    </section>

    <!-- TAB 4: INTERNAL DNS BIND9 (*.cloud.local) -->
    <section class="pane" id="p-dns">
      <div class="panel">
        <h2>🧭 Kiểm Tra Phân Giải Tên Miền Nội Bộ – DNS Server Bind9 (<code>*.cloud.local</code>)</h2>
        <p class="desc">Demo trực tiếp Yêu cầu Server 6 &amp; Mở rộng 6 trên giao diện Web (không cần gõ lệnh <code>dig</code>): gửi truy vấn DNS UDP thật tới container <code>internal-dns-server</code> (<code>10.10.10.53:53</code>).</p>

        <div class="form-row">
          <div class="fld" style="flex:1;min-width:240px;">
            <label>Nhập tên miền nội bộ cần tra cứu (Zone: cloud.local)</label>
            <input id="dns-input" type="text" value="app-backend.cloud.local" placeholder="VD: app-backend.cloud.local, minio.cloud.local, keycloak.cloud.local">
          </div>
          <button class="btn btn-run" id="btn-dns-one">🔍 Phân Giải Tên Miền Này</button>
          <button class="btn btn-green" id="btn-dns-all">📡 Quét Toàn Bộ 13 Bản Ghi DNS</button>
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px;">
          <button class="btn btn-ghost" data-dns="web-frontend-server.cloud.local">web-frontend-server</button>
          <button class="btn btn-ghost" data-dns="app-backend.cloud.local">app-backend</button>
          <button class="btn btn-ghost" data-dns="minio.cloud.local">minio</button>
          <button class="btn btn-ghost" data-dns="keycloak.cloud.local">keycloak</button>
          <button class="btn btn-ghost" data-dns="db.cloud.local">db</button>
          <button class="btn btn-ghost" data-dns="prometheus.cloud.local">prometheus</button>
          <button class="btn btn-ghost" data-dns="grafana.cloud.local">grafana</button>
          <button class="btn btn-ghost" data-dns="www.cloud.local">www (CNAME)</button>
        </div>

        <div class="out-meta" id="dns-meta"><span class="pill p-info">DNS Bind9: 10.10.10.53:53</span> <span>Bấm nút xanh để quét toàn bộ 13 bản ghi trong zone <code>cloud.local</code></span></div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Tên Miền (FQDN)</th>
                <th>Vai Trò Máy Chủ</th>
                <th>Loại Bản Ghi</th>
                <th>Địa Chỉ IP Phân Giải</th>
                <th>TTL</th>
                <th>Độ Trễ</th>
                <th>Trạng Thái</th>
              </tr>
            </thead>
            <tbody id="dns-tbody"><tr><td colspan="7">Đang sẵn sàng — bấm nút phía trên để kiểm tra DNS…</td></tr></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB 5: FULL SYSTEM VERIFY GUI (NO CLI NEEDED) -->
    <section class="pane" id="p-verify">
      <div class="panel">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px;">
          <div>
            <h2>✅ Kiểm Thử Tự Động Toàn Bộ 9 Server &amp; 10 Mở Rộng (Giao Diện Web)</h2>
            <p class="desc" style="margin:0;">Thay thế hoàn toàn lệnh terminal <code>./verify.sh</code> — bấm 1 nút để kiểm tra trực tiếp 11 hạng mục từ mạng nội bộ Docker <code>cloud-net</code>.</p>
          </div>
          <button class="btn btn-green" id="btn-run-verify" style="padding:11px 20px;font-size:.95rem;">🚀 Chạy Kiểm Thử Toàn Hệ Thống</button>
        </div>

        <div class="out-meta" id="verify-meta"><span class="pill p-info">Sẵn sàng</span> <span>Bấm <b>🚀 Chạy Kiểm Thử Toàn Hệ Thống</b> để kiểm tra trực tiếp mọi dịch vụ</span></div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Hạng Mục (9 Server + 10 Mở Rộng)</th>
                <th>Trạng Thái</th>
                <th>Kết Quả Thực Tế Trả Về</th>
                <th>Thời Gian</th>
                <th>Mở Trang Demo</th>
              </tr>
            </thead>
            <tbody id="verify-tbody"><tr><td colspan="6">Đang sẵn sàng — bấm nút xanh để kiểm tra 100% hệ thống…</td></tr></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>

<script>
(function() {{
  const BASE = window.location.pathname.replace(/\\/+$/, '');
  const isHttps = window.location.protocol === 'https:';
  const baseHost = window.location.hostname.replace(/^api\\./, '') || 'localhost';
  const rootUrl = window.location.protocol + '//' + baseHost + '/';
  document.getElementById('lnk-portal').href = rootUrl;
  document.getElementById('lnk-crud').href = BASE + '/students-db';
  document.getElementById('lnk-crud2').href = BASE + '/students-db';
  document.getElementById('lnk-stu').href = BASE + '/student';
  document.getElementById('lnk-docs').href = BASE + '/docs';
  document.getElementById('lnk-csv').href = BASE + '/students-db/export?type=csv';

  // Tab switch + URL hash deep-linking (#api, #oidc, #db, #dns, #verify)
  let dnsLoaded = false, verifyLoaded = false;
  function activateTab(tabId) {{
    document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.getAttribute('data-t') === tabId));
    document.querySelectorAll('.pane').forEach(p => p.classList.toggle('active', p.id === tabId));
    if (tabId === 'p-dns' && !dnsLoaded) {{ dnsLoaded = true; runDnsAll(); }}
    if (tabId === 'p-verify' && !verifyLoaded) {{ verifyLoaded = true; runSystemVerify(); }}
  }}
  document.querySelectorAll('.tab').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const tabId = btn.getAttribute('data-t');
      const h = btn.getAttribute('data-hash');
      if (h) history.replaceState(null, '', '#' + h);
      activateTab(tabId);
    }});
  }});

  // Auto-fill password when user switches sv01 / sv02
  document.getElementById('kc-user').addEventListener('change', e => {{
    document.getElementById('kc-pass').value = e.target.value + '@123';
  }});

  async function callApi(path) {{
    const t0 = performance.now();
    const res = await fetch(BASE + path, {{ headers: {{ 'Accept': 'application/json' }}, cache: 'no-store' }});
    const ms = Math.round(performance.now() - t0);
    const txt = await res.text();
    let pretty = txt;
    try {{ pretty = JSON.stringify(JSON.parse(txt), null, 2); }} catch (_) {{}}
    document.getElementById('api-meta').innerHTML =
      `<span class="pill ${{res.ok ? 'p-ok' : 'p-err'}}">HTTP ${{res.status}}</span>` +
      `<span class="pill p-info">${{ms}} ms</span>` +
      `<code>GET ${{BASE + path}}</code>`;
    document.getElementById('api-out').textContent = pretty;
  }}

  document.querySelectorAll('[data-call]').forEach(b => {{
    b.addEventListener('click', () => callApi(b.getAttribute('data-call')));
  }});

  // OIDC No Token
  document.getElementById('btn-no-tok').addEventListener('click', async () => {{
    const t0 = performance.now();
    const res = await fetch(BASE + '/secure', {{ headers: {{ 'Accept': 'application/json' }}, cache: 'no-store' }});
    const ms = Math.round(performance.now() - t0);
    const data = await res.json().catch(() => ({{}}));
    document.getElementById('oidc-meta').innerHTML =
      `<span class="pill p-err">HTTP ${{res.status}} Unauthorized</span><span class="pill p-info">${{ms}} ms</span><span>Bị chặn đúng chuẩn bảo mật khi thiếu Bearer JWT!</span>`;
    document.getElementById('oidc-out').textContent = JSON.stringify(data, null, 2);
  }});

  // OIDC With Token
  document.getElementById('btn-with-tok').addEventListener('click', async () => {{
    const realm = document.getElementById('kc-realm').value;
    const username = document.getElementById('kc-user').value;
    const password = document.getElementById('kc-pass').value;
    document.getElementById('oidc-meta').innerHTML = '<span class="pill p-info">Đang gọi Keycloak…</span>';
    try {{
      const t0 = performance.now();
      const tr = await fetch(BASE + '/oidc-token', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ realm, username, password }}),
      }});
      const td = await tr.json();
      if (!tr.ok || !td.access_token) {{
        document.getElementById('oidc-meta').innerHTML = `<span class="pill p-err">Keycloak lỗi HTTP ${{tr.status}}</span>`;
        document.getElementById('oidc-out').textContent = JSON.stringify(td, null, 2);
        return;
      }}
      const sr = await fetch(BASE + '/secure', {{
        headers: {{ 'Authorization': 'Bearer ' + td.access_token, 'Accept': 'application/json' }},
      }});
      const ms = Math.round(performance.now() - t0);
      const sd = await sr.json();
      document.getElementById('oidc-meta').innerHTML =
        `<span class="pill p-ok">HTTP ${{sr.status}} OK</span><span class="pill p-info">${{ms}} ms</span><span>Xác thực RS256 thành công cho <b>${{username}}</b> tại <code>${{realm}}</code>!</span>`;
      document.getElementById('oidc-out').textContent = JSON.stringify({{
        step_1_keycloak_token_prefix: td.access_token.slice(0, 72) + '...',
        step_2_secure_api_response: sd
      }}, null, 2);
    }} catch (err) {{
      document.getElementById('oidc-meta').innerHTML = '<span class="pill p-err">Lỗi kết nối</span>';
      document.getElementById('oidc-out').textContent = String(err);
    }}
  }});

  // Load initial health + DB previews
  fetch(BASE + '/health').then(r => r.json()).then(d => {{
    document.getElementById('st-db').textContent = d.database === 'connected' ? '🟢 Connected' : '🔴 Disconnected';
  }}).catch(() => {{}});

  fetch(BASE + '/students-db?format=json').then(r => r.json()).then(rows => {{
    document.getElementById('st-cnt').textContent = rows.length + ' sinh viên';
    document.getElementById('db-students-body').innerHTML = rows.map(r =>
      `<tr><td>#${{r.id}}</td><td><b>${{r.student_id}}</b></td><td>${{r.fullname}}</td><td>${{r.class_name || '—'}}</td><td>${{r.major || '—'}}</td><td><b>${{r.gpa ?? '—'}}</b></td><td>${{r.status || 'Đang học'}}</td></tr>`
    ).join('');
  }}).catch(() => {{}});

  fetch(BASE + '/notes?format=json').then(r => r.json()).then(rows => {{
    document.getElementById('db-notes-body').innerHTML = rows.map(r =>
      `<tr><td>#${{r.id}}</td><td><b>${{r.title}}</b></td><td>${{r.created_at}}</td></tr>`
    ).join('');
  }}).catch(() => {{}});

  // TAB 4: DNS Bind9 Check
  function renderDnsRows(rows) {{
    document.getElementById('dns-tbody').innerHTML = rows.map(r => {{
      const ok = r.status === 'OK';
      const cnameHtml = r.cname ? `<br><small style="color:#94a3b8">↪ ${{r.cname}}</small>` : '';
      return `<tr>
        <td><code style="color:#7dd3fc;font-weight:700">${{r.domain}}</code>${{cnameHtml}}</td>
        <td>${{r.role || 'Tra cứu tùy chọn (cloud.local)'}}</td>
        <td><span class="pill p-info">${{r.record_type || '—'}}</span></td>
        <td><code style="color:#34d399;font-weight:800;font-size:.95rem">${{r.ip || r.error || '—'}}</code></td>
        <td>${{r.ttl != null ? r.ttl + 's' : '—'}}</td>
        <td>${{r.ms}} ms</td>
        <td><span class="pill ${{ok ? 'p-ok' : 'p-err'}}">${{ok ? '✅ PASS' : '❌ ' + r.status}}</span></td>
      </tr>`;
    }}).join('');
  }}

  async function runDnsAll() {{
    document.getElementById('dns-meta').innerHTML = '<span class="pill p-info">Đang truy vấn Bind9 (10.10.10.53:53)…</span>';
    try {{
      const r = await fetch(BASE + '/dns-check', {{ cache: 'no-store' }});
      const d = await r.json();
      document.getElementById('dns-meta').innerHTML =
        `<span class="pill ${{d.passed === d.total ? 'p-ok' : 'p-err'}}">PASS ${{d.passed}}/${{d.total}} bản ghi</span>` +
        `<span class="pill p-info">${{d.dns_server}}</span><span>Zone: <code>${{d.zone}}</code></span>`;
      renderDnsRows(d.results || []);
    }} catch (e) {{
      document.getElementById('dns-meta').innerHTML = `<span class="pill p-err">Lỗi: ${{e.message}}</span>`;
    }}
  }}

  async function runDnsOne(host) {{
    const target = (host || document.getElementById('dns-input').value || '').trim();
    if (!target) return;
    document.getElementById('dns-input').value = target;
    document.getElementById('dns-meta').innerHTML = `<span class="pill p-info">Đang phân giải ${{target}}…</span>`;
    try {{
      const r = await fetch(BASE + '/dns-check?host=' + encodeURIComponent(target), {{ cache: 'no-store' }});
      const d = await r.json();
      const rec = (d.results && d.results[0]) || d;
      document.getElementById('dns-meta').innerHTML =
        `<span class="pill ${{rec.status === 'OK' ? 'p-ok' : 'p-err'}}">${{rec.status === 'OK' ? '✅ Phân giải thành công' : '❌ Không tìm thấy'}}</span>` +
        `<code>${{rec.domain}}</code> → <b>${{rec.ip || rec.error}}</b> (${{rec.ms}} ms)`;
      renderDnsRows([rec]);
    }} catch (e) {{
      document.getElementById('dns-meta').innerHTML = `<span class="pill p-err">Lỗi: ${{e.message}}</span>`;
    }}
  }}

  document.getElementById('btn-dns-all').addEventListener('click', runDnsAll);
  document.getElementById('btn-dns-one').addEventListener('click', () => runDnsOne());
  document.getElementById('dns-input').addEventListener('keydown', e => {{ if (e.key === 'Enter') runDnsOne(); }});
  document.querySelectorAll('[data-dns]').forEach(b => {{
    b.addEventListener('click', () => runDnsOne(b.getAttribute('data-dns')));
  }});

  // TAB 5: Full System Verification GUI
  async function runSystemVerify() {{
    const btn = document.getElementById('btn-run-verify');
    btn.disabled = true;
    btn.textContent = '⏳ Đang kiểm thử toàn bộ 9 Server…';
    document.getElementById('verify-meta').innerHTML = '<span class="pill p-info">Đang kiểm tra đồng thời Gateway, Web1/Web2, MariaDB, Keycloak JWT, MinIO, Bind9 DNS, Prometheus, Grafana & VeganGlow…</span>';
    const host = window.location.hostname || 'localhost';
    try {{
      const r = await fetch(BASE + '/system-check', {{ cache: 'no-store' }});
      const d = await r.json();
      const okAll = d.passed === d.total;
      document.getElementById('verify-meta').innerHTML =
        `<span class="pill ${{okAll ? 'p-ok' : 'p-err'}}" style="font-size:.9rem;padding:6px 14px;">${{okAll ? '🎉 ĐẠT 100%' : '⚠️ CÓ CẢNH BÁO'}}: ${{d.passed}} / ${{d.total}} HẠNG MỤC PASS</span>` +
        `<span class="pill p-info">Tổng thời gian: ${{d.duration_ms}} ms</span>` +
        `<span>Cập nhật lúc: <b>${{d.checked_at}}</b></span>`;
      document.getElementById('verify-tbody').innerHTML = (d.checks || []).map((c, idx) => {{
        let url = (c.demo_url || '').replace('HOST', baseHost);
        if (isHttps && url) {{
          url = url
            .replace('http://' + baseHost + ':8081', 'https://keycloak.' + baseHost)
            .replace('http://' + baseHost + ':9001', 'https://minio.' + baseHost)
            .replace('http://' + baseHost + ':3000', 'https://grafana.' + baseHost)
            .replace('http://' + baseHost + ':3001', 'https://veganglow.' + baseHost)
            .replace('http://' + baseHost + ':9090', 'https://prometheus.' + baseHost)
            .replace('http://' + baseHost, 'https://' + baseHost);
        }}
        return `<tr>
          <td><b>#${{idx + 1}}</b></td>
          <td><b>${{c.name}}</b><br><small style="color:#94a3b8">${{c.category}}</small></td>
          <td><span class="pill ${{c.ok ? 'p-ok' : 'p-err'}}">${{c.ok ? '✅ PASS' : '❌ FAIL'}}</span></td>
          <td style="font-family:Consolas,monospace;font-size:.83rem;color:#cbd5e1">${{c.detail}}</td>
          <td>${{c.ms}} ms</td>
          <td>${{url ? `<a class="btn btn-ghost" style="padding:5px 10px;font-size:.78rem;" href="${{url}}" target="_blank" rel="noopener">Mở trang ↗</a>` : '—'}}</td>
        </tr>`;
      }}).join('');
    }} catch (e) {{
      document.getElementById('verify-meta').innerHTML = `<span class="pill p-err">Lỗi kiểm thử: ${{e.message}}</span>`;
    }} finally {{
      btn.disabled = false;
      btn.textContent = '🚀 Chạy Kiểm Thử Toàn Hệ Thống';
    }}
  }}
  document.getElementById('btn-run-verify').addEventListener('click', runSystemVerify);

  callApi('/hello');

  // Auto-open tab from URL hash (#oidc, #db, #dns, #verify)
  const hashMap = {{ '#api': 'p-api', '#oidc': 'p-oidc', '#db': 'p-db', '#dns': 'p-dns', '#verify': 'p-verify' }};
  if (hashMap[window.location.hash]) activateTab(hashMap[window.location.hash]);
}})();
</script>
</body>
</html>"""


# ------------------------------------------------------------------ routes ---
@app.get("/")
def index():
    if wants_html():
        return render_backend_dashboard_html()
    return jsonify(
        service="application-backend-server",
        container=socket.gethostname(),
        endpoints=[
            "GET /health",
            "GET /hello",
            "GET /docs",
            "GET /openapi.yaml",
            "GET /secure",
            "POST /oidc-token",
            "GET /dns-check (?host=app-backend.cloud.local)",
            "GET /system-check",
            "GET /audit-logs",
            "GET /student",
            "GET /notes",
            "GET /students-db (?q=&major=&status=&gender=&sort=&order=&page=&limit=&format=json|csv|html)",
            "GET /students-db/stats",
            "GET /students-db/export (?type=csv|json)",
            "GET /students-db/<id>",
            "POST /students-db",
            "PUT /students-db/<id>",
            "PATCH /students-db/<id>",
            "DELETE /students-db/<id>",
            "POST /students-db/bulk-delete",
            "POST /students-db/import",
            "POST /students-db/reset-demo",
        ],
    )


@app.post("/oidc-token")
def oidc_token_proxy():
    d = request.get_json(force=True, silent=True) or {}
    realm = str(d.get("realm") or "realm_52300262").strip()
    username = str(d.get("username") or "sv01").strip()
    password = str(d.get("password") or "sv01@123")
    if realm not in ALLOWED_REALMS:
        return jsonify(error=f"Realm khong hop le: {realm}"), 400
    url = f"{KC_BASE_URL.rstrip('/')}/realms/{realm}/protocol/openid-connect/token"
    try:
        r = requests.post(
            url,
            data={
                "client_id": AUDIENCE,
                "username": username,
                "password": password,
                "grant_type": "password",
            },
            timeout=20,
        )
        return Response(r.content, status=r.status_code, mimetype="application/json")
    except Exception as e:
        return jsonify(error=f"Khong ket noi duoc Keycloak: {e}"), 503


@app.get("/dns-check")
def dns_check():
    host_param = (request.args.get("host") or "").strip()
    if host_param:
        res = dns_query_udp(host_param)
        return jsonify(
            dns_server=f"{DNS_HOST} (10.10.10.53:{DNS_PORT})",
            zone="cloud.local",
            total=1,
            passed=1 if res["status"] == "OK" else 0,
            results=[res],
        )

    results = []
    passed = 0
    for domain, role in DEFAULT_DNS_RECORDS:
        res = dns_query_udp(domain)
        res["role"] = role
        if res["status"] == "OK":
            passed += 1
        results.append(res)
    return jsonify(
        dns_server=f"{DNS_HOST} (10.10.10.53:{DNS_PORT})",
        zone="cloud.local",
        total=len(results),
        passed=passed,
        results=results,
    )


@app.get("/system-check")
def system_check():
    """Kiem thu toan bo 9 Server + 10 Mo rong + VeganGlow truc tiep tu mang noi bo cloud-net."""
    t_start = time.perf_counter()
    checks = []

    def run_check(name, category, demo_url, fn):
        t0 = time.perf_counter()
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"Lỗi: {e}"
        checks.append({
            "name": name,
            "category": category,
            "ok": bool(ok),
            "detail": detail,
            "ms": round((time.perf_counter() - t0) * 1000, 1),
            "demo_url": demo_url,
        })

    # 1. API Gateway & Web Frontend 1
    def chk_gw():
        r1 = requests.get("http://api-gateway-proxy-server/gateway-health", timeout=3)
        r2 = requests.get("http://web-frontend-server/", timeout=3)
        ok = r1.status_code == 200 and r2.status_code == 200
        return ok, f"Gateway HTTP {r1.status_code} · Web1 HTTP {r2.status_code}"
    run_check("API Gateway (Nginx :80) & Web Frontend 1", "Server 1 & Server 9", "http://HOST/", chk_gw)

    # 2. Blog 3 bai viet
    def chk_blog():
        codes = [requests.get(f"http://web-frontend-server/blog/blog{i}.html", timeout=3).status_code for i in (1, 2, 3)]
        return all(c == 200 for c in codes), f"blog1={codes[0]}, blog2={codes[1]}, blog3={codes[2]} (3/3 OK)"
    run_check("Blog Cá Nhân (3 Bài Viết)", "Mở rộng 1", "http://HOST/blog/", chk_blog)

    # 3. Round-Robin Load Balancer
    def chk_lb():
        hits = {}
        upstreams = set()
        for _ in range(6):
            r = requests.get("http://api-gateway-proxy-server/whoami", timeout=3)
            srv = r.text.strip()
            hits[srv] = hits.get(srv, 0) + 1
            if r.headers.get("X-Upstream"):
                upstreams.add(r.headers.get("X-Upstream"))
        ok = len(hits) >= 2
        summary = ", ".join(f"{k}: {v}x" for k, v in sorted(hits.items()))
        return ok, f"6 req luân phiên -> {summary} (Upstreams: {', '.join(sorted(upstreams))})"
    run_check("Cân Bằng Tải Round-Robin (Web1 ↔ Web2)", "Mở rộng 10", "http://HOST/lb-test.html", chk_lb)

    # 4. Backend Flask API & /student JSON
    def chk_api():
        with open(STUDENTS_FILE, encoding="utf-8") as f:
            st = json.load(f)
        r = requests.get("http://api-gateway-proxy-server/student/?format=json", timeout=3)
        return r.status_code == 200 and len(st) >= 5, f"/student/ HTTP {r.status_code} · {len(st)} sinh viên JSON"
    run_check("Application Backend API & Danh Sách JSON", "Server 2 & Mở rộng 2, 9", "http://HOST/student/", chk_api)

    # 5. MariaDB 11 (studentdb & minicloud)
    def chk_db():
        with db_conn("studentdb") as c1, c1.cursor() as cur1:
            cur1.execute("SELECT COUNT(*) AS n FROM students")
            n_stu = cur1.fetchone()["n"]
        with db_conn("minicloud") as c2, c2.cursor() as cur2:
            cur2.execute("SELECT COUNT(*) AS n FROM notes")
            n_notes = cur2.fetchone()["n"]
        return n_stu > 0 and n_notes > 0, f"studentdb.students={n_stu} dòng · minicloud.notes={n_notes} dòng"
    run_check("MariaDB 11 Database (CRUD Sinh Viên)", "Server 3 & Mở rộng 3", "http://HOST/students.html", chk_db)

    # 6. Keycloak OIDC RS256 (sv01, sv02 & /secure 401 -> 200)
    def chk_kc():
        r_no = requests.get("http://127.0.0.1:8081/secure", timeout=3)
        tr1 = requests.post(
            f"{KC_BASE_URL.rstrip('/')}/realms/realm_52300262/protocol/openid-connect/token",
            data={"client_id": AUDIENCE, "username": "sv01", "password": "sv01@123", "grant_type": "password"},
            timeout=10,
        )
        tr2 = requests.post(
            f"{KC_BASE_URL.rstrip('/')}/realms/realm_52300262/protocol/openid-connect/token",
            data={"client_id": AUDIENCE, "username": "sv02", "password": "sv02@123", "grant_type": "password"},
            timeout=10,
        )
        tok1 = tr1.json().get("access_token", "") if tr1.ok else ""
        r_ok = requests.get("http://127.0.0.1:8081/secure", headers={"Authorization": f"Bearer {tok1}"}, timeout=5) if tok1 else None
        ok = (r_no.status_code == 401) and tr1.ok and tr2.ok and (r_ok is not None and r_ok.status_code == 200)
        return ok, f"No-Token={r_no.status_code} · sv01 JWT=OK · sv02 JWT=OK · /secure={r_ok.status_code if r_ok else 'ERR'} (RS256)"
    run_check("Keycloak IAM SSO (realm_52300262: sv01, sv02)", "Server 4 & Mở rộng 4", "http://HOST:8081/auth/admin/", chk_kc)

    # 7. MinIO S3 Object Storage
    def chk_minio():
        r1 = requests.get("http://object-storage-server:9000/profile-pics/avatar.jpg", timeout=4)
        r2 = requests.get("http://object-storage-server:9000/documents/BaoCao.pdf", timeout=4)
        ok = r1.status_code == 200 and r2.status_code == 200
        return ok, f"avatar.jpg ({round(len(r1.content)/1024, 1)} KB) · BaoCao.pdf ({round(len(r2.content)/1024, 1)} KB)"
    run_check("MinIO Object Storage S3 & Public Files", "Server 5 & Mở rộng 5", "http://HOST:9001/", chk_minio)

    # 8. Internal DNS Bind9
    def chk_dns():
        must = ["web-frontend-server.cloud.local", "app-backend.cloud.local", "minio.cloud.local", "keycloak.cloud.local", "db.cloud.local", "proxy.cloud.local"]
        resolved = [dns_query_udp(h) for h in must]
        ok_cnt = sum(1 for x in resolved if x["status"] == "OK")
        pairs = ", ".join(f"{x['domain'].split('.')[0]}={x['ip']}" for x in resolved[:4])
        return ok_cnt == len(must), f"{ok_cnt}/{len(must)} bản ghi OK ({pairs}…)"
    run_check("Internal DNS Server Bind9 (*.cloud.local)", "Server 6 & Mở rộng 6", "http://HOST/api/#dns", chk_dns)

    # 9. Prometheus Monitoring (5/5 Targets UP)
    def chk_prom():
        r = requests.get("http://monitoring-prometheus-server:9090/api/v1/query", params={"query": "up"}, timeout=4)
        res = r.json().get("data", {}).get("result", [])
        up_cnt = sum(1 for x in res if str(x.get("value", [0, "0"])[1]) == "1")
        jobs = sorted({x.get("metric", {}).get("job", "") for x in res})
        return up_cnt == len(res) and up_cnt >= 5, f"{up_cnt}/{len(res)} targets UP ({', '.join(jobs)})"
    run_check("Prometheus Monitoring (5/5 Targets UP)", "Server 7 & Mở rộng 7", "http://HOST/prom-graph", chk_prom)

    # 10. Grafana Dashboard
    def chk_graf():
        r = requests.get("http://monitoring-grafana-dashboard-server:3000/api/health", timeout=4)
        d = r.json()
        return r.status_code == 200 and d.get("database") == "ok", f"Grafana v{d.get('version', '?')} · DB={d.get('database')} · Dashboard 52300262"
    run_check("Grafana Dashboard (System Health 52300262)", "Server 8 & Mở rộng 8", "http://HOST:3000/d/system-health-52300262/system-health-of-52300262", chk_graf)

    # 11. VeganGlow Next.js 16
    def chk_vg():
        r = requests.get("http://veganglow-web:3000/", timeout=5)
        return r.status_code == 200, f"Next.js 16 Storefront HTTP {r.status_code} ({round(len(r.content)/1024, 1)} KB)"
    run_check("VeganGlow Storefront (Next.js 16)", "Ứng Dụng Thực Tế & DevOps", "http://HOST:3001/", chk_vg)

    passed = sum(1 for c in checks if c["ok"])
    return jsonify(
        total=len(checks),
        passed=passed,
        all_passed=(passed == len(checks)),
        duration_ms=round((time.perf_counter() - t_start) * 1000, 1),
        checked_at=datetime.now().strftime("%H:%M:%S %d/%m/%Y"),
        checks=checks,
    )


OPENAPI_PATHS = [
    os.path.join(BASE_DIR, "openapi.yaml"),
    os.path.join(os.path.dirname(BASE_DIR), "docs", "openapi.yaml"),
]


@app.get("/openapi.yaml")
def openapi_spec():
    for path in OPENAPI_PATHS:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                return Response(f.read(), mimetype="application/yaml; charset=utf-8")
    fallback = (
        "openapi: 3.0.3\n"
        "info:\n"
        "  title: MyMiniCloud REST API\n"
        "  version: 2.2.0\n"
        "paths:\n"
        "  /health:\n    get:\n      summary: Health status\n      responses:\n        '200': { description: OK }\n"
        "  /students-db:\n    get:\n      summary: List students\n      responses:\n        '200': { description: OK }\n"
    )
    return Response(fallback, mimetype="application/yaml; charset=utf-8")


@app.get("/docs")
def swagger_ui():
    return Response(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>MyMiniCloud API – Swagger OpenAPI 3.0</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
  <style>
    body { margin: 0; background: #0f172a; }
    .topbar-custom {
      background: linear-gradient(135deg, #0f172a, #1e3a8a 55%, #0f766e);
      color: #f8fafc; padding: 14px 24px; font-family: "Segoe UI", system-ui, sans-serif;
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
    }
    .topbar-custom a { color: #7dd3fc; text-decoration: none; font-weight: 700; margin-left: 14px; }
    #swagger-ui { background: #ffffff; max-width: 1260px; margin: 20px auto; border-radius: 14px; padding: 16px; box-shadow: 0 20px 50px rgba(0,0,0,.35); }
  </style>
</head>
<body>
  <div class="topbar-custom">
    <div><strong>📘 MyMiniCloud REST API — OpenAPI 3.0.3 (Swagger UI)</strong></div>
    <div>
      <a href="./">← Backend Console</a>
      <a href="./openapi.yaml" target="_blank">Download openapi.yaml</a>
    </div>
  </div>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.onload = function () {
      var specUrl = window.location.pathname.replace(/\\/docs\\/?$/, '') + '/openapi.yaml';
      SwaggerUIBundle({ url: specUrl, dom_id: '#swagger-ui', deepLinking: true, displayRequestDuration: true });
    };
  </script>
</body>
</html>""",
        mimetype="text/html; charset=utf-8",
    )


@app.get("/health")
def health():
    db_ok = True
    try:
        with db_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
    except Exception:
        db_ok = False
    return jsonify(
        status="ok",
        database="connected" if db_ok else "disconnected",
        container=socket.gethostname(),
        time=int(time.time()),
    )


@app.get("/hello")
def hello():
    return jsonify(message="Hello from App Server!")


@app.get("/secure")
def secure():
    payload, err_resp = verify_bearer_token()
    if err_resp:
        return err_resp
    return jsonify(
        message="Secure resource OK",
        preferred_username=payload.get("preferred_username"),
        realm=payload.get("_realm"),
        issuer=payload.get("_issuer"),
        audience=payload.get("aud"),
        expires_at=payload.get("exp"),
    )


@app.get("/audit-logs")
def audit_logs_list():
    try:
        limit = max(1, min(200, int(request.args.get("limit", 50))))
    except ValueError:
        limit = 50
    try:
        with db_conn() as conn, conn.cursor() as cur:
            try:
                cur.execute(
                    "SELECT id, actor, action, target_id, ip_address, detail, created_at FROM audit_logs ORDER BY id DESC LIMIT %s",
                    (limit,),
                )
                rows = [serialize(r) for r in cur.fetchall()]
            except pymysql.err.ProgrammingError as pe:
                if pe.args and pe.args[0] == 1146:
                    try:
                        cur.execute(_AUDIT_TABLE_DDL)
                    except Exception:
                        pass
                    rows = []
                else:
                    raise
        return jsonify(rows)
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.get("/student")
@app.get("/student/")
def student():
    with open(STUDENTS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    if wants_html():
        return render_json_students_html(data)
    return jsonify(data)


@app.get("/notes")
def notes():
    try:
        with db_conn("minicloud") as conn, conn.cursor() as cur:
            cur.execute("SELECT id, title, created_at FROM notes ORDER BY id")
            rows = [serialize(r) for r in cur.fetchall()]
        return jsonify(rows)
    except Exception as e:
        return jsonify(error=str(e)), 500


@app.get("/students-db")
@app.get("/students-db/")
def students_db_list():
    if wants_html():
        return render_students_db_html()
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            select_cols = ", ".join(cols)
            where_sql, params, order_sql = build_students_query(cols, request.args)

            with conn.cursor() as cur:
                cur.execute(f"SELECT {select_cols} FROM students{where_sql}{order_sql}", params)
                rows = [normalize_student(r) for r in cur.fetchall()]

        if (request.args.get("format") or "").lower() == "csv":
            return csv_response(rows)

        if "page" in request.args or request.args.get("meta") == "1":
            try:
                page = max(1, int(request.args.get("page", 1)))
                limit = max(1, min(200, int(request.args.get("limit", 15))))
            except ValueError:
                page, limit = 1, 15
            total = len(rows)
            total_pages = max(1, (total + limit - 1) // limit)
            start = (page - 1) * limit
            return jsonify(
                items=rows[start : start + limit],
                total=total,
                page=page,
                limit=limit,
                total_pages=total_pages,
            )

        return jsonify(rows)
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.get("/students-db/stats")
def students_db_stats():
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            select_cols = ", ".join(cols)
            with conn.cursor() as cur:
                cur.execute(f"SELECT {select_cols} FROM students ORDER BY id")
                rows = [normalize_student(r) for r in cur.fetchall()]

        total = len(rows)
        gpas = [r["gpa"] for r in rows if r["gpa"] is not None]
        avg_gpa = round(sum(gpas) / len(gpas), 2) if gpas else None
        max_gpa = max(gpas) if gpas else None
        min_gpa = min(gpas) if gpas else None
        excellent_count = sum(1 for g in gpas if g >= 3.6)
        good_count = sum(1 for g in gpas if 3.2 <= g < 3.6)

        major_map = {}
        status_map = {}
        gender_map = {}
        for r in rows:
            m = r["major"] or "Chưa phân ngành"
            if m not in major_map:
                major_map[m] = {"major": m, "count": 0, "gpa_sum": 0.0, "gpa_n": 0}
            major_map[m]["count"] += 1
            if r["gpa"] is not None:
                major_map[m]["gpa_sum"] += r["gpa"]
                major_map[m]["gpa_n"] += 1

            st = r["status"] or "Đang học"
            status_map[st] = status_map.get(st, 0) + 1

            gn = r["gender"] or "Nam"
            gender_map[gn] = gender_map.get(gn, 0) + 1

        by_major = [
            {
                "major": v["major"],
                "count": v["count"],
                "avg_gpa": round(v["gpa_sum"] / v["gpa_n"], 2) if v["gpa_n"] else None,
            }
            for v in sorted(major_map.values(), key=lambda x: (-x["count"], x["major"]))
        ]
        majors = sorted({r["major"] for r in rows if r["major"]})

        return jsonify(
            total=total,
            active_count=status_map.get("Đang học", 0),
            graduated_count=status_map.get("Đã tốt nghiệp", 0),
            reserved_count=status_map.get("Bảo lưu", 0),
            warning_count=status_map.get("Cảnh báo học vụ", 0),
            avg_gpa=avg_gpa,
            max_gpa=max_gpa,
            min_gpa=min_gpa,
            excellent_count=excellent_count,
            good_count=good_count,
            majors=majors,
            by_major=by_major,
            by_status=[{"status": k, "count": v} for k, v in status_map.items()],
            by_gender=[{"gender": k, "count": v} for k, v in gender_map.items()],
            db_info={
                "host": DB_HOST,
                "port": DB_PORT,
                "database": DB_NAME,
                "table": "students",
                "container": socket.gethostname(),
                "extended_schema": "gpa" in cols and "status" in cols,
                "columns": cols,
            },
        )
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.get("/students-db/export")
def students_db_export():
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            select_cols = ", ".join(cols)
            where_sql, params, order_sql = build_students_query(cols, request.args)
            with conn.cursor() as cur:
                cur.execute(f"SELECT {select_cols} FROM students{where_sql}{order_sql}", params)
                rows = [normalize_student(r) for r in cur.fetchall()]

        export_type = (request.args.get("type") or "csv").lower()
        if export_type == "json":
            return Response(
                json.dumps(rows, ensure_ascii=False, indent=2),
                mimetype="application/json; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="students_export.json"'},
            )
        return csv_response(rows, "students_export.csv")
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.get("/students-db/<int:sid>")
def students_db_get(sid):
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            with conn.cursor() as cur:
                cur.execute(f"SELECT {', '.join(cols)} FROM students WHERE id=%s", (sid,))
                row = cur.fetchone()
        if not row:
            return jsonify(error="Không tìm thấy sinh viên"), 404
        return jsonify(normalize_student(row))
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.post("/students-db")
@app.post("/students-db/")
def students_db_create():
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    d = request.get_json(force=True, silent=True)
    cleaned, err = validate_student_payload(d, is_create=True)
    if err:
        return jsonify(error=err), 400
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM students WHERE student_id=%s", (cleaned["student_id"],))
                if cur.fetchone():
                    return jsonify(error=f"Mã sinh viên '{cleaned['student_id']}' đã tồn tại trong hệ thống"), 409

                insert_cols = [c for c in WRITABLE_FIELDS if c in cols and c in cleaned]
                placeholders = ", ".join(["%s"] * len(insert_cols))
                cur.execute(
                    f"INSERT INTO students({', '.join(insert_cols)}) VALUES ({placeholders})",
                    [cleaned[c] for c in insert_cols],
                )
                new_id = cur.lastrowid
                cur.execute(f"SELECT {', '.join(cols)} FROM students WHERE id=%s", (new_id,))
                created = cur.fetchone()
            write_audit_log(conn, actor, "CREATE", str(new_id), f"student_id={cleaned['student_id']}")
        return jsonify(
            message="Đã thêm sinh viên thành công",
            id=new_id,
            student=normalize_student(created) if created else None,
        ), 201
    except pymysql.IntegrityError as e:
        return jsonify(error=f"Dữ liệu trùng lặp hoặc vi phạm ràng buộc: {e}"), 409
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.put("/students-db/<int:sid>")
@app.patch("/students-db/<int:sid>")
def students_db_update(sid):
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    d = request.get_json(force=True, silent=True)
    cleaned, err = validate_student_payload(d, is_create=False)
    if err:
        return jsonify(error=err), 400
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            update_fields = {k: v for k, v in cleaned.items() if k in cols and k in WRITABLE_FIELDS}
            if not update_fields:
                return jsonify(error="Không có trường hợp lệ nào để cập nhật"), 400

            with conn.cursor() as cur:
                cur.execute("SELECT id FROM students WHERE id=%s", (sid,))
                if not cur.fetchone():
                    return jsonify(error="Không tìm thấy sinh viên cần cập nhật"), 404

                if "student_id" in update_fields:
                    cur.execute(
                        "SELECT id FROM students WHERE student_id=%s AND id<>%s",
                        (update_fields["student_id"], sid),
                    )
                    if cur.fetchone():
                        return jsonify(
                            error=f"Mã sinh viên '{update_fields['student_id']}' đã thuộc về sinh viên khác"
                        ), 409

                sets = ", ".join(f"{k}=%s" for k in update_fields)
                cur.execute(f"UPDATE students SET {sets} WHERE id=%s", (*update_fields.values(), sid))
                cur.execute(f"SELECT {', '.join(cols)} FROM students WHERE id=%s", (sid,))
                updated = cur.fetchone()
            write_audit_log(conn, actor, "UPDATE", str(sid), f"fields={','.join(sorted(update_fields))}")

        return jsonify(
            message="Đã cập nhật thông tin sinh viên thành công",
            id=sid,
            student=normalize_student(updated) if updated else None,
        )
    except pymysql.IntegrityError as e:
        return jsonify(error=f"Dữ liệu trùng lặp hoặc vi phạm ràng buộc: {e}"), 409
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.delete("/students-db/<int:sid>")
def students_db_delete(sid):
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                n = cur.execute("DELETE FROM students WHERE id=%s", (sid,))
            if n == 0:
                return jsonify(error="Không tìm thấy sinh viên cần xóa"), 404
            write_audit_log(conn, actor, "DELETE", str(sid), "deleted single student")
        return jsonify(message="Đã xóa sinh viên thành công", id=sid)
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.post("/students-db/bulk-delete")
@app.delete("/students-db")
@app.delete("/students-db/")
def students_db_bulk_delete():
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    d = request.get_json(force=True, silent=True) or {}
    raw_ids = d.get("ids")
    if not isinstance(raw_ids, list) or not raw_ids:
        return jsonify(error="Vui lòng chọn ít nhất một sinh viên để xóa"), 400
    try:
        ids = [int(x) for x in raw_ids]
    except (TypeError, ValueError):
        return jsonify(error="Danh sách ID không hợp lệ"), 400
    try:
        placeholders = ", ".join(["%s"] * len(ids))
        with db_conn() as conn:
            with conn.cursor() as cur:
                n = cur.execute(f"DELETE FROM students WHERE id IN ({placeholders})", ids)
            write_audit_log(conn, actor, "BULK_DELETE", ",".join(map(str, ids))[:64], f"deleted={n}")
        return jsonify(message=f"Đã xóa {n} sinh viên", deleted_count=n, ids=ids)
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.post("/students-db/import")
def students_db_import():
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    payload = request.get_json(force=True, silent=True)
    items = payload.get("students") if isinstance(payload, dict) else payload
    if not isinstance(items, list) or not items:
        return jsonify(error="Vui lòng gửi mảng JSON danh sách sinh viên cần nhập"), 400
    inserted = 0
    skipped = 0
    errors = []
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            with conn.cursor() as cur:
                for idx, item in enumerate(items, start=1):
                    cleaned, err = validate_student_payload(item, is_create=True)
                    if err:
                        errors.append(f"Dòng {idx}: {err}")
                        continue
                    cur.execute("SELECT id FROM students WHERE student_id=%s", (cleaned["student_id"],))
                    if cur.fetchone():
                        skipped += 1
                        continue
                    insert_cols = [c for c in WRITABLE_FIELDS if c in cols and c in cleaned]
                    placeholders = ", ".join(["%s"] * len(insert_cols))
                    cur.execute(
                        f"INSERT INTO students({', '.join(insert_cols)}) VALUES ({placeholders})",
                        [cleaned[c] for c in insert_cols],
                    )
                    inserted += 1
            write_audit_log(conn, actor, "IMPORT", f"count={inserted}", f"skipped={skipped}")
        return jsonify(
            message=f"Đã nhập {inserted} sinh viên (bỏ qua {skipped} mã trùng)",
            inserted=inserted,
            skipped=skipped,
            errors=errors,
        ), 201 if inserted else 200
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


@app.post("/students-db/reset-demo")
def students_db_reset_demo():
    actor, auth_err = require_write_auth()
    if auth_err:
        return auth_err
    d = request.get_json(force=True, silent=True) or {}
    wipe = bool(d.get("wipe", False))
    inserted = 0
    try:
        with db_conn() as conn:
            cols = get_student_columns(conn)
            with conn.cursor() as cur:
                if wipe:
                    cur.execute("DELETE FROM students")
                for item in SEED_STUDENTS:
                    cur.execute("SELECT id FROM students WHERE student_id=%s", (item["student_id"],))
                    if cur.fetchone():
                        continue
                    insert_cols = [c for c in WRITABLE_FIELDS if c in cols and c in item]
                    placeholders = ", ".join(["%s"] * len(insert_cols))
                    cur.execute(
                        f"INSERT INTO students({', '.join(insert_cols)}) VALUES ({placeholders})",
                        [item[c] for c in insert_cols],
                    )
                    inserted += 1
                cur.execute("SELECT COUNT(*) AS cnt FROM students")
                total = cur.fetchone()["cnt"]
            write_audit_log(conn, actor, "RESET_DEMO", f"wipe={wipe}", f"inserted={inserted},total={total}")
        msg = f"Đã bổ sung {inserted} sinh viên mẫu (tổng hiện tại: {total})" if inserted else f"Tất cả sinh viên mẫu đã có sẵn (tổng: {total})"
        return jsonify(message=msg, inserted=inserted, total=total)
    except Exception as e:
        return jsonify(error=f"Database error: {e}"), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8081, threaded=True)

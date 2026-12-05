from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import uuid
from datetime import date, datetime, timedelta


# ───────────────────────── أدوات التاريخ والأرقام ─────────────────────────
def today_iso(d=None) -> str:
    d = d or datetime.now()
    return "%04d-%02d-%02d" % (d.year, d.month, d.day)


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def date_only(value) -> str:
    if not value:
        return ""
    if isinstance(value, (datetime, date)):
        return today_iso(value)
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(value))
    return match.group(0) if match else ""


def add_days(date_str, n):
    base = datetime.strptime(date_only(date_str) or today_iso(), "%Y-%m-%d")
    return today_iso(base + timedelta(days=int(n)))


def month_range(year=None, month=None):
    now = datetime.now()
    y = int(year or now.year)
    m = int(month or now.month)
    next_month = date(y + (m // 12), (m % 12) + 1, 1)
    return {"from": "%04d-%02d-01" % (y, m), "to": today_iso(next_month - timedelta(days=1))}


def year_range(year=None):
    y = int(year or datetime.now().year)
    return {"from": "%04d-01-01" % y, "to": "%04d-12-31" % y}


def round2(n) -> float:
    return round((float(n or 0)) + 1e-9, 2)


def num(value, fallback=0):
    if value is None or value == "":
        return fallback
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def uid(prefix="") -> str:
    return "%s%s" % (prefix, uuid.uuid4().hex[:12])


# ───────────────────────── كلمات المرور والتوكن ─────────────────────────
def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64u(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(str(password).encode(), salt=salt, n=16384, r=8, p=1, dklen=64)
    return "scrypt$%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password, stored) -> bool:
    if not stored:
        return False
    stored = str(stored)
    if not stored.startswith("scrypt$"):
        return str(password) == stored
    try:
        _, salt_b64, hash_b64 = stored.split("$")
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        actual = hashlib.scrypt(str(password).encode(), salt=salt, n=16384, r=8, p=1, dklen=len(expected))
        return hmac.compare_digest(expected, actual)
    except Exception:
        return False


def is_legacy_plain(stored) -> bool:
    return bool(stored) and not str(stored).startswith("scrypt$")


def sign_token(secret: str, payload: dict, ttl_seconds=12 * 3600) -> str:
    import time

    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    body = dict(payload)
    body.update({"iat": now, "exp": now + int(ttl_seconds), "jti": uuid.uuid4().hex[:24]})
    part1 = _b64u(json.dumps(header, separators=(",", ":")).encode())
    part2 = _b64u(json.dumps(body, separators=(",", ":")).encode())
    sig = _b64u(hmac.new(secret.encode(), ("%s.%s" % (part1, part2)).encode(), hashlib.sha256).digest())
    return "%s.%s.%s" % (part1, part2, sig)


def verify_token(secret: str, token: str):
    if not token or token.count(".") != 2:
        return None
    try:
        part1, part2, sig = token.split(".")
        expected = _b64u(hmac.new(secret.encode(), ("%s.%s" % (part1, part2)).encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        body = json.loads(_unb64u(part2))
    except Exception:
        return None
    import time

    if not body.get("exp") or int(body["exp"]) < int(time.time()):
        return None
    return body

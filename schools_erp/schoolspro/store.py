"""تخزين حالة نظام المدارس الذكي في جدول واحد داخل قاعدة بيانات الفرابي.

كل مجموعة (collection) تُخزَّن كوثيقة JSON واحدة، مضغوطة بـ zlib ومرمّزة
بـ base64 ومقسّمة إلى أجزاء بحجم أقصى 3MB للصف، لتفادي حد max_allowed_packet.
"""
from __future__ import annotations

import base64
import json
import zlib

import frappe

from .defaults import COLLECTIONS, defaults_clone

TABLE = "tabSchools Pro State"
_SECRET_KEY = "__secret"
_CACHE_KEY = "schoolspro_state"
_CHUNK_SIZE = 3 * 1024 * 1024
_PREFIX = "z1:"
_CHUNK_SEP = "#"


def ensure_table():
    if frappe.db.table_exists("Schools Pro State", cached=False):
        return
    frappe.db.sql(
        """CREATE TABLE IF NOT EXISTS `tabSchools Pro State` (
            `name` VARCHAR(100) NOT NULL PRIMARY KEY,
            `data` LONGTEXT NOT NULL,
            `modified` DATETIME(6) NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"""
    )
    frappe.db.commit()


def ensure_state_row():
    ensure_table()
    if not frappe.db.sql("SELECT 1 FROM `tabSchools Pro State` WHERE name=%s", (COLLECTIONS[0],)):
        save(defaults_clone())


def _encode(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")
    return _PREFIX + base64.b64encode(zlib.compress(raw, 6)).decode("ascii")


def _decode(payload: str):
    text = payload or "null"
    if text.startswith(_PREFIX):
        text = zlib.decompress(base64.b64decode(text[len(_PREFIX):].encode("ascii"))).decode("utf-8")
    return json.loads(text)


def _split(payload: str) -> list:
    if not payload:
        return [""]
    return [payload[i:i + _CHUNK_SIZE] for i in range(0, len(payload), _CHUNK_SIZE)]


def _row_name(key: str, index: int) -> str:
    return key if index == 0 else "%s%s%d" % (key, _CHUNK_SEP, index)


def _read_docs() -> dict:
    ensure_table()
    chunks = {}
    for row in frappe.db.sql("SELECT name, data FROM `tabSchools Pro State`", as_dict=True):
        name = row.name or ""
        if name == _SECRET_KEY:
            continue
        base, sep, tail = name.partition(_CHUNK_SEP)
        if sep and tail.isdigit():
            chunks.setdefault(base, {})[int(tail)] = row.data or ""
        else:
            chunks.setdefault(base, {})[0] = row.data or ""

    docs = {}
    for base, parts in chunks.items():
        payload = "".join(parts[index] for index in sorted(parts))
        try:
            docs[base] = _decode(payload)
        except Exception:
            frappe.log_error("schoolspro: تعذر قراءة المجموعة %s" % base, "Schools Pro")
    return docs


def load_state() -> dict:
    cached = getattr(frappe.local, _CACHE_KEY, None)
    if cached is not None:
        return cached

    docs = _read_docs()
    state = defaults_clone()
    for key in COLLECTIONS:
        if docs.get(key) is not None:
            state[key] = docs[key]

    from .defaults import resolved_settings

    state["settings"] = resolved_settings(state)
    if not state.get("grades"):
        state["grades"] = defaults_clone()["grades"]
    if not state.get("subjects"):
        state["subjects"] = defaults_clone()["subjects"]
    if not isinstance(state.get("counters"), dict):
        state["counters"] = {}

    setattr(frappe.local, _CACHE_KEY, state)
    return state


def save(state: dict):
    ensure_table()
    now = frappe.utils.now()
    for key in COLLECTIONS:
        payload = _encode(state.get(key))
        rows = _split(payload)
        frappe.db.sql(
            "DELETE FROM `tabSchools Pro State` WHERE name = %s OR name LIKE %s",
            (key, key + _CHUNK_SEP + "%"),
        )
        for index, chunk in enumerate(rows):
            frappe.db.sql(
                """INSERT INTO `tabSchools Pro State` (name, data, modified) VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE data=VALUES(data), modified=VALUES(modified)""",
                (_row_name(key, index), chunk, now),
            )
    frappe.db.commit()
    setattr(frappe.local, _CACHE_KEY, state)


def commit(state: dict | None = None):
    save(state or load_state())


def get_secret() -> str:
    ensure_table()
    row = frappe.db.sql("SELECT data FROM `tabSchools Pro State` WHERE name=%s", (_SECRET_KEY,))
    if row:
        try:
            return json.loads(row[0][0])["value"]
        except Exception:
            pass
    import secrets

    value = secrets.token_hex(48)
    frappe.db.sql(
        """INSERT INTO `tabSchools Pro State` (name, data, modified) VALUES (%s, %s, %s)
           ON DUPLICATE KEY UPDATE data=VALUES(data)""",
        (_SECRET_KEY, json.dumps({"value": value}), frappe.utils.now()),
    )
    frappe.db.commit()
    return value


def reset_state():
    ensure_table()
    frappe.db.sql("DELETE FROM `tabSchools Pro State` WHERE name != %s", (_SECRET_KEY,))
    frappe.db.commit()
    setattr(frappe.local, _CACHE_KEY, None)
    return load_state()

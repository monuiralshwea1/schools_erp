"""الأرشيف الإلكتروني: مجلدات ومستندات مرتبطة بالطلاب والمعلمين والموظفين والامتحانات.

الملفات تُخزَّن على القرص داخل private/files/schoolspro/archive، ووصفها
(المجلد، الجهة المرتبطة، السنة، التصنيف، الوسوم…) يُخزَّن في مجموعة
``archiveDocuments`` داخل حالة النظام. الوصول كله محمي بصلاحية ``archive``.
"""
from __future__ import annotations

import base64
import binascii
import os
import re

import frappe

from . import engine
from .base import ApiError, find, require_record, route
from .utils import date_only, num, today_iso, uid

MAX_BYTES = 4 * 1024 * 1024
DEFAULT_CATEGORIES = [
    "وثائق الطلاب", "وثائق الموظفين", "وثائق الامتحانات", "شهادات ونتائج", "هويات وجوازات",
    "عقود واتفاقيات", "فواتير وسندات", "تقارير", "صور", "أخرى",
]
ENTITY_LABELS = {"student": "طالب", "staff": "معلم/موظف", "exam": "امتحان", "general": "عام"}
ALLOWED_EXT = {
    "pdf", "png", "jpg", "jpeg", "gif", "webp", "svg", "txt", "csv", "doc", "docx",
    "xls", "xlsx", "ppt", "pptx", "zip", "rar", "mp4", "mp3",
}
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp", "svg"}


# ───────────────────────── أدوات الملفات ─────────────────────────
def _dir() -> str:
    path = frappe.get_site_path("private", "files", "schoolspro", "archive")
    os.makedirs(path, exist_ok=True)
    return path


def _path(stored_name: str) -> str:
    safe = os.path.basename(str(stored_name or ""))
    if not safe:
        raise ApiError("ملف غير صالح")
    return os.path.join(_dir(), safe)


def _ext(filename: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(filename or "").rsplit(".", 1)[-1].lower())[:8] if "." in str(filename or "") else ""


def _write(stored_name: str, payload: bytes) -> None:
    with open(_path(stored_name), "wb") as handle:
        handle.write(payload)


def _remove(stored_name: str) -> None:
    try:
        os.remove(_path(stored_name))
    except OSError:
        pass


def _size_text(size) -> str:
    value = num(size)
    for unit in ("بايت", "ك.ب", "م.ب", "ج.ب"):
        if value < 1024 or unit == "ج.ب":
            return ("%d %s" % (value, unit)) if unit == "بايت" else ("%.1f %s" % (value, unit))
        value /= 1024.0
    return "%d بايت" % num(size)


def _tags(value) -> list:
    if isinstance(value, list):
        rows = value
    else:
        rows = str(value or "").replace("،", ",").split(",")
    result = []
    for row in rows:
        text = str(row or "").strip()[:40]
        if text and text not in result:
            result.append(text)
    return result[:12]


def _entity(state, entity_type, entity_id):
    """يتحقق من الجهة المرتبطة ويعيد بياناتها المخزَّنة مع المستند."""
    entity_type = entity_type if entity_type in ENTITY_LABELS else "general"
    if entity_type == "general":
        return {"entityType": "general", "entityId": "", "entityName": "", "entityCode": ""}
    collections = {"student": "students", "staff": "staff", "exam": "exams"}
    label = {"student": "الطالب", "staff": "الموظف", "exam": "الامتحان"}[entity_type]
    record = find(state.get(collections[entity_type]) or [], str(entity_id or ""))
    if not record:
        raise ApiError("%s غير موجود" % label, 404)
    return {"entityType": entity_type, "entityId": record.get("id"),
            "entityName": record.get("name") or "", "entityCode": record.get("code") or ""}


def _year_name(state, year_id) -> str:
    return next((str(row.get("name") or "") for row in state.get("academicYears") or []
                 if row.get("id") == year_id), "")


def _folder_ids(state, folder_id) -> list:
    """معرّفات المجلد وكل مجلداته الفرعية."""
    if not folder_id:
        return []
    folders = state.get("archiveFolders") or []
    result, pending = [], [str(folder_id)]
    while pending:
        current = pending.pop()
        if current in result:
            continue
        result.append(current)
        pending.extend(str(row.get("id")) for row in folders if row.get("parentId") == current)
    return result


def _folder_name(state, folder_id) -> str:
    return next((str(row.get("name") or "") for row in state.get("archiveFolders") or []
                 if row.get("id") == folder_id), "")


def _decorate(state, rows) -> list:
    """يضيف أسماء المجلد والسنة وتاريخاً مقروءاً لكل مستند."""
    years = {row.get("id"): row.get("name") for row in state.get("academicYears") or []}
    terms = {row.get("id"): row.get("name") for row in state.get("terms") or []}
    folders = {row.get("id"): row.get("name") for row in state.get("archiveFolders") or []}
    result = []
    for row in rows:
        item = dict(row)
        item["folderName"] = folders.get(row.get("folderId"), "")
        item["yearName"] = years.get(row.get("yearId"), "")
        item["termName"] = terms.get(row.get("termId"), "")
        item["entityLabel"] = ENTITY_LABELS.get(row.get("entityType"), "عام")
        item["sizeText"] = _size_text(row.get("size"))
        item["isImage"] = row.get("ext") in IMAGE_EXT
        result.append(item)
    return result


def _public(row) -> dict:
    clean = {key: value for key, value in row.items() if key != "storedName"}
    return clean


# ───────────────────────── نظرة عامة والمساعدة ─────────────────────────
@route("GET", r"/archive/overview")
def archive_overview(ctx):
    ctx.require("archive", "view")
    state = ctx.state
    rows = state.get("archiveDocuments") or []
    by_type = {key: 0 for key in ENTITY_LABELS}
    by_category, by_year = {}, {}
    for row in rows:
        by_type[row.get("entityType") or "general"] = by_type.get(row.get("entityType") or "general", 0) + 1
        category = str(row.get("category") or "غير مصنف")
        by_category[category] = by_category.get(category, 0) + 1
        year_name = _year_name(state, row.get("yearId")) or "بدون سنة"
        by_year[year_name] = by_year.get(year_name, 0) + 1
    recent = sorted(rows, key=lambda row: str(row.get("createdAt") or ""), reverse=True)[:6]
    return {"data": {
        "files": len(rows),
        "size": sum(num(row.get("size")) for row in rows),
        "sizeText": _size_text(sum(num(row.get("size")) for row in rows)),
        "folders": len(state.get("archiveFolders") or []),
        "students": len({row.get("entityId") for row in rows if row.get("entityType") == "student"}),
        "staff": len({row.get("entityId") for row in rows if row.get("entityType") == "staff"}),
        "exams": len({row.get("entityId") for row in rows if row.get("entityType") == "exam"}),
        "byType": by_type,
        "byCategory": [{"name": key, "count": value} for key, value in
                       sorted(by_category.items(), key=lambda pair: -pair[1])],
        "byYear": [{"name": key, "count": value} for key, value in
                   sorted(by_year.items(), key=lambda pair: -pair[1])],
        "recent": _decorate(state, recent),
        "entityLabels": ENTITY_LABELS,
    }}


@route("GET", r"/archive/options")
def archive_options(ctx):
    ctx.require("archive", "view")
    state = ctx.state
    existing_categories = [str(row.get("category") or "").strip() for row in state.get("archiveDocuments") or []]
    categories = []
    for name in DEFAULT_CATEGORIES + sorted(set(existing_categories)):
        if name and name not in categories:
            categories.append(name)
    tags = []
    for row in state.get("archiveDocuments") or []:
        for tag in row.get("tags") or []:
            if tag not in tags:
                tags.append(tag)
    grades = {row.get("id"): row.get("name") for row in state.get("grades") or []}
    sections = {row.get("id"): row.get("name") for row in state.get("sections") or []}
    students = [{
        "id": row.get("id"), "name": row.get("name"), "code": row.get("code") or "",
        "gradeName": grades.get(row.get("gradeId"), ""), "sectionName": sections.get(row.get("sectionId"), ""),
    } for row in state.get("students") or []]
    staff = [{
        "id": row.get("id"), "name": row.get("name"), "code": row.get("code") or "",
        "jobTitle": row.get("jobTitle") or "", "type": row.get("type") or "",
    } for row in state.get("staff") or []]
    exams = [{"id": row.get("id"), "name": row.get("name"), "type": row.get("type") or "",
              "yearId": row.get("yearId") or ""} for row in state.get("exams") or []]
    return {"data": {
        "students": sorted(students, key=lambda row: str(row.get("name") or "")),
        "staff": sorted(staff, key=lambda row: str(row.get("name") or "")),
        "exams": exams,
        "folders": sorted(state.get("archiveFolders") or [], key=lambda row: str(row.get("name") or "")),
        "categories": categories, "tags": tags[:100],
        "years": state.get("academicYears") or [], "terms": state.get("terms") or [],
        "entityLabels": ENTITY_LABELS, "maxBytes": MAX_BYTES,
    }}


# ───────────────────────── المجلدات ─────────────────────────
@route("GET", r"/archive/folders")
def archive_folders(ctx):
    ctx.require("archive", "view")
    state = ctx.state
    rows = state.get("archiveFolders") or []
    counts = {}
    for row in state.get("archiveDocuments") or []:
        counts[row.get("folderId") or ""] = counts.get(row.get("folderId") or "", 0) + 1
    data = []
    for row in rows:
        item = dict(row)
        item["filesCount"] = counts.get(row.get("id"), 0)
        item["entityLabel"] = ENTITY_LABELS.get(row.get("entityType"), "")
        item["parentName"] = _folder_name(state, row.get("parentId"))
        data.append(item)
    return {"data": sorted(data, key=lambda row: (str(row.get("parentId") or ""), str(row.get("name") or "")))}


@route("POST", r"/archive/folders")
def archive_folder_save(ctx):
    state = ctx.state
    body = ctx.body
    folder_id = str(body.get("id") or "").strip()
    ctx.require("archive", "edit" if folder_id else "add")
    name = str(body.get("name") or "").strip()
    if not name:
        raise ApiError("اسم المجلد مطلوب")
    if len(name) > 80:
        raise ApiError("اسم المجلد طويل جداً")
    rows = state.setdefault("archiveFolders", [])
    current = require_record(rows, folder_id, "المجلد") if folder_id else None
    parent_id = str(body.get("parentId") or "").strip()
    if parent_id:
        require_record(rows, parent_id, "المجلد الأب")
        if parent_id in _folder_ids(state, folder_id):
            raise ApiError("لا يمكن نقل المجلد داخل نفسه")
    for row in rows:
        if row.get("id") != folder_id and str(row.get("name")) == name and \
                str(row.get("parentId") or "") == parent_id:
            raise ApiError("يوجد مجلد بنفس الاسم في هذا المستوى")
    entity_type = str(body.get("entityType") or "").strip()
    if entity_type and entity_type not in ENTITY_LABELS:
        raise ApiError("نوع الجهة المرتبطة غير صحيح")
    values = {"name": name, "parentId": parent_id, "entityType": entity_type,
              "notes": str(body.get("notes") or "").strip()[:500]}
    if current:
        current.update(values)
        current["updatedAt"] = engine.now_iso()
        record = current
    else:
        record = {"id": uid("af_"), **values, "system": False,
                  "createdAt": engine.now_iso(), "createdBy": ctx.user.get("name") or ""}
        rows.append(record)
    ctx.audit("update" if current else "create", "archive", "archiveFolders", record["id"],
              "مجلد أرشيف: %s" % name)
    ctx.commit()
    return {"data": record, "message": "تم حفظ المجلد"}


@route("POST", r"/archive/folders/(?P<folder_id>[^/]+)/delete")
def archive_folder_delete(ctx, folder_id):
    ctx.require("archive", "delete")
    state = ctx.state
    rows = state.setdefault("archiveFolders", [])
    record = require_record(rows, folder_id, "المجلد")
    if record.get("system"):
        raise ApiError("مجلد نظامي لا يمكن حذفه — يمكن إعادة تسميته")
    if any(row.get("parentId") == folder_id for row in rows):
        raise ApiError("لا يمكن حذف مجلد يحتوي مجلدات فرعية")
    if any(row.get("folderId") == folder_id for row in state.get("archiveDocuments") or []):
        raise ApiError("لا يمكن حذف مجلد يحتوي مستندات — انقل المستندات أولاً")
    rows.remove(record)
    ctx.audit("delete", "archive", "archiveFolders", folder_id, "حذف مجلد %s" % record.get("name"))
    ctx.commit()
    return {"ok": True, "message": "تم حذف المجلد"}


# ───────────────────────── المستندات ─────────────────────────
def _filtered(state, query):
    rows = list(state.get("archiveDocuments") or [])
    search = str(query.get("q") or "").strip().lower()
    entity_type = str(query.get("entityType") or "").strip()
    entity_id = str(query.get("entityId") or "").strip()
    folder_id = str(query.get("folderId") or "").strip()
    category = str(query.get("category") or "").strip()
    year_id = str(query.get("yearId") or "").strip()
    term_id = str(query.get("termId") or "").strip()
    tag = str(query.get("tag") or "").strip()
    ext = str(query.get("ext") or "").strip().lower()
    date_from = date_only(query.get("from"))
    date_to = date_only(query.get("to"))
    folder_scope = set(_folder_ids(state, folder_id))

    def matches(row):
        if entity_type and (row.get("entityType") or "general") != entity_type:
            return False
        if entity_id and row.get("entityId") != entity_id:
            return False
        if folder_scope and row.get("folderId") not in folder_scope:
            return False
        if category and str(row.get("category") or "") != category:
            return False
        if year_id and row.get("yearId") != year_id:
            return False
        if term_id and row.get("termId") != term_id:
            return False
        if tag and tag not in (row.get("tags") or []):
            return False
        if ext and row.get("ext") != ext:
            return False
        item_date = str(row.get("date") or "")
        if date_from and item_date and item_date < date_from:
            return False
        if date_to and item_date and item_date > date_to:
            return False
        if date_from and not item_date:
            return False
        if search:
            haystack = " ".join([
                str(row.get("title") or ""), str(row.get("fileName") or ""),
                str(row.get("entityName") or ""), str(row.get("entityCode") or ""),
                str(row.get("notes") or ""), " ".join(row.get("tags") or []),
                str(row.get("category") or ""), _folder_name(state, row.get("folderId")),
            ]).lower()
            if search not in haystack:
                return False
        return True

    return [row for row in rows if matches(row)]


def _sorted(rows, sort):
    keys = {
        "newest": lambda row: str(row.get("createdAt") or row.get("date") or ""),
        "oldest": lambda row: str(row.get("createdAt") or row.get("date") or ""),
        "title": lambda row: str(row.get("title") or ""),
        "size": lambda row: num(row.get("size")),
        "date": lambda row: str(row.get("date") or ""),
    }
    key = keys.get(str(sort or "newest"), keys["newest"])
    return sorted(rows, key=key, reverse=str(sort or "newest") not in ("oldest", "title"))


@route("GET", r"/archive/files")
def archive_files(ctx):
    ctx.require("archive", "view")
    state = ctx.state
    rows = _sorted(_filtered(state, ctx.query), ctx.query.get("sort"))
    total = len(rows)
    limit = max(1, min(int(num(ctx.query.get("limit"), 200)), 1000))
    offset = max(0, int(num(ctx.query.get("offset"), 0)))
    page = rows[offset:offset + limit]
    return {"data": {
        "rows": _decorate(state, [(_public(row)) for row in page]),
        "total": total, "offset": offset, "limit": limit,
        "size": sum(num(row.get("size")) for row in rows),
        "sizeText": _size_text(sum(num(row.get("size")) for row in rows)),
    }}


@route("GET", r"/archive/files/(?P<file_id>[^/]+)/content")
def archive_file_content(ctx, file_id):
    ctx.require("archive", "view")
    state = ctx.state
    row = require_record(state.get("archiveDocuments") or [], file_id, "المستند")
    if not os.path.exists(_path(row.get("storedName"))):
        raise ApiError("الملف غير موجود على الخادم — أعد رفعه", 404)
    with open(_path(row.get("storedName")), "rb") as handle:
        payload = handle.read()
    return {"data": {
        "id": row.get("id"), "fileName": row.get("fileName"), "mime": row.get("mime") or "application/octet-stream",
        "size": row.get("size"), "ext": row.get("ext"), "title": row.get("title"),
        "data": base64.b64encode(payload).decode("ascii"),
    }}


@route("POST", r"/archive/files")
def archive_file_upload(ctx):
    ctx.require("archive", "add")
    state = ctx.state
    body = ctx.body
    file_name = os.path.basename(str(body.get("fileName") or "").strip())
    if not file_name:
        raise ApiError("اختر ملفاً للرفع")
    ext = _ext(file_name)
    if not ext or ext not in ALLOWED_EXT:
        raise ApiError("نوع الملف غير مدعوم — الأنواع المسموحة: %s" % "، ".join(sorted(ALLOWED_EXT)))
    raw = str(body.get("data") or "")
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        payload = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError("تعذر قراءة الملف — أعد المحاولة")
    if not payload:
        raise ApiError("الملف فارغ")
    if len(payload) > MAX_BYTES:
        raise ApiError("حجم الملف يتجاوز %s" % _size_text(MAX_BYTES))

    entity_type = str(body.get("entityType") or "general")
    entity = _entity(state, entity_type, body.get("entityId"))
    folder_id = str(body.get("folderId") or "").strip()
    if folder_id:
        require_record(state.get("archiveFolders") or [], folder_id, "المجلد")
    year_id = str(body.get("yearId") or "").strip()
    if year_id and not find(state.get("academicYears") or [], year_id):
        raise ApiError("العام الدراسي غير موجود")
    if not year_id:
        year_id = (engine.current_year(state) or {}).get("id") or ""
    term_id = str(body.get("termId") or "").strip()
    if term_id and not find(state.get("terms") or [], term_id):
        raise ApiError("الفترة الدراسية غير موجودة")

    stored_name = "%s.%s" % (uid("f_"), ext)
    _write(stored_name, payload)
    record = {
        "id": uid("doc_"), "title": str(body.get("title") or "").strip()[:160] or file_name[:160],
        "fileName": file_name[:180], "storedName": stored_name, "ext": ext,
        "mime": str(body.get("mime") or "").strip()[:100] or "application/octet-stream",
        "size": len(payload), "folderId": folder_id,
        "category": str(body.get("category") or "").strip()[:80],
        "yearId": year_id, "termId": term_id,
        "tags": _tags(body.get("tags")),
        "notes": str(body.get("notes") or "").strip()[:1000],
        "date": date_only(body.get("date")) or today_iso(),
        **entity,
        "createdAt": engine.now_iso(), "createdBy": ctx.user.get("name") or "",
    }
    state.setdefault("archiveDocuments", []).append(record)
    ctx.audit("create", "archive", "archiveDocuments", record["id"],
              "أرشفة %s (%s) — %s" % (record["title"], _size_text(record["size"]),
                                      record.get("entityName") or "عام"))
    try:
        ctx.commit()
    except Exception:
        _remove(stored_name)
        raise
    return {"data": _decorate(state, [_public(record)])[0], "message": "تمت أرشفة الملف"}


@route("POST", r"/archive/files/(?P<file_id>[^/]+)")
def archive_file_update(ctx, file_id):
    ctx.require("archive", "edit")
    state = ctx.state
    rows = state.get("archiveDocuments") or []
    record = require_record(rows, file_id, "المستند")
    body = ctx.body
    if body.get("title") is not None:
        title = str(body.get("title") or "").strip()
        if not title:
            raise ApiError("عنوان المستند مطلوب")
        record["title"] = title[:160]
    if body.get("folderId") is not None:
        folder_id = str(body.get("folderId") or "").strip()
        if folder_id:
            require_record(state.get("archiveFolders") or [], folder_id, "المجلد")
        record["folderId"] = folder_id
    if body.get("category") is not None:
        record["category"] = str(body.get("category") or "").strip()[:80]
    if body.get("yearId") is not None:
        year_id = str(body.get("yearId") or "").strip()
        if year_id and not find(state.get("academicYears") or [], year_id):
            raise ApiError("العام الدراسي غير موجود")
        record["yearId"] = year_id
    if body.get("termId") is not None:
        term_id = str(body.get("termId") or "").strip()
        if term_id and not find(state.get("terms") or [], term_id):
            raise ApiError("الفترة الدراسية غير موجودة")
        record["termId"] = term_id
    if body.get("tags") is not None:
        record["tags"] = _tags(body.get("tags"))
    if body.get("notes") is not None:
        record["notes"] = str(body.get("notes") or "").strip()[:1000]
    if body.get("date") is not None:
        record["date"] = date_only(body.get("date")) or record.get("date") or today_iso()
    if body.get("entityType") is not None or body.get("entityId") is not None:
        record.update(_entity(state, body.get("entityType") or record.get("entityType") or "general",
                              body.get("entityId") if body.get("entityId") is not None else record.get("entityId")))
    record["updatedAt"] = engine.now_iso()
    record["updatedBy"] = ctx.user.get("name") or ""
    ctx.audit("update", "archive", "archiveDocuments", file_id, "تعديل بيانات المستند %s" % record.get("title"))
    ctx.commit()
    return {"data": _decorate(state, [_public(record)])[0], "message": "تم تحديث المستند"}


@route("POST", r"/archive/files/(?P<file_id>[^/]+)/delete")
def archive_file_delete(ctx, file_id):
    ctx.require("archive", "delete")
    state = ctx.state
    rows = state.get("archiveDocuments") or []
    record = require_record(rows, file_id, "المستند")
    rows.remove(record)
    _remove(record.get("storedName"))
    ctx.audit("delete", "archive", "archiveDocuments", file_id, "حذف مستند %s" % record.get("title"))
    ctx.commit()
    return {"ok": True, "message": "تم حذف المستند"}


@route("GET", r"/archive/groups")
def archive_groups(ctx):
    """تجميع المستندات حسب الطالب أو الموظف أو الامتحان (تبويبات الأرشيف)."""
    ctx.require("archive", "view")
    state = ctx.state
    entity_type = str(ctx.query.get("type") or "student")
    if entity_type not in ENTITY_LABELS:
        raise ApiError("نوع التجميع غير صحيح")
    grouped = {}
    for row in state.get("archiveDocuments") or []:
        if (row.get("entityType") or "general") != entity_type:
            continue
        key = row.get("entityId") or ""
        bucket = grouped.setdefault(key, {
            "entityId": key, "entityName": row.get("entityName") or "—",
            "entityCode": row.get("entityCode") or "", "files": 0, "size": 0,
            "lastDate": "", "categories": [],
        })
        bucket["files"] += 1
        bucket["size"] += num(row.get("size"))
        stamp = str(row.get("createdAt") or row.get("date") or "")
        if stamp > bucket["lastDate"]:
            bucket["lastDate"] = stamp
        category = str(row.get("category") or "غير مصنف")
        if category not in bucket["categories"]:
            bucket["categories"].append(category)
    rows = sorted(grouped.values(), key=lambda row: -row["files"])
    for row in rows:
        row["sizeText"] = _size_text(row["size"])
        row["entityLabel"] = ENTITY_LABELS.get(entity_type, "")
    return {"data": {"type": entity_type, "label": ENTITY_LABELS.get(entity_type, ""), "rows": rows}}

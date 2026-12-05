"""واجهة نظام المدارس الذكي (SCHOOLS PRO) — نقطة دخول واحدة لكل عمليات الواجهة.

النظام مستقل تماماً: مستخدموه وصلاحياته وبياناته داخل جدول الحالة الخاص
بالتطبيق، ولا يعتمد على DocTypes.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime

import frappe

from . import engine, store
from .base import ApiError, Ctx, ROUTES, find, require_record, route
from .defaults import (ALL_VIEW, LEVEL_LABELS, MODULES, MODULE_GROUPS, ROLE_PRESETS,
                       resolved_settings)
from .utils import (add_days, date_only, hash_password, is_legacy_plain, num, round2,
                    sign_token, today_iso, uid, verify_password, verify_token)

MAX_ATTEMPTS = 6
LOCK_WINDOW = 15 * 60

COLLECTION_MODULE = {
    "users": "users",
    "roles": "users",
    "academicYears": "setup",
    "terms": "setup",
    "divisions": "setup",
    "grades": "setup",
    "sections": "setup",
    "subjects": "setup",
    "students": "students",
    "guardians": "students",
    "studentYearRecords": "students",
    "promotions": "students",
    "attendance": "students",
    "staff": "staff",
    "staffAttendance": "staff",
    "biometricDevices": "staff",
    "biometricPunches": "staff",
    "leaves": "staff",
    "payrollRuns": "staff",
    "teacherAssignments": "staff",
    "exams": "control",
    "examSchedules": "control",
    "examCommittees": "control",
    "marks": "control",
    "activities": "activities",
    "activitySubscriptions": "activities",
    "routes": "transport",
    "transportSubscriptions": "transport",
    "feeTypes": "finance",
    "feeStructures": "finance",
    "studentInvoices": "finance",
    "studentInstallments": "finance",
    "feePayments": "finance",
    "discounts": "finance",
    "studentDiscounts": "finance",
    "carryForwards": "finance",
    "accounts": "accounts",
    "journalEntries": "accounts",
    "cashboxes": "accounts",
    "cashMoves": "accounts",
    "items": "stores",
    "itemCategories": "stores",
    "units": "stores",
    "warehouses": "stores",
    "suppliers": "stores",
    "stockMoves": "stores",
    "stocktakes": "stores",
    "purchaseInvoices": "stores",
    "messages": "sms",
    "messageTemplates": "sms",
    "archiveFolders": "archive",
    "archiveDocuments": "archive",
}

MASTER_COLLECTIONS = set(COLLECTION_MODULE)

NUMERIC_FIELDS = (
    "order", "capacity", "maxMark", "passMark", "amount", "total", "paid", "due",
    "fee", "price", "cost", "qty", "rate", "salary", "installmentCount", "weight",
    "discount", "lateAfterMinutes", "opening", "percent", "graceMinutes",
)


# ───────────────────────── المصادقة ─────────────────────────
def _token_header():
    token = frappe.get_request_header("X-Schoolspro-Token") or ""
    if not token:
        header = frappe.get_request_header("Authorization") or ""
        if header.lower().startswith("bearer "):
            candidate = header[7:].strip()
            if candidate.count(".") == 2:
                token = candidate
    return token


def _current_user(ctx):
    token = _token_header()
    payload = verify_token(store.get_secret(), token)
    if not payload:
        raise ApiError("يجب تسجيل الدخول مرة أخرى", 401)
    revoked = set(ctx.state.get("revokedTokens") or [])
    revoked.update(frappe.cache().get_value("schoolspro_revoked") or [])
    if payload.get("jti") in revoked:
        raise ApiError("يجب تسجيل الدخول مرة أخرى", 401)
    user = next((u for u in ctx.state.get("users") or [] if u.get("id") == payload.get("uid")), None)
    if not user or user.get("disabled"):
        raise ApiError("الحساب غير متاح", 401)
    ctx.user = user
    ctx.token = token
    frappe.local.schoolspro_user = user
    return user


def _token_for(user):
    return sign_token(store.get_secret(), {"uid": user["id"], "role": user.get("role")}, 12 * 3600)


def password_issues(password, username=""):
    issues = []
    text = str(password or "")
    if len(text) < 8:
        issues.append("كلمة المرور يجب أن تكون 8 أحرف على الأقل")
    if username and text.lower() == str(username).lower():
        issues.append("يجب ألا تكون كلمة المرور مطابقة لاسم المستخدم")
    if not re.search(r"[A-Za-z\u0600-\u06FF]", text):
        issues.append("يجب أن تحتوي على حرف واحد على الأقل")
    return issues


@route("GET", r"/health", auth=False)
def health(ctx):
    return {"ok": True, "app": "schools_erp", "system": "schoolspro"}


@route("GET", r"/auth/setup-status", auth=False)
def auth_setup_status(ctx):
    users = ctx.state.get("users") or []
    has_admin = any(u.get("role") == "admin" and (u.get("passwordHash") or u.get("password")) for u in users)
    return {"setupRequired": not has_admin,
            "schoolName": (ctx.state.get("settings") or {}).get("schoolName") or ""}


@route("POST", r"/auth/setup", auth=False)
def auth_setup(ctx):
    users = ctx.state.setdefault("users", [])
    if any(u.get("role") == "admin" and (u.get("passwordHash") or u.get("password")) for u in users):
        raise ApiError("تم إعداد النظام مسبقاً", 409)
    body = ctx.body
    name, username, password = body.get("name"), body.get("username"), body.get("password")
    if not name or not username:
        raise ApiError("الاسم واسم الدخول مطلوبان")
    issues = password_issues(password, username)
    if issues:
        raise ApiError(" — ".join(issues))
    admin = {
        "id": uid("u_"), "name": name, "username": username, "role": "admin", "permissions": {},
        "phone": "", "email": "", "passwordHash": hash_password(password),
        "mustChangePassword": False, "createdAt": engine.now_iso(), "active": True,
    }
    users.append(admin)
    if body.get("schoolName"):
        ctx.state["settings"]["schoolName"] = str(body["schoolName"]).strip()
    ctx.state["settings"]["setupComplete"] = True
    engine.add_audit(ctx.state, admin, "setup", "users", "users", admin["id"], "إنشاء حساب مدير النظام")
    ctx.commit()
    return {"token": _token_for(admin), "user": engine.sanitize_user(ctx.state, admin), "setupComplete": True}


def _attempt_key(username):
    address = frappe.local.request.remote_addr if getattr(frappe.local, "request", None) else ""
    return "schoolspro_login:%s:%s" % (address, str(username).lower())


@route("POST", r"/auth/login", auth=False)
def auth_login(ctx):
    username, password = ctx.body.get("username"), ctx.body.get("password")
    if not username or not password:
        raise ApiError("اسم المستخدم وكلمة المرور مطلوبان")
    key = _attempt_key(username)
    cache = frappe.cache()
    if (cache.get_value(key) or 0) >= MAX_ATTEMPTS:
        raise ApiError("تم إيقاف المحاولات مؤقتاً. أعد المحاولة بعد 15 دقيقة", 429)
    user = next((u for u in ctx.state.get("users") or []
                 if str(u.get("username") or "").lower() == str(username).lower()
                 or str(u.get("email") or "").lower() == str(username).lower()), None)
    stored = (user or {}).get("passwordHash") or (user or {}).get("password")
    if not user or user.get("disabled") or not verify_password(password, stored):
        cache.set_value(key, (cache.get_value(key) or 0) + 1, expires_in_sec=LOCK_WINDOW)
        raise ApiError("اسم المستخدم أو كلمة المرور غير صحيحة", 401)
    cache.delete_value(key)
    if is_legacy_plain(stored):
        user["passwordHash"] = hash_password(password)
        user.pop("password", None)
    user["lastLoginAt"] = engine.now_iso()
    engine.add_audit(ctx.state, user, "login", "users", "users", user.get("id"), "تسجيل دخول ناجح")
    ctx.commit()
    return {"token": _token_for(user), "user": engine.sanitize_user(ctx.state, user),
            "mustChangePassword": bool(user.get("mustChangePassword"))}


@route("POST", r"/auth/logout")
def auth_logout(ctx):
    payload = verify_token(store.get_secret(), ctx.token)
    if payload and payload.get("jti"):
        revoked = ctx.state.setdefault("revokedTokens", [])
        revoked.append(payload["jti"])
        del revoked[:-3000]
        try:
            cache_revoked = frappe.cache().get_value("schoolspro_revoked") or []
            cache_revoked.append(payload["jti"])
            frappe.cache().set_value("schoolspro_revoked", cache_revoked[-3000:])
        except Exception:
            pass
    ctx.audit("logout", "users", "users", ctx.user.get("id"), "تسجيل خروج")
    ctx.commit()
    return {"ok": True}


@route("GET", r"/auth/me")
def auth_me(ctx):
    return {"user": engine.sanitize_user(ctx.state, ctx.user)}


@route("POST", r"/auth/change-password")
def auth_change_password(ctx):
    user = ctx.user
    if not verify_password(ctx.body.get("currentPassword") or "",
                           user.get("passwordHash") or user.get("password")):
        raise ApiError("كلمة المرور الحالية غير صحيحة")
    issues = password_issues(ctx.body.get("newPassword"), user.get("username"))
    if issues:
        raise ApiError(" — ".join(issues))
    user["passwordHash"] = hash_password(ctx.body["newPassword"])
    user.pop("password", None)
    user["mustChangePassword"] = False
    ctx.audit("update", "users", "users", user.get("id"), "تغيير كلمة المرور")
    ctx.commit()
    return {"ok": True, "message": "تم تحديث كلمة المرور"}


# ───────────────────────── التهيئة العامة ─────────────────────────
def _years(ctx):
    return sorted(ctx.state.get("academicYears") or [], key=lambda row: str(row.get("from") or ""), reverse=True)


def _terms(ctx, year_id=""):
    rows = [row for row in ctx.state.get("terms") or [] if not year_id or row.get("yearId") == year_id]
    return sorted(rows, key=lambda row: (str(row.get("yearId") or ""), str(row.get("order") or 0)))


@route("GET", r"/bootstrap")
def bootstrap(ctx):
    state = ctx.state
    user = ctx.user
    return {
        "user": engine.sanitize_user(state, user),
        "permissions": engine.user_permissions(state, user),
        "modules": engine.visible_modules(state, user),
        "moduleGroups": MODULE_GROUPS,
        "levels": LEVEL_LABELS,
        "roles": engine.role_defs(state),
        "settings": ctx.settings,
        "years": _years(ctx),
        "terms": _terms(ctx),
        "divisions": state.get("divisions") or [],
        "grades": state.get("grades") or [],
        "sections": state.get("sections") or [],
        "subjects": state.get("subjects") or [],
        "staff": state.get("staff") or [],
        "feeTypes": state.get("feeTypes") or [],
        "feeStructures": state.get("feeStructures") or [],
        "guardians": state.get("guardians") or [],
        "cashboxes": state.get("cashboxes") or [],
        "accounts": state.get("accounts") or [],
        "accountMappings": ctx.settings.get("accountMappings") or {},
        "accountTypes": {"asset": "أصول", "liability": "التزامات", "equity": "حقوق ملكية",
                         "revenue": "إيرادات", "expense": "مصروفات"},
        "items": state.get("items") or [],
        "units": state.get("units") or [],
        "itemCategories": state.get("itemCategories") or [],
        "warehouses": state.get("warehouses") or [],
        "routes": state.get("routes") or [],
        "activities": state.get("activities") or [],
        "exams": state.get("exams") or [],
        "messageTemplates": state.get("messageTemplates") or [],
        "users": [{key: value for key, value in row.items() if key not in ("password", "passwordHash")}
                  for row in state.get("users") or []],
        "summary": engine.summary(state),
        "notifications": engine.build_notifications(state, ctx.settings),
        "counts": {
            name: len(state.get(name) or []) for name in
            ("students", "staff", "guardians", "studentInvoices", "studentInstallments", "feePayments",
             "items", "routes", "activities", "exams", "messages", "archiveDocuments",
             "archiveFolders")
        },
        "brand": {"name": "المدارس الذكي", "code": "SP-Schools"},
    }


@route("GET", r"/summary")
def summary(ctx):
    return engine.summary(ctx.state)


# ───────────────────────── المجموعات ─────────────────────────
def _rows(state, name):
    rows = state.get(name) or []
    return rows if isinstance(rows, list) else []


@route("GET", r"/collections/(?P<name>[a-zA-Z]+)")
def collections_list(ctx, name):
    if name not in MASTER_COLLECTIONS:
        raise ApiError("المجموعة غير متاحة", 404)
    ctx.require(COLLECTION_MODULE[name], "view")
    search = str(ctx.query.get("search") or "").strip().lower()
    rows = list(_rows(ctx.state, name))
    if search:
        rows = [row for row in rows if search in json.dumps(row, ensure_ascii=False).lower()]
    key = lambda row: str(row.get("name") or row.get("title") or row.get("date") or  # noqa: E731
                          row.get("username") or row.get("createdAt") or "")
    rows.sort(key=key)
    limit = int(num(ctx.query.get("limit"), 1000))
    return {"data": rows[:limit]}


def _clean_text(value):
    return str(value).strip() if value is not None else ""


def _validate(state, name, payload, current):
    clean = dict(payload or {})
    clean.pop("passwordHash", None)
    for field, value in list(clean.items()):
        if isinstance(value, str):
            clean[field] = value.strip()
    for field in NUMERIC_FIELDS:
        if field in clean and clean[field] is not None:
            clean[field] = num(clean[field])

    def fail(message):
        raise ApiError(message)

    if name == "academicYears":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم العام الدراسي مطلوب")
        clean["from"] = date_only(clean.get("from")) or (current or {}).get("from") or ""
        clean["to"] = date_only(clean.get("to")) or (current or {}).get("to") or ""
        if not clean["from"] or not clean["to"]:
            fail("تاريخ بداية ونهاية العام مطلوبان")
        if clean["to"] < clean["from"]:
            fail("تاريخ النهاية يجب أن يكون بعد البداية")
        for row in state.get("academicYears") or []:
            if row.get("name") == clean["name"] and row.get("id") != (current or {}).get("id"):
                fail("اسم العام الدراسي مستخدم مسبقاً")
    elif name == "terms":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        clean["yearId"] = clean.get("yearId") or (current or {}).get("yearId") or ""
        if not clean["name"]:
            fail("اسم الفترة مطلوب")
        if not clean["yearId"]:
            fail("العام الدراسي مطلوب")
        for row in state.get("terms") or []:
            if (row.get("yearId") == clean["yearId"] and row.get("name") == clean["name"]
                    and row.get("id") != (current or {}).get("id")):
                fail("اسم الفترة مستخدم في نفس العام")
    elif name == "grades":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم الصف مطلوب")
        for row in state.get("grades") or []:
            if row.get("name") == clean["name"] and row.get("id") != (current or {}).get("id"):
                fail("اسم الصف مستخدم مسبقاً")
    elif name == "sections":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        clean["gradeId"] = clean.get("gradeId") or (current or {}).get("gradeId") or ""
        if not clean["name"]:
            fail("اسم الشعبة مطلوب")
        if not clean["gradeId"]:
            fail("الصف الدراسي مطلوب")
        for row in state.get("sections") or []:
            if (row.get("gradeId") == clean["gradeId"] and row.get("name") == clean["name"]
                    and row.get("id") != (current or {}).get("id")):
                fail("توجد شعبة بنفس الاسم في هذا الصف")
    elif name == "subjects":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم المادة مطلوب")
        code = str(clean.get("code") or "").strip().upper()
        clean["code"] = code
        if code:
            for row in state.get("subjects") or []:
                if str(row.get("code") or "").upper() == code and row.get("id") != (current or {}).get("id"):
                    fail("رمز المادة مستخدم مسبقاً")
    elif name == "divisions":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم القسم مطلوب")
        for row in state.get("divisions") or []:
            if row.get("name") == clean["name"] and row.get("id") != (current or {}).get("id"):
                fail("اسم القسم مستخدم مسبقاً")
    elif name == "users":
        username = clean.get("username") or (current or {}).get("username") or ""
        if not username:
            fail("اسم الدخول مطلوب")
        if not re.match(r"^[A-Za-z0-9_.@-]{3,60}$", username):
            fail("اسم الدخول يجب أن يكون 3 أحرف على الأقل (حروف إنجليزية أو أرقام)")
        clean["username"] = username
        for row in state.get("users") or []:
            if str(row.get("username")).lower() == username.lower() and row.get("id") != (current or {}).get("id"):
                fail("اسم الدخول مستخدم مسبقاً")
        role = clean.get("role") or (current or {}).get("role") or "viewer"
        if role != "admin" and role not in engine.role_defs(state):
            fail("الدور غير موجود")
        if role == "admin" and (current or {}).get("role") != "admin":
            actor = getattr(frappe.local, "schoolspro_user", None) or {}
            if actor.get("role") != "admin":
                fail("لا يمكن منح دور مدير النظام إلا بواسطة مدير النظام")
        clean["role"] = role
        if "permissions" in clean and not isinstance(clean["permissions"], dict):
            fail("صيغة الصلاحيات غير صحيحة")
    elif name == "roles":
        key = clean.get("key") or (current or {}).get("key")
        if not key or not re.match(r"^[a-z0-9_]{3,40}$", str(key)):
            fail("مفتاح الدور يجب أن يكون حروفاً إنجليزية صغيرة وأرقاماً")
        clean["key"] = key
        if not isinstance(clean.get("modules"), dict) and clean.get("modules") != "all":
            fail("صلاحيات الدور غير صحيحة")
    elif name == "students":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم الطالب مطلوب")
        year = engine.current_year(state) or {}
        if not clean.get("yearId"):
            clean["yearId"] = year.get("id") or (current or {}).get("yearId") or ""
        if not clean.get("code") and not (current or {}).get("code"):
            clean["code"] = engine.next_number(state, "student", "STU", 4,
                                                str(year.get("name") or today_iso())[:4])
        section_id = str(clean.get("sectionId") or (current or {}).get("sectionId") or "")
        if section_id:
            section = find(state.get("sections") or [], section_id)
            if not section:
                fail("الشعبة غير موجودة")
            clean["gradeId"] = section.get("gradeId")
        guardian_id = str(clean.get("guardianId") or "")
        if guardian_id and not find(state.get("guardians") or [], guardian_id):
            fail("ولي الأمر غير موجود")
        if not guardian_id and (clean.get("guardianName") or clean.get("guardianPhone")):
            phone = str(clean.get("guardianPhone") or "").strip()
            guardians = state.setdefault("guardians", [])
            existing = next((row for row in guardians if phone and row.get("phone") == phone), None)
            if not existing:
                existing = {"id": uid("grd_"), "name": str(clean.get("guardianName") or "ولي أمر").strip(),
                            "phone": phone, "whatsapp": phone, "email": "", "address": "",
                            "relation": "والد", "createdAt": engine.now_iso()}
                guardians.append(existing)
            clean["guardianId"] = existing["id"]
        clean["status"] = clean.get("status") or (current or {}).get("status") or "active"
        if clean["status"] not in ("active", "inactive", "withdrawn", "graduated"):
            fail("حالة الطالب غير صحيحة")
        clean.setdefault("enrollDate", (current or {}).get("enrollDate") or today_iso())
    elif name == "staff":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم الموظف مطلوب")
        if not clean.get("code") and not (current or {}).get("code"):
            clean["code"] = engine.next_number(state, "staff", "STF", 4)
        clean["type"] = clean.get("type") or (current or {}).get("type") or "teacher"
        clean["status"] = clean.get("status") or (current or {}).get("status") or "active"
        clean.setdefault("salary", num((current or {}).get("salary")))
        clean.setdefault("allowances", num((current or {}).get("allowances")))
        clean.setdefault("deductions", num((current or {}).get("deductions")))
    elif name == "feeStructures":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم هيكل الرسوم مطلوب")
        items = clean.get("items")
        if items is not None:
            if not isinstance(items, list):
                fail("بنود الرسوم غير صحيحة")
            clean["items"] = [{"name": str((row or {}).get("name") or "").strip(),
                               "amount": num((row or {}).get("amount")),
                               "feeTypeId": str((row or {}).get("feeTypeId") or ""),
                               "accountId": str((row or {}).get("accountId") or "")}
                              for row in items if str((row or {}).get("name") or "").strip()]
            if not clean["items"]:
                fail("أضف بنداً واحداً على الأقل")
        clean["total"] = round2(sum(num(row.get("amount")) for row in clean.get("items") or []))
        installments = clean.get("installments")
        if installments is not None:
            if not isinstance(installments, list):
                fail("خطة الأقساط غير صحيحة")
            clean["installments"] = [{
                "name": str((row or {}).get("name") or "").strip() or ("القسط %d" % (index + 1)),
                "percent": num((row or {}).get("percent")),
                "dueDate": date_only((row or {}).get("dueDate")),
            } for index, row in enumerate(installments)]
            percents = sum(num(row.get("percent")) for row in clean["installments"])
            if clean["installments"] and abs(percents - 100) > 0.5 and clean["total"]:
                fail("مجموع نسب الأقساط يجب أن يساوي 100%% (الحالي %s%%)" % percents)
        year = engine.current_year(state) or {}
        clean.setdefault("yearId", (current or {}).get("yearId") or year.get("id") or "")
        clean.setdefault("active", (current or {}).get("active", True))
    elif name == "exams":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم الامتحان مطلوب")
        clean["from"] = date_only(clean.get("from")) or (current or {}).get("from") or ""
        clean["to"] = date_only(clean.get("to")) or (current or {}).get("to") or ""
        clean["type"] = clean.get("type") or (current or {}).get("type") or "monthly"
        clean["status"] = clean.get("status") or (current or {}).get("status") or "open"
        year = engine.current_year(state) or {}
        clean.setdefault("yearId", (current or {}).get("yearId") or year.get("id") or "")
    elif name == "routes":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم خط السير مطلوب")
        clean.setdefault("fee", num((current or {}).get("fee")))
        clean.setdefault("capacity", num((current or {}).get("capacity"), 30))
    elif name == "activities":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم النشاط مطلوب")
        clean.setdefault("fee", num((current or {}).get("fee")))
        clean.setdefault("capacity", num((current or {}).get("capacity"), 30))
    elif name == "items":
        clean["name"] = clean.get("name") or (current or {}).get("name") or ""
        if not clean["name"]:
            fail("اسم الصنف مطلوب")
        if not clean.get("code") and not (current or {}).get("code"):
            clean["code"] = "IT-%04d" % (len(state.get("items") or []) + 1)
    return clean


@route("POST", r"/collections/(?P<name>[a-zA-Z]+)")
def collections_save(ctx, name):
    if name not in MASTER_COLLECTIONS:
        raise ApiError("المجموعة غير متاحة", 404)
    body = dict(ctx.body or {})
    record_id = str(body.get("id") or "").strip()
    ctx.require(COLLECTION_MODULE[name], "edit" if record_id else "add")
    rows = ctx.state.setdefault(name, [])
    if name == "roles" and not record_id:
        key_value = str(body.get("key") or "").strip()
        record_id = next((str(row.get("id")) for row in rows if str(row.get("key")) == key_value), "") \
            if key_value else ""
    current = next((row for row in rows if row.get("id") == record_id), None) if record_id else None
    if record_id and not current:
        raise ApiError("السجل غير موجود", 404)
    clean = _validate(ctx.state, name, body, current)
    now = engine.now_iso()

    if name == "users":
        if body.get("password"):
            issues = password_issues(body["password"], clean.get("username"))
            if issues:
                raise ApiError(" — ".join(issues))
            clean["passwordHash"] = hash_password(body["password"])
            clean["mustChangePassword"] = bool(body.get("mustChangePassword"))
        elif not current:
            raise ApiError("كلمة المرور مطلوبة للمستخدم الجديد")
        if current and current.get("id") == ctx.user.get("id") and clean.get("role") != current.get("role"):
            raise ApiError("لا يمكنك تغيير دور حسابك الحالي")
        if current and current.get("role") == "admin" and clean.get("role") != "admin":
            admins = [u for u in rows if u.get("role") == "admin" and not u.get("disabled")]
            if len(admins) <= 1:
                raise ApiError("لا يمكن إزالة دور المدير عن آخر حساب مدير")
        clean["disabled"] = bool(clean.get("disabled", (current or {}).get("disabled", False)))
        clean["active"] = not clean["disabled"]
    elif name == "academicYears" and clean.get("isCurrent"):
        for row in rows:
            row["isCurrent"] = False
        ctx.state["settings"]["currentYearId"] = record_id or (clean.get("id") or "")
    elif name == "grades":
        clean.setdefault("order", len(rows) + 1)
    elif name == "sections":
        if not clean.get("yearId"):
            current_year = engine.current_year(ctx.state) or {}
            clean["yearId"] = current_year.get("id") or (ctx.state.get("settings") or {}).get("currentYearId") or ""
    elif name == "subjects":
        clean.setdefault("maxMark", ctx.settings.get("maxMark", 100))
        clean.setdefault("passMark", ctx.settings.get("passMark", 50))

    if current:
        current.update(clean)
        current["updatedAt"] = now
        record = current
    else:
        record = dict(clean)
        record["id"] = record.get("id") or uid(name[:2] + "_")
        record["createdAt"] = now
        record["createdBy"] = ctx.user.get("name") or ""
        rows.append(record)

    if name == "academicYears" and record.get("isCurrent"):
        ctx.state["settings"]["currentYearId"] = record["id"]
        for row in rows:
            if row.get("id") != record["id"]:
                row["isCurrent"] = False

    module = COLLECTION_MODULE[name]
    ctx.audit("update" if current else "create", module, name, record.get("id"),
              ("تعديل %s" if current else "إضافة %s") % (record.get("name") or record.get("username") or ""))
    ctx.commit()
    return {"data": record, "message": "تم الحفظ بنجاح"}


@route("POST", r"/collections/(?P<name>[a-zA-Z]+)/(?P<record_id>[^/]+)/delete")
def collections_delete(ctx, name, record_id):
    if name not in MASTER_COLLECTIONS:
        raise ApiError("المجموعة غير متاحة", 404)
    ctx.require(COLLECTION_MODULE[name], "delete")
    rows = ctx.state.get(name) or []
    record = next((row for row in rows if row.get("id") == record_id), None)
    if not record:
        raise ApiError("السجل غير موجود", 404)
    if name == "users":
        if record_id == ctx.user.get("id"):
            raise ApiError("لا يمكنك حذف حسابك الحالي")
        if record.get("role") == "admin":
            admins = [u for u in rows if u.get("role") == "admin" and not u.get("disabled")]
            if len(admins) <= 1:
                raise ApiError("لا يمكن حذف آخر حساب مدير")
    if name == "grades":
        if any(row.get("gradeId") == record_id for row in ctx.state.get("sections") or []):
            raise ApiError("لا يمكن حذف صف مرتبط بشعب — احذف الشعب أولاً")
    if name == "academicYears":
        if any(row.get("yearId") == record_id for row in ctx.state.get("terms") or []):
            raise ApiError("لا يمكن حذف عام مرتبط بفترات — احذف الفترات أولاً")
        if (ctx.state.get("settings") or {}).get("currentYearId") == record_id:
            ctx.state["settings"]["currentYearId"] = ""
    if name == "sections":
        if any(row.get("sectionId") == record_id for row in ctx.state.get("students") or []):
            raise ApiError("لا يمكن حذف شعبة بها طلاب")
    rows.remove(record)
    ctx.audit("delete", COLLECTION_MODULE[name], name, record_id,
              "حذف %s" % (record.get("name") or record.get("username") or record_id))
    ctx.commit()
    return {"ok": True, "message": "تم الحذف"}


@route("POST", r"/settings")
def save_settings(ctx):
    ctx.require("setup", "edit")
    body = dict(ctx.body or {})
    allowed = {
        "schoolName", "schoolNameEn", "logoText", "address", "phone", "phone2", "email",
        "currency", "currencySymbol", "maxMark", "passMark", "attendanceDays", "theme",
        "smsEnabled", "whatsappEnabled", "parentPortalEnabled", "smsSender",
        "receiptFooter", "lateAfterMinutes", "installmentCount", "currentYearId",
        "logoData", "printHeaderData", "printFooterData", "stampData", "printHeaderText",
        "studentLedgerMode", "fiscalYearStart", "defaultDueDay", "feeReminderDays",
        "lateFeePercent", "autoAccrual", "carryForwardDue", "workStart", "workEnd",
        "graceMinutes", "biometricEnabled", "biometricAutoSync",
    }
    MAX_IMAGE = 800 * 1024
    settings = ctx.state.setdefault("settings", {})
    for key, value in body.items():
        if key not in allowed:
            continue
        if key in ("maxMark", "passMark", "lateAfterMinutes", "installmentCount",
                   "defaultDueDay", "feeReminderDays", "lateFeePercent", "graceMinutes"):
            value = num(value)
        elif key in ("smsEnabled", "whatsappEnabled", "parentPortalEnabled",
                     "autoAccrual", "carryForwardDue", "biometricEnabled", "biometricAutoSync"):
            value = bool(value)
        elif key in ("logoData", "printHeaderData", "printFooterData", "stampData"):
            value = str(value or "")
            if value and not value.startswith("data:image/"):
                raise ApiError("صيغة الصورة غير صحيحة — أعد رفع الصورة")
            if len(value) > MAX_IMAGE:
                raise ApiError("حجم الصورة كبير — الحد الأقصى 800 كيلوبايت")
        elif isinstance(value, str):
            value = value.strip()
        settings[key] = value
    if settings.get("maxMark") and settings.get("passMark") and settings["passMark"] > settings["maxMark"]:
        raise ApiError("درجة النجاح لا يمكن أن تتجاوز الدرجة العظمى")
    ctx.audit("update", "setup", "settings", "", "تحديث إعدادات النظام")
    ctx.commit()
    return {"data": resolved_settings(ctx.state), "message": "تم حفظ الإعدادات"}


@route("POST", r"/years/(?P<record_id>[^/]+)/activate")
def activate_year(ctx, record_id):
    ctx.require("setup", "edit")
    rows = ctx.state.get("academicYears") or []
    record = next((row for row in rows if row.get("id") == record_id), None)
    if not record:
        raise ApiError("العام الدراسي غير موجود", 404)
    for row in rows:
        row["isCurrent"] = row.get("id") == record_id
    ctx.state["settings"]["currentYearId"] = record_id
    ctx.audit("update", "setup", "academicYears", record_id, "تفعيل العام الدراسي %s" % record.get("name"))
    ctx.commit()
    return {"data": record, "message": "تم تفعيل العام الدراسي %s" % record.get("name")}


TERM_TEMPLATE = [("الفصل الدراسي الأول", 1), ("الفصل الدراسي الثاني", 2)]


@route("POST", r"/years/(?P<record_id>[^/]+)/terms")
def generate_terms(ctx, record_id):
    ctx.require("setup", "add")
    year = next((row for row in ctx.state.get("academicYears") or [] if row.get("id") == record_id), None)
    if not year:
        raise ApiError("العام الدراسي غير موجود", 404)
    rows = ctx.state.setdefault("terms", [])
    created = []
    from_date = date_only(year.get("from")) or today_iso()
    to_date = date_only(year.get("to")) or today_iso()
    span = 0
    try:
        span = (datetime.strptime(to_date, "%Y-%m-%d") - datetime.strptime(from_date, "%Y-%m-%d")).days
    except ValueError:
        span = 180
    for index, (name, order) in enumerate(TERM_TEMPLATE):
        if any(row.get("yearId") == record_id and row.get("name") == name for row in rows):
            continue
        start = index * span // len(TERM_TEMPLATE)
        end = (index + 1) * span // len(TERM_TEMPLATE) - 1
        rows.append({
            "id": uid("term_"), "name": name, "yearId": record_id, "order": order,
            "from": add_days(from_date, start),
            "to": add_days(from_date, max(start, end)),
            "createdAt": engine.now_iso(),
        })
        created.append(name)
    ctx.audit("create", "setup", "terms", record_id, "توليد فترات العام %s" % year.get("name"))
    ctx.commit()
    return {"data": [row for row in rows if row.get("yearId") == record_id],
            "message": "تم توليد %d فترة" % len(created) if created else "الفترات موجودة مسبقاً"}


# ───────────────────────── بيانات تجريبية ─────────────────────────
@route("POST", r"/demo/seed")
def demo_seed(ctx):
    ctx.require("setup", "add")
    if ctx.user.get("role") != "admin":
        raise ApiError("البيانات التجريبية تُنشأ بواسطة مدير النظام فقط", 403)
    state = ctx.state
    labels = []

    year = next((row for row in state.get("academicYears") or [] if row.get("demo")), None)
    if not year:
        year = {"id": "demo_year", "name": "2026-2027", "from": "2026-09-01", "to": "2027-06-30",
                "isCurrent": True, "demo": True, "createdAt": engine.now_iso()}
        state.setdefault("academicYears", []).append(year)
        for row in state["academicYears"]:
            row["isCurrent"] = row.get("id") == year["id"]
        state["settings"]["currentYearId"] = year["id"]
        labels.append("العام الدراسي 2026-2027")

    terms = state.setdefault("terms", [])
    for name, start, end, order in (("الفصل الدراسي الأول", "2026-09-01", "2026-12-31", 1),
                                    ("الفصل الدراسي الثاني", "2027-01-10", "2027-06-30", 2)):
        if not any(row.get("yearId") == year["id"] and row.get("name") == name for row in terms):
            terms.append({"id": "demo_term_%d" % order, "name": name, "yearId": year["id"],
                          "from": start, "to": end, "order": order, "demo": True,
                          "createdAt": engine.now_iso()})
            labels.append(name)

    divisions = state.get("divisions") or []
    division_id = (divisions[0].get("id") if divisions else "")
    sections = state.setdefault("sections", [])
    grades = [row for row in state.get("grades") or []][:6]
    for grade in grades:
        for suffix, arabic in (("a", "أ"), ("b", "ب")):
            section_id = "demo_sec_%s_%s" % (grade.get("id"), suffix)
            if any(row.get("id") == section_id for row in sections):
                continue
            sections.append({"id": section_id, "name": arabic, "gradeId": grade.get("id"),
                             "divisionId": division_id, "capacity": 30, "yearId": year["id"],
                             "demo": True, "createdAt": engine.now_iso()})
            labels.append("شعبة %s - %s" % (grade.get("name"), arabic))

    if not state.get("settings", {}).get("schoolName"):
        state["settings"]["schoolName"] = "مدرسة النخبة الأهلية"
        labels.append("اسم المدرسة التجريبي")

    users = state.get("users") or []
    if not any(row.get("username") == "demo_registrar" for row in users):
        users.append({"id": "demo_user_reg", "name": "أمين شؤون الطلاب", "username": "demo_registrar",
                      "role": "registrar", "permissions": {}, "phone": "", "email": "",
                      "passwordHash": hash_password("Demo@12345"), "mustChangePassword": False,
                      "active": True, "demo": True, "createdAt": engine.now_iso()})
        labels.append("مستخدم تجريبي demo_registrar / Demo@12345")

    ctx.audit("create", "setup", "demo", "", "إنشاء بيانات تجريبية")
    ctx.commit()
    return {"data": {"created": labels, "yearId": state["settings"].get("currentYearId")},
            "message": "تم إنشاء البيانات التجريبية (%d عنصر)" % len(labels)}


@route("POST", r"/demo/reset")
def demo_reset(ctx):
    ctx.require("setup", "delete")
    if ctx.user.get("role") != "admin":
        raise ApiError("حذف البيانات التجريبية متاح لمدير النظام فقط", 403)
    state = ctx.state
    removed = 0
    for name, rows in list(state.items()):
        if not isinstance(rows, list):
            continue
        keep = [row for row in rows if not (isinstance(row, dict) and row.get("demo"))]
        removed += len(rows) - len(keep)
        state[name] = keep
    if (state.get("settings") or {}).get("currentYearId") == "demo_year":
        state["settings"]["currentYearId"] = ""
    ctx.audit("delete", "setup", "demo", "", "حذف البيانات التجريبية")
    ctx.commit()
    return {"ok": True, "message": "تم حذف %d سجل تجريبي" % removed}


# ───────────────────────── الموزّع ─────────────────────────
@frappe.whitelist(allow_guest=True)
def dispatch(path=None):
    """نقطة الدخول الوحيدة لواجهة نظام المدارس الذكي."""
    request = frappe.local.request
    method = (request.method or "GET").upper()
    path = path or request.args.get("path") or ""
    query_string = ""
    if "?" in path:
        path, _, query_string = path.partition("?")
    if path and not path.startswith("/"):
        path = "/" + path
    body = {}
    content_type = str(request.headers.get("Content-Type") or "").lower()
    if "application/json" in content_type and request.data:
        try:
            raw = request.data.decode("utf-8") if isinstance(request.data, bytes) else request.data
            body = json.loads(raw)
        except Exception:
            body = {}
    elif request.form:
        body = dict(request.form)
    if isinstance(body, dict) and isinstance(body.get("body"), dict):
        body = body["body"]
    query = dict(request.args or {})
    query.pop("path", None)
    if query_string:
        for pair in query_string.split("&"):
            if not pair:
                continue
            key, _, value = pair.partition("=")
            query[urllib.parse.unquote(key)] = urllib.parse.unquote(value.replace("+", " "))

    state = store.load_state()
    ctx = Ctx(method, path, body, query, state)

    try:
        for route_method, pattern, handler, needs_auth in ROUTES:
            if route_method != method:
                continue
            match = pattern.match(path)
            if not match:
                continue
            if needs_auth:
                _current_user(ctx)
            result = handler(ctx, **match.groupdict())
            if result is None:
                return
            return result
        _current_user(ctx)
        raise ApiError("المسار غير موجود", 404)
    except ApiError as exc:
        frappe.local.response["http_status_code"] = exc.status
        return {"__error": exc.message, "status": exc.status}
    except ValueError as exc:
        frappe.local.response["http_status_code"] = 400
        return {"__error": str(exc), "status": 400}
    except Exception as exc:
        frappe.log_error(frappe.get_traceback(), "Schools Pro API %s %s" % (method, path))
        frappe.local.response["http_status_code"] = 500
        return {"__error": "خطأ في الخادم: %s" % str(exc)[:200], "status": 500}


# تسجيل مسارات الوحدات (تُضاف إلى ROUTES عند الاستيراد)
from . import students as _students_routes  # noqa: E402,F401
from . import accounting as _accounting_routes  # noqa: E402,F401
from . import finance as _finance_routes  # noqa: E402,F401
from . import biometric as _biometric_routes  # noqa: E402,F401
from . import academics as _academics_routes  # noqa: E402,F401
from . import operations as _operations_routes  # noqa: E402,F401
from . import staff as _staff_routes  # noqa: E402,F401
from . import insights as _insights_routes  # noqa: E402,F401
from . import archive as _archive_routes  # noqa: E402,F401

"""المحاسبة العامة: شجرة الحسابات والخرائط الافتراضية والسندات والقيود والتقارير.

كل القيود تُخزَّن في المجموعة ``journalEntries`` داخل جدول الحالة، وتُربط
العمليات المالية (الرسوم والتحصيل والخصومات) بالحسابات الافتراضية المحددة في
``settings.accountMappings`` حتى تعمل التقارير دون أي إعداد إضافي.
"""
from __future__ import annotations

from .base import ApiError, find, require_record, route
from . import engine
from .defaults import (ACCOUNT_MAPPING_LABELS, DEFAULT_ACCOUNT_MAPPINGS, DEFAULT_ACCOUNTS)
from .utils import date_only, num, round2, today_iso, uid

ACCOUNT_TYPES = {
    "asset": "أصول",
    "liability": "التزامات",
    "equity": "حقوق ملكية",
    "revenue": "إيرادات",
    "expense": "مصروفات",
}

DEBIT_TYPES = ("asset", "expense")

VOUCHER_TYPES = {
    "journal": {"label": "قيد يومية", "prefix": "JV"},
    "receipt": {"label": "سند قبض", "prefix": "RV"},
    "payment": {"label": "سند صرف", "prefix": "PV"},
    "opening": {"label": "قيد افتتاحي", "prefix": "OB"},
    "accrual": {"label": "قيد استحقاق", "prefix": "AC"},
}


# ───────────────────────── الحسابات ─────────────────────────
def ensure_accounts(state) -> list:
    rows = state.get("accounts")
    if not isinstance(rows, list):
        rows = []
    existing = {str(row.get("id")) for row in rows if isinstance(row, dict)}
    for row in DEFAULT_ACCOUNTS:
        if row["id"] in existing:
            continue
        rows.append(dict(row))
        existing.add(row["id"])
    for row in rows:
        row.setdefault("nature", "debit" if row.get("type") in DEBIT_TYPES else "credit")
        row.setdefault("isGroup", False)
        row.setdefault("parentId", "")
        row.setdefault("active", True)
    state["accounts"] = rows
    return rows


def account_index(state) -> dict:
    return {row.get("id"): row for row in ensure_accounts(state)}


def mappings(state) -> dict:
    rows = dict(DEFAULT_ACCOUNT_MAPPINGS)
    rows.update({key: value for key, value in ((state.get("settings") or {}).get("accountMappings") or {}).items()
                 if value})
    return rows


def mapping_account(state, key, fallback="") -> str:
    index = account_index(state)
    account_id = mappings(state).get(key) or fallback
    if account_id in index:
        return account_id
    fallback_id = fallback or "acc_5000"
    return fallback_id if fallback_id in index else "acc_5000"


def mapping_by_fee_kind(state, kind, fallback_key="otherRevenue") -> str:
    from .defaults import FEE_KIND_MAPPING

    return mapping_account(state, FEE_KIND_MAPPING.get(str(kind or ""), fallback_key))


def student_account(state, student) -> str:
    """حساب الطالب المخصص عند تفعيل نمط الحسابات المخصصة، وإلا حساب المدينون العام."""
    settings = state.get("settings") or {}
    if settings.get("studentLedgerMode") != "perStudent":
        return mapping_account(state, "receivable")
    student = student or {}
    student_id = str(student.get("id") or "")
    if not student_id:
        return mapping_account(state, "receivable")
    rows = ensure_accounts(state)
    existing = next((row for row in rows if row.get("studentId") == student_id), None)
    if existing:
        return existing["id"]
    parent_id = mapping_account(state, "studentParent")
    parent = find(rows, parent_id) or {}
    base_code = str(parent.get("code") or "1290")
    used = {str(row.get("code")) for row in rows}
    counter = 1
    while ("%s%04d" % (base_code, counter)) in used:
        counter += 1
    account = {
        "id": uid("acc_stu_"),
        "code": "%s%04d" % (base_code, counter),
        "name": "%s — %s" % (student.get("name") or "طالب", student.get("code") or ""),
        "type": "asset", "nature": "debit", "parentId": parent_id, "isGroup": False,
        "studentId": student_id, "active": True, "system": True,
        "createdAt": engine.now_iso(),
    }
    rows.append(account)
    return account["id"]


def is_student_account(state, account_id) -> bool:
    """هل الحساب من حسابات مدينين الطلاب (لكي يُطلب اختيار الطالب معه)؟"""
    account_id = str(account_id or "")
    if not account_id:
        return False
    if account_id == mapping_account(state, "receivable"):
        return True
    account = account_index(state).get(account_id) or {}
    if account.get("studentId"):
        return True
    parent_id = mapping_account(state, "studentParent")
    return bool(parent_id) and account_id in descendants(state, parent_id)


def student_balance(state, student_id) -> float:
    """رصيد الطالب من سطور المدينين — يعمل مع النمطين العام والمخصص."""
    if not student_id:
        return 0.0
    scope = descendants(state, mapping_account(state, "receivable")) | descendants(
        state, mapping_account(state, "studentParent"))
    debit = credit = 0.0
    for entry in state.get("journalEntries") or []:
        if entry.get("void"):
            continue
        for line in entry.get("lines") or []:
            if line.get("studentId") != student_id or line.get("accountId") not in scope:
                continue
            debit += num(line.get("debit"))
            credit += num(line.get("credit"))
    return round2(debit - credit)


def account_path(state, account) -> str:
    index = account_index(state)
    parts = []
    current = account
    guard = 0
    while current and guard < 20:
        parts.append(str(current.get("name") or ""))
        current = index.get(current.get("parentId")) if current.get("parentId") else None
        guard += 1
    return " / ".join(reversed(parts))


def descendants(state, account_id) -> set:
    rows = ensure_accounts(state)
    result = {account_id}
    changed = True
    while changed:
        changed = False
        for row in rows:
            parent = row.get("parentId") or ""
            if parent in result and row.get("id") not in result:
                result.add(row.get("id"))
                changed = True
    return result


def has_moves(state, account_id) -> bool:
    return any(line.get("accountId") == account_id
               for entry in state.get("journalEntries") or []
               for line in entry.get("lines") or [])


def account_balances(state, date_from="", date_to="") -> dict:
    totals = {}
    for entry in state.get("journalEntries") or []:
        if entry.get("void"):
            continue
        day = date_only(entry.get("date"))
        if date_from and day and day < date_from:
            continue
        if date_to and day and day > date_to:
            continue
        for line in entry.get("lines") or []:
            account_id = line.get("accountId")
            if not account_id:
                continue
            row = totals.setdefault(account_id, {"debit": 0.0, "credit": 0.0})
            row["debit"] = round2(row["debit"] + num(line.get("debit")))
            row["credit"] = round2(row["credit"] + num(line.get("credit")))
    return totals


def balance_of(state, account_id, totals=None, with_children=True) -> float:
    totals = totals if totals is not None else account_balances(state)
    scope = descendants(state, account_id) if with_children else {account_id}
    debit = sum(num((totals.get(item) or {}).get("debit")) for item in scope)
    credit = sum(num((totals.get(item) or {}).get("credit")) for item in scope)
    return round2(debit - credit)


def natural_balance(account, balance) -> float:
    return round2(balance if (account or {}).get("type") in DEBIT_TYPES else -balance)


def next_voucher_number(state, vtype, date="") -> str:
    prefix = (VOUCHER_TYPES.get(vtype) or VOUCHER_TYPES["journal"])["prefix"]
    year = (date_only(date) or today_iso())[:4]
    counters = state.setdefault("counters", {})
    key = "voucher:%s:%s" % (prefix, year)
    value = int(num(counters.get(key), 0)) + 1
    counters[key] = value
    return "%s-%s-%s" % (prefix, year, str(value).zfill(5))


def post_entry(state, date, description, lines, user=None, vtype="journal", ref="", source="manual"):
    """ترحيل قيد متوازن إلى دفتر اليومية. يُرجع القيد أو يرفع ApiError."""
    clean = []
    for line in lines or []:
        account_id = str((line or {}).get("accountId") or "")
        debit = round2(num((line or {}).get("debit")))
        credit = round2(num((line or {}).get("credit")))
        if not account_id or (debit == 0 and credit == 0):
            continue
        if debit < 0 or credit < 0:
            raise ApiError("لا يمكن أن يكون مبلغ القيد سالباً")
        clean.append({
            "accountId": account_id, "debit": debit, "credit": credit,
            "description": str((line or {}).get("description") or "").strip(),
            "studentId": str((line or {}).get("studentId") or ""),
            "studentName": str((line or {}).get("studentName") or ""),
        })
    if len(clean) < 2:
        raise ApiError("القيد يحتاج سطرين على الأقل")
    total_debit = round2(sum(line["debit"] for line in clean))
    total_credit = round2(sum(line["credit"] for line in clean))
    if abs(total_debit - total_credit) > 0.01:
        raise ApiError("القيد غير متوازن: مدين %s مقابل دائن %s" % (total_debit, total_credit))
    names = {str(row.get("id")): row.get("name") or "" for row in state.get("students") or []}
    for line in clean:
        if line["studentId"] and not line["studentName"]:
            line["studentName"] = names.get(line["studentId"]) or ""
    entry = {
        "id": uid("je_"),
        "number": next_voucher_number(state, vtype, date),
        "date": date_only(date) or today_iso(),
        "description": description or "قيد",
        "type": vtype,
        "typeLabel": (VOUCHER_TYPES.get(vtype) or {}).get("label") or "قيد",
        "lines": clean,
        "total": total_debit,
        "ref": ref,
        "source": source,
        "by": (user or {}).get("name") or "",
        "createdAt": engine.now_iso(),
    }
    state.setdefault("journalEntries", []).append(entry)
    return entry


def reverse_entry(state, entry, reason, user=None):
    if not entry:
        return None
    lines = [{"accountId": line.get("accountId"), "debit": num(line.get("credit")),
              "credit": num(line.get("debit")), "description": "عكس — " + str(line.get("description") or "")}
             for line in entry.get("lines") or []]
    return post_entry(state, today_iso(), reason, lines, user, "journal",
                      ref=entry.get("number") or "", source="reversal")


# ───────────────────────── المسارات ─────────────────────────
@route("GET", r"/accounts/tree")
def accounts_tree(ctx):
    ctx.require("accounts", "view")
    rows = ensure_accounts(ctx.state)
    totals = account_balances(ctx.state)
    settings = ctx.state.get("settings") or {}
    mapped = set(mappings(ctx.state).values())
    output = []
    for account in sorted(rows, key=lambda row: str(row.get("code") or "")):
        own = totals.get(account.get("id")) or {}
        own_balance = round2(num(own.get("debit")) - num(own.get("credit")))
        group = bool(account.get("isGroup"))
        output.append({
            "id": account.get("id"), "code": account.get("code"), "name": account.get("name"),
            "type": account.get("type"), "typeLabel": ACCOUNT_TYPES.get(account.get("type"), ""),
            "nature": account.get("nature") or ("debit" if account.get("type") in DEBIT_TYPES else "credit"),
            "parentId": account.get("parentId") or "", "isGroup": group,
            "active": account.get("active", True), "studentId": account.get("studentId") or "",
            "system": bool(account.get("system")),
            "level": len(str(account.get("code") or "")) // 2 or 1,
            "path": account_path(ctx.state, account),
            "debit": round2(num(own.get("debit"))), "credit": round2(num(own.get("credit"))),
            "balance": natural_balance(account, own_balance if not group else balance_of(ctx.state, account["id"], totals)),
            "rawBalance": own_balance if not group else balance_of(ctx.state, account["id"], totals),
            "hasMoves": has_moves(ctx.state, account.get("id")),
            "mapped": account.get("id") in mapped,
            "mappedKeys": [key for key, value in mappings(ctx.state).items() if value == account.get("id")],
        })
    return {"data": output,
            "types": [{"value": key, "label": label} for key, label in ACCOUNT_TYPES.items()],
            "settings": {"studentLedgerMode": settings.get("studentLedgerMode") or "general"}}


@route("POST", r"/accounts/save")
def accounts_save(ctx):
    ctx.require("accounts", "add" if not ctx.body.get("id") else "edit")
    body = ctx.body or {}
    rows = ensure_accounts(ctx.state)
    account_id = str(body.get("id") or "").strip()
    current = find(rows, account_id) if account_id else None
    if account_id and not current:
        raise ApiError("الحساب غير موجود", 404)
    name = str(body.get("name") or (current or {}).get("name") or "").strip()
    if not name:
        raise ApiError("اسم الحساب مطلوب")
    type_ = str(body.get("type") or (current or {}).get("type") or "asset")
    if type_ not in ACCOUNT_TYPES:
        raise ApiError("نوع الحساب غير صحيح")
    parent_id = str(body.get("parentId") if "parentId" in body else (current or {}).get("parentId") or "")
    if parent_id == account_id and account_id:
        raise ApiError("لا يمكن أن يكون الحساب أباً لنفسه")
    parent = find(rows, parent_id) if parent_id else None
    if parent_id and not parent:
        raise ApiError("الحساب الأب غير موجود")
    if parent and not parent.get("isGroup"):
        raise ApiError("الحساب الأب يجب أن يكون حساباً رئيسياً (مجموعة)")
    if parent and parent.get("type") != type_:
        raise ApiError("نوع الحساب يجب أن يطابق نوع الحساب الأب")
    code = str(body.get("code") or (current or {}).get("code") or "").strip()
    if not code:
        base = str((parent or {}).get("code") or "")
        used = {str(row.get("code")) for row in rows}
        code = ("%s%02d" % (base, 1)) if base else "9000"
        counter = 2
        while code in used:
            code = ("%s%02d" % (base, counter)) if base else str(9000 + counter)
            counter += 1
    for row in rows:
        if str(row.get("code")) == code and row.get("id") != account_id:
            raise ApiError("كود الحساب مستخدم مسبقاً")
    is_group = bool(body.get("isGroup")) if "isGroup" in body else bool((current or {}).get("isGroup"))
    if current and is_group and has_moves(ctx.state, account_id):
        raise ApiError("على الحساب حركة — لا يمكن تحويله إلى حساب رئيسي")
    nature = str(body.get("nature") or ("debit" if type_ in DEBIT_TYPES else "credit"))
    payload = {
        "name": name, "code": code, "type": type_, "parentId": parent_id, "isGroup": is_group,
        "nature": nature, "active": body.get("active") is not False,
        "description": str(body.get("description") or (current or {}).get("description") or "").strip(),
        "updatedAt": engine.now_iso(),
    }
    if current:
        current.update(payload)
        row = current
    else:
        row = dict(payload)
        row["id"] = uid("acc_")
        row["createdAt"] = engine.now_iso()
        rows.append(row)
    ctx.audit("update" if current else "create", "accounts", "accounts", row["id"],
              "%s حساب %s" % ("تعديل" if current else "إضافة", name))
    ctx.commit()
    return {"data": row, "message": "تم حفظ الحساب"}


@route("POST", r"/accounts/delete")
def accounts_delete(ctx):
    ctx.require("accounts", "delete")
    account_id = str(ctx.body.get("id") or "")
    rows = ensure_accounts(ctx.state)
    account = require_record(rows, account_id, "الحساب")
    if any(row.get("parentId") == account_id for row in rows):
        raise ApiError("لا يمكن حذف حساب له حسابات فرعية")
    if has_moves(ctx.state, account_id):
        raise ApiError("لا يمكن حذف حساب عليه قيود — أوقفه بدلاً من حذفه")
    used = [key for key, value in mappings(ctx.state).items() if value == account_id]
    if used:
        raise ApiError("الحساب مربوط بحساب افتراضي (%s) — غيّر الربط أولاً" % "، ".join(used))
    rows.remove(account)
    ctx.audit("delete", "accounts", "accounts", account_id, "حذف حساب %s" % account.get("name"))
    ctx.commit()
    return {"ok": True, "message": "تم حذف الحساب"}


@route("GET", r"/accounts/mappings")
def accounts_mappings(ctx):
    ctx.require("accounts", "view")
    index = account_index(ctx.state)
    current = mappings(ctx.state)
    rows = []
    for key, label in ACCOUNT_MAPPING_LABELS.items():
        account = index.get(current.get(key)) or {}
        rows.append({"key": key, "label": label, "accountId": current.get(key) or "",
                     "accountName": account.get("name") or "— غير مرتبط —",
                     "accountCode": account.get("code") or ""})
    options = [{"value": row["id"], "label": "%s — %s" % (row.get("code"), row.get("name")),
                "type": row.get("type")}
               for row in ensure_accounts(ctx.state) if not row.get("isGroup")]
    return {"data": rows, "accounts": options,
            "settings": {"studentLedgerMode": (ctx.state.get("settings") or {}).get("studentLedgerMode") or "general"}}


@route("POST", r"/accounts/mappings")
def accounts_mappings_save(ctx):
    ctx.require("accounts", "edit")
    incoming = ctx.body.get("mappings") or {}
    if not isinstance(incoming, dict):
        raise ApiError("صيغة الحسابات الافتراضية غير صحيحة")
    index = account_index(ctx.state)
    stored = dict(((ctx.state.get("settings") or {}).get("accountMappings") or {}))
    for key, account_id in incoming.items():
        if key not in ACCOUNT_MAPPING_LABELS:
            continue
        account_id = str(account_id or "")
        if account_id:
            account = index.get(account_id)
            if not account:
                raise ApiError("حساب غير صحيح في الربط: %s" % key)
            if account.get("isGroup"):
                raise ApiError("لا يمكن ربط حساب رئيسي (مجموعة): %s" % account.get("name"))
            if account.get("type") == "revenue" and key not in (
                    "tuitionRevenue", "activitiesRevenue", "transportRevenue", "registrationRevenue",
                    "booksRevenue", "discount", "otherRevenue", "penalty"):
                raise ApiError("نوع الحساب لا يناسب الربط: %s" % key)
        stored[key] = account_id
    mode = str(ctx.body.get("studentLedgerMode") or "").strip()
    settings = ctx.state.setdefault("settings", {})
    if mode in ("general", "perStudent"):
        settings["studentLedgerMode"] = mode
    settings["accountMappings"] = stored
    ctx.audit("update", "accounts", "settings", "", "تحديث الحسابات الافتراضية")
    ctx.commit()
    return {"data": mappings(ctx.state), "message": "تم حفظ الحسابات الافتراضية"}


@route("GET", r"/accounts/vouchers")
def vouchers_list(ctx):
    ctx.require("accounts", "view")
    index = account_index(ctx.state)
    vtype = str(ctx.query.get("type") or "")
    date_from = date_only(ctx.query.get("from"))
    date_to = date_only(ctx.query.get("to"))
    search = str(ctx.query.get("search") or "").strip().lower()
    rows = []
    for entry in ctx.state.get("journalEntries") or []:
        if entry.get("void"):
            continue
        if vtype and entry.get("type") != vtype:
            continue
        day = date_only(entry.get("date"))
        if date_from and day < date_from:
            continue
        if date_to and day > date_to:
            continue
        lines = []
        for line in entry.get("lines") or []:
            account = index.get(line.get("accountId")) or {}
            lines.append({**line, "accountName": account.get("name") or "",
                          "accountCode": account.get("code") or "",
                          "studentName": line.get("studentName") or ""})
        item = {**entry, "lines": lines,
                "typeLabel": (VOUCHER_TYPES.get(entry.get("type")) or {}).get("label")
                or entry.get("typeLabel") or "قيد"}
        if search and search not in " ".join(str(item.get(key) or "") for key in
                                             ("number", "description", "ref", "by")).lower() \
                and not any(search in str(line.get("accountName") or "").lower() for line in lines):
            continue
        rows.append(item)
    rows.sort(key=lambda row: (str(row.get("date") or ""), str(row.get("number") or "")), reverse=True)
    return {"data": rows[:500],
            "types": [{"value": key, "label": value["label"]} for key, value in VOUCHER_TYPES.items()]}


@route("POST", r"/accounts/vouchers")
def vouchers_save(ctx):
    ctx.require("accounts", "add")
    body = ctx.body or {}
    vtype = str(body.get("type") or "journal")
    if vtype not in VOUCHER_TYPES:
        raise ApiError("نوع السند غير صحيح")
    index = account_index(ctx.state)
    lines = []
    for line in body.get("lines") or []:
        account_id = str((line or {}).get("accountId") or "")
        if not account_id:
            continue
        account = index.get(account_id)
        if not account:
            raise ApiError("حساب غير موجود في القيد")
        if account.get("isGroup"):
            raise ApiError("لا يمكن التسجيل على حساب رئيسي: %s" % account.get("name"))
        debit = round2(num(line.get("debit")))
        credit = round2(num(line.get("credit")))
        if debit and credit:
            raise ApiError("لا يمكن إدخال مدين ودائن في نفس السطر")
        student_id = str(line.get("studentId") or "")
        student = find(ctx.state.get("students") or [], student_id) if student_id else None
        if student_id and not student:
            raise ApiError("الطالب المرتبط بالسطر غير موجود")
        if student and not is_student_account(ctx.state, account_id):
            raise ApiError("اختيار الطالب متاح فقط مع حسابات مدينين الطلاب")
        if is_student_account(ctx.state, account_id):
            if account.get("studentId") and student_id and account["studentId"] != student_id:
                raise ApiError("حساب الطالب لا يطابق الطالب المختار")
            if student:
                account_id = student_account(ctx.state, student)
            elif ctx.settings.get("studentLedgerMode") == "perStudent":
                raise ApiError("اختر الطالب المرتبط بحساب المدينين")
        lines.append({"accountId": account_id, "debit": debit, "credit": credit,
                      "description": str(line.get("description") or "").strip(),
                      "studentId": student_id,
                      "studentName": (student or {}).get("name") or ""})
    entry = post_entry(ctx.state, body.get("date"), str(body.get("description") or "").strip() or "قيد يومية",
                       lines, ctx.user, vtype, ref=str(body.get("ref") or "").strip(), source="manual")
    ctx.audit("create", "accounts", "journalEntries", entry["id"], "ترحيل %s %s" % (entry["typeLabel"], entry["number"]))
    ctx.commit()
    return {"data": entry, "message": "تم ترحيل %s %s" % (entry["typeLabel"], entry["number"])}


@route("POST", r"/accounts/vouchers/(?P<entry_id>[^/]+)/delete")
def vouchers_delete(ctx, entry_id):
    ctx.require("accounts", "delete")
    entry = require_record(ctx.state.get("journalEntries") or [], entry_id, "القيد")
    if entry.get("source") in ("fees", "discount", "carry", "payroll"):
        raise ApiError("لا يمكن حذف قيد تلقائي مرتبط بمستند — اعكس العملية من المستند نفسه")
    entry["void"] = True
    entry["voidedAt"] = engine.now_iso()
    entry["voidedBy"] = (ctx.user or {}).get("name") or ""
    ctx.audit("delete", "accounts", "journalEntries", entry_id, "إلغاء القيد %s" % entry.get("number"))
    ctx.commit()
    return {"ok": True, "message": "تم إلغاء القيد"}


@route("GET", r"/accounts/student-balances")
def accounts_student_balances(ctx):
    ctx.require("accounts", "view")
    state = ctx.state
    mode = (state.get("settings") or {}).get("studentLedgerMode") or "general"
    linked = {row.get("studentId"): row.get("id") for row in ensure_accounts(state) if row.get("studentId")}
    rows = []
    for student in state.get("students") or []:
        if student.get("status") in ("inactive", "graduated"):
            continue
        account_id = linked.get(student.get("id"), "") if mode == "perStudent" else ""
        rows.append({
            "id": student.get("id"), "name": student.get("name") or "", "code": student.get("code") or "",
            "sectionName": engine.section_label(state, student.get("sectionId")),
            "gradeName": engine.grade_name(state, student.get("gradeId")),
            "accountId": account_id, "balance": student_balance(state, student.get("id")),
        })
    rows.sort(key=lambda row: str(row.get("name") or ""))
    return {"data": rows, "mode": mode}


@route("GET", r"/accounts/trial-balance")
def trial_balance(ctx):
    ctx.require("accounts", "view")
    totals = account_balances(ctx.state, "", date_only(ctx.query.get("to")))
    rows = []
    for account in sorted(ensure_accounts(ctx.state), key=lambda row: str(row.get("code") or "")):
        if account.get("isGroup"):
            continue
        value = totals.get(account.get("id")) or {}
        rows.append({"id": account.get("id"), "code": account.get("code"), "name": account.get("name"),
                     "type": account.get("type"),
                     "debit": round2(num(value.get("debit"))), "credit": round2(num(value.get("credit"))),
                     "balance": round2(num(value.get("debit")) - num(value.get("credit")))})
    return {"data": rows,
            "totals": {"debit": round2(sum(row["debit"] for row in rows)),
                       "credit": round2(sum(row["credit"] for row in rows))}}


@route("GET", r"/accounts/ledger")
def accounts_ledger(ctx):
    ctx.require("accounts", "view")
    account_id = str(ctx.query.get("accountId") or "")
    account = require_record(ensure_accounts(ctx.state), account_id, "الحساب")
    date_from = date_only(ctx.query.get("from"))
    date_to = date_only(ctx.query.get("to"))
    scope = descendants(ctx.state, account_id)
    rows = []
    opening = 0.0
    for entry in sorted(ctx.state.get("journalEntries") or [], key=lambda row: (str(row.get("date") or ""),
                                                                               str(row.get("number") or ""))):
        if entry.get("void"):
            continue
        day = date_only(entry.get("date"))
        for line in entry.get("lines") or []:
            if line.get("accountId") not in scope:
                continue
            debit = num(line.get("debit"))
            credit = num(line.get("credit"))
            if date_from and day < date_from:
                opening = round2(opening + debit - credit)
                continue
            if date_to and day > date_to:
                continue
            rows.append({"date": day, "number": entry.get("number"), "type": entry.get("type"),
                         "typeLabel": (VOUCHER_TYPES.get(entry.get("type")) or {}).get("label") or "",
                         "description": line.get("description") or entry.get("description") or "",
                         "debit": round2(debit), "credit": round2(credit), "amount": round2(debit - credit)})
    running = opening
    for row in rows:
        running = round2(running + row["amount"])
        row["balance"] = running
    return {"data": {"account": {"id": account.get("id"), "code": account.get("code"),
                                 "name": account.get("name"), "type": account.get("type")},
                     "opening": round2(opening), "closing": round2(running),
                     "totalDebit": round2(sum(row["debit"] for row in rows)),
                     "totalCredit": round2(sum(row["credit"] for row in rows)),
                     "rows": rows}}


@route("GET", r"/accounts/income-statement")
def income_statement(ctx):
    ctx.require("accounts", "view")
    date_from = date_only(ctx.query.get("from"))
    date_to = date_only(ctx.query.get("to"))
    totals = account_balances(ctx.state, date_from, date_to)
    rows = ensure_accounts(ctx.state)
    revenue, expense = [], []
    for account in rows:
        if account.get("isGroup") or account.get("type") not in ("revenue", "expense"):
            continue
        if account.get("parentId"):
            continue
        value = natural_balance(account, balance_of(ctx.state, account["id"], totals, with_children=False))
        if not value:
            continue
        item = {"code": account.get("code"), "name": account.get("name"), "amount": round2(value)}
        (revenue if account.get("type") == "revenue" else expense).append(item)
    total_revenue = round2(sum(row["amount"] for row in revenue))
    total_expense = round2(sum(row["amount"] for row in expense))
    return {"data": {"from": date_from, "to": date_to, "revenue": revenue, "expense": expense,
                     "totalRevenue": total_revenue, "totalExpense": total_expense,
                     "profit": round2(total_revenue - total_expense)}}


@route("GET", r"/accounts/balance-sheet")
def balance_sheet(ctx):
    ctx.require("accounts", "view")
    date_to = date_only(ctx.query.get("to"))
    totals = account_balances(ctx.state, "", date_to)
    buckets = {"asset": [], "liability": [], "equity": []}
    totals_by_type = {"asset": 0.0, "liability": 0.0, "equity": 0.0, "revenue": 0.0, "expense": 0.0}
    for account in ensure_accounts(ctx.state):
        if account.get("isGroup"):
            continue
        value = natural_balance(account, balance_of(ctx.state, account["id"], totals, with_children=False))
        if not value:
            continue
        type_ = account.get("type")
        if type_ in totals_by_type:
            totals_by_type[type_] = round2(totals_by_type[type_] + value)
        if type_ in buckets and not account.get("parentId"):
            buckets[type_].append({"code": account.get("code"), "name": account.get("name"),
                                   "amount": round2(value)})
    profit = round2(totals_by_type["revenue"] - totals_by_type["expense"])
    return {"data": {"to": date_to, "assets": buckets["asset"], "liabilities": buckets["liability"],
                     "equity": buckets["equity"],
                     "totalAssets": totals_by_type["asset"],
                     "totalLiabilities": totals_by_type["liability"],
                     "totalEquity": round2(totals_by_type["equity"] + profit),
                     "profit": profit,
                     "balanced": abs(totals_by_type["asset"] -
                                     (totals_by_type["liability"] + totals_by_type["equity"] + profit)) < 0.05}}


@route("GET", r"/accounts/summary")
def accounts_summary(ctx):
    ctx.require("accounts", "view")
    totals = account_balances(ctx.state)
    index = account_index(ctx.state)
    cash = round2(balance_of(ctx.state, mapping_account(ctx.state, "cash"), totals, False)
                  + balance_of(ctx.state, mapping_account(ctx.state, "bank"), totals, False))
    receivable = balance_of(ctx.state, mapping_account(ctx.state, "receivable"), totals)
    revenue = 0.0
    expense = 0.0
    for account in index.values():
        if account.get("isGroup") or account.get("parentId"):
            continue
        value = natural_balance(account, balance_of(ctx.state, account["id"], totals, False))
        if account.get("type") == "revenue":
            revenue += value
        elif account.get("type") == "expense":
            expense += value
    return {"data": {"cash": cash, "receivable": round2(receivable),
                     "revenue": round2(revenue), "expense": round2(expense),
                     "profit": round2(revenue - expense),
                     "accounts": len(index),
                     "entries": len([row for row in ctx.state.get("journalEntries") or [] if not row.get("void")]),
                     "unbalanced": abs(round2(sum(row.get("debit", 0) for row in totals.values())
                                              - sum(row.get("credit", 0) for row in totals.values()))) > 0.01}}

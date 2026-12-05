"""شؤون الطلاب: الطلاب وأولياء الأمور والنقل والاستيراد والحضور."""
from __future__ import annotations

from datetime import datetime

from .base import ApiError, find, require_record, route
from . import engine
from .utils import date_only, num, round2, today_iso, uid

ATTENDANCE_STATUS = ("present", "absent", "late", "excused")


def _section_name(state, section_id):
    return engine.section_label(state, section_id)


def _balance(state, student_id):
    invoices = [row for row in state.get("studentInvoices") or []
                if row.get("studentId") == student_id and row.get("status") != "void"]
    total = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
    paid = round2(sum(num(row.get("amount")) for row in state.get("feePayments") or []
                     if row.get("studentId") == student_id and row.get("status") != "void"))
    return {"total": total, "paid": paid, "due": round2(total - paid), "invoices": len(invoices)}


def student_row(ctx, row):
    state = ctx.state
    guardian = find(state.get("guardians") or [], row.get("guardianId")) or {}
    balance = _balance(state, row.get("id"))
    return {
        **row,
        "gradeName": engine.grade_name(state, row.get("gradeId")),
        "sectionName": _section_name(state, row.get("sectionId")),
        "guardianName": guardian.get("name") or row.get("guardianName") or "",
        "guardianPhone": guardian.get("phone") or row.get("guardianPhone") or "",
        "balance": balance,
    }


@route("GET", r"/students")
def list_students(ctx):
    ctx.require("students", "view")
    search = str(ctx.query.get("search") or "").strip().lower()
    grade_id = str(ctx.query.get("gradeId") or "")
    section_id = str(ctx.query.get("sectionId") or "")
    status = str(ctx.query.get("status") or "")
    rows = []
    for row in ctx.state.get("students") or []:
        if grade_id and row.get("gradeId") != grade_id:
            continue
        if section_id and row.get("sectionId") != section_id:
            continue
        if status and row.get("status") != status:
            continue
        item = student_row(ctx, row)
        if search:
            haystack = " ".join(str(item.get(key) or "") for key in
                                ("name", "nameEn", "code", "guardianName", "guardianPhone",
                                 "nationalId", "phone", "sectionName", "gradeName")).lower()
            if search not in haystack:
                continue
        rows.append(item)
    rows.sort(key=lambda r: (r.get("gradeName") or "", r.get("sectionName") or "", r.get("name") or ""))
    return {"data": rows}


@route("GET", r"/students/(?P<student_id>[^/]+)")
def get_student(ctx, student_id):
    ctx.require("students", "view")
    row = require_record(ctx.state.get("students") or [], student_id, "الطالب")
    invoices = [doc for doc in ctx.state.get("studentInvoices") or [] if doc.get("studentId") == student_id]
    payments = [doc for doc in ctx.state.get("feePayments") or [] if doc.get("studentId") == student_id]
    marks = [doc for doc in ctx.state.get("marks") or [] if doc.get("studentId") == student_id]
    attendance = [doc for doc in ctx.state.get("attendance") or [] if doc.get("studentId") == student_id]
    present = [doc for doc in attendance if doc.get("status") == "present"]
    return {"data": {
        **student_row(ctx, row),
        "invoices": sorted(invoices, key=lambda d: str(d.get("date") or ""), reverse=True),
        "payments": sorted(payments, key=lambda d: str(d.get("date") or ""), reverse=True),
        "marks": marks,
        "attendance": {
            "total": len(attendance),
            "present": len(present),
            "absent": len([d for d in attendance if d.get("status") == "absent"]),
            "late": len([d for d in attendance if d.get("status") == "late"]),
            "rate": round2(len(present) * 100.0 / len(attendance)) if attendance else 0,
        },
        "history": [doc for doc in ctx.state.get("studentYearRecords") or [] if doc.get("studentId") == student_id],
    }}


@route("POST", r"/students/(?P<student_id>[^/]+)/transfer")
def transfer_student(ctx, student_id):
    ctx.require("students", "edit")
    row = require_record(ctx.state.get("students") or [], student_id, "الطالب")
    section_id = str(ctx.body.get("sectionId") or "").strip()
    section = require_record(ctx.state.get("sections") or [], section_id, "الشعبة")
    grade_id = section.get("gradeId") or row.get("gradeId")
    previous = {"gradeId": row.get("gradeId"), "sectionId": row.get("sectionId")}
    row["gradeId"] = grade_id
    row["sectionId"] = section_id
    row["updatedAt"] = engine.now_iso()
    ctx.state.setdefault("studentYearRecords", []).append({
        "id": uid("syr_"), "studentId": student_id, "yearId": row.get("yearId"),
        "kind": "transfer", "fromGradeId": previous["gradeId"], "fromSectionId": previous["sectionId"],
        "toGradeId": grade_id, "toSectionId": section_id,
        "at": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
        "note": str(ctx.body.get("note") or "").strip(),
    })
    ctx.audit("update", "students", "students", student_id,
              "نقل الطالب إلى %s" % _section_name(ctx.state, section_id))
    ctx.commit()
    return {"data": student_row(ctx, row), "message": "تم نقل الطالب بنجاح"}


@route("POST", r"/students/(?P<student_id>[^/]+)/status")
def student_status(ctx, student_id):
    ctx.require("students", "edit")
    row = require_record(ctx.state.get("students") or [], student_id, "الطالب")
    status = str(ctx.body.get("status") or "")
    if status not in ("active", "inactive", "withdrawn", "graduated"):
        raise ApiError("حالة الطالب غير صحيحة")
    previous = row.get("status")
    row["status"] = status
    row["statusNote"] = str(ctx.body.get("note") or "").strip()
    row["updatedAt"] = engine.now_iso()
    ctx.state.setdefault("studentYearRecords", []).append({
        "id": uid("syr_"), "studentId": student_id, "yearId": row.get("yearId"),
        "kind": "status", "fromStatus": previous, "toStatus": status,
        "at": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
        "note": row["statusNote"],
    })
    ctx.audit("update", "students", "students", student_id, "تغيير حالة الطالب إلى %s" % status)
    ctx.commit()
    return {"data": student_row(ctx, row), "message": "تم تحديث حالة الطالب"}


@route("POST", r"/students/import")
def import_students(ctx):
    ctx.require("students", "add")
    rows = ctx.body.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ApiError("أرسل صفوفاً للاستيراد")
    section_id = str(ctx.body.get("sectionId") or "").strip()
    section = find(ctx.state.get("sections") or [], section_id) if section_id else None
    year = engine.current_year(ctx.state) or {}
    guardians = ctx.state.setdefault("guardians", [])
    students = ctx.state.setdefault("students", [])
    created, errors = [], []
    for index, raw in enumerate(rows[:500], start=1):
        if not isinstance(raw, dict):
            errors.append({"row": index, "error": "صيغة الصف غير صحيحة"})
            continue
        name = str(raw.get("name") or "").strip()
        if not name:
            errors.append({"row": index, "error": "الاسم مطلوب"})
            continue
        phone = str(raw.get("guardianPhone") or "").strip()
        guardian = next((g for g in guardians if phone and g.get("phone") == phone), None)
        if not guardian and (raw.get("guardianName") or phone):
            guardian = {"id": uid("grd_"), "name": str(raw.get("guardianName") or "ولي أمر").strip(),
                        "phone": phone, "whatsapp": phone, "email": "", "address": "",
                        "relation": "والد", "createdAt": engine.now_iso()}
            guardians.append(guardian)
        code = engine.next_number(ctx.state, "student", "STU", 4, (year.get("name") or today_iso())[:4])
        row = {
            "id": uid("stu_"), "code": code, "name": name,
            "nameEn": str(raw.get("nameEn") or "").strip(),
            "gender": str(raw.get("gender") or "male"),
            "dob": date_only(raw.get("dob")), "nationalId": str(raw.get("nationalId") or "").strip(),
            "phone": str(raw.get("phone") or "").strip(),
            "address": str(raw.get("address") or "").strip(),
            "gradeId": (section or {}).get("gradeId") or str(raw.get("gradeId") or ""),
            "sectionId": section_id or str(raw.get("sectionId") or ""),
            "guardianId": (guardian or {}).get("id") or "",
            "status": "active", "yearId": (year or {}).get("id") or "",
            "enrollDate": date_only(raw.get("enrollDate")) or today_iso(),
            "createdAt": engine.now_iso(), "createdBy": (ctx.user or {}).get("name") or "",
            "imported": True,
        }
        students.append(row)
        created.append({"id": row["id"], "code": code, "name": name})
    ctx.audit("create", "students", "students", "", "استيراد %d طالب" % len(created))
    ctx.commit()
    return {"data": {"created": created, "errors": errors},
            "message": "تم استيراد %d طالباً" % len(created)}


# ───────────────────────── الحضور ─────────────────────────
@route("GET", r"/attendance/sheet")
def attendance_sheet(ctx):
    ctx.require("students", "view")
    date = date_only(ctx.query.get("date")) or today_iso()
    section_id = str(ctx.query.get("sectionId") or "")
    if not section_id:
        raise ApiError("اختر الشعبة")
    students = [row for row in ctx.state.get("students") or []
                if row.get("sectionId") == section_id and row.get("status") != "inactive"]
    existing = {row.get("studentId"): row for row in ctx.state.get("attendance") or []
                if row.get("date") == date and row.get("sectionId") == section_id}
    return {"data": {
        "date": date,
        "sectionId": section_id,
        "sectionName": _section_name(ctx.state, section_id),
        "students": [{"id": row.get("id"), "code": row.get("code"), "name": row.get("name"),
                      "status": (existing.get(row.get("id")) or {}).get("status") or "present",
                      "note": (existing.get(row.get("id")) or {}).get("note") or ""}
                     for row in sorted(students, key=lambda r: str(r.get("name") or ""))],
    }}


@route("POST", r"/attendance/bulk")
def attendance_bulk(ctx):
    ctx.require("students", "add")
    date = date_only(ctx.body.get("date")) or today_iso()
    section_id = str(ctx.body.get("sectionId") or "")
    entries = ctx.body.get("entries")
    if not section_id or not isinstance(entries, list):
        raise ApiError("بيانات الحضور غير مكتملة")
    rows = ctx.state.setdefault("attendance", [])
    index = {(row.get("date"), row.get("studentId")): row for row in rows}
    saved = 0
    for entry in entries:
        student_id = str((entry or {}).get("studentId") or "")
        if not student_id:
            continue
        status = str(entry.get("status") or "present")
        if status not in ATTENDANCE_STATUS:
            status = "present"
        key = (date, student_id)
        if key in index:
            index[key].update({"status": status, "note": str(entry.get("note") or ""),
                               "updatedAt": engine.now_iso()})
        else:
            row = {"id": uid("att_"), "date": date, "sectionId": section_id,
                   "studentId": student_id, "status": status,
                   "note": str(entry.get("note") or ""), "yearId": (engine.current_year(ctx.state) or {}).get("id") or "",
                   "by": (ctx.user or {}).get("name") or "", "createdAt": engine.now_iso()}
            rows.append(row)
            index[key] = row
        saved += 1
    ctx.audit("create", "students", "attendance", "", "حضور %d طالب بتاريخ %s" % (saved, date))
    ctx.commit()
    return {"ok": True, "message": "تم حفظ حضور %d طالب" % saved}


@route("POST", r"/attendance/staff/bulk")
def staff_attendance_bulk(ctx):
    ctx.require("staff", "add")
    date = date_only(ctx.body.get("date")) or today_iso()
    entries = ctx.body.get("entries")
    if not isinstance(entries, list):
        raise ApiError("بيانات الحضور غير مكتملة")
    rows = ctx.state.setdefault("staffAttendance", [])
    index = {(row.get("date"), row.get("staffId")): row for row in rows}
    saved = 0
    for entry in entries:
        staff_id = str((entry or {}).get("staffId") or "")
        if not staff_id:
            continue
        status = str(entry.get("status") or "present")
        if status not in ATTENDANCE_STATUS:
            status = "present"
        key = (date, staff_id)
        if key in index:
            index[key].update({"status": status, "note": str(entry.get("note") or ""),
                               "minutesLate": num(entry.get("minutesLate"))})
        else:
            rows.append({"id": uid("satt_"), "date": date, "staffId": staff_id, "status": status,
                         "note": str(entry.get("note") or ""), "minutesLate": num(entry.get("minutesLate")),
                         "createdAt": engine.now_iso(), "by": (ctx.user or {}).get("name") or ""})
        saved += 1
    ctx.audit("create", "staff", "staffAttendance", "", "حضور %d موظف بتاريخ %s" % (saved, date))
    ctx.commit()
    return {"ok": True, "message": "تم حفظ حضور %d موظف" % saved}

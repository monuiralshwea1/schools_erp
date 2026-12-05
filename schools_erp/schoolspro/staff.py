"""شؤون العاملين: حضور الموظفين وكشوف الرواتب."""
from __future__ import annotations

from .base import ApiError, find, route
from . import engine
from .utils import date_only, num, round2, today_iso, uid


@route("GET", r"/staff/attendance/sheet")
def staff_attendance_sheet(ctx):
    ctx.require("staff", "view")
    date = date_only(ctx.query.get("date")) or today_iso()
    staff = [row for row in ctx.state.get("staff") or [] if row.get("status") != "inactive"]
    existing = {row.get("staffId"): row for row in ctx.state.get("staffAttendance") or []
                if row.get("date") == date}
    rows = []
    for person in sorted(staff, key=lambda r: str(r.get("name") or "")):
        record = existing.get(person.get("id")) or {}
        rows.append({"id": person.get("id"), "code": person.get("code"), "name": person.get("name"),
                     "jobTitle": person.get("jobTitle") or "",
                     "status": record.get("status") or "present",
                     "minutesLate": record.get("minutesLate") or 0,
                     "checkIn": record.get("checkIn") or "",
                     "checkOut": record.get("checkOut") or "",
                     "source": record.get("source") or "manual"})
    return {"data": {"date": date, "staff": rows}}


@route("POST", r"/payroll/run")
def payroll_run(ctx):
    ctx.require("staff", "add")
    month = str(ctx.body.get("month") or "").strip()
    if not month or len(month) != 7 or month[4] != "-":
        raise ApiError("صيغة الشهر يجب أن تكون YYYY-MM")
    runs = ctx.state.setdefault("payrollRuns", [])
    existing = next((row for row in runs if row.get("month") == month), None)
    if existing and not ctx.body.get("force"):
        raise ApiError("كشف رواتب هذا الشهر موجود مسبقاً")
    staff = [row for row in ctx.state.get("staff") or [] if row.get("status") != "inactive"]
    if not staff:
        raise ApiError("لا يوجد موظفون نشطون")
    lines = []
    for person in staff:
        basic = num(person.get("salary"))
        allowances = num(person.get("allowances"))
        deductions = num(person.get("deductions"))
        net = round2(basic + allowances - deductions)
        lines.append({"staffId": person.get("id"), "name": person.get("name"),
                      "basic": basic, "allowances": allowances, "deductions": deductions,
                      "net": net})
    total = round2(sum(line["net"] for line in lines))
    payload = {
        "id": (existing or {}).get("id") or uid("pr_"),
        "month": month,
        "number": engine.next_number(ctx.state, "payroll", "PAY", 4),
        "lines": lines, "totalNet": total, "count": len(lines),
        "status": "approved",
        "createdAt": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
    }
    if existing:
        existing.update(payload)
    else:
        runs.append(payload)
    ctx.audit("create", "staff", "payrollRuns", payload["id"], "كشف رواتب %s" % month)
    ctx.commit()
    return {"data": payload, "message": "تم إنشاء كشف رواتب %s لعدد %d موظف" % (month, len(lines))}


@route("GET", r"/payroll/runs")
def payroll_runs(ctx):
    ctx.require("staff", "view")
    rows = sorted(ctx.state.get("payrollRuns") or [], key=lambda row: str(row.get("month") or ""), reverse=True)
    return {"data": rows}


@route("GET", r"/staff/summary")
def staff_summary(ctx):
    ctx.require("staff", "view")
    staff = ctx.state.get("staff") or []
    today = today_iso()
    today_rows = [row for row in ctx.state.get("staffAttendance") or [] if row.get("date") == today]
    leaves = ctx.state.get("leaves") or []
    return {"data": {
        "count": len(staff),
        "teachers": len([row for row in staff if row.get("type") == "teacher"]),
        "admins": len([row for row in staff if row.get("type") == "admin"]),
        "workers": len([row for row in staff if row.get("type") == "worker"]),
        "salaries": round2(sum(num(row.get("salary")) for row in staff)),
        "presentToday": len([row for row in today_rows if row.get("status") == "present"]),
        "absentToday": len([row for row in today_rows if row.get("status") == "absent"]),
        "openLeaves": len([row for row in leaves if row.get("status") in (None, "", "pending", "approved")]),
    }}


@route("POST", r"/leaves/(?P<leave_id>[^/]+)/status")
def leave_status(ctx, leave_id):
    ctx.require("staff", "edit")
    leave = find(ctx.state.get("leaves") or [], leave_id)
    if not leave:
        raise ApiError("طلب الإجازة غير موجود", 404)
    status = str(ctx.body.get("status") or "")
    if status not in ("pending", "approved", "rejected"):
        raise ApiError("حالة الطلب غير صحيحة")
    leave["status"] = status
    leave["decidedAt"] = engine.now_iso()
    leave["decidedBy"] = (ctx.user or {}).get("name") or ""
    ctx.audit("update", "staff", "leaves", leave_id, "تحديث حالة الإجازة إلى %s" % status)
    ctx.commit()
    return {"data": leave, "message": "تم تحديث حالة الطلب"}

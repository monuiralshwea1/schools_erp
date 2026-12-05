"""التقارير والمساعد الذكي والرسائل وسجل النشاط."""
from __future__ import annotations

from .base import ApiError, find, route
from . import engine
from .finance import invoice_due
from .operations import stock_balances
from .utils import date_only, num, round2, today_iso


# ───────────────────────── التقارير ─────────────────────────
def _report_students(ctx):
    state = ctx.state
    guardians = {row.get("id"): row for row in state.get("guardians") or []}
    rows = []
    for student in sorted(state.get("students") or [], key=lambda r: str(r.get("name") or "")):
        guardian = guardians.get(student.get("guardianId")) or {}
        rows.append({
            "code": student.get("code"), "name": student.get("name"),
            "grade": engine.grade_name(state, student.get("gradeId")),
            "section": engine.section_label(state, student.get("sectionId")),
            "guardian": guardian.get("name") or student.get("guardianName") or "",
            "phone": guardian.get("phone") or student.get("guardianPhone") or "",
            "status": student.get("status"),
        })
    return {"title": "بيان الطلاب", "columns": [
        {"key": "code", "label": "الرقم"}, {"key": "name", "label": "الطالب"},
        {"key": "grade", "label": "الصف"}, {"key": "section", "label": "الشعبة"},
        {"key": "guardian", "label": "ولي الأمر"}, {"key": "phone", "label": "الهاتف"},
        {"key": "status", "label": "الحالة"}], "rows": rows}


def _report_unpaid(ctx):
    state = ctx.state
    students = {row.get("id"): row for row in state.get("students") or []}
    rows = []
    for invoice in state.get("studentInvoices") or []:
        if invoice.get("status") == "void":
            continue
        due = invoice_due(invoice)
        if due <= 0:
            continue
        student = students.get(invoice.get("studentId")) or {}
        rows.append({"student": student.get("name"), "code": student.get("code"),
                     "section": engine.section_label(state, student.get("sectionId")),
                     "invoice": invoice.get("number"), "total": num(invoice.get("total")),
                     "paid": num(invoice.get("paid")), "due": due,
                     "dueDate": invoice.get("dueDate")})
    rows.sort(key=lambda row: str(row.get("dueDate") or ""))
    return {"title": "الرسوم غير المحصّلة", "columns": [
        {"key": "student", "label": "الطالب"}, {"key": "code", "label": "الرقم"},
        {"key": "section", "label": "الشعبة"}, {"key": "invoice", "label": "الفاتورة"},
        {"key": "total", "label": "الإجمالي", "type": "money"},
        {"key": "paid", "label": "المدفوع", "type": "money"},
        {"key": "due", "label": "المتبقي", "type": "money"},
        {"key": "dueDate", "label": "الاستحقاق"}],
        "rows": rows, "totals": {"due": round2(sum(row["due"] for row in rows))}}


def _report_payments(ctx):
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    rows = []
    for payment in sorted(ctx.state.get("feePayments") or [], key=lambda r: str(r.get("date") or ""), reverse=True):
        student = students.get(payment.get("studentId")) or {}
        rows.append({"number": payment.get("number"), "date": payment.get("date"),
                     "student": student.get("name"), "amount": num(payment.get("amount")),
                     "method": {"cash": "نقد", "bank": "بنك", "card": "شبكة"}.get(payment.get("method"), payment.get("method"))})
    return {"title": "سندات القبض", "columns": [
        {"key": "number", "label": "السند"}, {"key": "date", "label": "التاريخ"},
        {"key": "student", "label": "الطالب"}, {"key": "amount", "label": "المبلغ", "type": "money"},
        {"key": "method", "label": "الطريقة"}], "rows": rows,
        "totals": {"amount": round2(sum(row["amount"] for row in rows))}}


def _report_attendance(ctx):
    state = ctx.state
    per_student = {}
    for row in state.get("attendance") or []:
        bucket = per_student.setdefault(row.get("studentId"), {"present": 0, "absent": 0, "late": 0, "excused": 0})
        status = row.get("status") or "present"
        bucket[status] = bucket.get(status, 0) + 1
    rows = []
    for student in state.get("students") or []:
        bucket = per_student.get(student.get("id"))
        if not bucket:
            continue
        total = sum(bucket.values())
        rows.append({"student": student.get("name"), "code": student.get("code"),
                     "section": engine.section_label(state, student.get("sectionId")),
                     "present": bucket.get("present", 0), "absent": bucket.get("absent", 0),
                     "late": bucket.get("late", 0),
                     "rate": round2(bucket.get("present", 0) * 100.0 / total) if total else 0})
    rows.sort(key=lambda row: row["rate"])
    return {"title": "ملخص الحضور والغياب", "columns": [
        {"key": "student", "label": "الطالب"}, {"key": "code", "label": "الرقم"},
        {"key": "section", "label": "الشعبة"}, {"key": "present", "label": "حضور"},
        {"key": "absent", "label": "غياب"}, {"key": "late", "label": "تأخير"},
        {"key": "rate", "label": "النسبة %"}], "rows": rows}


def _report_results(ctx):
    exam_id = str(ctx.query.get("examId") or "")
    exams = ctx.state.get("exams") or []
    exam = find(exams, exam_id) or (sorted(exams, key=lambda r: str(r.get("from") or ""), reverse=True) or [None])[0]
    if not exam:
        return {"title": "النتائج", "columns": [], "rows": []}
    subjects = {row.get("id"): row for row in ctx.state.get("subjects") or []}
    marks = [row for row in ctx.state.get("marks") or [] if row.get("examId") == exam.get("id")]
    rows = []
    for student in ctx.state.get("students") or []:
        own = [row for row in marks if row.get("studentId") == student.get("id")]
        if not own:
            continue
        total = round2(sum(num(row.get("mark")) for row in own))
        max_total = round2(sum(num(row.get("maxMark")) for row in own))
        percent = round2(total * 100.0 / max_total) if max_total else 0
        failed = [row for row in own
                  if num(row.get("mark")) < num((subjects.get(row.get("subjectId")) or {}).get("passMark"),
                                                ctx.settings.get("passMark", 50))]
        rows.append({"student": student.get("name"), "code": student.get("code"),
                     "section": engine.section_label(ctx.state, student.get("sectionId")),
                     "total": total, "max": max_total, "percent": percent,
                     "status": "راسب" if failed else "ناجح"})
    rows.sort(key=lambda row: -row["percent"])
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return {"title": "نتائج %s" % exam.get("name"), "columns": [
        {"key": "rank", "label": "الترتيب"}, {"key": "student", "label": "الطالب"},
        {"key": "code", "label": "الرقم"}, {"key": "section", "label": "الشعبة"},
        {"key": "total", "label": "المجموع"}, {"key": "max", "label": "من"},
        {"key": "percent", "label": "النسبة %"}, {"key": "status", "label": "النتيجة"}], "rows": rows}


def _report_staff(ctx):
    rows = []
    for staff in sorted(ctx.state.get("staff") or [], key=lambda r: str(r.get("name") or "")):
        rows.append({"code": staff.get("code"), "name": staff.get("name"),
                     "job": staff.get("jobTitle"), "type": staff.get("type"),
                     "phone": staff.get("phone"), "salary": num(staff.get("salary")),
                     "status": staff.get("status")})
    return {"title": "بيان العاملين", "columns": [
        {"key": "code", "label": "الرقم"}, {"key": "name", "label": "الاسم"},
        {"key": "job", "label": "الوظيفة"}, {"key": "type", "label": "النوع"},
        {"key": "phone", "label": "الهاتف"}, {"key": "salary", "label": "الراتب", "type": "money"},
        {"key": "status", "label": "الحالة"}], "rows": rows,
        "totals": {"salary": round2(sum(row["salary"] for row in rows))}}


def _report_payroll(ctx):
    staff = {row.get("id"): row for row in ctx.state.get("staff") or []}
    rows = []
    for slip in ctx.state.get("payrollRuns") or []:
        for line in slip.get("lines") or []:
            rows.append({"month": slip.get("month"), "name": (staff.get(line.get("staffId")) or {}).get("name"),
                         "basic": num(line.get("basic")), "allowances": num(line.get("allowances")),
                         "deductions": num(line.get("deductions")), "net": num(line.get("net"))})
    return {"title": "كشوف الرواتب", "columns": [
        {"key": "month", "label": "الشهر"}, {"key": "name", "label": "الموظف"},
        {"key": "basic", "label": "الأساسي", "type": "money"},
        {"key": "allowances", "label": "البدلات", "type": "money"},
        {"key": "deductions", "label": "الخصومات", "type": "money"},
        {"key": "net", "label": "الصافي", "type": "money"}], "rows": rows,
        "totals": {"net": round2(sum(row["net"] for row in rows))}}


def _report_stock(ctx):
    balances = stock_balances(ctx.state)
    units = {row.get("id"): row.get("name") for row in ctx.state.get("units") or []}
    rows = []
    for item in ctx.state.get("items") or []:
        qty = balances.get(item.get("id"), 0)
        rows.append({"code": item.get("code"), "name": item.get("name"),
                     "unit": units.get(item.get("unitId")) or "", "qty": qty,
                     "min": num(item.get("minQty")),
                     "value": round2(qty * num(item.get("cost"), num(item.get("price")))),
                     "status": "ناقص" if qty <= num(item.get("minQty")) else "جيد"})
    return {"title": "أرصدة المخزون", "columns": [
        {"key": "code", "label": "الكود"}, {"key": "name", "label": "الصنف"},
        {"key": "unit", "label": "الوحدة"}, {"key": "qty", "label": "الرصيد"},
        {"key": "min", "label": "الحد الأدنى"}, {"key": "value", "label": "القيمة", "type": "money"},
        {"key": "status", "label": "الحالة"}], "rows": rows,
        "totals": {"value": round2(sum(row["value"] for row in rows))}}


def _report_transport(ctx):
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    routes = {row.get("id"): row for row in ctx.state.get("routes") or []}
    rows = []
    for sub in ctx.state.get("transportSubscriptions") or []:
        if sub.get("status") == "cancelled":
            continue
        student = students.get(sub.get("studentId")) or {}
        rows.append({"student": student.get("name"),
                     "section": engine.section_label(ctx.state, student.get("sectionId")),
                     "route": (routes.get(sub.get("routeId")) or {}).get("name"),
                     "type": {"daily": "يومي", "monthly": "شهري", "yearly": "سنوي"}.get(sub.get("type"), sub.get("type")),
                     "direction": {"both": "ذهاب وإياب", "go": "ذهاب", "return": "إياب"}.get(sub.get("direction")),
                     "fee": num(sub.get("fee"))})
    return {"title": "مشتركو المواصلات", "columns": [
        {"key": "student", "label": "الطالب"}, {"key": "section", "label": "الشعبة"},
        {"key": "route", "label": "الخط"}, {"key": "type", "label": "الاشتراك"},
        {"key": "direction", "label": "الاتجاه"}, {"key": "fee", "label": "الرسم", "type": "money"}],
        "rows": rows, "totals": {"fee": round2(sum(row["fee"] for row in rows))}}


def _report_activities(ctx):
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    activities = {row.get("id"): row for row in ctx.state.get("activities") or []}
    rows = [{"student": (students.get(sub.get("studentId")) or {}).get("name"),
             "activity": (activities.get(sub.get("activityId")) or {}).get("name"),
             "fee": num(sub.get("fee")), "paid": num(sub.get("paid"))}
            for sub in ctx.state.get("activitySubscriptions") or []]
    return {"title": "مشتركو الأنشطة", "columns": [
        {"key": "student", "label": "الطالب"}, {"key": "activity", "label": "النشاط"},
        {"key": "fee", "label": "الرسم", "type": "money"},
        {"key": "paid", "label": "المدفوع", "type": "money"}], "rows": rows}


REPORTS = {
    "students": _report_students,
    "unpaid": _report_unpaid,
    "payments": _report_payments,
    "attendance": _report_attendance,
    "results": _report_results,
    "staff": _report_staff,
    "payroll": _report_payroll,
    "stock": _report_stock,
    "transport": _report_transport,
    "activities": _report_activities,
}


@route("GET", r"/reports/(?P<key>[a-z]+)")
def run_report(ctx, key):
    ctx.require("reports", "view")
    builder = REPORTS.get(key)
    if not builder:
        raise ApiError("التقرير غير موجود", 404)
    payload = builder(ctx)
    payload["key"] = key
    payload["generatedAt"] = engine.now_iso()
    payload["school"] = ctx.settings.get("schoolName") or ""
    return {"data": payload}


# ───────────────────────── المساعد الذكي ─────────────────────────
def _fee_risk(ctx):
    state = ctx.state
    students = {row.get("id"): row for row in state.get("students") or []}
    risks = {}
    today = today_iso()
    for invoice in state.get("studentInvoices") or []:
        due = invoice_due(invoice)
        if due <= 0:
            continue
        student = students.get(invoice.get("studentId")) or {}
        if not student:
            continue
        entry = risks.setdefault(student.get("id"), {
            "studentId": student.get("id"), "name": student.get("name"),
            "code": student.get("code"),
            "section": engine.section_label(state, student.get("sectionId")),
            "due": 0.0, "invoices": 0, "overdue": 0, "score": 0,
        })
        entry["due"] = round2(entry["due"] + due)
        entry["invoices"] += 1
        if invoice.get("dueDate") and invoice.get("dueDate") < today:
            entry["overdue"] += 1
            entry["score"] += 30
    return sorted(risks.values(), key=lambda row: -row["score"] - row["due"] / 1000.0)[:20]


def _attendance_risk(ctx):
    state = ctx.state
    counts = {}
    for row in state.get("attendance") or []:
        if row.get("status") in ("absent", "late"):
            counts[row.get("studentId")] = counts.get(row.get("studentId"), 0) + 1
    students = {row.get("id"): row for row in state.get("students") or []}
    result = []
    for student_id, count in counts.items():
        if count < 3 or student_id not in students:
            continue
        student = students[student_id]
        result.append({"studentId": student_id, "name": student.get("name"),
                       "section": engine.section_label(state, student.get("sectionId")),
                       "absences": count, "score": min(90, count * 12)})
    return sorted(result, key=lambda row: -row["score"])[:20]


def _academic_risk(ctx):
    state = ctx.state
    exams = sorted(state.get("exams") or [], key=lambda r: str(r.get("from") or ""), reverse=True)
    if not exams:
        return []
    exam = exams[0]
    subjects = {row.get("id"): row for row in state.get("subjects") or []}
    marks = [row for row in state.get("marks") or [] if row.get("examId") == exam.get("id")]
    per_student = {}
    for row in marks:
        per_student.setdefault(row.get("studentId"), []).append(row)
    students = {row.get("id"): row for row in state.get("students") or []}
    result = []
    for student_id, own in per_student.items():
        failed = [row for row in own
                  if num(row.get("mark")) < num((subjects.get(row.get("subjectId")) or {}).get("passMark"),
                                                ctx.settings.get("passMark", 50))]
        if not failed or student_id not in students:
            continue
        student = students[student_id]
        result.append({"studentId": student_id, "name": student.get("name"),
                       "section": engine.section_label(state, student.get("sectionId")),
                       "failed": len(failed), "exam": exam.get("name"),
                       "score": 40 + 10 * len(failed)})
    return sorted(result, key=lambda row: -row["score"])[:20]


@route("GET", r"/smart/insights")
def smart_insights(ctx):
    ctx.require("dashboard", "view")
    fee_risks = _fee_risk(ctx)
    attendance_risks = _attendance_risk(ctx)
    academic_risks = _academic_risk(ctx)
    balances = stock_balances(ctx.state)
    low_stock = [{"name": item.get("name"), "qty": balances.get(item.get("id"), 0)}
                 for item in ctx.state.get("items") or []
                 if balances.get(item.get("id"), 0) <= num(item.get("minQty"))]
    return {"data": {
        "feeRisk": fee_risks,
        "attendanceRisk": attendance_risks,
        "academicRisk": academic_risks,
        "lowStock": low_stock[:10],
        "alerts": engine.build_notifications(ctx.state, ctx.settings),
        "generatedAt": engine.now_iso(),
    }}


def _answer(ctx, question):
    text = str(question or "").strip()
    lowered = text.lower()
    state = ctx.state
    students = [row for row in state.get("students") or [] if row.get("status") != "inactive"]
    invoices = [row for row in state.get("studentInvoices") or [] if row.get("status") != "void"]
    payments = state.get("feePayments") or []
    billed = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
    collected = round2(sum(num(row.get("amount")) for row in payments))
    due = round2(billed - collected)

    if any(word in text for word in ("أوائل", "الأول", "أفضل", "ترتيب")):
        exams_rank = sorted(state.get("exams") or [], key=lambda r: str(r.get("from") or ""), reverse=True)
        if not exams_rank:
            return {"answer": "لا توجد امتحانات مرصودة بعد.", "facts": []}
        exam_id_rank = exams_rank[0].get("id")
        totals_rank = {}
        for row in state.get("marks") or []:
            if row.get("examId") != exam_id_rank:
                continue
            totals_rank[row.get("studentId")] = totals_rank.get(row.get("studentId"), 0) + num(row.get("mark"))
        names_rank = {row.get("id"): row.get("name") for row in students}
        top_rank = sorted(totals_rank.items(), key=lambda pair: -pair[1])[:3]
        return {"answer": "الأوائل في %s: %s." % (
            exams_rank[0].get("name"),
            "، ".join("%s (%s)" % (names_rank.get(sid, ""), round2(total)) for sid, total in top_rank)),
            "facts": [{"label": "الطالب", "value": names_rank.get(sid, "")} for sid, _ in top_rank]}
    if any(word in text for word in ("عدد الطلاب", "كم طالب", "الطلاب")):
        return {"answer": "عدد الطلاب النشطين %d طالباً موزعين على %d شعبة." % (
            len(students), len(state.get("sections") or [])),
            "facts": [{"label": "الطلاب", "value": len(students)},
                      {"label": "الشعب", "value": len(state.get("sections") or [])}]}
    if any(word in text for word in ("متأخر", "مستحق", "غير محصل", "المتبقي")):
        return {"answer": "إجمالي المتأخرات %s من إجمالي رسوم %s." % (round2(due), billed),
                "facts": [{"label": "متأخرات", "value": due}, {"label": "إجمالي الرسوم", "value": billed}]}
    if any(word in text for word in ("تحصيل", "محصل", "مدفوع")):
        return {"answer": "تم تحصيل %s من أصل %s." % (round2(collected), billed),
                "facts": [{"label": "محصّل", "value": collected}, {"label": "المتبقي", "value": due}]}
    if "غياب" in text:
        absent = len([row for row in state.get("attendance") or [] if row.get("status") == "absent"])
        today = len([row for row in state.get("attendance") or []
                     if row.get("status") == "absent" and row.get("date") == today_iso()])
        return {"answer": "إجمالي حالات الغياب المسجلة %d، منها %d اليوم." % (absent, today),
                "facts": [{"label": "غياب اليوم", "value": today}, {"label": "الإجمالي", "value": absent}]}
    if any(word in text for word in ("أوائل", "الأول", "أفضل", "ترتيب")):
        exams = sorted(state.get("exams") or [], key=lambda r: str(r.get("from") or ""), reverse=True)
        if not exams:
            return {"answer": "لا توجد امتحانات مرصودة بعد.", "facts": []}
        exam_id = exams[0].get("id")
        subjects = {row.get("id"): row for row in state.get("subjects") or []}
        totals = {}
        for row in state.get("marks") or []:
            if row.get("examId") != exam_id:
                continue
            totals[row.get("studentId")] = totals.get(row.get("studentId"), 0) + num(row.get("mark"))
        names = {row.get("id"): row.get("name") for row in students}
        top = sorted(totals.items(), key=lambda pair: -pair[1])[:3]
        return {"answer": "الأوائل في %s: %s." % (
            exams[0].get("name"), "، ".join("%s (%s)" % (names.get(sid, ""), round2(total)) for sid, total in top)),
            "facts": [{"label": "الطالب", "value": names.get(sid, "")} for sid, _ in top]}
    if any(word in text for word in ("موظف", "معلم", "رواتب", "العاملين")):
        staff = state.get("staff") or []
        salaries = round2(sum(num(row.get("salary")) for row in staff))
        return {"answer": "لدينا %d من العاملين، وإجمالي الرواتب الشهرية %s." % (len(staff), salaries),
                "facts": [{"label": "العاملون", "value": len(staff)}, {"label": "الرواتب", "value": salaries}]}
    if "مخزون" in text or "مخزن" in text:
        balances = stock_balances(state)
        low = [item.get("name") for item in state.get("items") or []
               if balances.get(item.get("id"), 0) <= num(item.get("minQty"))]
        return {"answer": "لدينا %d صنفاً في المخزن، و%d بحاجة لتوريد." % (
            len(state.get("items") or []), len(low)),
            "facts": [{"label": "أصناف ناقصة", "value": len(low)}] +
                     [{"label": name, "value": "ناقص"} for name in low[:5]]}
    if any(word in text for word in ("نتيجة", "نتائج", "امتحان")):
        exams = sorted(state.get("exams") or [], key=lambda r: str(r.get("from") or ""), reverse=True)
        if not exams:
            return {"answer": "لا توجد امتحانات بعد.", "facts": []}
        marks = [row for row in state.get("marks") or [] if row.get("examId") == exams[0].get("id")]
        return {"answer": "امتحان %s: تم رصد %d درجة." % (exams[0].get("name"), len(marks)),
                "facts": [{"label": "الدرجات المرصودة", "value": len(marks)}]}
    if any(word in text for word in ("رسوم", "فاتورة", "فواتير")):
        return {"answer": "عدد الفواتير %d بإجمالي %s، والمتبقي %s." % (len(invoices), billed, due),
                "facts": [{"label": "الفواتير", "value": len(invoices)}, {"label": "المتبقي", "value": due}]}
    return {"answer": "يمكنني الإجابة عن: عدد الطلاب، المتأخرات والتحصيل، الغياب، الأوائل والنتائج، العاملين والرواتب، والمخزون.",
            "facts": [], "suggestions": ["كم عدد الطلاب؟", "ما إجمالي المتأخرات؟",
                                          "من أوائل الطلاب؟", "ما حالة المخزون؟"]}


@route("POST", r"/smart/ask")
def smart_ask(ctx):
    ctx.require("dashboard", "view")
    result = _answer(ctx, ctx.body.get("question"))
    result["question"] = str(ctx.body.get("question") or "")
    return {"data": result}


# ───────────────────────── الرسائل ─────────────────────────
@route("POST", r"/messages/send")
def send_messages(ctx):
    ctx.require("sms", "add")
    recipients = ctx.body.get("recipients")
    body = str(ctx.body.get("body") or "").strip()
    channel = str(ctx.body.get("channel") or "sms")
    if channel not in ("sms", "whatsapp"):
        raise ApiError("قناة الإرسال غير صحيحة")
    if not body:
        raise ApiError("نص الرسالة مطلوب")
    if not isinstance(recipients, list) or not recipients:
        raise ApiError("اختر مستلمين")
    rows = ctx.state.setdefault("messages", [])
    created = 0
    for recipient in recipients[:500]:
        to = str((recipient or {}).get("to") or (recipient or {}).get("phone") or "").strip()
        if not to:
            continue
        rows.append({
            "id": "msg_%s_%d" % (engine.now_iso().replace(" ", "").replace(":", "")[-8:], created),
            "to": to, "studentId": (recipient or {}).get("studentId") or "",
            "body": body, "channel": channel,
            "status": "queued" if not ctx.settings.get("smsEnabled") and not ctx.settings.get("whatsappEnabled") else "queued",
            "createdAt": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
        })
        created += 1
    ctx.audit("create", "sms", "messages", "", "إرسال %d رسالة %s" % (created, channel))
    ctx.commit()
    return {"data": {"created": created},
            "message": "تم تجهيز %d رسالة وحفظها في سجل الإرسال" % created}


@route("GET", r"/messages")
def list_messages(ctx):
    ctx.require("sms", "view")
    rows = sorted(ctx.state.get("messages") or [], key=lambda row: str(row.get("createdAt") or ""), reverse=True)
    return {"data": rows[:300]}


@route("GET", r"/audit/log")
def audit_log(ctx):
    ctx.require("adminTools", "view")
    rows = sorted(ctx.state.get("auditLog") or [], key=lambda row: str(row.get("at") or ""), reverse=True)
    return {"data": rows[:400]}

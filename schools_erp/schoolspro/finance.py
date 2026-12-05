"""الشؤون المالية: هيكل الرسوم والأقساط والفواتير والتحصيل والترحيل.

كل فاتورة تُنشئ جدول أقساط (studentInstallments) مربوطاً بالسنة الدراسية، مع
ترحيل قيد استحقاق تلقائي إلى الحسابات الافتراضية، وتحويل غير المحصّل إلى
السنة الجديدة عند الحاجة.
"""
from __future__ import annotations

from .base import ApiError, find, require_record, route
from . import accounting, engine
from .utils import add_days, date_only, num, round2, today_iso, uid

AGING_BUCKETS = [(0, 30, "0-30 يوماً"), (31, 60, "31-60 يوماً"), (61, 90, "61-90 يوماً"), (91, 99999, "أكثر من 90")]


# ───────────────────────── أدوات مشتركة ─────────────────────────
def invoice_due(invoice):
    return round2(num(invoice.get("total")) - num(invoice.get("discount")) - num(invoice.get("paid")))


def refresh_invoice(invoice):
    invoice["due"] = invoice_due(invoice)
    invoice["status"] = "void" if invoice.get("status") == "void" else (
        "paid" if invoice["due"] <= 0 else ("partial" if num(invoice.get("paid")) > 0 else "unpaid"))


def installment_due(row):
    return round2(num(row.get("amount")) - num(row.get("paid")))


def refresh_installment(row):
    row["due"] = installment_due(row)
    if row.get("carried"):
        row["status"] = "carried"
    else:
        row["status"] = "paid" if row["due"] <= 0 else ("partial" if num(row.get("paid")) > 0 else "unpaid")


def invoice_installments(state, invoice_id):
    rows = [row for row in state.get("studentInstallments") or [] if row.get("invoiceId") == invoice_id]
    rows.sort(key=lambda row: int(num(row.get("index"), 0)))
    return rows


def plan_rows(structure, total):
    """خطة الأقساط: إن لم تُحدد تُنشأ دفعة واحدة على تاريخ الاستحقاق."""
    plan = structure.get("installments") or []
    clean = []
    for index, row in enumerate(plan, start=1):
        percent = num((row or {}).get("percent"))
        amount = round2(num((row or {}).get("amount")))
        if not amount and percent:
            amount = round2(total * percent / 100.0)
        name = str((row or {}).get("name") or "").strip() or ("القسط %d" % index)
        if amount <= 0:
            continue
        clean.append({"name": name, "amount": amount,
                      "dueDate": date_only((row or {}).get("dueDate")) or structure.get("dueDate") or today_iso()})
    if not clean:
        clean = [{"name": "القسط الأول", "amount": round2(total),
                  "dueDate": structure.get("dueDate") or today_iso()}]
    diff = round2(total - sum(row["amount"] for row in clean))
    if abs(diff) >= 0.01 and clean:
        clean[-1]["amount"] = round2(clean[-1]["amount"] + diff)
    return clean


def _revenue_account(state, item, structure):
    if item.get("accountId") and find(accounting.ensure_accounts(state), item.get("accountId")):
        return item["accountId"]
    kind = item.get("feeTypeId") or structure.get("feeTypeId") or ""
    fee_type = find(state.get("feeTypes") or [], kind)
    return accounting.mapping_by_fee_kind(state, (fee_type or {}).get("kind") or "tuition")


def _post_accrual(ctx, invoice, student, structure):
    if not ctx.settings.get("autoAccrual", True):
        return None
    receivable = accounting.student_account(ctx.state, student)
    discount = round2(num(invoice.get("discount")))
    lines = [{"accountId": receivable, "debit": round2(num(invoice.get("total")) - discount),
              "credit": 0, "description": "استحقاق رسوم — %s" % student.get("name"),
              "studentId": student.get("id")}]
    if discount > 0:
        lines.append({"accountId": accounting.mapping_account(ctx.state, "discount"), "debit": discount,
                      "credit": 0, "description": "خصم/منحة — %s" %
                      (invoice.get("discountReason") or student.get("name"))})
    for item in invoice.get("items") or []:
        lines.append({"accountId": _revenue_account(ctx.state, item, structure),
                      "debit": 0, "credit": num(item.get("amount")),
                      "description": item.get("name") or "بند رسوم"})
    return accounting.post_entry(ctx.state, invoice.get("date"), "استحقاق رسوم الطالب %s" % student.get("name"),
                                 lines, ctx.user, "accrual", ref=invoice.get("number"), source="fees")


def _cash_account(state, cashbox_id):
    box = find(state.get("cashboxes") or [], cashbox_id)
    if box and box.get("accountId") and find(accounting.ensure_accounts(state), box.get("accountId")):
        return box["accountId"]
    return accounting.mapping_account(state, "cash")


def _students_in_scope(state, structure, section_id=""):
    students = [row for row in state.get("students") or [] if row.get("status") != "inactive"]
    if section_id:
        students = [row for row in students if row.get("sectionId") == section_id]
    elif structure.get("gradeId"):
        students = [row for row in students if row.get("gradeId") == structure.get("gradeId")]
    if structure.get("yearId"):
        students = [row for row in students
                    if not row.get("yearId") or row.get("yearId") == structure.get("yearId")]
    return students


def active_discount_rules(state, student_id, year_id=""):
    """قواعد الخصم والعروض الخاصة النشطة لطالب معين (كل عام أو عام محدد)."""
    rows = []
    for rule in state.get("studentDiscounts") or []:
        if rule.get("studentId") != student_id or rule.get("active") is False:
            continue
        rule_year = str(rule.get("yearId") or "")
        if rule_year and year_id and rule_year != year_id:
            continue
        rows.append(rule)
    return rows


def compute_discount(state, student, items, total, year_id="", extra_percent=0, extra_amount=0):
    """يحسب خصم الطالب من قواعده (نسبة أو مبلغ) مضافاً إليه خصم إضافي على الفاتورة."""
    applied = []
    amount = 0.0
    for rule in active_discount_rules(state, (student or {}).get("id"), year_id):
        base = total
        fee_type = str(rule.get("feeTypeId") or "")
        if fee_type:
            base = round2(sum(num(item.get("amount")) for item in items or []
                              if str(item.get("feeTypeId") or "") == fee_type))
        if base <= 0:
            continue
        if rule.get("type") == "percent":
            value = round2(base * num(rule.get("value")) / 100.0)
        else:
            value = round2(num(rule.get("value")))
        value = round2(min(value, max(total - amount, 0)))
        if value <= 0:
            continue
        amount = round2(amount + value)
        applied.append({"ruleId": rule.get("id"), "name": rule.get("name") or "خصم",
                        "type": rule.get("type") or "amount", "value": round2(num(rule.get("value"))),
                        "amount": value})
    extra = round2(num(extra_amount))
    if num(extra_percent):
        extra = round2(extra + (total - amount) * num(extra_percent) / 100.0)
    extra = round2(min(extra, max(total - amount, 0)))
    if extra > 0:
        amount = round2(amount + extra)
        applied.append({"ruleId": "", "name": "خصم إضافي", "type": "extra", "value": extra, "amount": extra})
    return round2(min(amount, total)), applied


def create_invoice(ctx, structure, student, due_date="", carried_from=None, extra_items=None,
                   discount_percent=0, discount_amount=0, discount_reason="", apply_rules=True):
    state = ctx.state
    items = extra_items if extra_items is not None else list(structure.get("items") or [])
    total = round2(sum(num(item.get("amount")) for item in items))
    if total <= 0:
        return None
    year_name = (engine.current_year(state) or {}).get("name") or today_iso()[:4]
    year_id = structure.get("yearId") or (engine.current_year(state) or {}).get("id") or ""
    discount, applied = (compute_discount(state, student, items, total, year_id, discount_percent, discount_amount)
                         if apply_rules else (0.0, []))
    net_total = round2(total - discount)
    invoice = {
        "id": uid("inv_"),
        "number": engine.next_number(state, "invoice", "INV", 4, str(year_name)[:4]),
        "date": today_iso(),
        "dueDate": date_only(due_date) or structure.get("dueDate") or today_iso(),
        "studentId": student.get("id"),
        "structureId": structure.get("id") or "",
        "yearId": year_id,
        "items": items, "total": total, "discount": discount, "discountPercent": round2(num(discount_percent)),
        "discountReason": discount_reason, "discountRules": applied,
        "paid": 0, "due": net_total, "status": "unpaid",
        "carriedFrom": carried_from or [],
        "createdAt": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
    }
    state.setdefault("studentInvoices", []).append(invoice)
    schedule = plan_rows(structure if not carried_from else {"dueDate": invoice["dueDate"],
                                                             "installments": [{"name": "رصيد مرحّل",
                                                                               "amount": net_total,
                                                                               "dueDate": invoice["dueDate"]}]},
                         net_total)
    for index, row in enumerate(schedule, start=1):
        installment = {
            "id": uid("inst_"), "invoiceId": invoice["id"], "studentId": student.get("id"),
            "number": "%s/%d" % (invoice["number"], index), "index": index,
            "name": row["name"], "dueDate": row["dueDate"], "amount": row["amount"],
            "paid": 0, "due": row["amount"], "status": "unpaid",
            "yearId": invoice["yearId"], "createdAt": engine.now_iso(),
        }
        state.setdefault("studentInstallments", []).append(installment)
        invoice.setdefault("installmentIds", []).append(installment["id"])
    if not carried_from:
        _post_accrual(ctx, invoice, student, structure)
    return invoice


# ───────────────────────── الملخص ─────────────────────────
@route("GET", r"/finance/summary")
def finance_summary(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    invoices = [row for row in state.get("studentInvoices") or [] if row.get("status") != "void"]
    payments = [row for row in state.get("feePayments") or [] if row.get("status") != "void"]
    installments = state.get("studentInstallments") or []
    today = today_iso()
    billed = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
    collected = round2(sum(num(row.get("amount")) for row in payments))
    overdue_rows = [row for row in installments if row.get("status") != "carried"
                    and installment_due(row) > 0 and date_only(row.get("dueDate")) and row["dueDate"] < today]
    overdue = round2(sum(installment_due(row) for row in overdue_rows))
    soon_rows = [row for row in installments if row.get("status") != "carried" and installment_due(row) > 0
                 and today <= (date_only(row.get("dueDate")) or "9999") <= add_days(today, 30)]
    by_method = {}
    for row in payments:
        key = row.get("method") or "cash"
        by_method[key] = round2(by_method.get(key, 0) + num(row.get("amount")))
    discounts = round2(sum(num(row.get("discount")) for row in invoices))
    return {"data": {
        "billed": billed, "collected": collected, "due": round2(billed - collected),
        "overdue": overdue, "invoices": len(invoices), "payments": len(payments),
        "discounts": discounts,
        "structures": len(state.get("feeStructures") or []),
        "installments": len(installments),
        "installmentsDue": len([row for row in installments if installment_due(row) > 0]),
        "overdueInstallments": len(overdue_rows),
        "soonAmount": round2(sum(installment_due(row) for row in soon_rows)),
        "soonCount": len(soon_rows),
        "collectionRate": round2(collected * 100.0 / billed) if billed else 0,
        "byMethod": [{"method": key, "amount": value} for key, value in by_method.items()],
        "todayCollected": round2(sum(num(row.get("amount")) for row in payments if row.get("date") == today)),
    }}


# ───────────────────────── الفواتير ─────────────────────────
@route("GET", r"/fees/invoices")
def list_invoices(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    student_id = str(ctx.query.get("studentId") or "")
    section_id = str(ctx.query.get("sectionId") or "")
    grade_id = str(ctx.query.get("gradeId") or "")
    year_id = str(ctx.query.get("yearId") or "")
    status = str(ctx.query.get("status") or "")
    search = str(ctx.query.get("search") or "").strip().lower()
    students = {row.get("id"): row for row in state.get("students") or []}
    rows = []
    for invoice in state.get("studentInvoices") or []:
        if invoice.get("status") == "void":
            continue
        if student_id and invoice.get("studentId") != student_id:
            continue
        if year_id and invoice.get("yearId") != year_id:
            continue
        student = students.get(invoice.get("studentId")) or {}
        if section_id and student.get("sectionId") != section_id:
            continue
        if grade_id and student.get("gradeId") != grade_id:
            continue
        refresh_invoice(invoice)
        if status and invoice.get("status") != status:
            continue
        item = {
            **invoice,
            "studentName": student.get("name") or "",
            "studentCode": student.get("code") or "",
            "sectionName": engine.section_label(state, student.get("sectionId")),
            "gradeName": engine.grade_name(state, student.get("gradeId")),
        }
        if search and search not in " ".join(str(item.get(key) or "") for key in
                                             ("number", "studentName", "studentCode", "sectionName", "gradeName")).lower():
            continue
        rows.append(item)
    rows.sort(key=lambda r: str(r.get("date") or ""), reverse=True)
    return {"data": rows}


@route("POST", r"/fees/generate")
def generate_invoices(ctx):
    ctx.require("finance", "add")
    structure_id = str(ctx.body.get("structureId") or "")
    structure = require_record(ctx.state.get("feeStructures") or [], structure_id, "هيكل الرسوم")
    section_id = str(ctx.body.get("sectionId") or "")
    student_ids = [str(item).strip() for item in (ctx.body.get("studentIds") or []) if str(item).strip()]
    if student_ids:
        students = [row for row in ctx.state.get("students") or []
                    if row.get("id") in student_ids and row.get("status") not in ("inactive", "graduated")]
    else:
        students = _students_in_scope(ctx.state, structure, section_id)
    existing = {row.get("studentId") for row in ctx.state.get("studentInvoices") or []
                if row.get("structureId") == structure_id and row.get("status") != "void"}
    created = 0
    total_billed = 0.0
    for student in students:
        if student.get("id") in existing:
            continue
        invoice = create_invoice(ctx, structure, student, ctx.body.get("dueDate"))
        if invoice:
            created += 1
            total_billed += num(invoice.get("total"))
    ctx.audit("create", "finance", "studentInvoices", structure_id,
              "توليد %d فاتورة من هيكل %s" % (created, structure.get("name")))
    ctx.commit()
    return {"data": {"created": created, "students": len(students), "total": round2(total_billed)},
            "message": "تم توليد %d فاتورة بإجمالي %s" % (created, round2(total_billed))}


@route("POST", r"/fees/invoice")
def create_single_invoice(ctx):
    """فاتورة جديدة مرتبطة بطالب واحد — من هيكل رسوم أو ببنود يدوية."""
    ctx.require("finance", "add")
    state = ctx.state
    body = ctx.body or {}
    student = require_record(state.get("students") or [], str(body.get("studentId") or ""), "الطالب")
    structure = find(state.get("feeStructures") or [], str(body.get("structureId") or "")) or {}
    items = body.get("items")
    if not isinstance(items, list) or not items:
        items = list(structure.get("items") or [])
    clean_items = []
    for item in items:
        name = str((item or {}).get("name") or "").strip()
        amount = round2(num((item or {}).get("amount")))
        if name and amount > 0:
            clean_items.append({"name": name, "amount": amount,
                                "feeTypeId": str((item or {}).get("feeTypeId") or "")})
    if not clean_items:
        raise ApiError("أضف بنداً واحداً على الأقل للفاتورة")
    due_date = date_only(body.get("dueDate")) or structure.get("dueDate") or today_iso()
    schedule = body.get("installments") if isinstance(body.get("installments"), list) else \
        (structure.get("installments") or [])
    temp_structure = {
        "id": structure.get("id") or "", "name": structure.get("name") or "فاتورة رسوم",
        "feeTypeId": str(body.get("feeTypeId") or structure.get("feeTypeId") or ""),
        "yearId": str(body.get("yearId") or structure.get("yearId") or
                      (engine.current_year(state) or {}).get("id") or ""),
        "dueDate": due_date, "items": clean_items, "installments": schedule,
    }
    invoice = create_invoice(ctx, temp_structure, student, due_date,
                             discount_percent=num(body.get("discountPercent")),
                             discount_amount=num(body.get("discountAmount")),
                             discount_reason=str(body.get("reason") or ""))
    if not invoice:
        raise ApiError("تعذر إنشاء الفاتورة — تأكد من مبالغ البنود")
    ctx.audit("create", "finance", "studentInvoices", invoice["id"],
              "فاتورة %s للطالب %s" % (invoice.get("number"), student.get("name")))
    ctx.commit()
    return {"data": invoice,
            "message": "تم إنشاء الفاتورة %s للطالب %s" % (invoice.get("number"), student.get("name"))}


@route("GET", r"/fees/students-due")
def students_due(ctx):
    """متبقي كل طالب على حدة لسند قبض جماعي (لا يعتمد على الشعبة)."""
    ctx.require("finance", "view")
    state = ctx.state
    search = str(ctx.query.get("search") or "").strip().lower()
    rows = []
    for student in state.get("students") or []:
        if student.get("status") in ("inactive", "graduated", "withdrawn"):
            continue
        invoices = [row for row in state.get("studentInvoices") or []
                    if row.get("studentId") == student.get("id") and row.get("status") != "void"]
        for invoice in invoices:
            refresh_invoice(invoice)
        billed = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
        paid = round2(sum(num(row.get("paid")) for row in invoices))
        due = round2(billed - paid)
        item = {"id": student.get("id"), "name": student.get("name") or "", "code": student.get("code") or "",
                "sectionName": engine.section_label(state, student.get("sectionId")),
                "gradeName": engine.grade_name(state, student.get("gradeId")),
                "billed": billed, "paid": paid, "due": due,
                "openInvoices": len([row for row in invoices if invoice_due(row) > 0])}
        if search and search not in " ".join(str(item.get(key) or "") for key in
                                             ("name", "code", "sectionName", "gradeName")).lower():
            continue
        rows.append(item)
    rows.sort(key=lambda row: -row["due"])
    return {"data": rows, "total": round2(sum(row["due"] for row in rows)),
            "studentsWithDue": len([row for row in rows if row["due"] > 0])}


def allocate_on_invoice(state, invoice, amount, allocations=None, installment_id="", student=None):
    """يوزّع مبلغاً على أقساط فاتورة (الأقدم استحقاقاً) ويرجع (المتبقي، المطبّق)."""
    allocations = allocations if allocations is not None else []
    rows = [row for row in invoice_installments(state, invoice.get("id")) if row.get("status") != "carried"]
    if installment_id:
        rows = [row for row in rows if row.get("id") == installment_id] or rows
    rows.sort(key=lambda row: str(row.get("dueDate") or ""))
    remaining = round2(num(amount))
    applied_total = 0.0
    for row in rows:
        if remaining <= 0.001:
            break
        due = installment_due(row)
        if due <= 0:
            continue
        applied = round2(min(due, remaining))
        row["paid"] = round2(num(row.get("paid")) + applied)
        refresh_installment(row)
        remaining = round2(remaining - applied)
        applied_total = round2(applied_total + applied)
        allocations.append({"installmentId": row.get("id"), "invoiceId": invoice.get("id"),
                            "invoiceNumber": invoice.get("number"),
                            "studentId": (student or {}).get("id") or invoice.get("studentId"),
                            "studentName": (student or {}).get("name") or "",
                            "number": row.get("number"), "name": row.get("name"), "amount": applied})
    if applied_total:
        invoice["paid"] = round2(num(invoice.get("paid")) + applied_total)
        refresh_invoice(invoice)
    return remaining, applied_total


def record_receipt(ctx, *, date, method, cashbox_id, total, entries, allocations, invoice_id="", note=""):
    """يسجّل سند القبض وحركة الخزينة والقيود المحاسبية لطالب واحد أو أكثر."""
    state = ctx.state
    number = engine.next_number(state, "receipt", "REC", 5)
    breakdown = [{"studentId": student.get("id"), "studentName": student.get("name") or "",
                  "studentCode": student.get("code") or "", "amount": amount}
                 for student, amount in entries]
    single = len(breakdown) == 1
    payment = {
        "id": uid("pay_"), "number": number, "invoiceId": invoice_id or "",
        "studentId": breakdown[0]["studentId"], "batch": not single,
        "studentName": breakdown[0]["studentName"] if single else "عدد %d طلاب" % len(breakdown),
        "students": breakdown, "amount": total, "method": method, "date": date,
        "cashboxId": cashbox_id, "note": note, "status": "posted",
        "allocations": allocations, "receivedBy": (ctx.user or {}).get("name") or "",
        "createdAt": engine.now_iso(),
    }
    state.setdefault("feePayments", []).append(payment)
    state.setdefault("cashMoves", []).append({
        "id": uid("cm_"), "date": date, "cashboxId": cashbox_id, "type": "in",
        "amount": total, "ref": number, "source": "fee", "createdAt": engine.now_iso(),
    })
    lines = [{"accountId": _cash_account(state, cashbox_id), "debit": total, "credit": 0,
              "description": "تحصيل رسوم — %s" % number}]
    for student, amount in entries:
        lines.append({"accountId": accounting.student_account(state, student), "debit": 0,
                      "credit": amount, "description": "سداد رسوم", "studentId": student.get("id")})
    accounting.post_entry(state, date, "تحصيل رسوم — %s" % number, lines, ctx.user, "receipt",
                          ref=number, source="fees")
    return payment


@route("POST", r"/fees/pay-students")
def pay_students(ctx):
    """سند قبض واحد لطالب أو أكثر — يوزّع المبلغ على أقساط كل طالب."""
    ctx.require("finance", "add")
    state = ctx.state
    body = ctx.body or {}
    raw = body.get("entries")
    if not isinstance(raw, list) or not raw:
        raise ApiError("أضف طالباً واحداً على الأقل في السند")
    cashbox_id = str(body.get("cashboxId") or "")
    cashbox = find(state.get("cashboxes") or [], cashbox_id)
    if not cashbox:
        raise ApiError("اختر الخزينة")
    date = date_only(body.get("date")) or today_iso()
    method = str(body.get("method") or "cash")
    students = {row.get("id"): row for row in state.get("students") or []}
    invoices = [row for row in state.get("studentInvoices") or [] if row.get("status") != "void"]
    for invoice in invoices:
        refresh_invoice(invoice)
    entries = []
    for item in raw:
        student_id = str((item or {}).get("studentId") or "")
        student = students.get(student_id)
        if not student:
            raise ApiError("طالب غير موجود في السند")
        amount = round2(num((item or {}).get("amount")))
        if amount <= 0:
            raise ApiError("مبلغ الطالب %s غير صحيح" % (student.get("name") or ""))
        open_invoices = [row for row in invoices
                         if row.get("studentId") == student_id and num(row.get("due")) > 0]
        invoice_id = str((item or {}).get("invoiceId") or "")
        if invoice_id:
            open_invoices = [row for row in open_invoices if row.get("id") == invoice_id]
        total_due = round2(sum(num(row.get("due")) for row in open_invoices))
        if total_due <= 0:
            raise ApiError("لا توجد فواتير مستحقة للطالب %s" % (student.get("name") or ""))
        if amount > total_due + 0.01:
            raise ApiError("المبلغ أكبر من متبقي الطالب %s (%s)" % (student.get("name") or "", total_due))
        entries.append({"student": student, "amount": amount, "invoices": open_invoices})
    total = round2(sum(entry["amount"] for entry in entries))
    allocations = []
    receipt_entries = []
    for entry in entries:
        student = entry["student"]
        remaining = entry["amount"]
        for invoice in sorted(entry["invoices"], key=lambda row: (str(row.get("date") or ""),
                                                                  str(row.get("number") or ""))):
            if remaining <= 0.001:
                break
            remaining, _ = allocate_on_invoice(state, invoice, remaining, allocations, student=student)
        receipt_entries.append((student, entry["amount"]))
    payment = record_receipt(
        ctx, date=date, method=method, cashbox_id=cashbox_id, total=total,
        entries=receipt_entries, allocations=allocations,
        invoice_id=(entries[0]["invoices"][0].get("id") if entries[0]["invoices"] else ""),
        note=str(body.get("note") or "").strip())
    ctx.audit("create", "finance", "feePayments", payment["id"],
              "سند قبض %s لعدد %d طالب بإجمالي %s" % (payment["number"], len(receipt_entries), total))
    ctx.commit()
    return {"data": {"payment": payment, "students": payment["students"]},
            "message": "تم تسجيل سند القبض %s بإجمالي %s" % (payment["number"], total)}


@route("POST", r"/fees/pay")
def pay_invoice(ctx):
    ctx.require("finance", "add")
    state = ctx.state
    invoice_id = str(ctx.body.get("invoiceId") or "")
    invoice = require_record(state.get("studentInvoices") or [], invoice_id, "الفاتورة")
    refresh_invoice(invoice)
    amount = round2(num(ctx.body.get("amount")))
    if amount <= 0:
        raise ApiError("المبلغ يجب أن يكون أكبر من صفر")
    if amount > invoice["due"] + 0.01:
        raise ApiError("المبلغ أكبر من المتبقي على الفاتورة (%s)" % invoice["due"])
    cashbox_id = str(ctx.body.get("cashboxId") or "")
    cashbox = find(state.get("cashboxes") or [], cashbox_id)
    if not cashbox:
        raise ApiError("اختر الخزينة")
    date = date_only(ctx.body.get("date")) or today_iso()
    method = str(ctx.body.get("method") or "cash")
    student = find(state.get("students") or [], invoice.get("studentId")) or {}

    allocations = []
    allocate_on_invoice(state, invoice, amount, allocations,
                        installment_id=str(ctx.body.get("installmentId") or ""), student=student)
    payment = record_receipt(
        ctx, date=date, method=method, cashbox_id=cashbox_id, total=amount,
        entries=[(student, amount)], allocations=allocations,
        invoice_id=invoice_id, note=str(ctx.body.get("note") or "").strip())
    ctx.audit("create", "finance", "feePayments", payment["id"],
              "تحصيل %s من الطالب %s" % (amount, invoice.get("studentId")))
    ctx.commit()
    return {"data": {"payment": payment, "invoice": invoice, "allocations": allocations,
                     "studentName": student.get("name") or ""},
            "message": "تم تسجيل دفعة %s" % amount}


def apply_invoice_discount(ctx, invoice, amount, reason="", percent=0):
    """يطبق خصماً على فاتورة ويعيد توزيع أقساطها غير المدفوعة (يُستخدم من عدة مسارات)."""
    state = ctx.state
    total = num(invoice.get("total"))
    paid = num(invoice.get("paid"))
    amount = round2(num(amount))
    if amount < 0:
        raise ApiError("قيمة الخصم غير صحيحة")
    if amount > total:
        raise ApiError("الخصم أكبر من إجمالي الفاتورة")
    amount = round2(min(amount, max(total - paid, 0)))
    previous = num(invoice.get("discount"))
    delta = round2(amount - previous)
    invoice["discount"] = amount
    invoice["discountPercent"] = round2(num(percent) or num(invoice.get("discountPercent")))
    invoice["discountReason"] = str(reason or invoice.get("discountReason") or "").strip()
    refresh_invoice(invoice)
    if abs(delta) >= 0.01:
        student = find(state.get("students") or [], invoice.get("studentId")) or {}
        lines = [{"accountId": accounting.mapping_account(state, "discount"), "debit": delta, "credit": 0,
                  "description": invoice.get("discountReason") or "خصم رسوم"},
                 {"accountId": accounting.student_account(state, student), "debit": 0, "credit": delta,
                  "description": "خصم على الفاتورة %s" % invoice.get("number"), "studentId": student.get("id")}]
        if delta < 0:
            for line in lines:
                line["debit"], line["credit"] = line["credit"], line["debit"]
        accounting.post_entry(state, today_iso(), "خصم رسوم — %s" % invoice.get("number"),
                              lines, ctx.user, "journal", ref=invoice.get("number"), source="discount")
        state.setdefault("discounts", []).append({
            "id": uid("dsc_"), "invoiceId": invoice.get("id"), "studentId": invoice.get("studentId"),
            "amount": amount, "delta": delta, "reason": invoice["discountReason"], "date": today_iso(),
            "percent": invoice.get("discountPercent") or 0,
            "by": (ctx.user or {}).get("name") or "",
        })
    # إعادة توزيع الأقساط غير المدفوعة على صافي الفاتورة
    net_total = round2(total - amount)
    schedule = invoice_installments(state, invoice.get("id"))
    open_rows = [row for row in schedule if installment_due(row) > 0]
    paid_total = round2(sum(num(row.get("paid")) for row in schedule))
    remaining_net = round2(net_total - paid_total)
    if open_rows and remaining_net >= 0:
        weights = [num(row.get("amount")) for row in open_rows]
        weight_sum = sum(weights) or len(open_rows)
        allocated = 0.0
        for index, row in enumerate(open_rows):
            if index == len(open_rows) - 1:
                share = round2(remaining_net - allocated)
            else:
                share = round2(remaining_net * (weights[index] / weight_sum))
                allocated = round2(allocated + share)
            row["amount"] = round2(num(row.get("paid")) + max(share, 0))
            refresh_installment(row)
    return invoice


def discount_amount_for(total, percent, amount):
    """يحوّل نسبة الخصم إلى مبلغ ويستخدم المبلغ مباشرة عند عدم وجود نسبة."""
    percent = round2(num(percent))
    return round2(num(total) * percent / 100.0) if percent > 0 else round2(num(amount))


@route("POST", r"/fees/discount")
def discount_invoice(ctx):
    ctx.require("finance", "edit")
    state = ctx.state
    invoice = require_record(state.get("studentInvoices") or [], str(ctx.body.get("invoiceId") or ""), "الفاتورة")
    percent = round2(num(ctx.body.get("percent")))
    amount = discount_amount_for(invoice.get("total"), percent, ctx.body.get("amount"))
    invoice = apply_invoice_discount(ctx, invoice, amount, ctx.body.get("reason"), percent)
    ctx.audit("update", "finance", "studentInvoices", invoice.get("id"), "خصم %s" % invoice.get("discount"))
    ctx.commit()
    return {"data": invoice, "message": "تم تطبيق الخصم"}


@route("POST", r"/fees/discount/student")
def discount_student_invoices(ctx):
    """خصم بنسبة أو مبلغ يوزّع على كل الفواتير غير المسددة لطالب واحد."""
    ctx.require("finance", "edit")
    state = ctx.state
    student = require_record(state.get("students") or [], str(ctx.body.get("studentId") or ""), "الطالب")
    percent = round2(num(ctx.body.get("percent")))
    amount = round2(num(ctx.body.get("amount")))
    reason = str(ctx.body.get("reason") or "").strip()
    invoices = [row for row in state.get("studentInvoices") or []
                if row.get("studentId") == student.get("id") and row.get("status") != "void"]
    for invoice in invoices:
        refresh_invoice(invoice)
    open_invoices = [row for row in invoices if invoice_due(row) > 0]
    if not open_invoices:
        raise ApiError("لا توجد فواتير غير مسددة لهذا الطالب")
    base_total = round2(sum(num(row.get("total")) for row in open_invoices))
    target = discount_amount_for(base_total, percent, amount)
    if target <= 0:
        raise ApiError("حدد نسبة أو مبلغ الخصم")
    applied_total = 0.0
    allocated = 0.0
    for index, invoice in enumerate(open_invoices):
        if index == len(open_invoices) - 1:
            share = round2(target - allocated)
        else:
            share = round2(target * num(invoice.get("total")) / base_total)
            allocated = round2(allocated + share)
        if share <= 0:
            continue
        before = num(invoice.get("discount"))
        apply_invoice_discount(ctx, invoice, round2(before + share), reason, percent)
        applied_total = round2(applied_total + num(invoice.get("discount")) - before)
    ctx.audit("update", "finance", "studentInvoices", student.get("id"),
              "خصم %s على فواتير الطالب %s" % (applied_total, student.get("name")))
    ctx.commit()
    return {"data": {"applied": applied_total, "invoices": len(open_invoices), "studentName": student.get("name")},
            "message": "تم تطبيق خصم %s على %d فاتورة" % (applied_total, len(open_invoices))}


# ───────────────────────── خصومات وعروض الطلاب ─────────────────────────
@route("GET", r"/fees/student-discounts")
def student_discounts_list(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    student_id = str(ctx.query.get("studentId") or "")
    students = {row.get("id"): row for row in state.get("students") or []}
    fee_types = {row.get("id"): row for row in state.get("feeTypes") or []}
    years = {row.get("id"): row for row in state.get("academicYears") or []}
    rows = []
    for rule in state.get("studentDiscounts") or []:
        if student_id and rule.get("studentId") != student_id:
            continue
        student = students.get(rule.get("studentId")) or {}
        rows.append({**rule,
                     "studentName": student.get("name") or "",
                     "studentCode": student.get("code") or "",
                     "sectionName": engine.section_label(state, student.get("sectionId")),
                     "feeTypeName": (fee_types.get(rule.get("feeTypeId")) or {}).get("name") or "كل البنود",
                     "yearName": (years.get(rule.get("yearId")) or {}).get("name") or "كل الأعوام",
                     "typeLabel": "نسبة %" if rule.get("type") == "percent" else "مبلغ ثابت"})
    rows.sort(key=lambda row: (str(row.get("studentName") or ""), str(row.get("name") or "")))
    return {"data": rows}


@route("POST", r"/fees/student-discounts")
def student_discounts_save(ctx):
    ctx.require("finance", "add" if not ctx.body.get("id") else "edit")
    state = ctx.state
    rows = state.setdefault("studentDiscounts", [])
    rule_id = str(ctx.body.get("id") or "").strip()
    current = find(rows, rule_id) if rule_id else None
    if rule_id and not current:
        raise ApiError("الخصم غير موجود", 404)
    student = require_record(state.get("students") or [],
                             str(ctx.body.get("studentId") or (current or {}).get("studentId") or ""), "الطالب")
    name = str(ctx.body.get("name") or (current or {}).get("name") or "").strip() or "خصم"
    type_ = str(ctx.body.get("type") or (current or {}).get("type") or "percent")
    if type_ not in ("percent", "amount"):
        raise ApiError("نوع الخصم غير صحيح")
    value = round2(num(ctx.body.get("value") if "value" in ctx.body else (current or {}).get("value")))
    if value <= 0:
        raise ApiError("قيمة الخصم يجب أن تكون أكبر من صفر")
    if type_ == "percent" and value > 100:
        raise ApiError("نسبة الخصم لا يمكن أن تتجاوز 100%")
    payload = {
        "studentId": student.get("id"), "name": name, "type": type_, "value": value,
        "feeTypeId": str(ctx.body.get("feeTypeId") or ""),
        "yearId": str(ctx.body.get("yearId") or ""),
        "note": str(ctx.body.get("note") or "").strip(),
        "active": ctx.body.get("active") is not False,
        "updatedAt": engine.now_iso(),
    }
    if current:
        current.update(payload)
        row = current
    else:
        row = dict(payload)
        row["id"] = uid("sd_")
        row["createdAt"] = engine.now_iso()
        rows.append(row)
    ctx.audit("update" if current else "create", "finance", "studentDiscounts", row["id"],
              "%s خصم %s للطالب %s" % ("تعديل" if current else "إضافة", name, student.get("name")))
    ctx.commit()
    return {"data": row, "message": "تم حفظ خصم الطالب"}


@route("POST", r"/fees/student-discounts/(?P<rule_id>[^/]+)/delete")
def student_discounts_delete(ctx, rule_id):
    ctx.require("finance", "delete")
    rows = ctx.state.setdefault("studentDiscounts", [])
    rule = require_record(rows, rule_id, "الخصم")
    rows.remove(rule)
    ctx.audit("delete", "finance", "studentDiscounts", rule_id, "حذف خصم %s" % rule.get("name"))
    ctx.commit()
    return {"ok": True, "message": "تم حذف الخصم"}


# ───────────────────────── الأقساط ─────────────────────────
@route("GET", r"/fees/installments")
def list_installments(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    student_id = str(ctx.query.get("studentId") or "")
    invoice_id = str(ctx.query.get("invoiceId") or "")
    section_id = str(ctx.query.get("sectionId") or "")
    grade_id = str(ctx.query.get("gradeId") or "")
    status = str(ctx.query.get("status") or "")
    date_from = date_only(ctx.query.get("from"))
    date_to = date_only(ctx.query.get("to"))
    students = {row.get("id"): row for row in state.get("students") or []}
    rows = []
    for row in state.get("studentInstallments") or []:
        refresh_installment(row)
        student = students.get(row.get("studentId")) or {}
        if student_id and row.get("studentId") != student_id:
            continue
        if invoice_id and row.get("invoiceId") != invoice_id:
            continue
        if section_id and student.get("sectionId") != section_id:
            continue
        if grade_id and student.get("gradeId") != grade_id:
            continue
        if status == "overdue":
            if not (row["due"] > 0 and (date_only(row.get("dueDate")) or "9999") < today_iso()):
                continue
        elif status and row.get("status") != status:
            continue
        due_date = date_only(row.get("dueDate"))
        if date_from and due_date < date_from:
            continue
        if date_to and due_date > date_to:
            continue
        rows.append({**row,
                     "studentName": student.get("name") or "",
                     "studentCode": student.get("code") or "",
                     "sectionName": engine.section_label(state, student.get("sectionId")),
                     "overdue": bool(row["due"] > 0 and due_date and due_date < today_iso())})
    rows.sort(key=lambda row: (str(row.get("dueDate") or ""), str(row.get("studentName") or "")))
    return {"data": rows, "totals": {
        "amount": round2(sum(num(row.get("amount")) for row in rows)),
        "paid": round2(sum(num(row.get("paid")) for row in rows)),
        "due": round2(sum(row.get("due") for row in rows)),
        "count": len(rows)}}


@route("POST", r"/fees/installments/(?P<installment_id>[^/]+)/reschedule")
def reschedule_installment(ctx, installment_id):
    ctx.require("finance", "edit")
    row = require_record(ctx.state.get("studentInstallments") or [], installment_id, "القسط")
    due_date = date_only(ctx.body.get("dueDate"))
    if not due_date:
        raise ApiError("تاريخ الاستحقاق مطلوب")
    row["dueDate"] = due_date
    row["updatedAt"] = engine.now_iso()
    ctx.audit("update", "finance", "studentInstallments", installment_id, "تأجيل قسط إلى %s" % due_date)
    ctx.commit()
    return {"data": row, "message": "تم تحديث تاريخ القسط"}


@route("GET", r"/fees/aging")
def fees_aging(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    students = {row.get("id"): row for row in state.get("students") or []}
    today = today_iso()
    buckets = {label: 0.0 for _, _, label in AGING_BUCKETS}
    by_student = {}
    for row in state.get("studentInstallments") or []:
        due = installment_due(row)
        if due <= 0 or row.get("status") == "carried":
            continue
        due_date = date_only(row.get("dueDate")) or today
        days = 0
        try:
            from datetime import datetime
            days = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(due_date, "%Y-%m-%d")).days
        except ValueError:
            days = 0
        label = next((text for low, high, text in AGING_BUCKETS if low <= max(days, 0) <= high), "أكثر من 90")
        buckets[label] = round2(buckets[label] + due)
        student = students.get(row.get("studentId")) or {}
        entry = by_student.setdefault(row.get("studentId"), {
            "studentId": row.get("studentId"), "studentName": student.get("name") or "",
            "code": student.get("code") or "",
            "sectionName": engine.section_label(state, student.get("sectionId")),
            "total": 0.0, "current": 0.0,
        })
        entry["total"] = round2(entry["total"] + due)
        if days <= 30:
            entry["current"] = round2(entry["current"] + due)
        for _, _, text in AGING_BUCKETS:
            entry.setdefault(text, 0.0)
        entry[label] = round2(entry[label] + due)
    rows = sorted(by_student.values(), key=lambda row: -row["total"])
    return {"data": rows, "buckets": [{"label": label, "amount": buckets[label]} for _, _, label in AGING_BUCKETS],
            "total": round2(sum(row["total"] for row in rows))}


# ───────────────────────── كشوف الحساب ─────────────────────────
def _student_movements(state, student_id):
    invoices = [row for row in state.get("studentInvoices") or []
                if row.get("studentId") == student_id and row.get("status") != "void"]
    payments = [row for row in state.get("feePayments") or []
                if row.get("studentId") == student_id and row.get("status") != "void"]
    for invoice in invoices:
        refresh_invoice(invoice)
    movements = []
    for row in invoices:
        net = round2(num(row.get("total")) - num(row.get("discount")))
        movements.append({"date": row.get("date"), "ref": row.get("number"), "type": "invoice",
                          "label": "فاتورة رسوم" + (" (رصيد مرحّل)" if row.get("carriedFrom") else ""),
                          "debit": net, "credit": 0})
    for row in payments:
        movements.append({"date": row.get("date"), "ref": row.get("number"), "type": "payment",
                          "label": "سند قبض", "debit": 0, "credit": num(row.get("amount"))})
    movements.sort(key=lambda row: (str(row.get("date") or ""), str(row.get("ref") or "")))
    return invoices, payments, movements


@route("GET", r"/fees/statement")
def student_statement(ctx):
    ctx.require("finance", "view")
    student_id = str(ctx.query.get("studentId") or "")
    student = require_record(ctx.state.get("students") or [], student_id, "الطالب")
    invoices, payments, movements = _student_movements(ctx.state, student_id)
    schedule = [row for row in ctx.state.get("studentInstallments") or [] if row.get("studentId") == student_id]
    for row in schedule:
        refresh_installment(row)
    billed = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
    paid = round2(sum(num(row.get("amount")) for row in payments))
    guardian = find(ctx.state.get("guardians") or [], student.get("guardianId")) or {}
    return {"data": {
        "student": {"id": student.get("id"), "name": student.get("name"), "code": student.get("code"),
                    "sectionName": engine.section_label(ctx.state, student.get("sectionId")),
                    "gradeName": engine.grade_name(ctx.state, student.get("gradeId")),
                    "guardianName": guardian.get("name") or "",
                    "guardianPhone": guardian.get("phone") or ""},
        "invoices": invoices, "payments": payments, "movements": movements,
        "installments": sorted(schedule, key=lambda row: int(num(row.get("index"), 0))),
        "totals": {"billed": billed, "paid": paid, "due": round2(billed - paid),
                   "discount": round2(sum(num(row.get("discount")) for row in invoices)),
                   "installments": len(schedule),
                   "unpaidInstallments": len([row for row in schedule if row.get("due", 0) > 0])},
    }}


@route("GET", r"/fees/guardian-statement")
def guardian_statement(ctx):
    ctx.require("finance", "view")
    guardian_id = str(ctx.query.get("guardianId") or "")
    guardian = require_record(ctx.state.get("guardians") or [], guardian_id, "ولي الأمر")
    children = [row for row in ctx.state.get("students") or [] if row.get("guardianId") == guardian_id]
    rows = []
    totals = {"billed": 0.0, "paid": 0.0, "due": 0.0}
    for student in children:
        invoices, payments, _ = _student_movements(ctx.state, student.get("id"))
        billed = round2(sum(num(row.get("total")) - num(row.get("discount")) for row in invoices))
        paid = round2(sum(num(row.get("amount")) for row in payments))
        rows.append({"studentId": student.get("id"), "studentName": student.get("name"),
                     "code": student.get("code"),
                     "sectionName": engine.section_label(ctx.state, student.get("sectionId")),
                     "billed": billed, "paid": paid, "due": round2(billed - paid)})
        totals["billed"] = round2(totals["billed"] + billed)
        totals["paid"] = round2(totals["paid"] + paid)
        totals["due"] = round2(totals["due"] + billed - paid)
    return {"data": {"guardian": {"id": guardian.get("id"), "name": guardian.get("name"),
                                  "phone": guardian.get("phone") or ""},
                     "children": rows, "totals": totals}}


@route("GET", r"/fees/collections")
def collections_report(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    date_from = date_only(ctx.query.get("from")) or today_iso()[:8] + "01"
    date_to = date_only(ctx.query.get("to")) or today_iso()
    students = {row.get("id"): row for row in state.get("students") or []}
    rows = {}
    total = 0.0
    for payment in state.get("feePayments") or []:
        if payment.get("status") == "void":
            continue
        day = date_only(payment.get("date"))
        if day < date_from or day > date_to:
            continue
        student = students.get(payment.get("studentId")) or {}
        key = engine.section_label(state, student.get("sectionId")) or "غير محدد"
        entry = rows.setdefault(key, {"sectionName": key, "amount": 0.0, "count": 0,
                                      "gradeName": engine.grade_name(state, student.get("gradeId"))})
        entry["amount"] = round2(entry["amount"] + num(payment.get("amount")))
        entry["count"] += 1
        total = round2(total + num(payment.get("amount")))
    return {"data": sorted(rows.values(), key=lambda row: -row["amount"]),
            "from": date_from, "to": date_to, "total": total}


@route("GET", r"/fees/payments")
def list_payments(ctx):
    ctx.require("finance", "view")
    state = ctx.state
    date_from = date_only(ctx.query.get("from"))
    date_to = date_only(ctx.query.get("to"))
    method = str(ctx.query.get("method") or "")
    student_id = str(ctx.query.get("studentId") or "")
    students = {row.get("id"): row for row in state.get("students") or []}
    invoices = {row.get("id"): row for row in state.get("studentInvoices") or []}
    cashboxes = {row.get("id"): row for row in state.get("cashboxes") or []}
    rows = []
    for payment in state.get("feePayments") or []:
        if payment.get("status") == "void":
            continue
        day = date_only(payment.get("date"))
        if date_from and day < date_from:
            continue
        if date_to and day > date_to:
            continue
        if method and payment.get("method") != method:
            continue
        if student_id and payment.get("studentId") != student_id:
            continue
        student = students.get(payment.get("studentId")) or {}
        rows.append({**payment,
                     "studentName": payment.get("studentName") or student.get("name") or "",
                     "studentCode": student.get("code") or "",
                     "sectionName": engine.section_label(state, student.get("sectionId")),
                     "invoiceNumber": (invoices.get(payment.get("invoiceId")) or {}).get("number") or "",
                     "cashboxName": (cashboxes.get(payment.get("cashboxId")) or {}).get("name") or ""})
    rows.sort(key=lambda row: (str(row.get("date") or ""), str(row.get("number") or "")), reverse=True)
    return {"data": rows,
            "totals": {"amount": round2(sum(num(row.get("amount")) for row in rows)), "count": len(rows)}}


@route("GET", r"/fees/reminders")
def fee_reminders(ctx):
    ctx.require("finance", "view")
    days = int(num(ctx.query.get("days"), ctx.settings.get("feeReminderDays") or 7))
    limit = add_days(today_iso(), days)
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    rows = []
    for row in ctx.state.get("studentInstallments") or []:
        due = installment_due(row)
        due_date = date_only(row.get("dueDate"))
        if due <= 0 or not due_date or due_date > limit:
            continue
        student = students.get(row.get("studentId")) or {}
        guardian = find(ctx.state.get("guardians") or [], student.get("guardianId")) or {}
        rows.append({"installmentId": row.get("id"), "studentId": student.get("id"),
                     "studentName": student.get("name"), "studentCode": student.get("code"),
                     "guardianName": guardian.get("name") or "", "guardianPhone": guardian.get("phone") or "",
                     "dueDate": due_date, "amount": due,
                     "overdue": due_date < today_iso()})
    rows.sort(key=lambda row: str(row.get("dueDate") or ""))
    return {"data": rows, "total": round2(sum(row["amount"] for row in rows)), "days": days}


# ───────────────────────── الترحيل للسنة الجديدة ─────────────────────────
@route("POST", r"/fees/carry-forward")
def carry_forward(ctx):
    ctx.require("finance", "add")
    state = ctx.state
    from_year = str(ctx.body.get("fromYearId") or "")
    to_year_id = str(ctx.body.get("toYearId") or "")
    target_year = find(state.get("academicYears") or [], to_year_id) if to_year_id else None
    if to_year_id and not target_year:
        raise ApiError("السنة الدراسية الهدف غير موجودة")
    due_date = date_only(ctx.body.get("dueDate")) or (target_year or {}).get("from") or today_iso()
    students = {row.get("id"): row for row in state.get("students") or []}
    balances = {}
    for student_id, student in students.items():
        if student.get("status") in ("graduated", "inactive"):
            continue
        if from_year and student.get("yearId") and student.get("yearId") != from_year:
            continue
        _, _, movements = _student_movements(state, student_id)
        net = round2(sum(num(row.get("debit")) for row in movements) -
                     sum(num(row.get("credit")) for row in movements))
        if net > 0.01:
            balances[student_id] = net
    if not balances:
        return {"data": {"created": 0, "total": 0}, "message": "لا توجد أرصدة مستحقة للترحيل"}
    created = 0
    total = 0.0
    structure = {"id": "", "name": "رصيد مرحّل", "feeTypeId": "", "yearId": to_year_id or "",
                 "dueDate": due_date, "items": [], "installments": []}
    for student_id, balance in balances.items():
        student = students[student_id]
        items = [{"name": "رصيد رسوم مرحّل من %s" % ((find(state.get("academicYears") or [], from_year) or
                                                     {}).get("name") or "السنة السابقة"), "amount": balance}]
        structure["items"] = items
        invoice = create_invoice(ctx, structure, student, due_date,
                                 carried_from=[from_year or "previous"], extra_items=items)
        if invoice:
            invoice["carryForward"] = True
            created += 1
            total += balance
    for row in state.get("studentInstallments") or []:
        if row.get("status") == "carried":
            continue
        if from_year and row.get("yearId") and row.get("yearId") != from_year:
            continue
        if installment_due(row) > 0.01 and row.get("studentId") in balances:
            row["carried"] = True
            refresh_installment(row)
    entry = {"id": uid("cf_"), "at": engine.now_iso(), "fromYearId": from_year, "toYearId": to_year_id,
             "count": created, "total": round2(total), "by": (ctx.user or {}).get("name") or ""}
    state.setdefault("carryForwards", []).append(entry)
    ctx.audit("create", "finance", "carryForwards", entry["id"],
              "ترحيل %d رصيد بإجمالي %s" % (created, round2(total)))
    ctx.commit()
    return {"data": {"created": created, "total": round2(total), "entry": entry},
            "message": "تم ترحيل %d رصيد طالب بإجمالي %s" % (created, round2(total))}


@route("GET", r"/fees/carry-forwards")
def carry_forward_log(ctx):
    ctx.require("finance", "view")
    rows = sorted(ctx.state.get("carryForwards") or [], key=lambda row: str(row.get("at") or ""), reverse=True)
    years = {row.get("id"): row.get("name") for row in ctx.state.get("academicYears") or []}
    for row in rows:
        row["fromYearName"] = years.get(row.get("fromYearId")) or "—"
        row["toYearName"] = years.get(row.get("toYearId")) or "—"
    return {"data": rows}

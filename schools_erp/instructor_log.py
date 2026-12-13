"""سجل المعلمين: صفحة Desk تجمع سجلات Instructor Log من كل المعلمين في جدول واحد.

سجلات المعلم جدول فرعي داخل ملف المعلم، فلا صفحة قائمة له في الديسك؛
هذه الصفحة تعرضها مجمّعة مع فلترة بالمعلم والبرنامج والمقرر والسنة الدراسية
وبحث نصي، وتُنشأ صفحتها (/app/instructor-log) تلقائياً بعد التثبيت أو الترحيل.
"""
from __future__ import annotations

import frappe

PAGE = "instructor-logs"
TITLE = "📔 سجل المعلمين"
ROW_LIMIT = 300
COLUMNS = (("l.parent", "instructor"), ("l.program", "program"),
           ("l.course", "course"), ("l.academic_year", "academic_year"))


def ensure_page():
    """ينشئ سجل الصفحة غير القياسية إن لم يكن موجوداً."""
    if frappe.db.exists("Page", PAGE):
        return False
    frappe.get_doc({
        "doctype": "Page",
        "page_name": PAGE,
        "title": TITLE,
        "module": "schools erp",
        "standard": "No",
    }).insert(ignore_permissions=True, ignore_validate=True)
    return True


def _options() -> dict:
    instructors = frappe.get_all("Instructor", fields=["name", "instructor_name"],
                                 order_by="instructor_name asc", limit_page_length=0)
    rows = frappe.db.sql("""SELECT DISTINCT program, course, academic_year
                            FROM `tabInstructor Log`""", as_dict=True)

    def uniq(key):
        return sorted({str(row.get(key) or "").strip() for row in rows} - {""})

    return {
        "instructors": [{"id": row["name"], "name": row.get("instructor_name") or row["name"]}
                        for row in instructors],
        "programs": uniq("program"),
        "courses": uniq("course"),
        "years": uniq("academic_year"),
    }


def _where(instructor, program, course, academic_year, search) -> tuple:
    values = [instructor, program, course, academic_year]
    clauses = ["%s = %%s" % column for (column, _key), value in zip(COLUMNS, values)
               if str(value or "").strip()]
    values = [value for value in values if str(value or "").strip()]
    search = str(search or "").strip()
    if search:
        like = "%" + search + "%"
        clauses.append("(i.instructor_name LIKE %s OR l.course LIKE %s OR l.program LIKE %s"
                       " OR l.student_group LIKE %s OR l.other_details LIKE %s)")
        values.extend([like] * 5)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", values


@frappe.whitelist()
def get_logs(instructor="", program="", course="", academic_year="", search="", limit=ROW_LIMIT):
    frappe.has_permission("Instructor", "read", throw=True)
    where, values = _where(instructor, program, course, academic_year, search)
    rows = frappe.db.sql(
        """SELECT l.parent AS instructor, i.instructor_name, l.academic_year, l.academic_term,
                  l.department, l.program, l.course, l.student_group, l.other_details
           FROM `tabInstructor Log` l
           LEFT JOIN `tabInstructor` i ON i.name = l.parent"""
        + where + " ORDER BY l.parent ASC, l.idx ASC LIMIT %s",
        values + [max(1, min(int(limit or ROW_LIMIT), 2000))],
        as_dict=True,
    )
    for row in rows:
        row["instructorName"] = row.get("instructor_name") or row.get("instructor")
    return {"ok": True, "rows": rows, "count": len(rows), "options": _options()}

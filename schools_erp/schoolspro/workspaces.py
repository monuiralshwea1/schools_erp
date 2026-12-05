"""مساحات عمل نظام المدارس الذكي داخل ERPNext (Desk).

تنشئ مساحة عمل رئيسية واحدة «🏫 نظام المدارس الذكي» تحتها مساحات فرعية
مرتبة حسب تسلسل إدخال البيانات في المدرسة، مع بطاقات مرتبة واختصارات
إنشاء سريعة.

التثبيت:  bench --site <site> execute schools_erp.schoolspro.workspaces.install
لا يعدّل هذا الملف أي DocType أو تخصيص قائم في تطبيقي Education أو Junior School.
"""
from __future__ import annotations

import json

import frappe

ROOT = "🏫 نظام المدارس الذكي"
MODULE = "schools erp"

_counter = [0]


# ── أدوات بناء محتوى مساحة العمل ────────────────────────────────────────────
def _uid() -> str:
    _counter[0] += 1
    return "sp%04d" % _counter[0]


def _header(text):
    return {"id": _uid(), "type": "header", "data": {"col": 12, "text": "<b>%s</b>" % text}}


def _shortcut_block(label, col=3):
    return {"id": _uid(), "type": "shortcut", "data": {"col": col, "shortcut_name": label}}


def _spacer():
    return {"id": _uid(), "type": "spacer", "data": {"col": 12}}


def _card_block(label, col=4):
    return {"id": _uid(), "type": "card", "data": {"col": col, "card_name": label}}


def _content(spec):
    blocks = [_header(spec["title"])]
    if spec.get("shortcuts"):
        blocks.append(_header("⚡ اختصارات سريعة"))
        for sc in spec["shortcuts"]:
            blocks.append(_shortcut_block(sc["label"]))
        blocks.append(_spacer())
    cards = [card_label for card_label, rows in spec.get("cards", []) if rows]
    if cards:
        blocks.append(_header("🗂 بطاقات العمل"))
        for label in cards:
            blocks.append(_card_block(label))
    return json.dumps(blocks, ensure_ascii=False)


# ── تعريف المساحات ─────────────────────────────────────────────────────────
# البطاقات مرتبة بترتيب إدخال البيانات الفعلي (الأولى أولاً).
SETUP = {
    "name": "⚙️ البدء والتهيئة",
    "title": "⚙️ البدء والتهيئة",
    "icon": "setting",
    "parent": ROOT,
    "seq": 1,
    "color": "orange",
    "shortcuts": [
        {"label": "🗓️ سنة دراسية جديدة", "type": "DocType", "link_to": "Academic Year", "doc_view": "New"},
        {"label": "📅 فصل دراسي جديد", "type": "DocType", "link_to": "Academic Term", "doc_view": "New"},
        {"label": "🎓 برنامج دراسي جديد", "type": "DocType", "link_to": "Program", "doc_view": "New"},
        {"label": "📘 مقرر جديد", "type": "DocType", "link_to": "Course", "doc_view": "New"},
        {"label": "🚪 قاعة جديدة", "type": "DocType", "link_to": "Room", "doc_view": "New"},
        {"label": "⚙️ إعدادات التعليم", "type": "DocType", "link_to": "Education Settings", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ السنة والفصول", [
            ("🗓️ السنة الدراسية", "Academic Year", "DocType"),
            ("📅 الفصل الدراسي", "Academic Term", "DocType"),
        ]),
        ("2️⃣ البرامج والمقررات", [
            ("🎓 البرنامج الدراسي", "Program", "DocType"),
            ("📘 المقرر الدراسي", "Course", "DocType"),
            ("📑 الموضوع", "Topic", "DocType"),
            ("📚 مجموعة مواد", "Subject Group", "DocType"),
        ]),
        ("3️⃣ التصنيفات والمقاييس", [
            ("🏷️ تصنيف الطالب", "Student Category", "DocType"),
            ("🔖 اسم الدفعة", "Student Batch Name", "DocType"),
            ("🎯 مقياس الدرجات", "Grading Scale", "DocType"),
            ("🗣️ لغة الطالب", "Student Language", "DocType"),
            ("🗂️ نوع الامتحان", "Exam Type", "DocType"),
        ]),
        ("4️⃣ المبنى والمرافق", [
            ("🚪 القاعة الدراسية", "Room", "DocType"),
            ("🏠 بيت الطلاب", "School House", "DocType"),
            ("🚪 قاعات التدريس", "Teaching Rooms", "DocType"),
            ("⏰ الفترات الزمنية", "Time Slots", "DocType"),
            ("☕ وقت الاستراحة", "Break", "DocType"),
        ]),
        ("5️⃣ المؤسسة والحسابات", [
            ("🏢 الشركة / المؤسسة", "Company", "DocType"),
            ("📅 السنة المالية", "Fiscal Year", "DocType"),
            ("💰 طرق الدفع", "Mode of Payment", "DocType"),
            ("🏦 الحساب البنكي", "Bank Account", "DocType"),
            ("⚙️ إعدادات النظام", "System Settings", "DocType"),
        ]),
        ("6️⃣ الصلاحيات والمستخدمون", [
            ("👤 المستخدمون", "User", "DocType"),
            ("🔑 الأدوار", "Role", "DocType"),
            ("🖨️ نماذج الطباعة", "Print Format", "DocType"),
            ("✉️ ترويسة الخطابات", "Letter Head", "DocType"),
        ]),
    ],
}

STUDENTS = {
    "name": "🎓 الطلاب والقبول",
    "title": "🎓 الطلاب والقبول",
    "icon": "users",
    "parent": ROOT,
    "seq": 2,
    "color": "blue",
    "shortcuts": [
        {"label": "🎒 طالب جديد", "type": "DocType", "link_to": "Student", "doc_view": "New"},
        {"label": "🧑‍💼 متقدم للتسجيل", "type": "DocType", "link_to": "Student Applicant", "doc_view": "New"},
        {"label": "📝 قبول طالب", "type": "DocType", "link_to": "Student Admission", "doc_view": "New"},
        {"label": "📋 التحاق ببرنامج", "type": "DocType", "link_to": "Program Enrollment", "doc_view": "New"},
        {"label": "👪 ولي أمر جديد", "type": "DocType", "link_to": "Guardian", "doc_view": "New"},
        {"label": "👥 مجموعة طلاب", "type": "DocType", "link_to": "Student Group", "doc_view": "New"},
    ],
    "cards": [
        ("1️⃣ القبول والتسجيل (بهذا الترتيب)", [
            ("🧑‍💼 متقدم للتسجيل", "Student Applicant", "DocType"),
            ("📝 قبول الطالب", "Student Admission", "DocType"),
            ("🎒 ملف الطالب", "Student", "DocType"),
            ("👪 ولي الأمر", "Guardian", "DocType"),
        ]),
        ("2️⃣ الالتحاق الدراسي", [
            ("📋 الالتحاق بالبرنامج", "Program Enrollment", "DocType"),
            ("✍️ تسجيل الطالب في المقرر", "Course Enrollment", "DocType"),
            ("🛠️ أداة الالتحاق بالبرامج", "Program Enrollment Tool", "DocType"),
            ("🛠️ أداة الالتحاق المحسّنة", "Enhanced Program Enrollment Tool", "DocType"),
            ("🤖 أداة الالتحاق الآلية", "Automated Program Enrollment Tool", "DocType"),
            ("🔀 نقل طالب", "Student Transfer", "DocType"),
        ]),
        ("3️⃣ المجموعات والتصنيف", [
            ("👥 مجموعة الطلاب", "Student Group", "DocType"),
            ("🏷️ تصنيف الطالب", "Student Category", "DocType"),
            ("🔖 اسم الدفعة", "Student Batch Name", "DocType"),
            ("🏠 بيت الطلاب", "School House", "DocType"),
            ("🛠️ أداة إنشاء مجموعات الطلاب", "Student Group Creation Tool", "DocType"),
        ]),
        ("4️⃣ المتابعة والتقارير", [
            ("📔 سجل متابعة الطالب", "Student Log", "DocType"),
            ("🖨️ أداة إصدار تقارير الطلاب", "Student Report Generation Tool", "DocType"),
            ("📄 بيانات التواصل مع الطلاب وأولياء الأمور", "Student and Guardian Contact Details", "Report"),
            ("📄 الخريجون", "Alumni", "DocType"),
        ]),
    ],
}

ACADEMIC = {
    "name": "📚 الأكاديمية والجدول",
    "title": "📚 الأكاديمية والجدول",
    "icon": "education",
    "parent": ROOT,
    "seq": 3,
    "color": "purple",
    "shortcuts": [
        {"label": "📘 مقرر جديد", "type": "DocType", "link_to": "Course", "doc_view": "New"},
        {"label": "🕒 جدول مقرر", "type": "DocType", "link_to": "Course Schedule", "doc_view": "New"},
        {"label": "🗓️ مولّد الجدول الدراسي", "type": "DocType", "link_to": "Timetable Generator", "doc_view": "New"},
        {"label": "⏱️ حصة دراسية", "type": "DocType", "link_to": "Session", "doc_view": "New"},
        {"label": "📚 مجموعة مواد", "type": "DocType", "link_to": "Subject Group", "doc_view": "New"},
        {"label": "🗓️ الجدول الدراسي", "type": "URL", "url": "/app/school-timetable", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ المقررات والمحتوى", [
            ("📘 المقرر الدراسي", "Course", "DocType"),
            ("📑 الموضوع", "Topic", "DocType"),
            ("🧩 نشاط المقرر", "Course Activity", "DocType"),
            ("🧠 الاختبار القصير", "Quiz", "DocType"),
            ("❓ السؤال", "Question", "DocType"),
            ("🎮 نشاط اختبار", "Quiz Activity", "DocType"),
            ("📰 مقال تعليمي", "Article", "DocType"),
        ]),
        ("2️⃣ الجدول والحصص", [
            ("🕒 جدول المقرر", "Course Schedule", "DocType"),
            ("🗓️ أداة جدولة المقررات", "Course Scheduling Tool", "DocType"),
            ("🗓️ أداة جدولة المواد", "Subject Scheduling Tool", "DocType"),
            ("🗓️ مولّد الجدول الدراسي", "Timetable Generator", "DocType"),
            ("📤 نتيجة توليد الجدول", "Timetable Generation Result", "DocType"),
            ("⏱️ الحصة الدراسية", "Session", "DocType"),
            ("🗓️ عرض الجدول الدراسي", "school-timetable", "Page"),
        ]),
        ("3️⃣ التوزيع والمواد", [
            ("📚 مجموعة مواد", "Subject Group", "DocType"),
            ("🧭 توزيع الشعب", "Subject Stream Assignment", "DocType"),
            ("📏 قواعد المواد", "Subject Rules", "DocType"),
            ("⭐ تفضيلات المعلم", "Teacher Preference", "DocType"),
        ]),
    ],
}

STAFF = {
    "name": "👨‍🏫 المعلمون والموظفون",
    "title": "👨‍🏫 المعلمون والموظفون",
    "icon": "organization",
    "parent": ROOT,
    "seq": 4,
    "color": "green",
    "shortcuts": [
        {"label": "👨‍🏫 معلم جديد", "type": "DocType", "link_to": "Instructor", "doc_view": "New"},
        {"label": "🧑‍💼 موظف جديد", "type": "DocType", "link_to": "Employee", "doc_view": "New"},
        {"label": "🤝 مرشد طلابي", "type": "DocType", "link_to": "Mentor", "doc_view": "New"},
        {"label": "🔄 نقل معلم", "type": "DocType", "link_to": "Teacher Transfer", "doc_view": "New"},
        {"label": "🌴 طلب إجازة", "type": "DocType", "link_to": "Leave Application", "doc_view": "New"},
        {"label": "✅ الحضور", "type": "DocType", "link_to": "Attendance", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ الطاقم التعليمي", [
            ("👨‍🏫 المعلم", "Instructor", "DocType"),
            ("📔 سجل المعلمين", "instructor-logs", "Page"),
            ("🧑‍💼 الموظف", "Employee", "DocType"),
            ("🏛️ القسم", "Department", "DocType"),
            ("💼 المسمى الوظيفي", "Designation", "DocType"),
        ]),
        ("2️⃣ التوزيع والنقل", [
            ("🔄 نقل معلم", "Teacher Transfer", "DocType"),
            ("⭐ تفضيلات المعلم", "Teacher Preference", "DocType"),
            ("🧑‍🏫 أنشطة إرشادية", "Mentorship Activity", "DocType"),
            ("📋 قالب نشاط إرشادي", "Mentorship Activity Template", "DocType"),
            ("🤝 المرشد الطلابي", "Mentor", "DocType"),
        ]),
        ("3️⃣ الحضور والإجازات", [
            ("✅ حضور الموظفين", "Attendance", "DocType"),
            ("🌴 طلب إجازة", "Leave Application", "DocType"),
        ]),
    ],
}

EXAMS = {
    "name": "📝 الحضور والامتحانات والنتائج",
    "title": "📝 الحضور والامتحانات والنتائج",
    "icon": "review",
    "parent": ROOT,
    "seq": 5,
    "color": "red",
    "shortcuts": [
        {"label": "✅ تسجيل حضور", "type": "DocType", "link_to": "Student Attendance", "doc_view": "New"},
        {"label": "🛠️ أداة الحضور", "type": "DocType", "link_to": "Student Attendance Tool", "doc_view": "New"},
        {"label": "🗒️ خطة تقييم", "type": "DocType", "link_to": "Assessment Plan", "doc_view": "New"},
        {"label": "🏅 نتيجة تقييم", "type": "DocType", "link_to": "Assessment Result", "doc_view": "New"},
        {"label": "🧮 أداة النتائج", "type": "DocType", "link_to": "Assessment Result Tool", "doc_view": "New"},
        {"label": "📄 كشف الحضور الشهري", "type": "Report", "link_to": "Student Monthly Attendance Sheet", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ الحضور والغياب", [
            ("✅ حضور الطالب", "Student Attendance", "DocType"),
            ("🛠️ أداة تسجيل الحضور", "Student Attendance Tool", "DocType"),
            ("🛠️ أداة الحضور المحسّنة", "Enhanced Student Attendance Tool", "DocType"),
            ("🌴 طلب إجازة طالب", "Student Leave Application", "DocType"),
        ]),
        ("2️⃣ التقييم والدرجات", [
            ("👥 مجموعة التقييم", "Assessment Group", "DocType"),
            ("📏 معيار التقييم", "Assessment Criteria", "DocType"),
            ("📐 مجموعة معايير التقييم", "Assessment Criteria Group", "DocType"),
            ("🗒️ خطة التقييم", "Assessment Plan", "DocType"),
            ("🏅 نتيجة التقييم", "Assessment Result", "DocType"),
            ("🛠️ أداة خطط التقييم", "Assessment Plan Tool", "DocType"),
            ("🎯 مقياس الدرجات", "Grading Scale", "DocType"),
        ]),
        ("3️⃣ التقارير", [
            ("📄 كشف الحضور الشهري", "Student Monthly Attendance Sheet", "Report"),
            ("📄 حضور الطلاب حسب الدفعة", "Student Batch-Wise Attendance", "Report"),
            ("📄 تقرير الطلاب الغائبين", "Absent Student Report", "Report"),
            ("📄 حالة خطط التقييم", "Assessment Plan Status", "Report"),
            ("📄 تقرير التقييم حسب المقرر", "Course wise Assessment Report", "Report"),
            ("📄 الدرجات النهائية", "Final Assessment Grades", "Report"),
        ]),
    ],
}

FEES = {
    "name": "💳 الرسوم والتحصيل",
    "title": "💳 الرسوم والتحصيل",
    "icon": "card",
    "parent": ROOT,
    "seq": 6,
    "color": "yellow",
    "shortcuts": [
        {"label": "🏗️ هيكل رسوم", "type": "DocType", "link_to": "Fee Structure", "doc_view": "New"},
        {"label": "🧾 جدول رسوم", "type": "DocType", "link_to": "Fee Schedule", "doc_view": "New"},
        {"label": "💵 سند رسوم طالب", "type": "DocType", "link_to": "Fees", "doc_view": "New"},
        {"label": "💳 سند دفع/قبض", "type": "DocType", "link_to": "Payment Entry", "doc_view": "New"},
        {"label": "🧾 فاتورة مبيعات", "type": "DocType", "link_to": "Sales Invoice", "doc_view": "New"},
        {"label": "📄 تحصيل رسوم الطلاب", "type": "Report", "link_to": "Student Fee Collection", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ تعريف الرسوم (بالترتيب)", [
            ("🏷️ فئة الرسم", "Fee Category", "DocType"),
            ("🏗️ هيكل الرسوم", "Fee Structure", "DocType"),
            ("🧾 جدول الرسوم", "Fee Schedule", "DocType"),
            ("📅 السنة المالية", "Fiscal Year", "DocType"),
        ]),
        ("2️⃣ التحصيل والسندات", [
            ("💵 سند رسوم الطالب", "Fees", "DocType"),
            ("🧾 سجل الدفع", "Payment Record", "DocType"),
            ("💳 سند دفع/قبض", "Payment Entry", "DocType"),
            ("🧾 فاتورة مبيعات", "Sales Invoice", "DocType"),
            ("💳 طريقة الدفع", "Mode of Payment", "DocType"),
        ]),
        ("3️⃣ تقارير التحصيل", [
            ("📄 تحصيل رسوم الطلاب", "Student Fee Collection", "Report"),
            ("📄 التحصيل حسب البرنامج", "Program wise Fee Collection", "Report"),
        ]),
    ],
}

ACCOUNTING = {
    "name": "📊 المحاسبة والتقارير المالية",
    "title": "📊 المحاسبة والتقارير المالية",
    "icon": "chart",
    "parent": ROOT,
    "seq": 7,
    "color": "blue",
    "shortcuts": [
        {"label": "📝 قيد يومية", "type": "DocType", "link_to": "Journal Entry", "doc_view": "New"},
        {"label": "💳 سند دفع/قبض", "type": "DocType", "link_to": "Payment Entry", "doc_view": "New"},
        {"label": "📒 دليل الحسابات", "type": "DocType", "link_to": "Account", "doc_view": "List"},
        {"label": "🧾 فاتورة مبيعات", "type": "DocType", "link_to": "Sales Invoice", "doc_view": "New"},
        {"label": "📄 ميزان المراجعة", "type": "Report", "link_to": "Trial Balance", "doc_view": "List"},
        {"label": "📄 قائمة الأرباح والخسائر", "type": "Report", "link_to": "Profit and Loss Statement", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ الإعداد المحاسبي", [
            ("🏢 الشركة / المؤسسة", "Company", "DocType"),
            ("📅 السنة المالية", "Fiscal Year", "DocType"),
            ("📒 الحساب", "Account", "DocType"),
            ("🏷️ مركز التكلفة", "Cost Center", "DocType"),
            ("🏦 الحساب البنكي", "Bank Account", "DocType"),
            ("💱 العملة", "Currency", "DocType"),
        ]),
        ("2️⃣ العمليات اليومية", [
            ("📝 قيد يومية", "Journal Entry", "DocType"),
            ("💳 سند دفع/قبض", "Payment Entry", "DocType"),
            ("🧾 فاتورة مبيعات", "Sales Invoice", "DocType"),
            ("🧾 فاتورة مشتريات", "Purchase Invoice", "DocType"),
            ("👤 العميل", "Customer", "DocType"),
            ("🚚 المورد", "Supplier", "DocType"),
        ]),
        ("3️⃣ التقارير المالية", [
            ("📄 ميزان المراجعة", "Trial Balance", "Report"),
            ("📄 دفتر الأستاذ", "General Ledger", "Report"),
            ("📄 قائمة الأرباح والخسائر", "Profit and Loss Statement", "Report"),
            ("📄 الميزانية العمومية", "Balance Sheet", "Report"),
            ("📄 تحصيل رسوم الطلاب", "Student Fee Collection", "Report"),
        ]),
    ],
}

STORES = {
    "name": "📦 المخازن والمشتريات",
    "title": "📦 المخازن والمشتريات",
    "icon": "stock",
    "parent": ROOT,
    "seq": 8,
    "color": "orange",
    "shortcuts": [
        {"label": "📦 صنف جديد", "type": "DocType", "link_to": "Item", "doc_view": "New"},
        {"label": "🏬 مخزن جديد", "type": "DocType", "link_to": "Warehouse", "doc_view": "New"},
        {"label": "🚚 مورد جديد", "type": "DocType", "link_to": "Supplier", "doc_view": "New"},
        {"label": "📥 حركة مخزنية", "type": "DocType", "link_to": "Stock Entry", "doc_view": "New"},
        {"label": "🧾 فاتورة مشتريات", "type": "DocType", "link_to": "Purchase Invoice", "doc_view": "New"},
        {"label": "📄 أرصدة المخزون", "type": "Report", "link_to": "Stock Balance", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ البيانات الأساسية", [
            ("📦 الصنف", "Item", "DocType"),
            ("🗂️ مجموعة الأصناف", "Item Group", "DocType"),
            ("📐 وحدة القياس", "UOM", "DocType"),
            ("🏬 المخزن", "Warehouse", "DocType"),
            ("🚚 المورد", "Supplier", "DocType"),
        ]),
        ("2️⃣ الحركات والمشتريات", [
            ("📥 حركة مخزنية", "Stock Entry", "DocType"),
            ("⚖️ تسوية المخزون", "Stock Reconciliation", "DocType"),
            ("📋 أمر شراء", "Purchase Order", "DocType"),
            ("📥 استلام مشتريات", "Purchase Receipt", "DocType"),
            ("🧾 فاتورة مشتريات", "Purchase Invoice", "DocType"),
        ]),
        ("3️⃣ التقارير", [
            ("📄 أرصدة المخزون", "Stock Balance", "Report"),
            ("📄 حركة المخزون", "Stock Ledger", "Report"),
        ]),
    ],
}

SERVICES = {
    "name": "🚌 الأنشطة والخدمات",
    "title": "🚌 الأنشطة والخدمات",
    "icon": "support",
    "parent": ROOT,
    "seq": 9,
    "color": "green",
    "shortcuts": [
        {"label": "🎨 نشاط لاصفي", "type": "DocType", "link_to": "Extra Curricular Activity", "doc_view": "New"},
        {"label": "🎓 الخريجون", "type": "DocType", "link_to": "Alumni", "doc_view": "New"},
        {"label": "👨‍👩‍👦 تواصل أولياء الأمور", "type": "DocType", "link_to": "Parental Engagement", "doc_view": "New"},
        {"label": "😊 رضا أولياء الأمور", "type": "DocType", "link_to": "Satisfaction", "doc_view": "New"},
    ],
    "cards": [
        ("الأنشطة والفعاليات", [
            ("🎨 نشاط لاصفي", "Extra Curricular Activity", "DocType"),
            ("🎓 الخريجون", "Alumni", "DocType"),
            ("🤝 نشاط إرشادي", "Mentorship Activity", "DocType"),
        ]),
        ("التواصل والرضا", [
            ("👨‍👩‍👦 تواصل أولياء الأمور", "Parental Engagement", "DocType"),
            ("😊 رضا أولياء الأمور", "Satisfaction", "DocType"),
        ]),
    ],
}

WHATSAPP = {
    "name": "📱 الواتساب والرسائل",
    "title": "📱 الواتساب والرسائل",
    "icon": "small-message",
    "parent": ROOT,
    "seq": 11,
    "color": "green",
    "shortcuts": [
        {"label": "🔗 ربط واتساب المدرسة", "type": "URL", "url": "/app/whatsapp-link", "doc_view": "List"},
        {"label": "👪 أرقام أولياء الأمور", "type": "URL", "url": "/app/whatsapp-link", "doc_view": "List"},
        {"label": "📤 إرسال الرسائل", "type": "URL", "url": "/app/whatsapp-link", "doc_view": "List"},
        {"label": "🧾 سجل الرسائل وSMS", "type": "URL", "url": "/app/whatsapp-link", "doc_view": "List"},
        {"label": "💬 سجل الاتصالات", "type": "DocType", "link_to": "Communication", "doc_view": "List"},
        {"label": "📇 جهة اتصال ولي أمر", "type": "DocType", "link_to": "Contact", "doc_view": "New"},
    ],
    "cards": [
        ("1️⃣ الإعداد والاتصال", [
            ("💬 سجل الاتصالات", "Communication", "DocType"),
            ("📇 جهة اتصال ولي أمر", "Contact", "DocType"),
            ("⚙️ إعدادات التعليم", "Education Settings", "DocType"),
        ]),
        ("2️⃣ التقارير والمالية", [
            ("🏅 كشف الدرجات النهائية", "Final Assessment Grades", "Report"),
            ("📄 كشف الحضور الشهري", "Student Monthly Attendance Sheet", "Report"),
            ("📄 تحصيل رسوم الطلاب", "Student Fee Collection", "Report"),
        ]),
    ],
}


# ── تطبيق جونيور سكول (nl_school) داخل شجرة مساحات المدارس ────────────────
JUNIOR = {
    "name": "🧒 جونيور سكول",
    "title": "🧒 جونيور سكول",
    "icon": "star",
    "parent": ROOT,
    "seq": 10,
    "color": "cyan",
    "shortcuts": [
        {"label": "⏱️ حصة دراسية", "type": "DocType", "link_to": "Session", "doc_view": "New"},
        {"label": "🗓️ مولّد الجدول الدراسي", "type": "DocType", "link_to": "Timetable Generator", "doc_view": "New"},
        {"label": "🛠️ جدولة المواد", "type": "DocType", "link_to": "Subject Scheduling Tool", "doc_view": "New"},
        {"label": "🤝 مرشد طلابي", "type": "DocType", "link_to": "Mentor", "doc_view": "New"},
        {"label": "🔀 نقل طالب", "type": "DocType", "link_to": "Student Transfer", "doc_view": "New"},
        {"label": "🗓️ الجدول الدراسي", "type": "URL", "url": "/app/school-timetable", "doc_view": "List"},
    ],
    "cards": [
        ("1️⃣ الجدول والحصص", [
            ("⏱️ الحصة الدراسية", "Session", "DocType"),
            ("🗓️ مولّد الجدول الدراسي", "Timetable Generator", "DocType"),
            ("📤 نتيجة توليد الجدول", "Timetable Generation Result", "DocType"),
            ("🗓️ أداة جدولة المواد", "Subject Scheduling Tool", "DocType"),
            ("☕ وقت الاستراحة", "Break", "DocType"),
            ("🚪 قاعات التدريس", "Teaching Rooms", "DocType"),
            ("⏰ الفترات الزمنية", "Time Slots", "DocType"),
            ("🗓️ عرض الجدول الدراسي", "school-timetable", "Page"),
        ]),
        ("2️⃣ المواد والامتحانات", [
            ("🗂️ نوع الامتحان", "Exam Type", "DocType"),
            ("📚 مجموعة مواد", "Subject Group", "DocType"),
            ("📏 قواعد المواد", "Subject Rules", "DocType"),
            ("⭐ تفضيلات المعلم", "Teacher Preference", "DocType"),
        ]),
        ("3️⃣ الأدوات المساعدة", [
            ("🛠️ أداة الالتحاق المحسّنة", "Enhanced Program Enrollment Tool", "DocType"),
            ("🤖 أداة الالتحاق الآلية", "Automated Program Enrollment Tool", "DocType"),
            ("🗒️ أداة خطط التقييم", "Assessment Plan Tool", "DocType"),
            ("🛠️ أداة الحضور المحسّنة", "Enhanced Student Attendance Tool", "DocType"),
            ("🖨️ أداة إصدار تقارير الطلاب", "Student Report Generation Tool", "DocType"),
        ]),
        ("4️⃣ الانتقالات", [
            ("🔀 نقل طالب", "Student Transfer", "DocType"),
            ("🔄 نقل معلم", "Teacher Transfer", "DocType"),
        ]),
        ("5️⃣ الإرشاد والتواصل", [
            ("🤝 المرشد الطلابي", "Mentor", "DocType"),
            ("🧑‍🏫 أنشطة إرشادية", "Mentorship Activity", "DocType"),
            ("📋 قالب نشاط إرشادي", "Mentorship Activity Template", "DocType"),
            ("👨‍👩‍👦 تواصل أولياء الأمور", "Parental Engagement", "DocType"),
            ("😊 رضا أولياء الأمور", "Satisfaction", "DocType"),
            ("🎨 نشاط لاصفي", "Extra Curricular Activity", "DocType"),
        ]),
        ("6️⃣ الخريجون والمنح", [
            ("🎓 الخريجون", "Alumni", "DocType"),
            ("🎓 المنح الدراسية", "Scholarship", "DocType"),
        ]),
        ("7️⃣ التقارير", [
            ("📈 تحليل الأداء الأكاديمي", "Academic Performance Analysis", "Report"),
            ("📋 ملخص الأداء الأكاديمي", "Academic Performance Summary", "Report"),
            ("📊 تقرير التحليل", "Analysis Report", "Report"),
            ("📅 مقارنة الأداء السنوي", "Annual Performance Comparison", "Report"),
            ("📊 تحليل مجموعة التقييم", "Assessment Group Analysis", "Report"),
            ("📊 متوسط الأداء حسب الشعبة", "Average Performance per Stream", "Report"),
            ("📉 مخطط متوسط الأداء حسب الشعبة", "Average Performance per Stream Chart", "Report"),
            ("🏛️ تقرير تحليل الأقسام", "Departmental Analysis Report", "Report"),
            ("🌟 الطلاب الأكثر تحسناً", "Most Improved Students", "Report"),
            ("📈 الأداء حسب الشعب", "Stream Wise Performance", "Report"),
            ("🏅 الدرجات النهائية المحسّنة", "Enhanced Final Assessment Grades", "Report"),
            ("📄 تقرير الطلاب الغائبين المحسّن", "Enhanced Absent Student", "Report"),
            ("👨‍👩‍👦 تقرير تواصل أولياء الأمور", "Parental Engagement", "Report"),
            ("😊 تقرير رضا أولياء الأمور", "Satisfaction Report", "Report"),
            ("🧠 تقرير الرفاه النفسي", "Mental Well-Being", "Report"),
        ]),
    ],
}

SPECS = [SETUP, STUDENTS, ACADEMIC, STAFF, EXAMS, FEES, ACCOUNTING, STORES, SERVICES, JUNIOR, WHATSAPP]

MAIN = {
    "name": ROOT,
    "title": ROOT,
    "icon": "getting-started",
    "parent": None,
    "seq": 3,
    "color": "green",
    "shortcuts": [
        {"label": "⚙️ البدء والتهيئة", "type": "DocType", "link_to": "Academic Year", "doc_view": "List"},
        {"label": "🎒 طالب جديد", "type": "DocType", "link_to": "Student", "doc_view": "New"},
        {"label": "📝 قبول طالب", "type": "DocType", "link_to": "Student Admission", "doc_view": "New"},
        {"label": "💵 سند رسوم طالب", "type": "DocType", "link_to": "Fees", "doc_view": "New"},
        {"label": "✅ تسجيل حضور", "type": "DocType", "link_to": "Student Attendance", "doc_view": "New"},
        {"label": "🖥️ الواجهة المبسطة", "type": "URL", "url": "/schoolspro", "doc_view": "List"},
        {"label": "📘 دليل استخدام نظام المدارس", "type": "URL", "url": "/app/schools-guide", "doc_view": "List"},
    ],
    "cards": [
        ("🚀 ابدأ من هنا", [
            ("🗓️ السنة الدراسية", "Academic Year", "DocType"),
            ("📅 الفصل الدراسي", "Academic Term", "DocType"),
            ("🎓 البرنامج الدراسي", "Program", "DocType"),
            ("⚙️ إعدادات التعليم", "Education Settings", "DocType"),
        ]),
        ("🎓 شؤون الطلاب", [
            ("🧑‍💼 متقدم للتسجيل", "Student Applicant", "DocType"),
            ("📝 قبول الطالب", "Student Admission", "DocType"),
            ("🎒 ملف الطالب", "Student", "DocType"),
            ("📋 الالتحاق بالبرنامج", "Program Enrollment", "DocType"),
            ("👪 ولي الأمر", "Guardian", "DocType"),
        ]),
        ("📚 التدريس", [
            ("📘 المقرر الدراسي", "Course", "DocType"),
            ("🕒 جدول المقرر", "Course Schedule", "DocType"),
            ("🗓️ مولّد الجدول الدراسي", "Timetable Generator", "DocType"),
            ("👨‍🏫 المعلم", "Instructor", "DocType"),
        ]),
        ("📝 الحضور والامتحانات", [
            ("✅ حضور الطالب", "Student Attendance", "DocType"),
            ("🗒️ خطة التقييم", "Assessment Plan", "DocType"),
            ("🏅 نتيجة التقييم", "Assessment Result", "DocType"),
            ("📄 الدرجات النهائية", "Final Assessment Grades", "Report"),
        ]),
        ("💳 الرسوم والمالية", [
            ("🏗️ هيكل الرسوم", "Fee Structure", "DocType"),
            ("💵 سند رسوم الطالب", "Fees", "DocType"),
            ("💳 سند دفع/قبض", "Payment Entry", "DocType"),
            ("📄 تحصيل رسوم الطلاب", "Student Fee Collection", "Report"),
            ("📄 ميزان المراجعة", "Trial Balance", "Report"),
        ]),
    ],
}


# ── التثبيت ────────────────────────────────────────────────────────────────
def _exists(dt, name):
    return bool(frappe.db.exists(dt, name))


def _link_ok(link_type, target) -> bool:
    """هل يُفتح الرابط فعلاً في الديسك؟

    الجدول الفرعي DocType موجود لكن بلا صفحة قائمة، فرابطه يعطي
    «الصفحة غير موجودة»؛ نستبعده مع الروابط المفقودة.
    """
    if link_type == "URL":
        return True
    if not target:
        return False
    if not _exists(link_type, target):
        return False
    if link_type == "DocType":
        try:
            return not frappe.get_meta(target).istable
        except Exception:  # noqa: BLE001
            return False
    return True


def _clean_shortcuts(spec):
    return [row for row in spec.get("shortcuts", [])
            if _link_ok(row.get("type"), row.get("link_to"))]


def _clean_links(spec):
    cards = []
    for card_label, rows in spec.get("cards", []):
        kept = [row for row in rows if _link_ok(row[2], row[1])]
        if kept:
            cards.append((card_label, kept))
    return cards


def _apply(spec):
    name = spec["name"]
    is_new = not _exists("Workspace", name)
    doc = frappe.new_doc("Workspace") if is_new else frappe.get_doc("Workspace", name)
    doc.label = name
    doc.title = spec["title"]
    doc.icon = spec.get("icon")
    doc.parent_page = spec.get("parent") or ""
    doc.public = 1
    doc.is_hidden = 0
    doc.sequence_id = spec.get("seq", 1)
    doc.indicator_color = spec.get("color", "blue")
    doc.for_user = ""
    # لا نضبط module: مساحة العمل التي تحمل مديولاً غير مدرج في Module Profile
    # للمستخدم تُستبعد من قائمة مساحات الديسك، فيفشل فتح مسارها بخطأ صلاحية.
    doc.module = ""
    doc.content = _content(spec)
    doc.set("shortcuts", [])
    doc.set("links", [])
    for sc in _clean_shortcuts(spec):
        row = {"label": sc["label"], "type": sc["type"], "doc_view": sc.get("doc_view") or "List"}
        if sc["type"] == "URL":
            row["url"] = sc["url"]
        else:
            row["link_to"] = sc["link_to"]
        doc.append("shortcuts", row)
    for card_label, rows in _clean_links(spec):
        doc.append("links", {"type": "Card Break", "label": card_label, "link_count": len(rows)})
        for label, link_to, link_type in rows:
            doc.append("links", {
                "type": "Link",
                "label": label,
                "link_to": link_to,
                "link_type": link_type,
                "link_count": 0,
                "onboard": 0,
                "hidden": 0,
                "is_query_report": 1 if link_type == "Report" else 0,
            })
    doc.save(ignore_permissions=True)
    return is_new


def _unset_module():
    """يفرّغ مديول المساحات القائمة حتى لا تُستبعد من قائمة مساحات الديسك."""
    changed = 0
    for spec in [MAIN] + SPECS:
        if frappe.db.get_value("Workspace", spec["name"], "module"):
            frappe.db.set_value("Workspace", spec["name"], "module", "")
            changed += 1
    return changed


def install():
    """ينشئ/يحدّث مساحات عمل نظام المدارس الذكي."""
    results = [(_apply(MAIN), MAIN["name"])]
    for spec in SPECS:
        results.append((_apply(spec), spec["name"]))
    _unset_module()
    frappe.db.commit()
    frappe.clear_cache()
    for created, name in results:
        print(("CREATED " if created else "UPDATED ") + name)
    return "OK"


def ensure():
    """ينشئ المساحات الناقصة فقط (يُستدعى بعد الترحيل)."""
    created = 0
    for spec in [MAIN] + SPECS:
        if not _exists("Workspace", spec["name"]):
            _apply(spec)
            created += 1
    if created or _unset_module():
        frappe.db.commit()
        frappe.clear_cache()
    return created

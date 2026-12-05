# -*- coding: utf-8 -*-
"""بيانات تجريبية لنظام التعليم (تطبيق Education).

يُستدعى من زرَّي «إنشاء بيانات تجريبية» و«مسح البيانات التجريبية» داخل
واجهة Education Settings. كل سجل يُنشأ هنا يُسجَّل في ملف سجل خاص بالموقع،
ولا يُحذف عند المسح إلا ما أنشأه هذا الملف — فلا تُمس البيانات الحقيقية.
"""

import json
import os

import frappe
from frappe import _
from frappe.utils import cint
from frappe.utils.file_manager import save_file

LOG_NAME = "education_demo_log.json"

YEAR_NAME = "2026-2027"
TERM_ONE = "الفصل الدراسي الأول"
TERM_TWO = "الفصل الدراسي الثاني"


# ───────────────────────────── السجل ─────────────────────────────
def _log_path():
    return frappe.get_site_path("private", "files", LOG_NAME)


def _read_log():
    path = _log_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle) or {}
    except Exception:
        return {}


def _write_log(data):
    path = _log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)


# ───────────────────────────── أدوات ─────────────────────────────
def _company():
    company = frappe.defaults.get_defaults().get("company")
    if company and frappe.db.exists("Company", company):
        return company
    rows = frappe.get_all("Company", pluck="name", limit=1)
    if not rows:
        frappe.throw(_("لا توجد شركة/مؤسسة معرّفة في النظام. أنشئ شركة أولاً."))
    return rows[0]


def _branch(company):
    rows = frappe.get_all("Branch", pluck="name", limit=1)
    return rows[0] if rows else None


def _company_currency(company):
    return frappe.get_cached_value("Company", company, "default_currency") or "YER"


def _first_existing(doctype, filters=None):
    rows = frappe.get_all(doctype, filters=filters or {}, pluck="name", limit=1)
    return rows[0] if rows else None


class _Recorder:
    """ينشئ المستندات ويسجّل أسماءها للحذف الآمن لاحقاً."""

    def __init__(self):
        self.records = []

    def make(self, doctype, values, submit=False, link_course_enrollments=False):
        values = dict(values)
        values["doctype"] = doctype
        doc = frappe.get_doc(values)
        doc.insert(ignore_permissions=True)
        if submit:
            doc.submit()
        self.records.append([doctype, doc.name])
        if doctype == "Student":
            # تطبيق التعليم ينشئ عميلاً لكل طالب تلقائياً
            customer = frappe.db.get_value("Student", doc.name, "customer")
            if customer:
                self.records.append(["Customer", customer])
        if link_course_enrollments and doctype == "Program Enrollment":
            for row in frappe.get_all(
                "Course Enrollment", filters={"program_enrollment": doc.name}, pluck="name"
            ):
                self.records.append(["Course Enrollment", row])
        return doc


def _make_without_overlap(rec, doctype, values):
    """ينشئ خطة امتحان أو جدولاً دراسياً دون فحص التعارض.

    تطبيق Junior School يستبدل دالة فحص التعارض بنسخة تبحث عن عمود company
    غير موجود في جدول Assessment Plan، فيفشل أي إنشاء لخطة امتحان أو جدول
    دراسي على الموقع. نعطّل الفحص أثناء إنشاء البيانات التجريبية فقط
    (لا توجد تعارضات حقيقية في مواعيدها).
    """
    from education.education import utils as edu_utils

    original = edu_utils.validate_overlap_for
    edu_utils.validate_overlap_for = lambda *args, **kwargs: None
    try:
        return rec.make(doctype, values)
    finally:
        edu_utils.validate_overlap_for = original


def _make_fees(rec, values, submit=False):
    """ينشئ سند رسوم مع تجاوز ربط income_account المعطوب.

    حقل income_account في Fees يُجلب من fee_structure.income_account،
    وهذا الحقل غير موجود في Fee Structure على هذا الموقع فتتعطل كل عملية
    إنشاء أو ترحيل. نتجاوز الجلب أثناء الإنشاء والترحيل فقط.
    """
    meta = frappe.get_meta("Fees")
    field = meta.get_field("income_account")
    fetch_from = field.fetch_from if field else None
    if field:
        field.fetch_from = None
    try:
        fee = rec.make("Fees", values)
        if submit:
            frappe.db.savepoint("edu_demo_fee")
            try:
                fee.submit()
            except Exception:
                frappe.db.rollback(save_point="edu_demo_fee")
                frappe.log_error(
                    frappe.get_traceback(), "Education demo: submit Fees %s" % fee.name
                )
        return fee
    finally:
        if field:
            field.fetch_from = fetch_from


def _settings_snapshot():
    settings = frappe.get_single("Education Settings")
    return {
        "current_academic_year": settings.get("current_academic_year"),
        "current_academic_term": settings.get("current_academic_term"),
        "user_creation_skip": cint(settings.get("user_creation_skip")),
        "school_college_name_abbreviation": settings.get("school_college_name_abbreviation"),
    }


# ───────────────────────────── الإنشاء ─────────────────────────────
@frappe.whitelist()
def seed_education_demo():
    """ينشئ بيانات تجريبية شاملة في تطبيق Education."""
    frappe.only_for(("System Manager",))

    existing = _read_log()
    if existing.get("records"):
        return {
            "ok": True,
            "already": True,
            "message": _(
                "توجد بيانات تجريبية بالفعل (%d سجل). استخدم زر «مسح البيانات التجريبية» أولاً."
            ) % len(existing.get("records") or []),
        }
    if frappe.db.exists("Academic Year", YEAR_NAME):
        return {
            "ok": True,
            "already": True,
            "message": _("يوجد عام دراسي باسم %s مسبقاً. اختر اسماً آخر أو احذفه أولاً.") % YEAR_NAME,
        }

    company = _company()
    currency = _company_currency(company)
    branch = _branch(company)
    receivable = frappe.get_cached_value("Company", company, "default_receivable_account")
    cost_center = frappe.get_cached_value("Company", company, "cost_center")
    shift = _first_existing("Shift Type")
    rec = _Recorder()
    previous = _settings_snapshot()

    try:
        # 1) العام الدراسي والفترات
        year = rec.make("Academic Year", {
            "academic_year_name": YEAR_NAME,
            "year_start_date": "2026-09-01",
            "year_end_date": "2027-06-30",
        })
        term_one = rec.make("Academic Term", {
            "title": "%s %s" % (YEAR_NAME, TERM_ONE),
            "term_name": TERM_ONE,
            "academic_year": year.name,
            "term_start_date": "2026-09-01",
            "term_end_date": "2026-12-31",
        })
        term_two = rec.make("Academic Term", {
            "title": "%s %s" % (YEAR_NAME, TERM_TWO),
            "term_name": TERM_TWO,
            "academic_year": year.name,
            "term_start_date": "2027-01-10",
            "term_end_date": "2027-06-30",
        })

        # ضبط إعدادات التعليم على العام التجريبي ومنع إنشاء مستخدمين للطلاب
        settings = frappe.get_single("Education Settings")
        settings.current_academic_year = year.name
        settings.current_academic_term = term_one.name
        settings.user_creation_skip = 1
        if not settings.school_college_name_abbreviation:
            settings.school_college_name_abbreviation = "SE"
        settings.save(ignore_permissions=True)

        # 2) الصفوف (Programs) والقاعات والمعلمون والمواد
        programs = {}
        for program_name, abbr in (("الصف الأول", "P1"), ("الصف الثاني", "P2"), ("الصف الثالث", "P3")):
            programs[program_name] = rec.make("Program", {
                "program_name": program_name,
                "program_abbreviation": abbr,
            })

        rooms = []
        for index in (1, 2, 3):
            rooms.append(rec.make("Room", {
                "company": company,
                "room_name": "قاعة %d" % index,
                "room_number": str(index),
                "seating_capacity": "30",
            }))

        instructors = []
        for name, gender in (("أحمد الشامي", "Male"), ("سعاد العمري", "Female"),
                             ("خالد الحميري", "Male"), ("نجاة الشرعبي", "Female"),
                             ("محمد المقطري", "Male")):
            instructors.append(rec.make("Instructor", {
                "naming_series": "EDU-INS-.YYYY.-",
                "instructor_name": name,
                "gender": gender if frappe.db.exists("Gender", gender) else None,
                "status": "Active",
            }))

        subjects = {
            "الصف الأول": [("القرآن الكريم", 0), ("اللغة العربية", 1), ("الرياضيات", 2)],
            "الصف الثاني": [("العلوم", 3), ("اللغة الإنجليزية", 4), ("الحاسوب", 0)],
            "الصف الثالث": [("الدراسات الاجتماعية", 1), ("الرياضيات", 2), ("اللغة العربية", 3)],
        }
        courses = {}
        for program_name, rows in subjects.items():
            courses[program_name] = []
            for subject, teacher_index in rows:
                course = rec.make("Course", {
                    "course_name": subject,
                    "program": programs[program_name].name,
                    "custom_class": programs[program_name].name,
                    "custom_teacher": instructors[teacher_index].name,
                    "company": company,
                    "description": "مادة %s — %s" % (subject, program_name),
                })
                courses[program_name].append(course)

        for program_name, program in programs.items():
            for course in courses[program_name]:
                program.append("courses", {
                    "course": course.name,
                    "course_name": course.course_name,
                })
            program.save(ignore_permissions=True)

        # 3) فئات الطلاب والدفعات وأولياء الأمور
        category = rec.make("Student Category", {"category": "عادي"})
        batch = rec.make("Student Batch Name", {"batch_name": "دفعة 2026"})

        families = [
            ("عبدالله", "محمد", "الحكيمي", "أحمد", "0501110001", "father1@example.com"),
            ("فاطمة", "علي", "الصلوي", "سعيد", "0501110002", "mother1@example.com"),
            ("يوسف", "حسن", "المروني", "عمر", "0501110003", "father2@example.com"),
        ]
        guardians = []
        for first, middle, last, _unused, mobile, email in families:
            guardian = rec.make("Guardian", {
                "guardian_name": "%s %s %s" % (first, middle, last),
                "email_address": email,
                "mobile_number": mobile,
            })
            guardians.append(guardian)

        # 4) الطلاب (3 أسر × 3 طلاب)
        student_rows = [
            ("محمد", "عبدالله", "الحكيمي", "Male", "2015-03-12", "الصف الأول", 0),
            ("مريم", "عبدالله", "الحكيمي", "Female", "2014-06-20", "الصف الثاني", 0),
            ("سارة", "عبدالله", "الحكيمي", "Female", "2013-01-08", "الصف الثالث", 0),
            ("علي", "سعيد", "الصلوي", "Male", "2015-09-02", "الصف الأول", 1),
            ("نورة", "سعيد", "الصلوي", "Female", "2014-11-15", "الصف الثاني", 1),
            ("حسن", "سعيد", "الصلوي", "Male", "2013-04-25", "الصف الثالث", 1),
            ("خالد", "عمر", "المروني", "Male", "2015-05-18", "الصف الأول", 2),
            ("لمى", "عمر", "المروني", "Female", "2014-02-09", "الصف الثاني", 2),
            ("زياد", "عمر", "المروني", "Male", "2013-08-30", "الصف الثالث", 2),
        ]
        students = []
        for index, (first, middle, last, gender, dob, program_name, family) in enumerate(student_rows, 1):
            guardian = guardians[family]
            values = {
                "naming_series": "EDU-STU-.YYYY.-",
                "custom_student_id": "DEMO%04d" % index,
                "student_name": "%s %s %s" % (first, middle, last),
                "first_name": first,
                "middle_name": middle,
                "last_name": last,
                "student_email_id": "demo.student%d@example.com" % index,
                "gender": gender if frappe.db.exists("Gender", gender) else None,
                "date_of_birth": dob,
                "joining_date": "2026-09-01",
                "custom_education_level": "Primary",
                "custom_status": "Active",
                "student_mobile_number": "0533%07d" % index,
                "nationality": "يمني",
                "blood_group": "O+",
                "guardians": [{
                    "guardian": guardian.name,
                    "guardian_name": guardian.guardian_name,
                    "relation": "Father" if family != 1 else "Mother",
                }],
                "student_applicant": None,
            }
            if branch:
                values["custom_branch"] = branch
            students.append((rec.make("Student", values), program_name))

        # 5) التسجيل الأكاديمي
        enrollments = {}
        for student, program_name in students:
            enrollment = rec.make("Program Enrollment", {
                "student": student.name,
                "student_name": student.student_name,
                "enrollment_date": "2026-09-01",
                "program": programs[program_name].name,
                "academic_year": year.name,
                "academic_term": term_one.name,
                "student_category": category.name,
                "courses": [
                    {"course": course.name, "course_name": course.course_name}
                    for course in courses[program_name]
                ],
            }, submit=True, link_course_enrollments=True)
            enrollments[student.name] = enrollment.name

        # 6) الشعب (Student Groups)
        sections = {}
        for program_name in ("الصف الأول", "الصف الثاني", "الصف الثالث"):
            group_students = [
                {"student": student.name, "student_name": student.student_name, "active": 1}
                for student, student_program in students if student_program == program_name
            ]
            group = rec.make("Student Group", {
                "company": company,
                "academic_year": year.name,
                "academic_term": term_one.name,
                "group_based_on": "Batch",
                "program": programs[program_name].name,
                "student_group_name": "شعبة أ",
                "custom_abbr": "أ",
                "max_strength": 40,
                "student_category": category.name,
                "batch": batch.name,
                "custom_class_teacher": instructors[0].name,
                "students": group_students,
                "instructors": [{
                    "instructor": instructors[0].name,
                    "instructor_name": instructors[0].instructor_name,
                    "custom_is_class_teacher": 1,
                }],
            })
            sections[program_name] = group

        # 7) معايير التقدير والامتحانات
        grading = rec.make("Grading Scale", {
            "grading_scale_name": "معيار التقدير المدرسي",
            "intervals": [
                {"grade_code": "A", "threshold": 90, "grade_description": "ممتاز"},
                {"grade_code": "B", "threshold": 80, "grade_description": "جيد جداً"},
                {"grade_code": "C", "threshold": 70, "grade_description": "جيد"},
                {"grade_code": "D", "threshold": 60, "grade_description": "مقبول"},
                {"grade_code": "F", "threshold": 0, "grade_description": "راسب"},
            ],
            "description": "معيار تقدير تجريبي بدرجات من 100",
        })
        criteria = []
        for name in ("أعمال السنة", "الامتحان النهائي"):
            criteria.append(rec.make("Assessment Criteria", {
                "assessment_criteria": name,
                "assessment_criteria_group": None,
            }))

        assessment_groups = _first_existing("Assessment Group")
        plan = _make_without_overlap(rec, "Assessment Plan", {
            "student_group": sections["الصف الأول"].name,
            "assessment_name": "امتحان القرآن الكريم — الفصل الأول",
            "assessment_group": assessment_groups,
            "grading_scale": grading.name,
            "program": programs["الصف الأول"].name,
            "course": courses["الصف الأول"][0].name,
            "academic_year": year.name,
            "academic_term": term_one.name,
            "status": "Open",
            "schedule_date": "2026-11-10",
            "room": rooms[0].name,
            "examiner": instructors[0].name,
            "examiner_name": instructors[0].instructor_name,
            "supervisor": instructors[1].name,
            "supervisor_name": instructors[1].instructor_name,
            "from_time": "08:00:00",
            "to_time": "09:30:00",
            "maximum_assessment_score": 100,
            "assessment_criteria": [
                {"assessment_criteria": criteria[0].name, "maximum_score": 40},
                {"assessment_criteria": criteria[1].name, "maximum_score": 60},
            ],
        })

        result_scores = {
            "محمد عبدالله الحكيمي": (35, 52),
            "علي سعيد الصلوي": (30, 45),
            "خالد عمر المروني": (38, 57),
        }
        for student, program_name in students:
            if program_name != "الصف الأول":
                continue
            scores = result_scores.get(student.student_name)
            if not scores:
                continue
            rec.make("Assessment Result", {
                "assessment_plan": plan.name,
                "program": programs["الصف الأول"].name,
                "course": courses["الصف الأول"][0].name,
                "academic_year": year.name,
                "academic_term": term_one.name,
                "student": student.name,
                "student_name": student.student_name,
                "student_group": sections["الصف الأول"].name,
                "assessment_group": assessment_groups,
                "grading_scale": grading.name,
                "details": [
                    {"assessment_criteria": criteria[0].name, "score": scores[0], "maximum_score": 40},
                    {"assessment_criteria": criteria[1].name, "score": scores[1], "maximum_score": 60},
                ],
                "maximum_score": 100,
            })

        # 8) الرسوم والفواتير
        fee_categories = {}
        for name in ("رسوم دراسية", "رسوم أنشطة"):
            # صنف الخدمة أولاً: Fee Category يحاول إنشاء Item ويحتاج وحدة قياس
            rec.make("Item", {
                "item_code": name,
                "item_name": name,
                "description": name,
                "item_group": "Fee Component",
                "stock_uom": "Nos",
                "is_stock_item": 0,
                "is_sales_item": 1,
                "is_service_item": 1,
            })
            fee_categories[name] = rec.make("Fee Category", {
                "category_name": name,
                "description": name,
                "item": name,
            })

        structure = rec.make("Fee Structure", {
            "naming_series": "EDU-FST-.YYYY.-",
            "program": programs["الصف الأول"].name,
            "academic_year": year.name,
            "academic_term": term_one.name,
            "components": [
                {"fees_category": fee_categories["رسوم دراسية"].name, "amount": 150000, "item": "رسوم دراسية"},
                {"fees_category": fee_categories["رسوم أنشطة"].name, "amount": 15000, "item": "رسوم أنشطة"},
            ],
            "receivable_account": receivable,
            "cost_center": cost_center,
            "company": company,
        })

        rec.make("Fee Schedule", {
            "fee_structure": structure.name,
            "posting_date": "2026-09-01",
            "due_date": "2026-09-20",
            "academic_year": year.name,
            "academic_term": term_one.name,
            "program": programs["الصف الأول"].name,
            "student_category": category.name,
            "student_groups": [{"student_group": sections["الصف الأول"].name}],
            "components": [
                {"fees_category": fee_categories["رسوم دراسية"].name, "amount": 150000, "total": 150000},
                {"fees_category": fee_categories["رسوم أنشطة"].name, "amount": 15000, "total": 15000},
            ],
            "receivable_account": receivable,
            "company": company,
            "currency": currency,
        })

        fee_count = 0
        for student, program_name in students:
            if program_name != "الصف الأول":
                continue
            fee_count += 1
            fee = _make_fees(rec, {
                "naming_series": "EDU-FEE-.YYYY.-",
                "student": student.name,
                "student_name": student.student_name,
                "company": company,
                "currency": currency,
                "posting_date": "2026-09-01",
                "due_date": "2026-09-20",
                "program": programs["الصف الأول"].name,
                "academic_year": year.name,
                "academic_term": term_one.name,
                "program_enrollment": enrollments[student.name],
                "fee_structure": structure.name,
                "components": [
                    {"fees_category": fee_categories["رسوم دراسية"].name, "amount": 150000},
                    {"fees_category": fee_categories["رسوم أنشطة"].name, "amount": 15000},
                ],
                "receivable_account": receivable,
                "cost_center": cost_center,
            }, submit=(fee_count <= 2))

        # 9) الجدول الدراسي والحضور والإجازات
        schedule_days = ["2026-11-29", "2026-11-30", "2026-12-01"]
        for index, program_name in enumerate(("الصف الأول", "الصف الثاني", "الصف الثالث")):
            group = sections[program_name]
            for day_index, day in enumerate(schedule_days):
                _make_without_overlap(rec, "Course Schedule", {
                    "naming_series": "EDU-CSH-.YYYY.-",
                    "student_group": group.name,
                    "instructor": instructors[index].name,
                    "instructor_name": instructors[index].instructor_name,
                    "program": programs[program_name].name,
                    "course": courses[program_name][day_index % len(courses[program_name])].name,
                    "schedule_date": day,
                    "room": rooms[index].name,
                    "from_time": "08:00:00",
                    "to_time": "08:45:00",
                    "class_schedule_color": "blue",
                    "company": company,
                    "title": "%s — %s" % (program_name, day),
                })

        attendance_dates = ["2026-11-24", "2026-11-25"]
        for date_index, date in enumerate(attendance_dates):
            for student, program_name in students:
                if program_name != "الصف الأول":
                    continue
                status = "Absent" if (date_index == 1 and student.student_name.startswith("علي")) else "Present"
                values = {
                    "naming_series": "EDU-ATT-.YYYY.-",
                    "student": student.name,
                    "student_name": student.student_name,
                    "student_mobile_number": student.student_mobile_number,
                    "student_group": sections["الصف الأول"].name,
                    "date": date,
                    "status": status,
                    "link_nvfk": programs["الصف الأول"].name,
                }
                if shift:
                    values["custom_shift"] = shift
                    values["custom_start_time"] = "07:30:00"
                    values["custom_end_time"] = "13:30:00"
                rec.make("Student Attendance", values)

        rec.make("Student Leave Application", {
            "student": students[0][0].name,
            "student_name": students[0][0].student_name,
            "from_date": "2026-11-26",
            "to_date": "2026-11-27",
            "total_leave_days": 2,
            "attendance_based_on": "Student Group",
            "student_group": sections["الصف الأول"].name,
            "mark_as_present": 1,
            "reason": "إجازة عائلية (بيانات تجريبية)",
        })

        # 10) القبول والتقديم
        admission = rec.make("Student Admission", {
            "title": "القبول — %s" % YEAR_NAME,
            "academic_year": year.name,
            "admission_start_date": "2026-05-01",
            "admission_end_date": "2026-08-31",
            "published": 1,
            "enable_admission_application": 1,
            "introduction": "<p>باب القبول للعام الدراسي %s (بيانات تجريبية).</p>" % YEAR_NAME,
            "program_details": [{
                "program": programs["الصف الأول"].name,
                "min_age": 4,
                "max_age": 12,
                "application_fee": 5000,
                "description": "القبول في الصف الأول",
            }],
        })

        attachment = save_file(
            "education-demo-age-verification.txt",
            "مستند تجريبي للتحقق من العمر".encode("utf-8"),
            None, None, is_private=0,
        )
        rec.records.append(["File", attachment.name])
        applicants = [
            ("ريم", "عبدالرحمن", "الشميري", "Female", "2019-02-14"),
            ("عمار", "صالح", "الحبيشي", "Male", "2018-10-05"),
            ("هند", "ياسر", "العماد", "Female", "2019-06-30"),
        ]
        for index, (first, middle, last, gender, dob) in enumerate(applicants, 1):
            rec.make("Student Applicant", {
                "naming_series": "EDU-APP-.YYYY.-",
                "first_name": first,
                "middle_name": middle,
                "last_name": last,
                "gender": gender if frappe.db.exists("Gender", gender) else None,
                "date_of_birth": dob,
                "custom_interviewer_name": "لجنة القبول",
                "custom_age_verification_document": attachment.file_url,
                "application_date": "2026-06-%02d" % (index * 5),
                "academic_year": year.name,
                "academic_term": term_one.name,
                "program": programs["الصف الأول"].name,
                "student_admission": admission.name,
                "student_category": category.name,
                "application_status": "Applied",
                "student_email_id": "demo.applicant%d@example.com" % index,
                "student_mobile_number": "0533999%03d" % index,
                "nationality": "يمني",
            })

        frappe.db.commit()
        _write_log({
            "created_on": frappe.utils.now(),
            "company": company,
            "previous_settings": previous,
            "records": rec.records,
        })
    except Exception:
        frappe.db.rollback()
        frappe.log_error(frappe.get_traceback(), "Education demo seed failed")
        raise

    return {
        "ok": True,
        "created": len(rec.records),
        "message": _("تم إنشاء %d سجل تجريبي في نظام التعليم.") % len(rec.records),
        "details": _summary(rec.records),
    }


def _summary(records):
    counts = {}
    for doctype, _name in records:
        counts[doctype] = counts.get(doctype, 0) + 1
    return counts


# ───────────────────────────── المسح ─────────────────────────────
@frappe.whitelist()
def reset_education_demo():
    """يحذف السجلات التي أنشأها زر البيانات التجريبية فقط."""
    frappe.only_for(("System Manager",))

    log = _read_log()
    records = log.get("records") or []
    if not records:
        return {"ok": True, "removed": 0, "message": _("لا توجد بيانات تجريبية لحذفها.")}

    removed = 0
    failures = []

    for doctype, name in reversed(records):
        if not frappe.db.exists(doctype, name):
            continue
        try:
            doc = frappe.get_doc(doctype, name)
            if getattr(doc, "docstatus", 0) == 1:
                doc.flags.ignore_permissions = True
                doc.cancel()
            frappe.delete_doc(
                doctype, name, force=1, ignore_permissions=True,
                ignore_missing=True, delete_permanently=False,
            )
            removed += 1
        except Exception as exc:
            failures.append("%s %s: %s" % (doctype, name, str(exc)[:120]))
            frappe.log_error(frappe.get_traceback(), "Education demo reset %s %s" % (doctype, name))

    # استعادة إعدادات التعليم السابقة
    previous = log.get("previous_settings") or {}
    if previous:
        try:
            settings = frappe.get_single("Education Settings")
            settings.current_academic_year = previous.get("current_academic_year") or None
            settings.current_academic_term = previous.get("current_academic_term") or None
            settings.user_creation_skip = cint(previous.get("user_creation_skip"))
            settings.school_college_name_abbreviation = previous.get("school_college_name_abbreviation") or None
            settings.save(ignore_permissions=True)
        except Exception:
            frappe.log_error(frappe.get_traceback(), "Education demo reset settings")

    frappe.db.commit()
    if not failures:
        try:
            os.remove(_log_path())
        except OSError:
            pass
    else:
        _write_log({"records": [[dt, nm] for dt, nm in records if frappe.db.exists(dt, nm)],
                    "previous_settings": previous})

    message = _("تم حذف %d سجل تجريبي.") % removed
    if failures:
        message += " " + _("تعذّر حذف %d سجل: %s") % (len(failures), " | ".join(failures[:5]))
    return {"ok": not failures, "removed": removed, "failures": failures, "message": message}

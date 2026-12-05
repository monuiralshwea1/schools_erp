"""القيم الافتراضية لنظام المدارس الذكي (schools_erp).

كل مجموعة بيانات تُخزَّن كوثيقة JSON واحدة في جدول حالة مستقل، على نفس
أسلوب نظامي سمارت برو وTageep HRMS، ليعمل النظام مستقلاً تماماً دون DocTypes.
"""
from __future__ import annotations

import copy

COLLECTIONS = [
    # تهيئة النظام
    "settings",
    "academicYears",
    "terms",
    "divisions",
    "grades",
    "sections",
    "subjects",
    # شؤون الطلاب
    "students",
    "guardians",
    "studentYearRecords",
    "promotions",
    "attendance",
    # شؤون العاملين
    "staff",
    "staffAttendance",
    "biometricDevices",
    "biometricPunches",
    "leaves",
    "payrollRuns",
    "teacherAssignments",
    # الكنترول
    "exams",
    "examSchedules",
    "examCommittees",
    "marks",
    # الأنشطة
    "activities",
    "activitySubscriptions",
    # المواصلات
    "routes",
    "transportSubscriptions",
    # الشؤون المالية
    "feeTypes",
    "feeStructures",
    "studentInvoices",
    "studentInstallments",
    "feePayments",
    "discounts",
    "studentDiscounts",
    "carryForwards",
    # الحسابات
    "accounts",
    "journalEntries",
    "cashboxes",
    "cashMoves",
    # المخازن
    "items",
    "itemCategories",
    "units",
    "warehouses",
    "suppliers",
    "stockMoves",
    "stocktakes",
    "purchaseInvoices",
    # الرسائل والأرشيف
    "messages",
    "messageTemplates",
    "archiveFolders",
    "archiveDocuments",
    # إدارة النظام
    "users",
    "roles",
    "auditLog",
    "counters",
    "revokedTokens",
]

# الفروع الـ13 + لوحة النبض
MODULES = {
    "dashboard": "نبض المدرسة",
    "students": "شؤون الطلاب",
    "staff": "شؤون العاملين",
    "control": "الكنترول والامتحانات",
    "activities": "الأنشطة الطلابية",
    "transport": "المواصلات",
    "finance": "الشؤون المالية",
    "accounts": "الحسابات (الأستاذ العام)",
    "stores": "مخازن المدرسة",
    "sms": "الرسائل والإشعارات",
    "archive": "الأرشيف الإلكتروني",
    "reports": "التقارير",
    "adminTools": "أدوات إدارية",
    "setup": "تهيئة النظام",
    "users": "إدارة النظام",
}

MODULE_GROUPS = [
    ("الرئيسية", ["dashboard"]),
    ("الشؤون الأكاديمية", ["students", "staff", "control", "activities"]),
    ("المالية والمخازن", ["finance", "accounts", "stores", "transport"]),
    ("الإدارة والتقارير", ["archive", "reports", "sms", "adminTools"]),
    ("الإعداد", ["setup", "users"]),
]

LEVELS = {"none": 0, "view": 1, "add": 2, "edit": 3, "delete": 4, "all": 5}

LEVEL_LABELS = {
    "none": "بدون",
    "view": "عرض",
    "add": "إضافة",
    "edit": "تعديل",
    "delete": "حذف",
    "all": "كل الصلاحيات",
}

ALL_VIEW = {key: "view" for key in MODULES}


def _preset(modules):
    return {"label": modules.pop("_label"), "modules": modules}


ROLE_PRESETS = {
    "admin": {"label": "مدير النظام", "modules": "all"},
    "principal": {
        "label": "مدير المدرسة",
        "modules": {
            **ALL_VIEW,
            "dashboard": "all", "students": "all", "staff": "all", "control": "all",
            "activities": "all", "transport": "all", "finance": "all", "accounts": "view",
            "stores": "all", "sms": "all", "archive": "all", "reports": "all", "adminTools": "all",
            "setup": "all", "users": "view",
        },
    },
    "registrar": {
        "label": "شؤون الطلاب",
        "modules": {
            **ALL_VIEW,
            "dashboard": "all", "students": "all", "control": "view",
            "activities": "all", "transport": "all", "archive": "all", "reports": "view", "sms": "all",
        },
    },
    "accountant": {
        "label": "مدير مالي",
        "modules": {
            **ALL_VIEW,
            "dashboard": "all", "finance": "all", "accounts": "all", "stores": "all",
            "archive": "all", "reports": "all", "students": "view", "settings": "view",
        },
    },
    "teacher": {
        "label": "معلم",
        "modules": {
            "dashboard": "view", "students": "view", "control": "add",
            "activities": "view", "archive": "view", "reports": "view", "setup": "view",
        },
    },
    "storekeeper": {
        "label": "أمين مخزن",
        "modules": {
            "dashboard": "view", "stores": "all", "archive": "view", "reports": "view",
            "students": "view",
        },
    },
    "transport": {
        "label": "مسؤول المواصلات",
        "modules": {
            "dashboard": "view", "transport": "all", "students": "view",
            "archive": "view", "reports": "view",
        },
    },
    "viewer": {"label": "مطالع", "modules": dict(ALL_VIEW)},
}

DEFAULT_SETTINGS = {
    "schoolName": "",
    "schoolNameEn": "",
    "logoText": "SE",
    "address": "",
    "phone": "",
    "phone2": "",
    "email": "",
    "currency": "YER",
    "currencySymbol": "﷼",
    "maxMark": 100,
    "passMark": 50,
    "attendanceDays": "0,1,2,3,4",
    "currentYearId": "",
    "theme": "auto",
    "smsEnabled": False,
    "whatsappEnabled": False,
    "parentPortalEnabled": False,
    "smsSender": "",
    "receiptFooter": "شكراً لتعاملكم معنا",
    "lateAfterMinutes": 15,
    "installmentCount": 4,
    "setupComplete": False,
    # ── الهوية البصرية والطباعة ──
    "logoData": "",
    "printHeaderData": "",
    "printFooterData": "",
    "stampData": "",
    "printHeaderText": "",
    # ── الإعدادات المالية والمحاسبية ──
    "studentLedgerMode": "general",
    "fiscalYearStart": "01-01",
    "defaultDueDay": 10,
    "feeReminderDays": 7,
    "lateFeePercent": 0,
    "autoAccrual": True,
    "carryForwardDue": True,
    # ── الحضور والبصمة ──
    "workStart": "07:30",
    "workEnd": "14:00",
    "graceMinutes": 10,
    "biometricEnabled": False,
    "biometricAutoSync": False,
    # ── ربط واتساب والرسائل ──
    "whatsappNumber": "",
    "whatsappCountry": "967",
    "whatsappMode": "link",
    "whatsappBridgeUrl": "",
    "whatsappPhoneId": "",
    "whatsappToken": "",
    "whatsappSendMode": "manual",
    "whatsappNotifyFees": True,
    "whatsappNotifyReports": True,
    "whatsappNotifyResults": True,
    "parentNumberSource": "both",
}

# الحسابات الافتراضية التي تُربط بها العمليات التلقائية (قابلة للتغيير من شاشة
# الإعدادات ← الحسابات الافتراضية، ويُخزَّن الاختيار في settings.accountMappings).
DEFAULT_ACCOUNT_MAPPINGS = {
    "receivable": "acc_1200",
    "studentParent": "acc_1290",
    "cash": "acc_1000",
    "bank": "acc_1010",
    "inventory": "acc_1300",
    "payable": "acc_2000",
    "advance": "acc_2010",
    "payrollPayable": "acc_2100",
    "equity": "acc_3000",
    "opening": "acc_3100",
    "tuitionRevenue": "acc_4000",
    "activitiesRevenue": "acc_4100",
    "transportRevenue": "acc_4100",
    "registrationRevenue": "acc_4110",
    "booksRevenue": "acc_4120",
    "discount": "acc_4150",
    "otherRevenue": "acc_4200",
    "penalty": "acc_4200",
    "generalExpense": "acc_5000",
    "payrollExpense": "acc_5100",
    "operatingExpense": "acc_5200",
}

ACCOUNT_MAPPING_LABELS = {
    "receivable": "مدينون رسوم الطلاب",
    "studentParent": "الحساب الأب لحسابات الطلاب",
    "cash": "النقدية بالصندوق",
    "bank": "النقدية بالبنك",
    "inventory": "المخزون",
    "payable": "الدائنون (الموردون)",
    "advance": "دفعات مقدمة وأمانات",
    "payrollPayable": "رواتب مستحقة",
    "equity": "حقوق الملكية",
    "opening": "أرصدة افتتاحية",
    "tuitionRevenue": "إيراد الرسوم الدراسية",
    "activitiesRevenue": "إيراد الأنشطة",
    "transportRevenue": "إيراد المواصلات",
    "registrationRevenue": "إيراد رسوم التسجيل",
    "booksRevenue": "إيراد الكتب والقرطاسية",
    "discount": "خصومات ومنح الرسوم",
    "otherRevenue": "إيرادات أخرى",
    "penalty": "غرامات تأخير السداد",
    "generalExpense": "مصروفات عمومية",
    "payrollExpense": "الرواتب والأجور",
    "operatingExpense": "مصروفات تشغيلية",
}

# ربط نوع الرسم بحساب الإيراد الافتراضي
FEE_KIND_MAPPING = {
    "tuition": "tuitionRevenue",
    "registration": "registrationRevenue",
    "transport": "transportRevenue",
    "activity": "activitiesRevenue",
    "books": "booksRevenue",
}

DEFAULT_GRADE_NAMES = [
    "الصف الأول", "الصف الثاني", "الصف الثالث", "الصف الرابع",
    "الصف الخامس", "الصف السادس", "الصف السابع", "الصف الثامن",
    "الصف التاسع", "الأول الثانوي", "الثاني الثانوي", "الثالث الثانوي",
]

DEFAULT_SUBJECTS = [
    ("القرآن الكريم", "QUR"),
    ("التربية الإسلامية", "ISL"),
    ("اللغة العربية", "ARA"),
    ("اللغة الإنجليزية", "ENG"),
    ("الرياضيات", "MAT"),
    ("العلوم", "SCI"),
    ("الاجتماعيات", "SOC"),
    ("الحاسوب", "ICT"),
    ("التربية البدنية", "PE"),
    ("الفنون", "ART"),
]

DEFAULT_DIVISIONS = ["بنين", "بنات"]


DEFAULT_ACCOUNTS = [
    {"id": "acc_1000", "code": "1000", "name": "النقدية بالصندوق", "type": "asset", "nature": "debit"},
    {"id": "acc_1010", "code": "1010", "name": "النقدية بالبنك", "type": "asset", "nature": "debit"},
    {"id": "acc_1200", "code": "1200", "name": "مدينون رسوم الطلاب", "type": "asset", "nature": "debit"},
    {"id": "acc_1290", "code": "1290", "name": "حسابات الطلاب المخصصة", "type": "asset", "nature": "debit", "isGroup": True},
    {"id": "acc_1300", "code": "1300", "name": "المخزون", "type": "asset", "nature": "debit"},
    {"id": "acc_1400", "code": "1400", "name": "أصول ثابتة", "type": "asset", "nature": "debit"},
    {"id": "acc_2000", "code": "2000", "name": "الدائنون (الموردون)", "type": "liability", "nature": "credit"},
    {"id": "acc_2010", "code": "2010", "name": "دفعات مقدمة وأمانات", "type": "liability", "nature": "credit"},
    {"id": "acc_2100", "code": "2100", "name": "رواتب مستحقة", "type": "liability", "nature": "credit"},
    {"id": "acc_3000", "code": "3000", "name": "حقوق الملكية", "type": "equity", "nature": "credit"},
    {"id": "acc_3100", "code": "3100", "name": "أرصدة افتتاحية", "type": "equity", "nature": "credit"},
    {"id": "acc_4000", "code": "4000", "name": "إيرادات الرسوم الدراسية", "type": "revenue", "nature": "credit"},
    {"id": "acc_4100", "code": "4100", "name": "إيرادات الأنشطة والمواصلات", "type": "revenue", "nature": "credit"},
    {"id": "acc_4110", "code": "4110", "name": "إيرادات رسوم التسجيل", "type": "revenue", "nature": "credit"},
    {"id": "acc_4120", "code": "4120", "name": "إيرادات الكتب والقرطاسية", "type": "revenue", "nature": "credit"},
    {"id": "acc_4150", "code": "4150", "name": "خصومات ومنح الرسوم", "type": "revenue", "nature": "debit"},
    {"id": "acc_4200", "code": "4200", "name": "إيرادات أخرى وغرامات", "type": "revenue", "nature": "credit"},
    {"id": "acc_5000", "code": "5000", "name": "مصروفات عمومية وإدارية", "type": "expense", "nature": "debit"},
    {"id": "acc_5100", "code": "5100", "name": "الرواتب والأجور", "type": "expense", "nature": "debit"},
    {"id": "acc_5200", "code": "5200", "name": "مصروفات تشغيلية وصيانة", "type": "expense", "nature": "debit"},
    {"id": "acc_5400", "code": "5400", "name": "مصروف الإهلاك", "type": "expense", "nature": "debit"},
]


def default_grades():
    return [
        {"id": "g_%02d" % (index + 1), "name": name, "order": index + 1, "stage": "أساسي" if index < 9 else "ثانوي"}
        for index, name in enumerate(DEFAULT_GRADE_NAMES)
    ]


def default_subjects():
    return [
        {"id": "s_%02d" % (index + 1), "name": name, "code": code, "maxMark": 100, "passMark": 50,
         "type": "أساسية"}
        for index, (name, code) in enumerate(DEFAULT_SUBJECTS)
    ]


def default_divisions():
    return [{"id": "d_%d" % (index + 1), "name": name, "order": index + 1}
            for index, name in enumerate(DEFAULT_DIVISIONS)]


def defaults_clone() -> dict:
    state = {key: [] for key in COLLECTIONS}
    state["settings"] = dict(DEFAULT_SETTINGS)
    state["grades"] = default_grades()
    state["subjects"] = default_subjects()
    state["divisions"] = default_divisions()
    state["roles"] = [
        {"id": "role_%s" % key, "key": key, "label": value["label"], "modules": value["modules"]}
        for key, value in ROLE_PRESETS.items()
    ]
    state["units"] = [{"id": "u_1", "name": "حبة"}, {"id": "u_2", "name": "علبة"}, {"id": "u_3", "name": "كرتون"}]
    state["itemCategories"] = [
        {"id": "c_1", "name": "المنهج الدراسي"},
        {"id": "c_2", "name": "الزي المدرسي"},
        {"id": "c_3", "name": "القرطاسية"},
        {"id": "c_4", "name": "مستلزمات عامة"},
    ]
    state["warehouses"] = [
        {"id": "w_1", "name": "المخزن الرئيسي"},
        {"id": "w_2", "name": "مخزن الزي المدرسي"},
    ]
    state["cashboxes"] = [{"id": "cash_1", "name": "الصندوق الرئيسي", "opening": 0,
                           "accountId": "acc_1000"}]
    state["accounts"] = [dict(row) for row in DEFAULT_ACCOUNTS]
    state["archiveFolders"] = [
        {"id": "af_students", "name": "وثائق الطلاب", "parentId": "", "entityType": "student",
         "system": True, "createdAt": ""},
        {"id": "af_staff", "name": "وثائق المعلمين والموظفين", "parentId": "", "entityType": "staff",
         "system": True, "createdAt": ""},
        {"id": "af_exams", "name": "وثائق الامتحانات", "parentId": "", "entityType": "exam",
         "system": True, "createdAt": ""},
    ]
    state["messageTemplates"] = [
        {"id": "t_1", "key": "fee_due", "name": "تذكير بقسط مستحق",
         "body": "عزيزي ولي الأمر، على الطالب {student} مبلغ {amount} مستحق السداد. نرجو التكرم بالسداد."},
        {"id": "t_2", "key": "absence", "name": "إشعار غياب",
         "body": "نفيدكم بغياب الطالب {student} بتاريخ {date}."},
        {"id": "t_3", "key": "result", "name": "إشعار نتيجة",
         "body": "نتيجة الطالب {student} في {exam}: {total} من {max} بمعدل {percent}%."},
    ]
    state["feeTypes"] = [
        {"id": "f_1", "name": "رسوم دراسية", "kind": "tuition"},
        {"id": "f_2", "name": "رسوم تسجيل", "kind": "registration"},
        {"id": "f_3", "name": "رسوم مواصلات", "kind": "transport"},
        {"id": "f_4", "name": "رسوم نشاط", "kind": "activity"},
        {"id": "f_5", "name": "رسوم كتب وقرطاسية", "kind": "books"},
    ]
    return copy.deepcopy(state)


def resolved_settings(state) -> dict:
    from .utils import num

    settings = dict(DEFAULT_SETTINGS)
    settings.update(state.get("settings") or {})
    settings["maxMark"] = num(settings.get("maxMark"), 100) or 100
    settings["passMark"] = num(settings.get("passMark"), 50)
    settings["installmentCount"] = int(num(settings.get("installmentCount"), 4) or 4)
    mappings = dict(DEFAULT_ACCOUNT_MAPPINGS)
    mappings.update({k: v for k, v in (settings.get("accountMappings") or {}).items() if v})
    settings["accountMappings"] = mappings
    if settings.get("studentLedgerMode") not in ("general", "perStudent"):
        settings["studentLedgerMode"] = "general"
    return settings

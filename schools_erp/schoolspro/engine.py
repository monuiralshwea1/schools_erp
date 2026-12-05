"""محرك الصلاحيات والسجلات والتنبيهات لنظام المدارس الذكي."""
from __future__ import annotations

from datetime import datetime

from .defaults import ALL_VIEW, LEVELS, MODULES, ROLE_PRESETS
from .utils import num, round2, today_iso


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def role_defs(state) -> dict:
    """تعريفات الأدوار: من الحالة إن وُجدت، وإلا الافتراضية."""
    rows = state.get("roles") or []
    result = {}
    for row in rows:
        key = str(row.get("key") or "").strip()
        if not key:
            continue
        modules = row.get("modules")
        result[key] = {"label": row.get("label") or key,
                       "modules": modules if modules == "all" else (modules or {})}
    for key, value in ROLE_PRESETS.items():
        result.setdefault(key, {"label": value["label"], "modules": value["modules"]})
    return result


def effective_level(state, user, module) -> str:
    if not user or user.get("disabled"):
        return "none"
    if user.get("role") == "admin":
        return "all"
    level = (user.get("permissions") or {}).get(module)
    if level is None:
        preset = role_defs(state).get(str(user.get("role") or "")) or {}
        modules = preset.get("modules")
        if modules == "all":
            level = "all"
        else:
            level = (modules or {}).get(module, "none")
    return level if level in LEVELS else "none"


def has_permission(state, user, module, action="view") -> bool:
    level = effective_level(state, user, module)
    if level == "none":
        return False
    if action == "view":
        return True
    needed = LEVELS.get(action, 1)
    return LEVELS[level] >= needed and LEVELS[level] > LEVELS["view"]


def user_permissions(state, user) -> dict:
    return {module: effective_level(state, user, module) for module in MODULES}


def visible_modules(state, user) -> dict:
    permissions = user_permissions(state, user)
    return {key: label for key, label in MODULES.items()
            if permissions.get(key, "none") != "none"
            and (key != "adminTools" or user.get("role") == "admin")}


def sanitize_user(state, user) -> dict:
    if not user:
        return {}
    clean = {key: value for key, value in user.items() if key not in ("password", "passwordHash")}
    clean["permissions"] = user_permissions(state, user)
    clean["roleLabel"] = (role_defs(state).get(str(user.get("role"))) or {}).get("label") or user.get("role")
    return clean


def add_audit(state, user, action, module, collection, record_id, details) -> None:
    rows = state.setdefault("auditLog", [])
    rows.append({
        "id": "audit_%s_%s" % (int(datetime.now().timestamp() * 1000), len(rows)),
        "at": now_iso(),
        "userId": (user or {}).get("id") or "",
        "userName": (user or {}).get("name") or "",
        "action": action,
        "module": module,
        "collection": collection,
        "recordId": record_id or "",
        "details": details or "",
    })
    if len(rows) > 4000:
        del rows[:len(rows) - 4000]


def next_number(state, key, prefix, width=4, year=None) -> str:
    counters = state.setdefault("counters", {})
    suffix = str(year or datetime.now().year)
    counter_key = "%s:%s" % (key, suffix)
    value = int(num(counters.get(counter_key), 0)) + 1
    counters[counter_key] = value
    return "%s-%s-%s" % (prefix, suffix, str(value).zfill(width))


def current_year(state):
    year_id = (state.get("settings") or {}).get("currentYearId")
    years = state.get("academicYears") or []
    return next((row for row in years if row.get("id") == year_id), None) or \
        next((row for row in years if row.get("isCurrent")), None)


def grade_name(state, grade_id) -> str:
    return next((row.get("name") for row in state.get("grades") or [] if row.get("id") == grade_id), "")


def section_label(state, section_id) -> str:
    section = next((row for row in state.get("sections") or [] if row.get("id") == section_id), None)
    if not section:
        return ""
    return "%s - %s" % (grade_name(state, section.get("gradeId")), section.get("name") or "")


def setup_progress(state) -> dict:
    settings = state.get("settings") or {}
    checks = [
        {"key": "school", "label": "اسم المدرسة والبيانات الأساسية", "done": bool(settings.get("schoolName"))},
        {"key": "year", "label": "عام دراسي حالي", "done": bool(current_year(state))},
        {"key": "grades", "label": "الصفوف الدراسية", "done": bool(state.get("grades"))},
        {"key": "subjects", "label": "المواد الدراسية", "done": bool(state.get("subjects"))},
        {"key": "sections", "label": "الشعب", "done": bool(state.get("sections"))},
        {"key": "users", "label": "مستخدمان على الأقل", "done": len(state.get("users") or []) > 1},
        {"key": "students", "label": "تسجيل أول طالب", "done": bool(state.get("students"))},
    ]
    done = len([row for row in checks if row["done"]])
    return {"checks": checks, "done": done, "total": len(checks),
            "percent": int(round(done * 100.0 / len(checks))) if checks else 0}


def build_notifications(state, settings) -> list:
    alerts = []
    if not settings.get("schoolName"):
        alerts.append({"level": "warning", "title": "لم تُكمل بيانات المدرسة",
                       "body": "أضف اسم المدرسة والعملة من صفحة الإعدادات.", "link": "#/setup"})
    if not current_year(state):
        alerts.append({"level": "warning", "title": "لا يوجد عام دراسي حالي",
                       "body": "أنشئ عاماً دراسياً وفعّله لتبدأ التسجيل والرسوم.", "link": "#/setup"})
    if not state.get("sections"):
        alerts.append({"level": "info", "title": "لم تُنشئ الشعب",
                       "body": "أنشئ الشعب لكل صف لربط الطلاب والمعلمين.", "link": "#/setup"})
    if not state.get("students"):
        alerts.append({"level": "info", "title": "لم يُسجّل أي طالب",
                       "body": "شؤون الطلاب في المهمة التالية من خطة البناء.", "link": "#/students"})
    current = current_year(state) or {}
    if current and (current.get("to") or "") < today_iso():
        alerts.append({"level": "danger", "title": "العام الدراسي الحالي منتهٍ",
                       "body": "أنشئ عاماً جديداً وابدأ إجراءات الترحيل.", "link": "#/setup"})
    return alerts


def summary(state) -> dict:
    settings = state.get("settings") or {}
    invoices = [row for row in state.get("studentInvoices") or [] if row.get("status") != "void"]
    payments = state.get("feePayments") or []
    total_fees = round2(sum(num(row.get("total")) for row in invoices))
    collected = round2(sum(num(row.get("amount")) for row in payments))
    today = today_iso()
    attendance = [row for row in state.get("attendance") or [] if row.get("date") == today]
    current = current_year(state) or {}
    return {
        "studentsCount": len([row for row in state.get("students") or [] if row.get("status") != "inactive"]),
        "staffCount": len([row for row in state.get("staff") or [] if row.get("status") != "inactive"]),
        "guardiansCount": len(state.get("guardians") or []),
        "sectionsCount": len(state.get("sections") or []),
        "gradesCount": len(state.get("grades") or []),
        "subjectsCount": len(state.get("subjects") or []),
        "usersCount": len(state.get("users") or []),
        "feesTotal": total_fees,
        "feesCollected": collected,
        "feesDue": round2(total_fees - collected),
        "attendanceToday": {
            "present": len([row for row in attendance if row.get("status") == "present"]),
            "absent": len([row for row in attendance if row.get("status") == "absent"]),
            "late": len([row for row in attendance if row.get("status") == "late"]),
        },
        "currentYear": {"id": current.get("id"), "name": current.get("name"),
                        "from": current.get("from"), "to": current.get("to")} if current else None,
        "progress": setup_progress(state),
        "alerts": build_notifications(state, settings),
    }

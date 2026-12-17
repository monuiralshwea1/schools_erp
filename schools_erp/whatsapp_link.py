"""ربط واتساب المدرسة: رمز QR، مستلمو أولياء الأمور، الإرسال، وسجل الرسائل.

• الأرقام تُقرأ من نظام التعليم الحقيقي: حقل الجوال في الطالب
  (Student.student_mobile_number) أو جوال ولي الأمر (Guardian.mobile_number)
  عبر جدول أولياء أمور الطالب (Student Guardian).
• البيانات المالية/النتائج/الحضور تُقرأ من Fees وAssessment Result
  وStudent Attendance لبناء نص الرسالة.
• إعدادات الربط وسجل الرسائل تُحفظ في حالة «نظام المدارس الذكي»
  (tabSchools Pro State) فلا حاجة إلى DocType جديد ولا إلى أي تعديل
  في تخصيصات تطبيقي Education أو nl_school.
• قنوات الإرسال: رابط مباشر (QR يفتح محادثة المدرسة)، وسيط محلي (Bridge)،
  واتساب السحابي (Cloud API)، وSMS عبر إعدادات SMS في الفرابي.
  وإن لم تُضبط قناة إرسال تُحفظ الرسائل في السجل بحالة «بالانتظار».
"""
from __future__ import annotations

import base64
import glob
import os
import shlex
import shutil
import subprocess
import time
from io import BytesIO

import frappe
import requests

from schools_erp.schoolspro import store
from schools_erp.schoolspro.utils import num

SETTING_KEYS = (
    "whatsappNumber",
    "whatsappCountry",
    "whatsappMode",
    "whatsappBridgeUrl",
    "whatsappPhoneId",
    "whatsappToken",
    "whatsappSendMode",
    "whatsappNotifyFees",
    "whatsappNotifyReports",
    "whatsappNotifyResults",
    "parentNumberSource",
    "smsEnabled",
    "smsSender",
)

MANAGER_ROLES = ("System Manager", "Education Manager")

PAGE = "whatsapp-link"
PAGE_TITLE = "📱 ربط واتساب المدرسة"
PAGE_JS = "schools_erp/page/whatsapp_link/whatsapp_link.js"


# ── صفحة الديسك: إنشاء السجل تلقائيًا ───────────────────────────────────────
def ensure_page():
    """ينشئ سجل الصفحة غير القياسية إن لم يكن موجوداً.

    المسار /app/whatsapp-link يحتاج سجل Page في قاعدة البيانات، وواجهته
    تُحمَّل من page_js في hooks.py. السيرفر الجديد لا يملك السجل فيظهر خطأ
    «الصفحة whatsapp-link غير موجود»، لذلك يُنشأ هنا بعد التثبيت والترحيل
    وعند أول فتح للمسار.
    """
    try:
        if frappe.db.exists("Page", PAGE):
            return False
    except Exception:  # noqa: BLE001 - قد لا يوجد جدول الصفحات بعد
        return False
    doc = frappe.get_doc({
        "doctype": "Page",
        "page_name": PAGE,
        "title": PAGE_TITLE,
        "module": "schools erp",
        "standard": "No",
    })
    try:
        # ignore_validate يتجاوز شرط «Not in Developer Mode» في الإنتاج
        doc.insert(ignore_permissions=True, ignore_validate=True)
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "whatsapp_link: ensure_page insert")
        try:
            doc = frappe.get_doc({
                "doctype": "Page", "name": PAGE, "page_name": PAGE,
                "title": PAGE_TITLE, "module": "schools erp", "standard": "No",
            })
            doc.db_insert()
        except Exception:  # noqa: BLE001
            frappe.log_error(frappe.get_traceback(), "whatsapp_link: ensure_page db_insert")
            return False
    frappe.db.commit()
    frappe.clear_cache()
    return True


def ensure_page_on_request():
    """يستدعيه Frappe قبل كل طلب: ينشئ الصفحة فقط عند فتح مسارها."""
    try:
        request = getattr(frappe.local, "request", None)
        path = str(getattr(request, "path", "") or "")
        if not path.startswith("/app/" + PAGE):
            return
        if getattr(frappe.local.flags, "in_install", False):
            return
        ensure_page()
    except Exception:  # noqa: BLE001 - لا نُفشل الطلب بسبب الإصلاح الذاتي
        frappe.log_error(frappe.get_traceback(), "whatsapp_link: ensure_page_on_request")


# ── صلاحيات وأدوات عامة ─────────────────────────────────────────────────────
def _require_manager():
    user = frappe.session.user
    if user in (None, "", "Guest"):
        raise frappe.PermissionError("سجّل الدخول أولاً")
    if user == "Administrator":
        return
    roles = frappe.get_roles(user) or []
    if not any(role in roles for role in MANAGER_ROLES):
        raise frappe.PermissionError("هذا الإجراء متاح لمدير النظام أو مدير التعليم فقط")


def _state():
    return store.load_state()


def _settings(state) -> dict:
    raw = state.get("settings") or {}
    return {key: raw.get(key) for key in SETTING_KEYS}


def _digits(raw) -> str:
    text = "".join(ch for ch in str(raw or "") if ch.isdigit())
    if text.startswith("00"):
        text = text[2:]
    return text


def _school_name() -> str:
    for field in ("school_name", "school", "institution_name"):
        try:
            value = frappe.db.get_single_value("Education Settings", field)
        except Exception:  # noqa: BLE001
            value = None
        if value:
            return str(value)
    return ""


def _intl(settings, raw) -> str:
    """رقم دولي كامل: يحذف صفر البداية ثم يضيف مفتاح الدولة للأرقام المحلية.

    الأرقام تُخزَّن أحياناً بالصيغة المحلية 05xxxxxxxx؛ إرسالها كما هي إلى
    الوسيط يفشل لأن واتساب يحتاج الرقم الدولي، لذلك يُطبَّع الصفر أولاً.
    """
    digits = _digits(raw).lstrip("0")
    country = _digits(settings.get("whatsappCountry"))
    if digits and country and not digits.startswith(country) and len(digits) <= 10:
        digits = country + digits
    return digits


def _wa_number(settings) -> str:
    return _intl(settings, settings.get("whatsappNumber"))


def _qr_data_uri(text: str) -> str:
    if not text:
        return ""
    try:
        import qrcode

        image = qrcode.make(text)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "whatsapp_link: qr")
        return ""


BRIDGE_DEFAULT = "http://127.0.0.1:3100"
BRIDGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "whatsapp_bridge")
BRIDGE_LOG = "/tmp/wa_bridge.log"
BRIDGE_PID_FILE = os.path.join(BRIDGE_DIR, ".bridge.pid")
BRIDGE_DEPS = ("qrcode", "@whiskeysockets/baileys", "baileys-core", "libsignal", "ws", "pino")
NODE_NVM_DIRS = ("/home/newsmart/.nvm/versions/node", os.path.expanduser("~/.nvm/versions/node"))
NODE_CANDIDATES = ("/usr/local/bin/node", "/usr/bin/node")
MIN_NODE_MAJOR = 18


def _nvm_node() -> str:
    """أحدث نسخة Node مثبتة عبر nvm (تُرتَّب رقماً لا نصاً حتى يسبق v24 نسخة v9)."""
    found = []
    for folder in NODE_NVM_DIRS:
        found += glob.glob(os.path.join(folder, "*", "bin", "node"))
    if not found:
        return ""

    def version(path):
        name = os.path.basename(os.path.dirname(os.path.dirname(path))).lstrip("v")
        return tuple(int(part) if part.isdigit() else 0 for part in name.split("."))

    return max(found, key=version)


def _node_bin() -> str:
    """مسار Node.js لتشغيل الوسيط: nvm ثم مسارات النظام ثم PATH."""
    for candidate in (_nvm_node(),) + NODE_CANDIDATES:
        if candidate and os.path.exists(candidate):
            return candidate
    return shutil.which("node") or ""


def _npm_bin(node: str = "") -> str:
    """مسار npm — عادةً بجانب node في نفس المجلد (تثبيت nvm أو النظام)."""
    folder = os.path.dirname(node) if node else ""
    if folder:
        candidate = os.path.join(folder, "npm")
        if os.path.exists(candidate):
            return candidate
    return shutil.which("npm") or ""


def _bridge_deps_ok() -> bool:
    """هل حزم الوسيط مثبتة فعلاً؟ node_modules لا يُرفع إلى المستودع."""
    root = os.path.join(BRIDGE_DIR, "node_modules")
    return all(os.path.isfile(os.path.join(root, *dep.split("/"), "package.json"))
               for dep in BRIDGE_DEPS)


def _node_major(node: str) -> int:
    """إصدار Node الرئيسي (0 إن تعذر تشغيله)."""
    try:
        text = subprocess.check_output([node, "-v"], stderr=subprocess.DEVNULL, timeout=5)
        return int(text.decode("utf-8", "replace").strip().lstrip("v").split(".")[0])
    except Exception:  # noqa: BLE001
        return 0


def _pid_alive(pid: int) -> bool:
    """هل العملية حية؟ (تجاهل عملية الزومبي التي لم يجمعها الخادم بعد)."""
    if pid <= 0:
        return False
    try:
        with open("/proc/%d/stat" % pid, "r") as fh:
            fields = fh.read().split()
        if len(fields) > 2 and fields[2] == "Z":
            return False
    except FileNotFoundError:
        if os.path.isdir("/proc"):
            return False
    except Exception:  # noqa: BLE001 - نظام بلا /proc
        pass
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _bridge_pid() -> int:
    """رقم عملية الوسيط/التثبيت الجارية التي بدأها الزر، أو 0."""
    try:
        with open(BRIDGE_PID_FILE, "r") as fh:
            pid = int(fh.read().strip() or "0")
    except Exception:  # noqa: BLE001
        return 0
    return pid if _pid_alive(pid) else 0


def _bridge_response(status) -> dict:
    """استجابة موحدة من حالة وسيط متصل عبر HTTP."""
    linked = bool(status.get("connected") or status.get("linked"))
    user = str(status.get("user") or "")
    message = (("شُغّل الوسيط وواتساب مربوط" + ((" بالرقم " + user) if user else ""))
               if linked else "الوسيط يعمل — امسح رمز QR لربط واتساب")
    return {"ok": True, "online": True, "linked": linked, "user": user, "message": message}


def _bridge_pending(installing: bool) -> dict:
    return {"ok": True, "online": False, "starting": True, "installing": installing,
            "message": ("جارٍ تثبيت حزم الوسيط… قد يستغرق دقيقتين ثم يعمل ويعرض رمز QR"
                        if installing else "جارٍ تشغيل الوسيط المحلي…")}


def _bridge_failed() -> dict:
    tail = _bridge_log_tail(6)
    message = ("تعذر تشغيل الوسيط: " + tail) if tail else "لم يستجب الوسيط؛ راجع السجل %s" % BRIDGE_LOG
    return {"ok": False, "online": False, "starting": False, "message": message}


def _bridge_log_tail(lines: int = 10) -> str:
    """آخر أسطر سجل الوسيط — تُعرض في رسالة الخطأ ليعرف المستخدم السبب."""
    try:
        with open(BRIDGE_LOG, "rb") as log:
            log.seek(0, os.SEEK_END)
            size = log.tell()
            log.seek(max(0, size - 6000))
            text = log.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return ""
    rows = [row.strip() for row in text.splitlines() if row.strip()]
    return " | ".join(rows[-lines:])[-900:]


def _bridge_base(settings) -> str:
    base = str(settings.get("whatsappBridgeUrl") or "").strip().rstrip("/")
    return base or BRIDGE_DEFAULT


def _bridge_get(settings, path: str, timeout: float = 4.0):
    base = _bridge_base(settings)
    try:
        response = requests.get(base + path, timeout=timeout)
        if response.status_code != 200:
            return None
        return response.json()
    except Exception:  # noqa: BLE001
        return None


def _bridge_post(settings, path: str, payload: dict, timeout: float = 20.0):
    base = _bridge_base(settings)
    try:
        response = requests.post(base + path, json=payload, timeout=timeout)
        if response.status_code >= 400:
            return None
        return response.json()
    except Exception:  # noqa: BLE001
        return None


def _bridge_receipts(settings) -> dict:
    """تأكيدات التسليم التي يتابعها الوسيط من واتساب."""
    data = _bridge_get(settings, "/receipts", timeout=8.0)
    if not data or not data.get("ok"):
        return {}
    return {str(row.get("id")): row for row in data.get("receipts") or [] if row.get("id")}


def _refresh_statuses(state, settings) -> bool:
    """يحدّث حالة سجل الرسائل بحالة التسليم الحقيقية من الوسيط."""
    if str(settings.get("whatsappMode") or "link") != "bridge":
        return False
    rows = [row for row in state.get("messages") or []
            if str(row.get("messageId") or "") and row.get("channel") != "sms"]
    if not rows:
        return False
    receipts = _bridge_receipts(settings)
    if not receipts:
        return False
    changed = False
    for row in rows:
        receipt = receipts.get(str(row.get("messageId")))
        if not receipt:
            continue
        status = str(receipt.get("status") or "")
        if not status:
            continue
        if STATUS_RANK.get(status, 0) < STATUS_RANK.get(str(row.get("status") or ""), 0):
            continue
        if status != str(row.get("status") or "") or str(receipt.get("updatedAt") or "") != str(row.get("statusAt") or ""):
            row["status"] = status
            row["statusAt"] = str(receipt.get("updatedAt") or "")
            if str(receipt.get("error") or ""):
                row["error"] = str(receipt.get("error"))
            changed = True
    if changed:
        store.save(state)
    return changed


STATUS_TEXT = {
    "queued": "بالانتظار",
    "pending": "بانتظار التأكيد",
    "sent": "أُرسلت — بانتظار التأكيد",
    "delivered": "تم التسليم",
    "read": "تم التسليم (قُرئت)",
    "failed": "لم تُسلَّم",
}

STATUS_RANK = {"failed": 0, "queued": 0, "pending": 1, "sent": 2, "delivered": 3, "read": 4}


def _status_text(status) -> str:
    return STATUS_TEXT.get(str(status or ""), "بالانتظار")


def _guardian_labels() -> dict:
    """اسم ولي الأمر لكل طالب — لعرضه في سجل الرسائل حتى للرسائل القديمة."""
    guardians = _load_guardian_phones()
    labels = {}
    for student, links in _load_student_guardians().items():
        names = []
        for link in links:
            guardian = guardians.get(link.get("guardian")) or {}
            name = str(guardian.get("guardian_name") or link.get("guardian_name") or "")
            if name and name not in names:
                names.append(name)
        if names:
            labels[student] = "، ".join(names)
    return labels


STUCK_MINUTES = 3


def _status_hint(row, settings) -> str:
    """سطر توضيحي تحت الحالة: لماذا لم يصل تأكيد التسليم بعد؟"""
    status = str(row.get("status") or "")
    if status == "failed":
        return str(row.get("error") or "رفض واتساب الإرسال — تحقق من الرقم")
    if status == "queued":
        if str(settings.get("whatsappMode") or "link") != "bridge":
            return "لم تُرسل: وضع الرابط المباشر لا يرسل تلقائياً — اختر الوسيط المحلي"
        return "لم تُرسل: الوسيط غير متاح أو الرقم غير مسجل في واتساب"
    if status in ("sent", "pending"):
        stamp = str(row.get("statusAt") or row.get("createdAt") or "")
        minutes = 0
        if stamp:
            try:
                minutes = int((frappe.utils.get_datetime(frappe.utils.now()) -
                               frappe.utils.get_datetime(stamp)).total_seconds() // 60)
            except Exception:  # noqa: BLE001
                minutes = 0
        if minutes >= STUCK_MINUTES:
            return ("خرجت الرسالة من جوال المدرسة، ولم يصل تأكيد التسليم بعد "
                    "(يتأكد التسليم عند اتصال جوال المستلم بالإنترنت)")
        return "خرجت من جوال المدرسة — بانتظار تأكيد واتساب"
    return ""


def _with_status(rows, settings=None) -> list:
    """يضيف نص الحالة وسببه واسم ولي الأمر الظاهرين في سجل الرسائل."""
    rows = list(rows or [])
    settings = settings or _settings(_state())
    missing = any(not row.get("guardianName") and row.get("studentId") for row in rows)
    labels = _guardian_labels() if missing else {}
    result = []
    for row in rows:
        item = dict(row)
        item["statusText"] = _status_text(item.get("status"))
        item["statusHint"] = _status_hint(item, settings)
        if not item.get("guardianName"):
            item["guardianName"] = labels.get(str(item.get("studentId") or ""), "")
        result.append(item)
    return result


def _is_waiting(settings, channel) -> bool:
    """رسائل لم تُرسل بعد لأن قناة الرابط المباشر لا ترسل تلقائياً."""
    return channel == "whatsapp" and str(settings.get("whatsappMode") or "link") == "link"


# ── رمز QR ──────────────────────────────────────────────────────────────────
def _qr_panel(settings) -> dict:
    number = _wa_number(settings)
    mode = str(settings.get("whatsappMode") or "link")
    link = ("https://wa.me/%s" % number) if number else ""

    if mode == "bridge":
        status = _bridge_get(settings, "/status")
        if status is None:
            return {"mode": "bridge", "linked": False, "text": "", "link": "", "image": "",
                    "bridgeOnline": False,
                    "hint": "وسيط الواتساب غير متصل. اضغط زر «تشغيل الوسيط المحلي» في هذه الصفحة "
                            "وسيثبّت حزمه ويبدأ تلقائياً."}

        linked = bool(status.get("connected") or status.get("linked"))
        phone = str(status.get("user") or "")
        if linked:
            return {"mode": "bridge", "linked": True, "text": "", "link": "", "image": "",
                    "bridgeOnline": True, "phone": phone,
                    "hint": "واتساب مربوط بالجوال%s — لا حاجة لباركود أو رقم. "
                            "سترسل الرسائل من هذه الجلسة." % ((" (%s)" % phone) if phone else "")}

        payload = str(status.get("qr") or "")
        if payload:
            image = payload if payload.startswith("data:") else _qr_data_uri(payload)
            return {"mode": "bridge", "linked": False, "text": payload, "link": "", "image": image,
                    "bridgeOnline": True,
                    "hint": "امسح الرمز من واتساب في الجوال: الإعدادات ← الأجهزة المرتبطة ← ربط جهاز. "
                            "الرمز يتجدد تلقائياً كل ١٥ ثانية."}

        return {"mode": "bridge", "linked": False, "text": "", "link": "", "image": "",
                "bridgeOnline": True,
                "hint": "الوسيط يعمل لكن واتساب لم يرسل رمزاً بعد؛ انتظر ثوانٍ ثم اضغط «تحديث الباركود». "
                        "وإن استمر ذلك فافحص سجل الوسيط /tmp/wa_bridge.log"}

    if not link:
        return {"mode": mode, "linked": False, "text": "", "link": "", "image": "",
                "hint": "أدخل رقم واتساب المدرسة أولاً لتوليد الرمز."}

    text = "%s?text=%s" % (link, quote("مرحباً، أرغب في التواصل مع %s" % (_school_name() or "المدرسة")))
    return {"mode": mode, "linked": False, "text": text, "link": link,
            "image": _qr_data_uri(text),
            "hint": "امسح الرمز لفتح محادثة واتساب مع رقم المدرسة (يصلح للطباعة والبطاقات)."}


# ── قراءة الطلاب وأولياء الأمور من نظام التعليم ──────────────────────────────
def _student_fields() -> list:
    wanted = ["first_name", "middle_name", "last_name", "student_mobile_number",
              "custom_education_level", "custom_student_id", "enabled"]
    meta = frappe.get_meta("Student")
    return ["name"] + [field for field in wanted if meta.has_field(field)]


def _student_name(row) -> str:
    parts = [str(row.get("first_name") or ""), str(row.get("middle_name") or ""),
             str(row.get("last_name") or "")]
    name = " ".join(part.strip() for part in parts if part.strip())
    return name or str(row.get("name") or "")


def _load_students() -> list:
    try:
        rows = frappe.get_all("Student", fields=_student_fields(), order_by="name asc")
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "whatsapp_link: students")
        return []
    return [row for row in rows if row.get("enabled") in (None, 1)]


def _load_guardian_phones() -> dict:
    try:
        rows = frappe.get_all("Guardian", fields=["name", "guardian_name", "mobile_number"])
    except Exception:  # noqa: BLE001
        return {}
    return {row.get("name"): row for row in rows}


def _load_student_guardians() -> dict:
    links = {}
    try:
        rows = frappe.db.sql(
            """SELECT parent, guardian, guardian_name FROM `tabStudent Guardian`""",
            as_dict=True,
        )
    except Exception:  # noqa: BLE001
        return {}
    for row in rows:
        links.setdefault(row.get("parent"), []).append(row)
    return links


def _id_set(raw) -> set:
    """معرّفات من نص مفصول بفواصل أو من مصفوفة JSON."""
    if isinstance(raw, (list, tuple, set)):
        return {str(item).strip() for item in raw if str(item).strip()}
    text = str(raw or "").strip()
    if not text:
        return set()
    if text.startswith("["):
        try:
            parsed = frappe.parse_json(text)
        except Exception:  # noqa: BLE001
            parsed = None
        if isinstance(parsed, list):
            return {str(item).strip() for item in parsed if str(item).strip()}
    return {part.strip() for part in text.split(",") if part.strip()}


def _load_groups() -> tuple:
    """مجموعات الطلاب (الشعب) وعضوية كل طالب فيها."""
    groups, members = [], {}
    try:
        groups = frappe.get_all("Student Group", fields=["name", "student_group_name"],
                               order_by="name asc", limit_page_length=500)
    except Exception:  # noqa: BLE001
        groups = []
    try:
        rows = frappe.db.sql("""SELECT parent, student FROM `tabStudent Group Student`""", as_dict=True)
        for row in rows:
            members.setdefault(row.get("student"), set()).add(row.get("parent"))
    except Exception:  # noqa: BLE001
        members = {}
    return groups, members


def _load_fees() -> dict:
    due = {}
    try:
        rows = frappe.get_all("Fees", filters={"docstatus": 1},
                              fields=["student", "grand_total", "outstanding_amount", "due_date"])
    except Exception:  # noqa: BLE001
        return {}
    for row in rows:
        student = row.get("student")
        due[student] = due.get(student, 0.0) + num(row.get("outstanding_amount"))
    return due


def _load_results() -> dict:
    results = {}
    try:
        rows = frappe.get_all("Assessment Result", filters={"docstatus": 1},
                              fields=["student", "total_score", "maximum_score",
                                      "assessment_plan", "student_name"])
    except Exception:  # noqa: BLE001
        return {}
    for row in rows:
        student = row.get("student")
        item = results.setdefault(student, {"total": 0.0, "max": 0.0, "plan": ""})
        item["total"] += num(row.get("total_score"))
        item["max"] += num(row.get("maximum_score"))
        if row.get("assessment_plan"):
            item["plan"] = str(row.get("assessment_plan"))
    return results


def _load_attendance() -> dict:
    stats = {}
    since = (date.today() - timedelta(days=30)).isoformat()
    try:
        rows = frappe.db.sql(
            """SELECT student, status, COUNT(*) AS total FROM `tabStudent Attendance`
               WHERE date >= %s AND docstatus != 2 GROUP BY student, status""",
            (since,), as_dict=True,
        )
    except Exception:  # noqa: BLE001
        return {}
    for row in rows:
        item = stats.setdefault(row.get("student"), {"present": 0, "absent": 0, "late": 0})
        status = str(row.get("status") or "")
        if status == "Present":
            item["present"] += int(num(row.get("total")))
        elif status == "Absent":
            item["absent"] += int(num(row.get("total")))
        elif status == "Late":
            item["late"] += int(num(row.get("total")))
    return stats


# ── المستلمون ────────────────────────────────────────────────────────────────
def _recipients(grade_id="", section_id="", source="", student_id="", guardian_id="") -> list:
    """المستلمون: الطالب/ولي الأمر مع فلترة بالصف والشعبة والطالب وولي الأمر.

    guardian_id فارغ = كل أولياء أمور الطالب المتوفرين، وتحديده = ولي الأمر المحدد فقط.
    """
    settings = _settings(_state())
    source = source or str(settings.get("parentNumberSource") or "both")
    if source not in ("student", "guardian", "both"):
        source = "both"

    students = _load_students()
    guardians = _load_guardian_phones()
    links = _load_student_guardians()
    _groups, members = _load_groups()

    student_ids = _id_set(student_id)
    guardian_ids = _id_set(guardian_id)

    rows = []
    for student in students:
        student_key = student.get("name")
        if student_ids and student_key not in student_ids:
            continue
        if section_id and section_id not in members.get(student_key, set()):
            continue
        if grade_id and str(student.get("custom_education_level") or "") != grade_id:
            continue

        contacts = []
        for link in links.get(student_key) or []:
            guardian = guardians.get(link.get("guardian")) or {}
            guardian_key = link.get("guardian") or guardian.get("name") or ""
            name = str(guardian.get("guardian_name") or link.get("guardian_name") or "")
            if guardian_ids and guardian_key not in guardian_ids and name not in guardian_ids:
                continue
            phone = _intl(settings, guardian.get("mobile_number"))
            if phone:
                contacts.append({"phone": phone, "name": name, "id": guardian_key})

        own = _intl(settings, student.get("student_mobile_number"))
        label = "، ".join(item["name"] for item in contacts if item["name"])
        same = next((item for item in contacts if own and item["phone"] == own), None)
        if guardian_ids:
            picks = [dict(item, origin="ولي الأمر") for item in contacts]
        elif source == "student":
            picks = [{"phone": own, "id": "", "origin": "الطالب"}] if own else []
        elif source == "guardian":
            picks = [dict(item, origin="ولي الأمر") for item in contacts]
        elif same:
            # رقم الطالب نفسه مسجّل لولي أمره: ننسبه لولي الأمر
            picks = [dict(same, origin="ولي الأمر")]
        elif own:
            picks = [{"phone": own, "id": "", "origin": "الطالب"}]
        else:
            picks = [dict(item, origin="ولي الأمر") for item in contacts]
        if not picks:
            continue

        groups = sorted(members.get(student_key) or set())
        for item in picks:
            rows.append({
                "studentId": student_key,
                "studentName": _student_name(student),
                "code": student.get("custom_student_id") or student_key,
                "gradeName": str(student.get("custom_education_level") or ""),
                "sectionName": groups[0] if groups else "",
                "guardianId": item.get("id") or "",
                "guardianName": item.get("name") or label,
                "phone": item.get("phone") or "",
                "source": item.get("origin") or "",
            })
    rows.sort(key=lambda r: (r.get("gradeName") or "", r.get("sectionName") or "",
                             r.get("studentName") or "", r.get("guardianName") or ""))
    return rows


def _catalog() -> dict:
    students = _load_students()
    groups, members = _load_groups()
    guardian_map = _load_guardian_phones()
    links = _load_student_guardians()
    settings = _settings(_state())
    guardian_rows = guardian_map.values()
    guardians = sorted(
        [{"id": row.get("name"), "name": str(row.get("guardian_name") or row.get("name") or "")}
         for row in guardian_rows if row.get("name")],
        key=lambda item: item["name"],
    )
    grades = sorted({str(row.get("custom_education_level") or "").strip()
                     for row in students if str(row.get("custom_education_level") or "").strip()})
    sections = []
    for group in groups:
        label = str(group.get("student_group_name") or group.get("name") or "")
        if label:
            sections.append({"id": group.get("name"), "name": label})

    options = []
    for row in students:
        key = row.get("name")
        student_groups = sorted(members.get(key) or set())
        guardian_rows_for_student = []
        for link in links.get(key) or []:
            guardian = guardian_map.get(link.get("guardian")) or {}
            guardian_rows_for_student.append({
                "id": link.get("guardian") or guardian.get("name") or "",
                "name": str(guardian.get("guardian_name") or link.get("guardian_name") or ""),
                "phone": _intl(settings, guardian.get("mobile_number")),
            })
        own = _intl(settings, row.get("student_mobile_number"))
        phones = [item["phone"] for item in guardian_rows_for_student if item["phone"]]
        if own:
            phones.append(own)
        options.append({
            "id": key,
            "name": _student_name(row),
            "code": str(row.get("custom_student_id") or key or ""),
            "gradeName": str(row.get("custom_education_level") or ""),
            "sectionName": student_groups[0] if student_groups else "",
            "guardianName": "، ".join(item["name"] for item in guardian_rows_for_student if item["name"]),
            "guardianId": (guardian_rows_for_student[0]["id"] if guardian_rows_for_student else ""),
            "guardianNames": [item["name"] for item in guardian_rows_for_student if item["name"]],
            "phones": phones,
        })

    return {
        "students": students,
        "studentOptions": options,
        "guardians": guardians,
        "grades": [{"id": grade, "name": grade} for grade in grades],
        "sections": sections,
    }


# ── القوالب والنص ────────────────────────────────────────────────────────────
BUILTIN_TEMPLATES = [
    {"id": "sys_fee", "key": "fee_due", "name": "تذكير بقسط مستحق", "kind": "fees",
     "body": "عزيزي ولي الأمر، على الطالب {student} مبلغ {amount} مستحق السداد. نرجو التكرم بالسداد."},
    {"id": "sys_result", "key": "result", "name": "إشعار نتيجة", "kind": "results",
     "body": "نتيجة الطالب {student} في {exam}: {total} من {max} بمعدل {percent}%."},
    {"id": "sys_report", "key": "report", "name": "إشعار تقرير الحضور", "kind": "reports",
     "body": "تقرير الطالب {student} خلال آخر 30 يوماً: حاضر {present}، غائب {absent}، متأخر {late}."},
]


def templates(state) -> list:
    rows = [dict(row) for row in state.get("messageTemplates") or []]
    keys = {str(row.get("key") or "") for row in rows}
    for row in BUILTIN_TEMPLATES:
        if row["key"] not in keys:
            rows.append(dict(row))
    return rows


def _render(body, recipient, facts=None) -> str:
    facts = facts or {}
    fees = facts.get("fees") or {}
    results = facts.get("results") or {}
    attendance = facts.get("attendance") or {}
    total = num(results.get("total"))
    maximum = num(results.get("max")) or 100
    try:
        text = str(body or "").format(
            student=recipient.get("studentName") or "",
            guardian=recipient.get("guardianName") or "",
            grade=recipient.get("gradeName") or "",
            section=recipient.get("sectionName") or "",
            school=_school_name() or "المدرسة",
            amount=round(num(fees.get("due")), 2),
            date=str(frappe.utils.today()),
            exam=results.get("plan") or "الامتحان",
            total=round(total, 2),
            max=round(maximum, 2),
            percent=round(total * 100.0 / maximum, 1) if maximum else 0,
            present=int(num(attendance.get("present"))),
            absent=int(num(attendance.get("absent"))),
            late=int(num(attendance.get("late"))),
        )
    except (KeyError, IndexError, ValueError):
        text = str(body or "")
    return text


def _facts() -> dict:
    return {"fees": _load_fees(), "results": _load_results(), "attendance": _load_attendance()}


def _fact_for(facts, student_id) -> dict:
    return {
        "fees": {"due": (facts.get("fees") or {}).get(student_id, 0.0)},
        "results": (facts.get("results") or {}).get(student_id) or {},
        "attendance": (facts.get("attendance") or {}).get(student_id) or {},
    }


# ── الإرسال ─────────────────────────────────────────────────────────────────
def _cloud_send(settings, number, body):
    phone_id = str(settings.get("whatsappPhoneId") or "").strip()
    token = str(settings.get("whatsappToken") or "").strip()
    if not (phone_id and token):
        return False, "لم تُضبط بيانات واتساب السحابي", ""
    url = "https://graph.facebook.com/v20.0/%s/messages" % phone_id
    payload = {"messaging_product": "whatsapp", "to": number, "type": "text",
               "text": {"preview_url": False, "body": body}}
    try:
        response = requests.post(url, timeout=15, json=payload,
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    except Exception as exc:  # noqa: BLE001
        return False, "تعذر الاتصال بخدمة واتساب: %s" % exc, ""
    if response.status_code >= 400:
        return False, "رفضت خدمة واتساب الإرسال (%s)" % response.status_code, ""
    message_id = ""
    try:
        payload = response.json()
        message_id = str(((payload.get("messages") or [{}])[0] or {}).get("id") or "")
    except Exception:  # noqa: BLE001
        message_id = ""
    return True, "", message_id


def _sms_send(settings, number, body):
    if not settings.get("smsEnabled"):
        return False, "قناة SMS غير مفعّلة", ""
    try:
        from frappe.core.doctype.sms_settings.sms_settings import send_sms

        send_sms([number], body, sender=str(settings.get("smsSender") or ""))
        return True, "", ""
    except Exception as exc:  # noqa: BLE001
        return False, "تعذر إرسال SMS: %s" % exc, ""


def _deliver(settings, number, body, channel):
    """يرسل رسالة ويرجع (نجح، السبب، معرّف الرسالة لمتابعة التسليم)."""
    if channel == "sms":
        return _sms_send(settings, number, body)
    mode = str(settings.get("whatsappMode") or "link")
    if mode == "bridge":
        result = _bridge_post(settings, "/send", {"to": number, "text": body})
        if result and result.get("ok"):
            return True, "", str(result.get("id") or "")
        return False, str((result or {}).get("error") or "الوسيط المحلي غير متاح"), ""
    if mode == "cloud":
        return _cloud_send(settings, number, body)
    return False, "قناة الرابط المباشر لا ترسل تلقائياً", ""


def _log(state, rows, channel, message):
    log_rows = state.setdefault("messages", [])
    stamp = frappe.utils.now()
    for recipient in rows[:300]:
        log_rows.append({
            "id": "msg_%s_%d" % (stamp.replace(" ", "").replace(":", "").replace("-", "")[-10:], len(log_rows)),
            "to": recipient.get("phone"),
            "studentId": recipient.get("studentId") or "",
            "studentName": recipient.get("studentName") or "",
            "guardianName": recipient.get("guardianName") or "",
            "body": message,
            "channel": channel,
            "status": recipient.get("status") or "queued",
            "statusAt": stamp,
            "messageId": recipient.get("messageId") or "",
            "error": recipient.get("error") or "",
            "createdAt": stamp,
            "by": frappe.session.user,
        })
    if len(log_rows) > 4000:
        del log_rows[:len(log_rows) - 4000]


# ── واجهات الخادم ───────────────────────────────────────────────────────────
@frappe.whitelist()
def render_panel():
    """يرجع ترميز لوحة الربط لصفحة Desk (لا يعتمد على جلسة الموقع)."""
    _require_manager()
    html = frappe.render_template("templates/includes/whatsapp_link_panel.html", {})
    try:
        csrf = frappe.sessions.get_csrf_token()
    except Exception:  # noqa: BLE001 - خارج سياق الطلب لا توجد جلسة
        csrf = frappe.local.session.get("csrf_token") if getattr(frappe.local, "session", None) else ""
    return {"html": html, "csrf_token": csrf or ""}


@frappe.whitelist()
def get_panel():
    _require_manager()
    state = _state()
    settings = _settings(state)
    _refresh_statuses(state, settings)
    catalog = _catalog()
    rows = _recipients(source=settings.get("parentNumberSource"))
    all_students = catalog["students"]

    bridge = {}
    if str(settings.get("whatsappMode") or "link") == "bridge":
        status = _bridge_get(settings, "/status")
        bridge = {"whatsappMode": "bridge", "bridgeOnline": status is not None,
                  "bridgeLinked": bool((status or {}).get("connected") or (status or {}).get("linked")),
                  "bridgeUser": str((status or {}).get("user") or "")}
    else:
        bridge = {"whatsappMode": str(settings.get("whatsappMode") or "link")}

    return {
        "ok": True,
        "school": _school_name(),
        "settings": {key: value for key, value in settings.items() if key != "whatsappToken"},
        "hasToken": bool(settings.get("whatsappToken")),
        "qr": _qr_panel(settings),
        "bridge": bridge,
        "grades": catalog["grades"],
        "sections": catalog["sections"],
        "students": catalog["studentOptions"],
        "guardians": catalog["guardians"],
        "counts": {
            "students": len(all_students),
            "withNumber": len({row.get("studentId") for row in rows}),
            "withoutNumber": max(0, len(all_students) - len({row.get("studentId") for row in rows})),
        },
        "phones": len(rows),
        "recipients": rows[:60],
        "templates": templates(state),
        "messages": _with_status(sorted(state.get("messages") or [],
                                         key=lambda row: str(row.get("createdAt") or ""),
                                         reverse=True)[:40], settings),
    }


@frappe.whitelist()
def save_settings(values):
    _require_manager()
    if isinstance(values, str):
        values = frappe.parse_json(values) or {}
    state = _state()
    settings = state.setdefault("settings", {})
    for key in SETTING_KEYS:
        if key in values:
            settings[key] = values.get(key)
    store.save(state)
    return {"ok": True, "message": "حُفظت إعدادات الربط", "qr": _qr_panel(_settings(_state()))}


@frappe.whitelist()
def refresh_qr():
    _require_manager()
    return {"ok": True, "qr": _qr_panel(_settings(_state()))}


@frappe.whitelist()
def start_bridge():
    """يشغّل وسيط واتساب المحلي من الواجهة: يثبّت الحزم إن لزم ثم يبدأ الوسيط."""
    _require_manager()
    state = _state()
    settings = _settings(state)
    if str(settings.get("whatsappMode") or "") != "bridge":
        # الضغط على زر الوسيط يعني اختياره، فيظهر رمز QR فور جهوزه.
        state.setdefault("settings", {})["whatsappMode"] = "bridge"
        store.save(state)
    status = _bridge_get(settings, "/status", timeout=3.0)
    if status is not None:
        return _bridge_response(status)

    installing = not _bridge_deps_ok()
    if _bridge_pid():
        return _bridge_pending(installing)

    node = _node_bin()
    if not node:
        return {"ok": False, "online": False,
                "message": "لم يُعثر على Node.js على الخادم؛ ثبّته أو شغّل الوسيط يدوياً"}
    if _node_major(node) < MIN_NODE_MAJOR:
        return {"ok": False, "online": False,
                "message": "إصدار Node.js على الخادم أقل من 18؛ ثبّت Node.js 18 أو أحدث"}
    entry = os.path.join(BRIDGE_DIR, "server.js")
    if not os.path.exists(entry):
        return {"ok": False, "online": False, "message": "ملف الوسيط غير موجود: %s" % entry}

    # على سيرفر جديد لا يوجد node_modules: نثبّت الحزم مرة واحدة ثم نبدأ الوسيط.
    node_dir = os.path.dirname(node)
    command = "export PATH=%s:$PATH" % shlex.quote(node_dir)
    if installing:
        npm = _npm_bin(node)
        if not npm:
            return {"ok": False, "message": "حزم الوسيط غير مثبتة ولم يُعثر على npm؛ "
                                            "ثبّت npm أو انسخ مجلد node_modules من سيرفر يعمل"}
        # --ignore-scripts يتجاوز فحص preinstall في Baileys الذي يرفض Node 18؛
        # الوسيط نفسه يضيف بديل globalThis.crypto الناقص في Node 18.
        command += " && %s install --omit=dev --no-audit --no-fund --ignore-scripts" % shlex.quote(npm)
    command += " && exec %s server.js" % shlex.quote(node)

    try:
        with open(BRIDGE_LOG, "ab") as log:
            log.write(("\n=== %s | %s\n" % (frappe.utils.now(), command)).encode("utf-8"))
            log.flush()
            proc = subprocess.Popen(
                ["bash", "-lc", command],
                cwd=BRIDGE_DIR,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        with open(BRIDGE_PID_FILE, "w") as fh:
            fh.write(str(proc.pid))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "online": False, "message": "تعذر تشغيل الوسيط: %s" % exc}

    # ننتظر حتى يفتح الوسيط منفذه. التثبيت الأول قد يطول، فتتابع الصفحة الحالة بنفسها.
    for _ in range(8 if installing else 25):
        time.sleep(1.0)
        status = _bridge_get(settings, "/status", timeout=2.0)
        if status is not None:
            return _bridge_response(status)
        if not _bridge_pid():
            return _bridge_failed()
    return _bridge_pending(installing) if _bridge_pid() else _bridge_failed()


@frappe.whitelist()
def bridge_status():
    """حالة تشغيل الوسيط لمتابعة زر التشغيل أثناء التثبيت أو الإقلاع."""
    _require_manager()
    settings = _settings(_state())
    status = _bridge_get(settings, "/status", timeout=2.0)
    if status is not None:
        return _bridge_response(status)
    if _bridge_pid():
        return _bridge_pending(not _bridge_deps_ok())
    return _bridge_failed()


@frappe.whitelist()
def test_connection(to=""):
    """اختبار الاتصال بالوسيط، وإرسال رسالة اختبار حقيقية عند تحديد رقم."""
    _require_manager()
    settings = _settings(_state())
    status = _bridge_get(settings, "/status", timeout=6.0)
    if status is None:
        return {"ok": False, "online": False, "linked": False,
                "message": "الوسيط غير متاح على %s — اضغط «تشغيل الوسيط المحلي» أولاً" % _bridge_base(settings)}

    linked = bool(status.get("connected") or status.get("linked"))
    phone = str(status.get("user") or "")
    uptime = int(num(status.get("uptimeSeconds"), 0))
    result = {"ok": linked, "online": True, "linked": linked, "user": phone,
              "uptimeSeconds": uptime}
    if not linked:
        result["message"] = ("الوسيط يعمل لكن واتساب غير مربوط؛ امسح رمز الربط. %s"
                             % str(status.get("error") or ""))
        return result

    number = _intl(settings, to) if str(to or "").strip() else ""
    if not number:
        result["message"] = "الاتصال سليم — واتساب مربوط%s والوسيط يعمل منذ %d ثانية" % (
            (" بالرقم " + phone) if phone else "", uptime)
        return result

    stamp = frappe.utils.now()
    text = "رسالة اختبار من %s — %s" % (_school_name() or "نظام المدارس", stamp)
    sent = _bridge_post(settings, "/send", {"to": number, "text": text}, timeout=30.0)
    if not (sent and sent.get("ok")):
        result["ok"] = False
        result["message"] = "الوسيط متصل لكن فشل الإرسال: %s" % str((sent or {}).get("error") or "سبب غير معروف")
        return result

    message_id = str(sent.get("id") or "")
    final = "sent"
    for _ in range(10):
        time.sleep(1.5)
        receipt = _bridge_receipts(settings).get(message_id) if message_id else None
        if receipt and receipt.get("status"):
            final = str(receipt.get("status"))
        if final in ("delivered", "read", "failed"):
            break

    result.update({"ok": final != "failed", "messageId": message_id, "status": final,
                   "statusText": _status_text(final), "to": number,
                   "message": "أُرسلت رسالة اختبار إلى %s — الحالة: %s" % (number, _status_text(final))})
    return result


@frappe.whitelist()
def preview_recipients(grade_id="", section_id="", source="", student_id="", guardian_id=""):
    _require_manager()
    rows = _recipients(grade_id=grade_id, section_id=section_id, source=source,
                       student_id=student_id, guardian_id=guardian_id)
    return {"ok": True, "count": len(rows), "recipients": rows[:120]}


@frappe.whitelist()
def send_message(kind="custom", grade_id="", section_id="", source="", channel="whatsapp",
                 template="", body="", dry_run=0, student_id="", guardian_id=""):
    _require_manager()
    if channel not in ("whatsapp", "sms"):
        frappe.throw("قناة الإرسال غير صحيحة")
    state = _state()
    settings = _settings(state)
    rows = _recipients(grade_id=grade_id, section_id=section_id, source=source,
                       student_id=student_id, guardian_id=guardian_id)
    if not rows:
        return {"ok": False, "message": "لا يوجد أولياء أمور بأرقام جوال مطابقة"}

    text = str(body or "").strip()
    if not text and template:
        chosen = next((row for row in templates(state)
                       if str(row.get("key") or "") == template or str(row.get("id") or "") == template), None)
        text = (chosen or {}).get("body") or ""
    if not text:
        return {"ok": False, "message": "نص الرسالة مطلوب"}

    facts = _facts()
    preview = [_render(text, row, _fact_for(facts, row["studentId"])) for row in rows[:3]]
    if int(num(dry_run, 0)):
        return {"ok": True, "dryRun": True, "count": len(rows), "preview": preview}

    delivered = 0
    failed = 0
    waiting = 0
    reason = ""
    for row in rows[:300]:
        message = _render(text, row, _fact_for(facts, row["studentId"]))
        sent, why, message_id = _deliver(settings, row.get("phone"), message, channel)
        row["messageId"] = message_id or ""
        row["error"] = ""
        if sent:
            row["status"] = "sent"
            delivered += 1
        elif _is_waiting(settings, channel):
            row["status"] = "queued"
            waiting += 1
        else:
            row["status"] = "failed"
            row["error"] = str(why or "")
            failed += 1
            reason = reason or str(why or "")
        _log(state, [row], channel, message)

    store.save(state)
    summary = "أُرسلت %d رسالة" % delivered
    if waiting:
        summary += "، و%d في الانتظار" % waiting
    if failed:
        summary += "، و%d لم تُرسَل" % failed
        if reason:
            summary += " — سبب الفشل: " + reason
    return {
        "ok": True,
        "count": len(rows[:300]),
        "delivered": delivered,
        "failed": failed,
        "queued": waiting,
        "message": summary,
        "preview": preview,
    }


@frappe.whitelist()
def messages(limit=100):
    _require_manager()
    state = _state()
    _refresh_statuses(state, _settings(state))
    rows = sorted(state.get("messages") or [],
                  key=lambda row: str(row.get("createdAt") or ""), reverse=True)
    return {"ok": True, "messages": _with_status(rows[: max(1, min(int(num(limit, 100)), 400))],
                                                 _settings(state))}


@frappe.whitelist()
def resend_pending(limit=30, refresh=1):
    """يعيد إرسال الرسائل المعلقة بعد تصحيح أرقامها إلى الصيغة الدولية.

    يأخذ أحدث رسالة لكل طالب لم تصل إلى «تم التسليم»، يطبّع رقمها، ويجدد مفتاح
    التشفير مع جهاز المستلم (refresh) لأن الرسائل العالقة غالباً لم تُفكّ عنده.
    """
    _require_manager()
    state = _state()
    settings = _settings(state)
    if str(settings.get("whatsappMode") or "link") != "bridge":
        return {"ok": False, "message": "إعادة الإرسال تحتاج وسيط الواتساب المحلي"}

    latest = {}
    for row in state.get("messages") or []:
        if str(row.get("channel") or "") != "whatsapp":
            continue
        if str(row.get("status") or "") in ("delivered", "read"):
            continue
        key = str(row.get("studentId") or row.get("to") or "")
        stamp = str(row.get("createdAt") or "")
        if key and (key not in latest or stamp > str(latest[key].get("createdAt") or "")):
            latest[key] = row

    rows = sorted(latest.values(), key=lambda item: str(item.get("createdAt") or ""))
    rows = rows[-max(1, int(num(limit, 30))):]
    if not rows:
        return {"ok": True, "sent": 0, "failed": 0, "message": "لا توجد رسائل معلقة"}

    known = {str(item.get("phone") or "") for item in _recipients()} - {""}
    sent = failed = 0
    skipped = 0
    problems = []
    for row in rows:
        number = _intl(settings, row.get("to")) or str(row.get("to") or "")
        body = str(row.get("body") or "").strip()
        if not (number and body):
            continue
        if known and number not in known:
            row["status"] = "failed"
            row["statusAt"] = frappe.utils.now()
            row["error"] = "رقم غير مسجل لأي ولي أمر في النظام — صحّح رقم ولي الأمر ثم أعد المحاولة"
            skipped += 1
            continue
        result = _bridge_post(settings, "/send",
                              {"to": number, "text": body,
                               "refresh": 1 if int(num(refresh, 1)) else 0}, timeout=30.0)
        row["to"] = number
        row["statusAt"] = frappe.utils.now()
        if result and result.get("ok"):
            row["messageId"] = str(result.get("id") or "")
            row["status"] = "sent"
            row["error"] = ""
            sent += 1
        else:
            row["status"] = "failed"
            row["error"] = str((result or {}).get("error") or "الوسيط المحلي غير متاح")
            failed += 1
            problems.append("%s — %s" % (number, row["error"]))
    store.save(state)

    summary = "أُعيد إرسال %d رسالة" % sent
    if failed:
        summary += "، و%d تعذر إرسالها" % failed
    if skipped:
        summary += "، و%d رقمها غير مسجّل في النظام" % skipped
    return {"ok": sent > 0, "sent": sent, "failed": failed, "skipped": skipped,
            "count": len(rows), "message": summary, "problems": problems[:10]}


def auto_dispatch():
    """إرسال تلقائي لتذكيرات الأقساط المستحقة عند اختيار الوضع التلقائي."""
    try:
        state = _state()
        settings = _settings(state)
        if not settings.get("whatsappNotifyFees"):
            return 0
        if str(settings.get("whatsappSendMode") or "manual") != "auto":
            return 0
        facts = {"fees": _load_fees(), "results": {}, "attendance": {}}
        rows = [row for row in _recipients()
                if num((facts["fees"] or {}).get(row["studentId"])) > 0]
        sent = 0
        for row in rows[:300]:
            message = _render("عزيزي ولي الأمر، على الطالب {student} مبلغ {amount} مستحق السداد.",
                              row, _fact_for(facts, row["studentId"]))
            ok, _reason, message_id = _deliver(settings, row.get("phone"), message, "whatsapp")
            row["status"] = "sent" if ok else "queued"
            row["messageId"] = message_id or ""
            _log(state, [row], "whatsapp", message)
            sent += 1
        if sent:
            store.save(state)
        return sent
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "whatsapp_link: auto_dispatch")
        return 0

"""تسجيل الدخول من صفحة نظام المدارس الذكي (/schools-login).

الصفحة الواحدة تخدم حسابين:
1) حساب النظام المستقل (مستخدمو /schoolspro المخزّنون في مجموعة users): يُتحقق
   من كلمة المرور ويعيد توكن الجلسة، فتُفتح الواجهة المبسطة مباشرة.
2) حساب ERPNext (Desk): تُفتح جلسة فرابي ويُعاد المستخدم إلى مساحة عمل
   «🏫 نظام المدارس الذكي» بدل الصفحة الرئيسية.
"""
from __future__ import annotations

import frappe
from frappe.auth import LoginManager
from frappe.desk.utils import slug

from . import engine, store
from .utils import hash_password, is_legacy_plain, sign_token, verify_password

ROOT = "🏫 نظام المدارس الذكي"
SCHOOLSPRO_PATH = "/schoolspro"
DESK_PREFIXES = ("/app", "/schools-login")
MAX_ATTEMPTS = 8
LOCK_WINDOW = 15 * 60


def _workspace_path():
    """مسار مساحة المدارس لكل من يملك عرض مساحات العمل، وإلا الصفحة الرئيسية.

    لا نشترط صلاحية Page: مساحة العمل تُعرض لكل من يملك Workspace read،
    ومستخدم الديسك يملكها، فكان اشتراط Page هو ما يدفعه إلى /app.
    """
    try:
        if frappe.db.exists("Workspace", ROOT) and frappe.has_permission("Workspace", "read", doc=ROOT):
            return "/app/%s" % slug(ROOT)
    except Exception:  # noqa: BLE001 - لا نُفشل الدخول بسبب فحص الصلاحية
        pass
    return "/app"


def _target(redirect_to):
    """نقبل مسارات الديسك الداخلية فقط لمنع إعادة التوجيه المفتوح."""
    path = str(redirect_to or "").strip()
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        return ""
    return path if path.startswith(DESK_PREFIXES) else ""


def _find_schools_user(usr):
    name = str(usr or "").strip().lower()
    if not name:
        return None
    for user in store.load_state().get("users") or []:
        if name in (str(user.get("username") or "").lower(), str(user.get("email") or "").lower()):
            return user
    return None


def _attempt_key(usr):
    address = frappe.local.request.remote_addr if getattr(frappe.local, "request", None) else ""
    return "schools_login:%s:%s" % (address, str(usr).lower())


def _sign_in_schoolspro(usr, pwd):
    """يعيد نتيجة الدخول لمستخدم النظام المستقل، أو None إن لم يكن مسجّلاً فيه."""
    user = _find_schools_user(usr)
    if not user:
        return None

    cache = frappe.cache()
    key = _attempt_key(usr)
    if (cache.get_value(key) or 0) >= MAX_ATTEMPTS:
        frappe.throw("تم إيقاف المحاولات مؤقتاً. أعد المحاولة بعد 15 دقيقة")

    stored = user.get("passwordHash") or user.get("password")
    if user.get("disabled") or not verify_password(pwd, stored):
        cache.set_value(key, (cache.get_value(key) or 0) + 1, expires_in_sec=LOCK_WINDOW)
        frappe.throw("اسم المستخدم أو كلمة المرور غير صحيحة")
    cache.delete_value(key)

    if is_legacy_plain(stored):
        user["passwordHash"] = hash_password(pwd)
        user.pop("password", None)
    user["lastLoginAt"] = engine.now_iso()
    state = store.load_state()
    engine.add_audit(state, user, "login", "users", "users", user.get("id"), "تسجيل دخول ناجح")
    store.save(state)

    return {
        "mode": "schoolspro",
        "redirect": SCHOOLSPRO_PATH,
        "token": sign_token(store.get_secret(), {"uid": user["id"], "role": user.get("role")}, 12 * 3600),
        "user": user.get("name") or user.get("username") or "",
    }


def _sign_in_desk(usr, pwd):
    login_manager = LoginManager()
    login_manager.authenticate(user=usr, pwd=pwd)
    login_manager.post_login()
    return {"mode": "desk", "redirect": _workspace_path(), "user": frappe.session.user}


@frappe.whitelist(allow_guest=True)
def sign_in(usr=None, pwd=None, redirect_to=None):
    usr = (usr or "").strip()
    if not usr or not pwd:
        frappe.throw("أدخل اسم المستخدم وكلمة المرور")

    result = _sign_in_schoolspro(usr, pwd)
    if result:
        return result

    result = _sign_in_desk(usr, pwd)
    target = _target(redirect_to)
    if target:
        result["redirect"] = target
    return result

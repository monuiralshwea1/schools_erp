"""إعداد نظام المدارس الذكي بعد التثبيت أو الترحيل."""
from __future__ import annotations

import frappe

from schools_erp.instructor_log import ensure_page
from schools_erp.schools_guide import ensure_page as ensure_guide_page
from schools_erp.whatsapp_link import ensure_page as ensure_whatsapp_page

from . import store, translations, workspaces


def prune_orphan_accounting_dimensions():
    """يحذف أبعاد المحاسبة التي لم يعد نوع مستندها موجوداً (مثل Campus).

    بقاء بعد كهذا يجعل كل نموذج يستدعي أبعاد المحاسبة يفشل بالخطأ
    «DocType Campus غير موجود»، ويتكرر بعد أي إعادة بناء أو تحديث، لذلك
    يُنفَّذ التنظيف تلقائياً بعد كل ترحيل بدل معالجته يدوياً.
    """
    if not frappe.db.table_exists("Accounting Dimension", cached=False):
        return []
    removed = []
    for row in frappe.get_all("Accounting Dimension", fields=["name", "document_type"]):
        document_type = (row.get("document_type") or "").strip()
        if document_type and frappe.db.exists("DocType", document_type):
            continue
        # الحذف المباشر يتجاوز on_trash (الذي يضع مهمة في الطابور الطويل)
        # لأن نوع المستند غير موجود أصلاً فلا شيء يُنظَّف في مخططه.
        frappe.db.delete("Accounting Dimension", {"name": row.get("name")})
        removed.append(row.get("name"))
    if removed:
        frappe.db.commit()
        frappe.clear_cache()
        frappe.log_error(
            "schools_erp: حُذفت أبعاد محاسبة يتيمة: %s" % ", ".join(removed),
            "Schools Pro: orphan accounting dimensions",
        )
    return removed


def after_install():
    store.ensure_state_row()
    ensure_page()
    ensure_guide_page()
    ensure_whatsapp_page()
    try:
        workspaces.install()
    except Exception:  # noqa: BLE001 - لا نُفشل التثبيت بسبب مساحات العمل
        frappe.log_error(frappe.get_traceback(), "schools_erp: install workspaces")
    try:
        translations.apply()
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "schools_erp: apply translations")
    try:
        prune_orphan_accounting_dimensions()
    except Exception:  # noqa: BLE001 - التنظيف لا يجب أن يُفشل التثبيت
        frappe.log_error(frappe.get_traceback(), "schools_erp: prune accounting dimensions")
    frappe.db.commit()


def after_migrate():
    store.ensure_state_row()
    ensure_page()
    ensure_guide_page()
    ensure_whatsapp_page()
    try:
        workspaces.ensure()
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "schools_erp: ensure workspaces")
    try:
        prune_orphan_accounting_dimensions()
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "schools_erp: prune accounting dimensions")
    frappe.db.commit()

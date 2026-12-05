"""سياق صفحة ربط واتساب المدرسة (/whatsapp-link)."""
from __future__ import annotations

import frappe

from schools_erp.assets import asset


def get_context(context):
    context.no_cache = 1
    no_cache = 1  # noqa: F841 — يقرأها نظام مواقع الفرابي
    context.title = "ربط واتساب المدرسة — نظام المدارس الذكي"
    context.page_title = context.title
    context.logged_in = frappe.session.user not in (None, "", "Guest")
    try:
        context.csrf_token = frappe.sessions.get_csrf_token()
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "whatsapp-link: csrf_token")
        context.csrf_token = ""
    context.asset_css = asset("/assets/schools_erp/css/whatsapp_link.css")
    context.asset_js = asset("/assets/schools_erp/js/whatsapp_link_panel.js")
    context.school_name = ""
    for field in ("school_name", "school", "institution_name"):
        try:
            value = frappe.db.get_single_value("Education Settings", field)
        except Exception:  # noqa: BLE001
            value = None
        if value:
            context.school_name = str(value)
            break
    return context

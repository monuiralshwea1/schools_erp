"""سياق صفحة تسجيل الدخول الخاصة بنظام المدارس الذكي (/schools-login)."""
from __future__ import annotations

import frappe


def get_context(context):
    context.no_cache = 1
    no_cache = 1  # noqa: F841 — يقرأها نظام مواقع الفرابي
    context.title = "تسجيل الدخول — نظام المدارس الذكي"
    context.page_title = "تسجيل الدخول — نظام المدارس الذكي"
    try:
        context.csrf_token = frappe.sessions.get_csrf_token()
    except Exception:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "Schools Pro: login csrf_token")
        context.csrf_token = ""
    try:
        context.school_name = frappe.db.get_single_value("Education Settings", "school_name") or ""
    except Exception:  # noqa: BLE001
        context.school_name = ""
    context.logged_user = frappe.session.user if frappe.session.user != "Guest" else ""
    return context

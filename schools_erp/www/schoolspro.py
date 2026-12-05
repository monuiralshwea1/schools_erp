"""سياق صفحة نظام المدارس الذكي (www/schoolspro.html)."""
from __future__ import annotations

import frappe


def get_context(context):
    context.no_cache = 1
    no_cache = 1  # noqa: F841 — يقرأها نظام مواقع الفرابي
    try:
        context.csrf_token = frappe.sessions.get_csrf_token()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Schools Pro: csrf_token")
        context.csrf_token = ""
    return context

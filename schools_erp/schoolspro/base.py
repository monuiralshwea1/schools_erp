"""أساس واجهة نظام المدارس الذكي: الأخطاء والسياق وسجل المسارات."""
from __future__ import annotations

import re

import frappe

from . import engine, store
from .defaults import resolved_settings


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class Ctx:
    def __init__(self, method, path, body, query, state):
        self.method = method
        self.path = path
        self.body = body or {}
        self.query = query or {}
        self.state = state
        self.user = None
        self.token = ""
        self.settings = resolved_settings(state)

    def audit(self, action, module, collection, record_id, details):
        engine.add_audit(self.state, self.user, action, module, collection, record_id, details)

    def require(self, module, action="view"):
        if not engine.has_permission(self.state, self.user, module, action):
            raise ApiError("لا تملك صلاحية لهذا الإجراء", 403)

    def commit(self):
        store.save(self.state)


ROUTES = []


def route(method, pattern, auth=True):
    def decorator(fn):
        ROUTES.append((method, re.compile("^%s$" % pattern), fn, auth))
        return fn
    return decorator


def find(rows, record_id):
    return next((row for row in rows or [] if row.get("id") == record_id), None)


def require_record(rows, record_id, label="السجل"):
    record = find(rows, record_id)
    if not record:
        raise ApiError("%s غير موجود" % label, 404)
    return record


def current_year(state):
    return engine.current_year(state)


def audit(ctx, action, module, collection, record_id, details):
    engine.add_audit(ctx.state, ctx.user, action, module, collection, record_id, details)

"""ربط أجهزة البصمة بالحضور: الأجهزة والوسيط والبصمات الواردة والمزامنة.

طريقة العمل نفسها المعتمدة في نظام الموارد البشرية: جهاز البصمة في الفرع
(أو برنامج الوسيط BiometricBridge) يرسل البصمات إلى هذا المسار بمفتاح الجهاز،
ثم تُحوَّل البصمات إلى سجل حضور الموظفين مع التأخير والانصراف.
"""
from __future__ import annotations

import re
from datetime import datetime

from .base import ApiError, find, require_record, route
from . import engine
from .utils import date_only, num, round2, today_iso, uid

PUNCH_DIRECTIONS = {"in": "دخول", "out": "خروج", "auto": "تلقائي"}


def _devices(state):
    return state.setdefault("biometricDevices", [])


def _punches(state):
    return state.setdefault("biometricPunches", [])


def _minutes(value):
    """'07:45' → 465"""
    match = re.match(r"^(\d{1,2}):(\d{2})", str(value or ""))
    if not match:
        return 0
    return int(match.group(1)) * 60 + int(match.group(2))


def _stamp(value):
    """يطبع وقت البصمة بصيغة ISO مقتطعة مع تجاهل الصيغ غير الصحيحة."""
    text = str(value or "").strip()
    if not text:
        return ""
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text[:19], pattern).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})", text)
    if match:
        return "%s-%s-%s %s:%s:00" % match.groups()
    return ""


def _staff_match(state, punch):
    staff = state.get("staff") or []
    staff_id = str((punch or {}).get("staffId") or "")
    if staff_id:
        row = find(staff, staff_id)
        if row:
            return row
    code = str((punch or {}).get("code") or (punch or {}).get("biometricId") or "").strip()
    if not code:
        return None
    return next((row for row in staff if str(row.get("biometricId") or "").strip() == code
                 or str(row.get("code") or "").strip().lower() == code.lower()), None)


def _save_punch(state, device, punch):
    stamp = _stamp((punch or {}).get("at") or (punch or {}).get("time"))
    if not stamp:
        return None
    staff = _staff_match(state, punch)
    row = {
        "id": uid("bp_"),
        "deviceId": device.get("id") or "",
        "deviceName": device.get("name") or "",
        "serial": device.get("serial") or "",
        "staffId": (staff or {}).get("id") or "",
        "staffName": (staff or {}).get("name") or "",
        "staffCode": (staff or {}).get("code") or str((punch or {}).get("code") or ""),
        "at": stamp,
        "date": stamp[:10],
        "time": stamp[11:16],
        "direction": (punch or {}).get("direction") or "auto",
        "verifyMode": (punch or {}).get("verifyMode") or "fingerprint",
        "source": "device",
        "createdAt": engine.now_iso(),
    }
    rows = _punches(state)
    duplicate = next((item for item in rows if item.get("staffCode") == row["staffCode"]
                      and item.get("at") == row["at"] and item.get("deviceId") == row["deviceId"]), None)
    if duplicate:
        return duplicate
    rows.append(row)
    if len(rows) > 20000:
        del rows[:len(rows) - 20000]
    return row


@route("GET", r"/biometric/summary")
def biometric_summary(ctx):
    ctx.require("staff", "view")
    state = ctx.state
    today = today_iso()
    punches = [row for row in _punches(state) if row.get("date") == today]
    devices = _devices(state)
    staff = [row for row in state.get("staff") or [] if row.get("status") != "inactive"]
    mapped = [row for row in staff if str(row.get("biometricId") or "").strip()]
    attendance = [row for row in state.get("staffAttendance") or [] if row.get("date") == today]
    return {"data": {
        "devices": len(devices), "activeDevices": len([row for row in devices if row.get("active", True)]),
        "todayPunches": len(punches),
        "unmappedPunches": len([row for row in punches if not row.get("staffId")]),
        "staff": len(staff), "mappedStaff": len(mapped),
        "present": len([row for row in attendance if row.get("status") == "present"]),
        "late": len([row for row in attendance if row.get("status") == "late"]),
        "absent": len([row for row in attendance if row.get("status") == "absent"]),
        "lastPunchAt": max([row.get("at") or "" for row in _punches(state)] or [""]),
        "workStart": ctx.settings.get("workStart") or "07:30",
        "workEnd": ctx.settings.get("workEnd") or "14:00",
        "graceMinutes": num(ctx.settings.get("graceMinutes"), 10),
    }}


@route("GET", r"/biometric/devices")
def biometric_devices(ctx):
    ctx.require("staff", "view")
    state = ctx.state
    today = today_iso()
    rows = []
    for device in _devices(state):
        device_punches = [row for row in _punches(state) if row.get("deviceId") == device.get("id")]
        rows.append({**device, "apiKey": device.get("apiKey") or "",
                     "todayPunches": len([row for row in device_punches if row.get("date") == today]),
                     "totalPunches": len(device_punches),
                     "lastPunchAt": max([row.get("at") or "" for row in device_punches] or [""])})
    rows.sort(key=lambda row: str(row.get("name") or ""))
    return {"data": rows, "directions": [{"value": key, "label": label}
                                         for key, label in PUNCH_DIRECTIONS.items()]}


@route("POST", r"/biometric/devices/save")
def biometric_device_save(ctx):
    ctx.require("staff", "add" if not ctx.body.get("id") else "edit")
    rows = _devices(ctx.state)
    device_id = str(ctx.body.get("id") or "").strip()
    current = find(rows, device_id) if device_id else None
    if device_id and not current:
        raise ApiError("الجهاز غير موجود", 404)
    name = str(ctx.body.get("name") or (current or {}).get("name") or "").strip()
    if not name:
        raise ApiError("اسم الجهاز مطلوب")
    serial = str(ctx.body.get("serial") or (current or {}).get("serial") or "").strip()
    if not serial:
        raise ApiError("الرقم التسلسلي للجهاز مطلوب")
    for row in rows:
        if row.get("serial") == serial and row.get("id") != device_id:
            raise ApiError("الرقم التسلسلي مستخدم لجهاز آخر")
    import secrets

    payload = {
        "name": name, "serial": serial,
        "ip": str(ctx.body.get("ip") or (current or {}).get("ip") or "").strip(),
        "port": str(ctx.body.get("port") or (current or {}).get("port") or "4370").strip(),
        "model": str(ctx.body.get("model") or (current or {}).get("model") or "ZKTeco").strip(),
        "branch": str(ctx.body.get("branch") or (current or {}).get("branch") or "").strip(),
        "autoSync": bool(ctx.body.get("autoSync", (current or {}).get("autoSync", True))),
        "active": ctx.body.get("active") is not False,
        "apiKey": (current or {}).get("apiKey") or secrets.token_hex(16),
        "updatedAt": engine.now_iso(),
    }
    if current:
        current.update(payload)
        row = current
    else:
        row = dict(payload)
        row["id"] = uid("dev_")
        row["createdAt"] = engine.now_iso()
        rows.append(row)
    ctx.audit("update" if current else "create", "staff", "biometricDevices", row["id"],
              "%s جهاز بصمة %s" % ("تعديل" if current else "إضافة", name))
    ctx.commit()
    return {"data": row, "message": "تم حفظ الجهاز — مفتاح الربط: %s" % row["apiKey"]}


@route("POST", r"/biometric/punch", auth=False)
def biometric_punch(ctx):
    """يستقبل البصمات من جهاز/وسيط الفرع. المصادقة بمفتاح الجهاز نفسه."""
    body = ctx.body or {}
    serial = str(body.get("serial") or body.get("deviceSerial") or "").strip()
    device_id = str(body.get("deviceId") or "").strip()
    devices = _devices(ctx.state)
    device = find(devices, device_id) if device_id else next(
        (row for row in devices if str(row.get("serial") or "") == serial), None)
    if not device:
        raise ApiError("جهاز غير مسجل — أضف الجهاز من شاشة البصمة أولاً", 403)
    token = str(body.get("token") or body.get("apiKey") or "").strip()
    if not token or token != str(device.get("apiKey") or ""):
        raise ApiError("مفتاح الجهاز غير صحيح", 403)
    if not device.get("active", True):
        raise ApiError("الجهاز موقوف", 403)
    raw = body.get("punches")
    punches = raw if isinstance(raw, list) else [body]
    saved = 0
    unmapped = 0
    for punch in punches:
        row = _save_punch(ctx.state, device, punch)
        if row:
            saved += 1
            if not row.get("staffId"):
                unmapped += 1
    device["lastPunchAt"] = engine.now_iso()
    ctx.commit()
    return {"ok": True, "saved": saved, "unmapped": unmapped,
            "message": "تم استلام %d بصمة" % saved}


@route("GET", r"/biometric/punches")
def biometric_punches(ctx):
    ctx.require("staff", "view")
    date = date_only(ctx.query.get("date"))
    device_id = str(ctx.query.get("deviceId") or "")
    staff_id = str(ctx.query.get("staffId") or "")
    status = str(ctx.query.get("status") or "")
    rows = []
    for row in _punches(ctx.state):
        if date and row.get("date") != date:
            continue
        if device_id and row.get("deviceId") != device_id:
            continue
        if staff_id and row.get("staffId") != staff_id:
            continue
        if status == "unmapped" and row.get("staffId"):
            continue
        if status == "mapped" and not row.get("staffId"):
            continue
        rows.append(row)
    rows.sort(key=lambda row: str(row.get("at") or ""), reverse=True)
    return {"data": rows[:500]}


@route("POST", r"/biometric/punches/(?P<punch_id>[^/]+)/link")
def biometric_link(ctx, punch_id):
    ctx.require("staff", "edit")
    punch = require_record(_punches(ctx.state), punch_id, "البصمة")
    staff = require_record(ctx.state.get("staff") or [], str(ctx.body.get("staffId") or ""), "الموظف")
    punch["staffId"] = staff.get("id")
    punch["staffName"] = staff.get("name")
    punch["staffCode"] = staff.get("code")
    if not staff.get("biometricId"):
        staff["biometricId"] = str(ctx.body.get("biometricId") or "").strip()
    ctx.audit("update", "staff", "biometricPunches", punch_id, "ربط بصمة بالموظف %s" % staff.get("name"))
    ctx.commit()
    return {"data": punch, "message": "تم ربط البصمة بالموظف"}


def _sync_day(state, date, settings):
    """يحوّل بصمات يوم كامل إلى سجل حضور وانصراف. يُرجع عدد السجلات."""
    start = _minutes(settings.get("workStart") or "07:30")
    grace = num(settings.get("graceMinutes"), 10)
    staff = {row.get("id"): row for row in state.get("staff") or []}
    grouped = {}
    for punch in _punches(state):
        if punch.get("date") != date or not punch.get("staffId"):
            continue
        grouped.setdefault(punch["staffId"], []).append(punch)
    if not grouped:
        return 0
    rows = state.setdefault("staffAttendance", [])
    index = {(row.get("date"), row.get("staffId")): row for row in rows}
    saved = 0
    for staff_id, punches in grouped.items():
        if staff_id not in staff:
            continue
        punches.sort(key=lambda row: str(row.get("at") or ""))
        first, last = punches[0], punches[-1]
        in_minutes = _minutes(first.get("time"))
        late = max(0, in_minutes - (start + grace))
        status = "late" if late > 0 else "present"
        payload = {
            "status": status, "minutesLate": late,
            "checkIn": first.get("time"), "checkOut": last.get("time") if len(punches) > 1 else "",
            "workedMinutes": max(0, _minutes(last.get("time")) - in_minutes) if len(punches) > 1 else 0,
            "source": "biometric", "punches": len(punches), "updatedAt": engine.now_iso(),
        }
        existing = index.get((date, staff_id))
        if existing:
            existing.update(payload)
        else:
            row = {"id": uid("satt_"), "date": date, "staffId": staff_id, "note": "",
                   "createdAt": engine.now_iso(), "by": ""}
            row.update(payload)
            rows.append(row)
            index[(date, staff_id)] = row
        saved += 1
    return saved


@route("POST", r"/biometric/sync")
def biometric_sync(ctx):
    """يحوّل بصمات يوم كامل إلى سجل حضور وانصراف للموظفين."""
    ctx.require("staff", "add")
    date = date_only(ctx.body.get("date")) or today_iso()
    saved = _sync_day(ctx.state, date, ctx.settings)
    if not saved:
        return {"data": {"saved": 0}, "message": "لا توجد بصمات مرتبطة في %s" % date}
    ctx.audit("create", "staff", "staffAttendance", "", "مزامنة بصمات %s لعدد %d موظف" % (date, saved))
    ctx.commit()
    return {"data": {"saved": saved, "date": date},
            "message": "تم ترحيل بصمات %d موظف إلى الحضور" % saved}


@route("POST", r"/biometric/devices/(?P<device_id>[^/]+)/test")
def biometric_device_test(ctx, device_id):
    """إرسال بصمة تجريبية من الجهاز للتأكد من الوصول والمزامنة."""
    ctx.require("staff", "add")
    device = require_record(_devices(ctx.state), device_id, "الجهاز")
    staff = find(ctx.state.get("staff") or [], str(ctx.body.get("staffId") or ""))
    if not staff:
        code = str(ctx.body.get("biometricId") or "").strip()
        staff = next((row for row in ctx.state.get("staff") or []
                      if code and str(row.get("biometricId") or "").strip() == code), None)
    if not staff:
        raise ApiError("اختر موظفاً مربوطاً بالبصمة أولاً")
    stamp = _stamp(ctx.body.get("at")) or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    punch = _save_punch(ctx.state, device, {
        "staffId": staff.get("id"), "code": staff.get("biometricId") or staff.get("code"),
        "at": stamp, "direction": str(ctx.body.get("direction") or "in"), "verifyMode": "test"})
    if not punch:
        raise ApiError("تعذر تسجيل البصمة التجريبية — تحقق من وقت البصمة")
    device["lastPunchAt"] = engine.now_iso()
    synced = 0
    if ctx.settings.get("biometricAutoSync") or ctx.body.get("sync"):
        synced = _sync_day(ctx.state, punch.get("date") or stamp[:10], ctx.settings)
    ctx.audit("create", "staff", "biometricPunches", punch.get("id"),
              "بصمة تجريبية للموظف %s" % staff.get("name"))
    ctx.commit()
    return {"data": {"punch": punch, "synced": synced},
            "message": "تم استلام بصمة تجريبية%s" % (" ومزامنتها إلى الحضور" if synced else "")}


@route("GET", r"/biometric/staff-map")
def biometric_staff_map(ctx):
    ctx.require("staff", "view")
    rows = []
    for staff in ctx.state.get("staff") or []:
        rows.append({"id": staff.get("id"), "code": staff.get("code"), "name": staff.get("name"),
                     "jobTitle": staff.get("jobTitle") or "",
                     "biometricId": staff.get("biometricId") or "",
                     "mapped": bool(str(staff.get("biometricId") or "").strip())})
    rows.sort(key=lambda row: str(row.get("name") or ""))
    return {"data": rows,
            "unmapped": len([row for row in rows if not row["mapped"]]),
            "total": len(rows)}


@route("POST", r"/biometric/staff-map")
def biometric_staff_map_save(ctx):
    ctx.require("staff", "edit")
    incoming = ctx.body.get("rows") or []
    if not isinstance(incoming, list):
        raise ApiError("صيغة الربط غير صحيحة")
    staff = {row.get("id"): row for row in ctx.state.get("staff") or []}
    saved = 0
    for row in incoming:
        staff_id = str((row or {}).get("id") or "")
        if staff_id not in staff:
            continue
        staff[staff_id]["biometricId"] = str((row or {}).get("biometricId") or "").strip()
        saved += 1
    ctx.audit("update", "staff", "staff", "", "تحديث أرقام البصمة لعدد %d موظف" % saved)
    ctx.commit()
    return {"data": {"saved": saved}, "message": "تم حفظ أرقام البصمة"}

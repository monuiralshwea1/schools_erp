"""المواصلات والأنشطة ومخازن المدرسة."""
from __future__ import annotations

from .base import ApiError, find, require_record, route
from . import engine
from .utils import date_only, num, round2, today_iso, uid


# ───────────────────────── المخازن ─────────────────────────
def stock_balances(state):
    balances = {}
    for move in state.get("stockMoves") or []:
        item_id = move.get("itemId")
        if not item_id:
            continue
        qty = num(move.get("qty"))
        balances[item_id] = round2(balances.get(item_id, 0) + (qty if move.get("type") == "in" else -qty))
    return balances


@route("GET", r"/stores/stock")
def stores_stock(ctx):
    ctx.require("stores", "view")
    balances = stock_balances(ctx.state)
    categories = {row.get("id"): row.get("name") for row in ctx.state.get("itemCategories") or []}
    units = {row.get("id"): row.get("name") for row in ctx.state.get("units") or []}
    rows = []
    for item in ctx.state.get("items") or []:
        qty = balances.get(item.get("id"), 0)
        cost = num(item.get("cost"), num(item.get("price")))
        rows.append({
            "id": item.get("id"), "code": item.get("code"), "name": item.get("name"),
            "category": categories.get(item.get("categoryId")) or "",
            "unit": units.get(item.get("unitId")) or "",
            "qty": qty, "minQty": num(item.get("minQty")),
            "cost": cost, "value": round2(qty * cost),
            "status": "low" if qty <= num(item.get("minQty")) else "ok",
        })
    rows.sort(key=lambda row: str(row.get("name") or ""))
    return {"data": rows,
            "totals": {"items": len(rows), "value": round2(sum(row["value"] for row in rows)),
                       "low": len([row for row in rows if row["status"] == "low"])}}


@route("POST", r"/stores/move")
def stores_move(ctx):
    ctx.require("stores", "add")
    item = require_record(ctx.state.get("items") or [], str(ctx.body.get("itemId") or ""), "الصنف")
    warehouse = require_record(ctx.state.get("warehouses") or [], str(ctx.body.get("warehouseId") or ""), "المخزن")
    move_type = str(ctx.body.get("type") or "in")
    if move_type not in ("in", "out", "adjust"):
        raise ApiError("نوع الحركة غير صحيح")
    qty = round2(num(ctx.body.get("qty")))
    if qty <= 0:
        raise ApiError("الكمية يجب أن تكون أكبر من صفر")
    balances = stock_balances(ctx.state)
    current = balances.get(item.get("id"), 0)
    if move_type == "out" and qty > current:
        raise ApiError("الكمية المتوفرة %s فقط" % current)
    if move_type == "adjust":
        qty = round2(qty - current)
        move_type = "in" if qty >= 0 else "out"
        qty = abs(qty)
        if qty == 0:
            raise ApiError("الرصيد مطابق للكمية المطلوبة")
    move = {
        "id": uid("sm_"), "date": date_only(ctx.body.get("date")) or today_iso(),
        "type": move_type, "itemId": item.get("id"), "itemName": item.get("name"),
        "warehouseId": warehouse.get("id"), "warehouseName": warehouse.get("name"),
        "qty": qty, "cost": num(item.get("cost"), num(item.get("price"))),
        "note": str(ctx.body.get("note") or "").strip(),
        "by": (ctx.user or {}).get("name") or "", "createdAt": engine.now_iso(),
    }
    ctx.state.setdefault("stockMoves", []).append(move)
    ctx.audit("create", "stores", "stockMoves", move["id"],
              "%s %s %s" % ("توريد" if move_type == "in" else "صرف", item.get("name"), qty))
    ctx.commit()
    return {"data": move, "balance": round2(current + (qty if move_type == "in" else -qty)),
            "message": "تم تسجيل حركة المخزن"}


@route("GET", r"/stores/moves")
def stores_moves(ctx):
    ctx.require("stores", "view")
    rows = sorted(ctx.state.get("stockMoves") or [], key=lambda row: str(row.get("createdAt") or ""), reverse=True)
    return {"data": rows[:300]}


# ───────────────────────── المواصلات ─────────────────────────
@route("GET", r"/transport/overview")
def transport_overview(ctx):
    ctx.require("transport", "view")
    routes = ctx.state.get("routes") or []
    subs = ctx.state.get("transportSubscriptions") or []
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    rows = []
    for route in routes:
        own = [row for row in subs if row.get("routeId") == route.get("id") and row.get("status") != "cancelled"]
        rows.append({**route, "subscribers": len(own),
                     "revenue": round2(sum(num(row.get("fee")) for row in own)),
                     "capacity": num(route.get("capacity")),
                     "seatsLeft": max(0, int(num(route.get("capacity")) - len(own)))})
    for row in subs:
        row["studentName"] = (students.get(row.get("studentId")) or {}).get("name") or ""
        row["routeName"] = (find(routes, row.get("routeId")) or {}).get("name") or ""
    return {"data": {"routes": rows, "subscriptions": subs,
                     "summary": {"routes": len(routes), "subscribers": len(
                         [row for row in subs if row.get("status") != "cancelled"]),
                         "revenue": round2(sum(num(row.get("fee")) for row in subs
                                               if row.get("status") != "cancelled"))}}}


@route("POST", r"/transport/subscribe")
def transport_subscribe(ctx):
    ctx.require("transport", "add")
    student = require_record(ctx.state.get("students") or [], str(ctx.body.get("studentId") or ""), "الطالب")
    route_row = require_record(ctx.state.get("routes") or [], str(ctx.body.get("routeId") or ""), "الخط")
    active = [row for row in ctx.state.get("transportSubscriptions") or []
              if row.get("routeId") == route_row.get("id") and row.get("status") != "cancelled"]
    if len(active) >= num(route_row.get("capacity"), 999):
        raise ApiError("الخط مكتمل العدد")
    if any(row.get("studentId") == student.get("id") and row.get("status") != "cancelled"
           for row in ctx.state.get("transportSubscriptions") or []):
        raise ApiError("الطالب مشترك في المواصلات بالفعل")
    period = str(ctx.body.get("type") or "monthly")
    direction = str(ctx.body.get("direction") or "both")
    base_fee = num(route_row.get("fee"))
    multiplier = {"both": 1.0, "go": 0.6, "return": 0.6}.get(direction, 1.0)
    period_multiplier = {"daily": 0.1, "monthly": 1.0, "yearly": 9.0}.get(period, 1.0)
    fee = num(ctx.body.get("fee")) or round2(base_fee * multiplier * period_multiplier)
    subscription = {
        "id": uid("tsub_"), "studentId": student.get("id"), "studentName": student.get("name"),
        "routeId": route_row.get("id"), "routeName": route_row.get("name"),
        "type": period, "direction": direction, "fee": fee,
        "from": date_only(ctx.body.get("from")) or today_iso(),
        "to": date_only(ctx.body.get("to")),
        "status": "active", "createdAt": engine.now_iso(),
        "by": (ctx.user or {}).get("name") or "",
    }
    ctx.state.setdefault("transportSubscriptions", []).append(subscription)
    ctx.audit("create", "transport", "transportSubscriptions", subscription["id"],
              "اشتراك %s في %s" % (student.get("name"), route_row.get("name")))
    ctx.commit()
    return {"data": subscription, "message": "تم تسجيل الاشتراك"}


@route("POST", r"/transport/subscriptions/(?P<sub_id>[^/]+)/cancel")
def transport_cancel(ctx, sub_id):
    ctx.require("transport", "edit")
    subscription = require_record(ctx.state.get("transportSubscriptions") or [], sub_id, "الاشتراك")
    subscription["status"] = "cancelled"
    subscription["cancelledAt"] = engine.now_iso()
    ctx.audit("update", "transport", "transportSubscriptions", sub_id, "إلغاء اشتراك مواصلات")
    ctx.commit()
    return {"data": subscription, "message": "تم إلغاء الاشتراك"}


# ───────────────────────── الأنشطة ─────────────────────────
@route("GET", r"/activities/overview")
def activities_overview(ctx):
    ctx.require("activities", "view")
    activities = ctx.state.get("activities") or []
    subs = ctx.state.get("activitySubscriptions") or []
    students = {row.get("id"): row for row in ctx.state.get("students") or []}
    rows = []
    for activity in activities:
        own = [row for row in subs if row.get("activityId") == activity.get("id")]
        rows.append({**activity, "subscribers": len(own),
                     "revenue": round2(sum(num(row.get("fee")) for row in own)),
                     "seatsLeft": max(0, int(num(activity.get("capacity")) - len(own)))})
    for row in subs:
        row["studentName"] = (students.get(row.get("studentId")) or {}).get("name") or ""
        row["activityName"] = (find(activities, row.get("activityId")) or {}).get("name") or ""
    return {"data": {"activities": rows, "subscriptions": subs,
                     "summary": {"activities": len(activities), "subscriptions": len(subs),
                                 "revenue": round2(sum(num(row.get("fee")) for row in subs))}}}


@route("POST", r"/activities/subscribe")
def activity_subscribe(ctx):
    ctx.require("activities", "add")
    student = require_record(ctx.state.get("students") or [], str(ctx.body.get("studentId") or ""), "الطالب")
    activity = require_record(ctx.state.get("activities") or [], str(ctx.body.get("activityId") or ""), "النشاط")
    subs = ctx.state.setdefault("activitySubscriptions", [])
    if any(row.get("studentId") == student.get("id") and row.get("activityId") == activity.get("id")
           for row in subs):
        raise ApiError("الطالب مشترك في هذا النشاط بالفعل")
    own = [row for row in subs if row.get("activityId") == activity.get("id")]
    if len(own) >= num(activity.get("capacity"), 999):
        raise ApiError("النشاط مكتمل العدد")
    subscription = {
        "id": uid("asub_"), "studentId": student.get("id"), "studentName": student.get("name"),
        "activityId": activity.get("id"), "activityName": activity.get("name"),
        "fee": num(ctx.body.get("fee"), num(activity.get("fee"))),
        "paid": num(ctx.body.get("paid")), "date": today_iso(),
        "createdAt": engine.now_iso(), "by": (ctx.user or {}).get("name") or "",
    }
    subs.append(subscription)
    ctx.audit("create", "activities", "activitySubscriptions", subscription["id"],
              "اشتراك %s في %s" % (student.get("name"), activity.get("name")))
    ctx.commit()
    return {"data": subscription, "message": "تم تسجيل الاشتراك في النشاط"}


@route("GET", r"/operations/summary")
def operations_summary(ctx):
    ctx.require("dashboard", "view")
    balances = stock_balances(ctx.state)
    activities = ctx.state.get("activities") or []
    routes = ctx.state.get("routes") or []
    return {"data": {
        "items": len(ctx.state.get("items") or []),
        "stockValue": round2(sum(balances.get(item.get("id"), 0) * num(item.get("cost"), num(item.get("price")))
                                 for item in ctx.state.get("items") or [])),
        "lowStock": len([item for item in ctx.state.get("items") or []
                         if balances.get(item.get("id"), 0) <= num(item.get("minQty"))]),
        "routes": len(routes),
        "transportSubscribers": len([row for row in ctx.state.get("transportSubscriptions") or []
                                     if row.get("status") != "cancelled"]),
        "activities": len(activities),
        "activitySubscribers": len(ctx.state.get("activitySubscriptions") or []),
    }}

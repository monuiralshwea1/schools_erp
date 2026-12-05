"""الكنترول: الامتحانات والجداول واللجان والدرجات والنتائج."""
from __future__ import annotations

from .base import ApiError, find, require_record, route
from . import engine
from .utils import date_only, num, round2, today_iso, uid


def _grade_letter(percent, settings):
    pass_mark = num(settings.get("passMark"), 50)
    if percent >= 90:
        return "A"
    if percent >= 80:
        return "B"
    if percent >= 70:
        return "C"
    if percent >= 60:
        return "D"
    if percent >= pass_mark:
        return "E"
    return "F"


def _students(state, section_id="", grade_id=""):
    rows = [row for row in state.get("students") or [] if row.get("status") != "inactive"]
    if section_id:
        rows = [row for row in rows if row.get("sectionId") == section_id]
    elif grade_id:
        rows = [row for row in rows if row.get("gradeId") == grade_id]
    return rows


@route("POST", r"/exams/(?P<exam_id>[^/]+)/schedule")
def save_schedule(ctx, exam_id):
    ctx.require("control", "add")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    rows = ctx.body.get("rows")
    if not isinstance(rows, list):
        raise ApiError("أرسل صفوف الجدول")
    current = [row for row in ctx.state.get("examSchedules") or [] if row.get("examId") != exam_id]
    created = []
    for item in rows:
        subject_id = str((item or {}).get("subjectId") or "")
        section_id = str((item or {}).get("sectionId") or "")
        if not subject_id:
            continue
        created.append({
            "id": uid("sch_"), "examId": exam_id, "subjectId": subject_id,
            "sectionId": section_id, "date": date_only(item.get("date")),
            "time": str(item.get("time") or ""), "room": str(item.get("room") or ""),
            "maxMark": num(item.get("maxMark"), ctx.settings.get("maxMark", 100)),
            "createdAt": engine.now_iso(),
        })
    ctx.state["examSchedules"] = current + created
    ctx.audit("create", "control", "examSchedules", exam_id, "جدول امتحان %s" % exam.get("name"))
    ctx.commit()
    subjects = {row.get("id"): row.get("name") for row in ctx.state.get("subjects") or []}
    for row in created:
        row["subjectName"] = subjects.get(row.get("subjectId")) or ""
        row["sectionName"] = engine.section_label(ctx.state, row.get("sectionId"))
    return {"data": created, "message": "تم حفظ %d مادة في الجدول" % len(created)}


@route("GET", r"/exams/(?P<exam_id>[^/]+)/schedule")
def get_schedule(ctx, exam_id):
    ctx.require("control", "view")
    rows = [row for row in ctx.state.get("examSchedules") or [] if row.get("examId") == exam_id]
    subjects = {row.get("id"): row.get("name") for row in ctx.state.get("subjects") or []}
    for row in rows:
        row["subjectName"] = subjects.get(row.get("subjectId")) or ""
        row["sectionName"] = engine.section_label(ctx.state, row.get("sectionId"))
    rows.sort(key=lambda row: (str(row.get("date") or ""), str(row.get("time") or "")))
    return {"data": rows}


@route("POST", r"/exams/(?P<exam_id>[^/]+)/seats")
def assign_seats(ctx, exam_id):
    ctx.require("control", "add")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    section_id = str(ctx.body.get("sectionId") or "")
    students = sorted(_students(ctx.state, section_id), key=lambda row: str(row.get("name") or ""))
    if not students:
        raise ApiError("لا يوجد طلاب في هذه الشعبة")
    rooms = [str(room).strip() for room in (ctx.body.get("rooms") or []) if str(room).strip()] or ["قاعة 1"]
    per_room = max(1, int(num(ctx.body.get("perRoom"), 30)))
    number = 1
    for index, student in enumerate(students):
        room = rooms[min(len(rooms) - 1, index // per_room)]
        seat = "%s-%03d" % (str(number).zfill(2), number)
        student["seatNumber"] = seat
        number += 1
        ctx.state.setdefault("studentYearRecords", []).append({
            "id": uid("syr_"), "studentId": student.get("id"), "yearId": exam.get("yearId") or "",
            "kind": "seat", "examId": exam_id, "seat": seat, "room": room, "at": engine.now_iso(),
        })
    ctx.state.setdefault("examCommittees", []).append({
        "id": uid("com_"), "examId": exam_id, "sectionId": section_id,
        "rooms": rooms, "students": len(students), "createdAt": engine.now_iso(),
    })
    ctx.audit("update", "control", "exams", exam_id, "توزيع أرقام جلوس %d طالب" % len(students))
    ctx.commit()
    return {"data": [{"id": row.get("id"), "name": row.get("name"), "seatNumber": row.get("seatNumber")}
                     for row in students],
            "message": "تم توزيع أرقام الجلوس على %d طالب" % len(students)}


@route("GET", r"/marks/sheet")
def marks_sheet(ctx):
    ctx.require("control", "view")
    exam_id = str(ctx.query.get("examId") or "")
    subject_id = str(ctx.query.get("subjectId") or "")
    section_id = str(ctx.query.get("sectionId") or "")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    if not subject_id or not section_id:
        raise ApiError("اختر المادة والشعبة")
    subject = require_record(ctx.state.get("subjects") or [], subject_id, "المادة")
    max_mark = num(subject.get("maxMark"), ctx.settings.get("maxMark", 100))
    existing = {row.get("studentId"): row for row in ctx.state.get("marks") or []
                if row.get("examId") == exam_id and row.get("subjectId") == subject_id}
    students = sorted(_students(ctx.state, section_id), key=lambda row: str(row.get("name") or ""))
    return {"data": {
        "exam": {"id": exam.get("id"), "name": exam.get("name")},
        "subject": {"id": subject.get("id"), "name": subject.get("name"), "maxMark": max_mark,
                    "passMark": num(subject.get("passMark"), ctx.settings.get("passMark", 50))},
        "sectionName": engine.section_label(ctx.state, section_id),
        "students": [{"id": row.get("id"), "code": row.get("code"), "name": row.get("name"),
                      "mark": (existing.get(row.get("id")) or {}).get("mark")}
                     for row in students],
    }}


@route("POST", r"/marks/bulk")
def save_marks(ctx):
    ctx.require("control", "add")
    exam_id = str(ctx.body.get("examId") or "")
    subject_id = str(ctx.body.get("subjectId") or "")
    section_id = str(ctx.body.get("sectionId") or "")
    entries = ctx.body.get("entries")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    subject = require_record(ctx.state.get("subjects") or [], subject_id, "المادة")
    if not isinstance(entries, list):
        raise ApiError("أرسل درجات الطلاب")
    max_mark = num(subject.get("maxMark"), ctx.settings.get("maxMark", 100))
    rows = ctx.state.setdefault("marks", [])
    index = {(row.get("examId"), row.get("subjectId"), row.get("studentId")): row for row in rows}
    saved = 0
    for entry in entries:
        student_id = str((entry or {}).get("studentId") or "")
        if not student_id:
            continue
        raw = entry.get("mark")
        if raw in (None, ""):
            continue
        mark = num(raw)
        if mark < 0 or mark > max_mark:
            raise ApiError("درجة الطالب يجب أن تكون بين 0 و%s" % max_mark)
        key = (exam_id, subject_id, student_id)
        if key in index:
            index[key].update({"mark": mark, "maxMark": max_mark, "updatedAt": engine.now_iso(),
                               "enteredBy": (ctx.user or {}).get("name") or ""})
        else:
            row = {"id": uid("mk_"), "examId": exam_id, "subjectId": subject_id,
                   "studentId": student_id, "sectionId": section_id, "mark": mark,
                   "maxMark": max_mark, "enteredAt": engine.now_iso(),
                   "enteredBy": (ctx.user or {}).get("name") or ""}
            rows.append(row)
            index[key] = row
        saved += 1
    ctx.audit("create", "control", "marks", exam_id,
              "رصد %d درجة في %s — %s" % (saved, exam.get("name"), subject.get("name")))
    ctx.commit()
    return {"ok": True, "message": "تم حفظ %d درجة" % saved}


@route("GET", r"/results")
def exam_results(ctx):
    ctx.require("control", "view")
    exam_id = str(ctx.query.get("examId") or "")
    section_id = str(ctx.query.get("sectionId") or "")
    grade_id = str(ctx.query.get("gradeId") or "")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    subjects = {row.get("id"): row for row in ctx.state.get("subjects") or []}
    marks = [row for row in ctx.state.get("marks") or [] if row.get("examId") == exam_id]
    students = _students(ctx.state, section_id, grade_id)
    rows = []
    for student in students:
        own = [row for row in marks if row.get("studentId") == student.get("id")]
        total = round2(sum(num(row.get("mark")) for row in own))
        max_total = round2(sum(num(row.get("maxMark")) for row in own))
        percent = round2(total * 100.0 / max_total) if max_total else 0
        failed = [subjects.get(row.get("subjectId"), {}).get("name") for row in own
                  if num(row.get("mark")) < num((subjects.get(row.get("subjectId")) or {}).get("passMark"),
                                                ctx.settings.get("passMark", 50))]
        rows.append({
            "id": student.get("id"), "code": student.get("code"), "name": student.get("name"),
            "sectionName": engine.section_label(ctx.state, student.get("sectionId")),
            "subjects": len(own), "total": total, "max": max_total, "percent": percent,
            "grade": _grade_letter(percent, ctx.settings) if own else "—",
            "status": ("fail" if failed else "pass") if own else "pending",
            "failedSubjects": [name for name in failed if name],
        })
    rows.sort(key=lambda row: (-row["percent"], str(row.get("name") or "")))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index if row["subjects"] else ""
    graded = [row for row in rows if row["subjects"]]
    return {"data": {
        "exam": {"id": exam.get("id"), "name": exam.get("name"), "type": exam.get("type")},
        "rows": rows,
        "summary": {
            "students": len(rows), "graded": len(graded),
            "passed": len([row for row in graded if row["status"] == "pass"]),
            "failed": len([row for row in graded if row["status"] == "fail"]),
            "average": round2(sum(row["percent"] for row in graded) / len(graded)) if graded else 0,
            "passRate": round2(len([row for row in graded if row["status"] == "pass"]) * 100.0 / len(graded))
            if graded else 0,
        },
    }}


@route("GET", r"/results/student")
def student_report(ctx):
    ctx.require("control", "view")
    exam_id = str(ctx.query.get("examId") or "")
    student_id = str(ctx.query.get("studentId") or "")
    exam = require_record(ctx.state.get("exams") or [], exam_id, "الامتحان")
    student = require_record(ctx.state.get("students") or [], student_id, "الطالب")
    subjects = {row.get("id"): row for row in ctx.state.get("subjects") or []}
    marks = [row for row in ctx.state.get("marks") or []
             if row.get("examId") == exam_id and row.get("studentId") == student_id]
    lines = []
    for row in marks:
        subject = subjects.get(row.get("subjectId")) or {}
        mark = num(row.get("mark"))
        max_mark = num(row.get("maxMark")) or num(subject.get("maxMark"), 100)
        pass_mark = num(subject.get("passMark"), ctx.settings.get("passMark", 50))
        lines.append({"subject": subject.get("name") or "", "mark": mark, "maxMark": max_mark,
                      "passMark": pass_mark, "percent": round2(mark * 100.0 / max_mark) if max_mark else 0,
                      "status": "pass" if mark >= pass_mark else "fail"})
    total = round2(sum(line["mark"] for line in lines))
    max_total = round2(sum(line["maxMark"] for line in lines))
    percent = round2(total * 100.0 / max_total) if max_total else 0
    attendance = [row for row in ctx.state.get("attendance") or [] if row.get("studentId") == student_id]
    return {"data": {
        "exam": exam.get("name"), "examType": exam.get("type"),
        "student": {"name": student.get("name"), "code": student.get("code"),
                    "sectionName": engine.section_label(ctx.state, student.get("sectionId")),
                    "gradeName": engine.grade_name(ctx.state, student.get("gradeId"))},
        "lines": lines, "total": total, "max": max_total, "percent": percent,
        "grade": _grade_letter(percent, ctx.settings) if lines else "—",
        "status": "pass" if lines and all(line["status"] == "pass" for line in lines) else "fail",
        "attendance": {"total": len(attendance),
                       "absent": len([row for row in attendance if row.get("status") == "absent"])},
        "school": ctx.settings.get("schoolName") or "",
    }}

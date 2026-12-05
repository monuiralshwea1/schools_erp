"""تطبيق ملف ترجمة schools_erp على الموقع.

يقرأ ``translations/ar.csv`` داخل التطبيق ويكتب كل سطر كسجل «Translation»
على الموقع، لأن سجلات الترجمة تتفوّق على ملفات CSV في بقية التطبيقات
(education / nl_school) التي قد تكون بعدنا في ترتيب التحميل.

التشغيل:  bench --site <site> execute schools_erp.schoolspro.translations.apply
"""
from __future__ import annotations

import csv
import os

import frappe
from frappe.translate import clear_cache

LANG = "ar"


def _rows():
    path = os.path.join(frappe.get_app_path("schools_erp"), "translations", "%s.csv" % LANG)
    with open(path, encoding="utf-8") as fh:
        for row in csv.reader(fh):
            if len(row) >= 2 and row[0].strip() and row[1].strip():
                # نحفظ المصدر كما هو لأن بعض الحقول تعرّفه بمسافة زائدة
                yield row[0], row[1].strip()


def _existing():
    records = {}
    for row in frappe.get_all(
        "Translation",
        filters={"language": LANG},
        fields=["name", "source_text"],
        order_by="creation desc",
        limit_page_length=0,
    ):
        records.setdefault(row.source_text, []).append(row.name)
    return records


def apply():
    existing = _existing()
    created = updated = removed = 0
    for source, translated in _rows():
        names = existing.get(source) or []
        if names:
            if frappe.db.get_value("Translation", names[0], "translated_text") != translated:
                frappe.db.set_value("Translation", names[0], "translated_text", translated, update_modified=False)
                updated += 1
            for duplicate in names[1:]:
                frappe.delete_doc("Translation", duplicate, force=True, ignore_permissions=True, delete_permanently=True)
                removed += 1
            continue
        frappe.get_doc({
            "doctype": "Translation",
            "language": LANG,
            "source_text": source,
            "translated_text": translated,
            "contributed": 1,
        }).insert(ignore_permissions=True)
        created += 1
    frappe.db.commit()
    clear_cache()
    print("translations: created=%s updated=%s removed=%s" % (created, updated, removed))
    return "OK"

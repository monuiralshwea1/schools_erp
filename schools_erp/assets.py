"""إصدار ملفات أصول تطبيق المدارس — مكان واحد لرقم الإصدار.

يُستعمل في hooks.py (تحميل أصول Desk) وفي صفحة /whatsapp-link، فلا يتكرر
الرقم في أكثر من ملف. زد الرقم عند تعديل CSS أو JS لتجاوز كاش المتصفح
(الأصول تُخدَم بترويسة max-age=43200).
"""

ASSET_VERSION = "20261205a"


def asset(path: str) -> str:
    return "%s?v=%s" % (path, ASSET_VERSION)

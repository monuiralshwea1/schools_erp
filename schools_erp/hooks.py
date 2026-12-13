app_name = "schools_erp"
app_title = "نظام المدارس الذكي"
app_publisher = "moneer"
app_description = "نظام المدارس الذكي — إدارة أكاديمية ومالية وموارد بشرية ومخازن ومواصلات"
app_email = "moneer@gmail.com"
app_license = "mit"

from schools_erp.assets import asset

# ── نظام المدارس الذكي المستقل (واجهة /schoolspro) ────────────────────────
app_include_css = [
    asset("/assets/schools_erp/css/whatsapp_link.css"),
]

app_include_js = [
    "/assets/schools_erp/js/ui_ar.js",
    "/assets/schools_erp/js/education_settings_demo.js",
    asset("/assets/schools_erp/js/whatsapp_link_panel.js"),
]

# صفحة Desk: /app/whatsapp-link — تربط سجل الصفحة بملف واجهتها داخل التطبيق،
# فبدون هذا الربط يُفتح المسار فارغًا أو تظهر رسالة «الصفحة غير موجودة»
page_js = {
    "whatsapp-link": "schools_erp/page/whatsapp_link/whatsapp_link.js",
}

# إصلاح ذاتي: يضمن وجود سجل الصفحة قبل فتح /app/whatsapp-link على أي سيرفر
# (السيرفر الجديد قد يكون منسوخًا من المستودع قبل إضافة إنشاء الصفحة)
before_request = ["schools_erp.whatsapp_link.ensure_page_on_request"]

# إرسال تلقائي لتذكيرات الأقساط عند اختيار الوضع التلقائي في صفحة ربط واتساب
scheduler_events = {
    "daily": ["schools_erp.whatsapp_link.auto_dispatch"],
}


after_install = "schools_erp.schoolspro.install.after_install"
after_migrate = "schools_erp.schoolspro.install.after_migrate"

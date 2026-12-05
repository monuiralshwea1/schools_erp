/* صفحة Desk: /app/schools-guide — دليل استخدام نظام المدارس الذكي */
frappe.pages["schools-guide"].on_page_load = function (wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "📘 دليل استخدام نظام المدارس",
        single_column: true,
    });

    page.set_primary_action("⬇️ تنزيل الدليل (PDF)", function () {
        window.open("/api/method/schools_erp.schools_guide.download_pdf", "_blank");
    }, "download");

    page.set_secondary_action("🏠 العودة إلى الصفحة الرئيسية", function () {
        window.location.href = page.home_route;
    });

    page.main.html(
        '<div style="padding:40px;text-align:center" class="text-muted">' +
        "جارٍ تحميل دليل الاستخدام…</div>"
    );

    frappe.call({
        method: "schools_erp.schools_guide.get_guide",
        callback: function (response) {
            var data = response.message || {};
            page.home_route = data.home || "/app";
            page.main.html(data.html || '<div class="text-muted">لا يوجد محتوى.</div>');
        },
    });

    // روابط الفهرس: تمرير داخل الصفحة بدل تغيير مسار الديسك
    page.main.on("click", "a[href^='#']", function (event) {
        event.preventDefault();
        var target = page.main.find(this.getAttribute("href"))[0];
        if (target) {
            target.scrollIntoView({ behavior: "smooth", block: "start" });
        }
    });
};

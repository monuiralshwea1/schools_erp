/* صفحة Desk: /app/whatsapp-link — يقرأها Frappe عبر load_assets لسجل Page */
frappe.pages["whatsapp-link"].on_page_load = function (wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "📱 ربط واتساب المدرسة",
        single_column: true
    });

    function mount_panel(payload) {
        var root = page.main.find(".wa-panel");
        root.attr("data-wa-mounted", "0");
        root.html(payload.html || '<div class="muted p-4">' + __("تعذر تحميل الواجهة") + "</div>");
        if (payload.html && window.schools_whatsapp_panel) {
            window.schools_whatsapp_panel.mount(root[0], payload.csrf_token || frappe.csrf_token);
        }
    }

    function load_panel() {
        frappe.call({
            method: "schools_erp.whatsapp_link.render_panel",
            callback: function (response) {
                mount_panel(response.message || {});
            }
        });
    }

    page.main.html('<div class="wa-panel"><div class="text-muted p-4">' + __("جارٍ التحميل…") + "</div></div>");
    page.set_secondary_action(__("تحديث"), load_panel);
    $(wrapper).bind("show", function () {
        var hash = (frappe.get_route() || [])[2];
        var root = page.main.find(".wa-panel")[0];
        if (!hash || !root) return;
        var button = root.querySelector('.tabs button[data-tab="' + hash + '"]');
        if (button) button.click();
    });
    load_panel();
};

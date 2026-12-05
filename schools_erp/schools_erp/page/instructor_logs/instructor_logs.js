/* صفحة Desk: /app/instructor-logs — سجلات المعلمين في جدول واحد مع فلترة */
frappe.pages["instructor-logs"].on_page_load = function (wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "📔 سجل المعلمين",
        single_column: true,
    });

    var filters = [
        { key: "instructor", label: "المعلم" },
        { key: "program", label: "البرنامج" },
        { key: "course", label: "المقرر" },
        { key: "academic_year", label: "السنة الدراسية" },
    ];

    function esc(value) {
        return String(value == null ? "" : value)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function selects() {
        return filters.map(function (filter) {
            return '<div style="min-width:170px"><label class="text-muted small">' + filter.label +
                '</label><select class="form-control input-sm" data-filter="' + filter.key +
                '"><option value="">الكل</option></select></div>';
        }).join("");
    }

    page.main.html(
        '<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin-bottom:12px">' +
        selects() +
        '<div style="min-width:220px"><label class="text-muted small">بحث</label>' +
        '<input type="text" class="form-control input-sm" data-filter="search" ' +
        'placeholder="اسم المعلم أو المقرر أو التفاصيل…"></div>' +
        '<button class="btn btn-primary btn-sm" data-action="refresh">🔄 تحديث</button>' +
        '<button class="btn btn-default btn-sm" data-action="clear">مسح الفلاتر</button>' +
        "</div>" +
        '<div class="text-muted small" data-role="count" style="margin-bottom:8px">جارٍ التحميل…</div>' +
        '<div style="overflow:auto"><table class="table table-bordered table-sm">' +
        "<thead><tr><th>المعلم</th><th>السنة الدراسية</th><th>الفصل الدراسي</th><th>القسم</th>" +
        "<th>البرنامج</th><th>المقرر</th><th>الشعبة</th><th>التفاصيل</th></tr></thead>" +
        '<tbody data-role="rows"></tbody></table></div>'
    );

    var $main = page.main;

    function renderOptions(options) {
        filters.forEach(function (filter) {
            var $select = $main.find('[data-filter="' + filter.key + '"]');
            var rows = options[filter.key === "academic_year" ? "years" : filter.key + "s"] || [];
            rows.forEach(function (row) {
                $select.append('<option value="' + esc(row.id || row) + '">' +
                    esc(row.name || row) + "</option>");
            });
        });
    }

    function args() {
        var out = {};
        $main.find("[data-filter]").each(function () {
            out[this.getAttribute("data-filter")] = this.value.trim();
        });
        return out;
    }

    function render(data) {
        var rows = data.rows || [];
        $main.find('[data-role="count"]').text(rows.length ? "عدد السجلات: " + rows.length
            : "لا توجد سجلات مطابقة بعد — تُضاف من نموذج المعلم.");
        $main.find('[data-role="rows"]').html(rows.length ? rows.map(function (row) {
            return "<tr><td>" + esc(row.instructorName) + "</td><td>" + esc(row.academic_year) +
                "</td><td>" + esc(row.academic_term) + "</td><td>" + esc(row.department) +
                "</td><td>" + esc(row.program) + "</td><td>" + esc(row.course) +
                "</td><td>" + esc(row.student_group) + "</td><td>" + esc(row.other_details) +
                "</td></tr>";
        }).join("") : '<tr><td colspan="8" class="text-muted">لا توجد سجلات</td></tr>');
    }

    function load() {
        frappe.call({
            method: "schools_erp.instructor_log.get_logs",
            args: args(),
            callback: function (response) {
                var data = response.message || {};
                if (!page.options_loaded) {
                    renderOptions(data.options || {});
                    page.options_loaded = true;
                }
                render(data);
            },
        });
    }

    $main.on("click", "[data-action='refresh']", load);
    $main.on("change", "select[data-filter]", load);
    $main.on("keydown", "input[data-filter='search']", function (event) {
        if (event.key === "Enter") load();
    });
    $main.on("click", "[data-action='clear']", function () {
        $main.find("[data-filter]").each(function () { this.value = ""; });
        load();
    });

    page.set_secondary_action(__("تحديث"), load);
    load();
};

// أزرار البيانات التجريبية والربط داخل واجهة إعدادات التعليم
// (Single DocType: نضع الأزرار في شريط النموذج وفي جسم الصفحة معاً حتى تظهر دائماً)
;(function () {
	if (window.__schools_edu_demo_ready) return;
	window.__schools_edu_demo_ready = true;

	var METHODS = {
		seed: "schools_erp.education_demo.seed_education_demo",
		reset: "schools_erp.education_demo.reset_education_demo",
	};

	function allowed() {
		if (frappe.session.user === "Administrator") return true;
		var roles = ["System Manager", "Education Manager"];
		try {
			return roles.some(function (role) { return frappe.user.has_role(role); });
		} catch (e) {
			return false;
		}
	}

	function can_write() {
		try {
			return frappe.model.can_write("Education Settings");
		} catch (e) {
			return false;
		}
	}

	function run(action) {
		var label = action === "seed" ? "جارٍ إنشاء البيانات التجريبية…" : "جارٍ مسح البيانات التجريبية…";
		frappe.dom.freeze(label);
		frappe.call({
			method: METHODS[action],
			args: {},
			callback: function (r) {
				frappe.dom.unfreeze();
				var result = r.message || {};
				var lines = [result.message || "تم"];
				if (result.details) {
					lines.push(Object.keys(result.details).map(function (key) {
						return key + ": " + result.details[key];
					}).join(" • "));
				}
				frappe.msgprint({
					title: "البيانات التجريبية",
					message: lines.join("<br><br>"),
					indicator: result.ok === false ? "red" : (result.already ? "orange" : "green"),
				});
				if (cur_frm && cur_frm.doctype === "Education Settings") cur_frm.reload_doc();
			},
			error: function () {
				frappe.dom.unfreeze();
			},
		});
	}

	function panel_html() {
		return (
			'<div class="schools-edu-demo" style="padding:14px 16px;margin-bottom:14px;' +
			'border:1px solid #d5dbe7;border-radius:12px;background:#f8fafd">' +
			'<div style="font-weight:600;margin-bottom:4px">🧪 البيانات التجريبية وربط الواتساب</div>' +
			'<div style="color:#7b8794;font-size:12px;margin-bottom:10px">' +
			'أنشئ بيانات شاملة (سنة دراسية، صفوف، شعب، طلاب، معلمين، رسوم، امتحانات، حضور) ' +
			'ويمكنك مسح ما أنشأه الزر فقط دون المساس بأي بيانات حقيقية.</div>' +
			'<div style="display:flex;gap:8px;flex-wrap:wrap">' +
			'<button class="btn btn-primary btn-sm edu-seed">🧪 إنشاء بيانات تجريبية</button>' +
			'<button class="btn btn-default btn-sm edu-reset">🗑️ مسح البيانات التجريبية</button>' +
			'<a class="btn btn-default btn-sm" href="/whatsapp-link" target="_blank">📱 ربط واتساب المدرسة</a>' +
			'</div></div>'
		);
	}

	function render(frm) {
		if (!frm || frm.doctype !== "Education Settings") return;
		if (!can_write()) return;

		// 1) الأزرار في شريط النموذج
		try {
			if (frm.page && frm.page.add_inner_button) {
				frm.page.add_inner_button("🧪 إنشاء بيانات تجريبية", function () { confirm_seed(frm); });
				frm.page.add_inner_button("🗑️ مسح البيانات التجريبية", function () { confirm_reset(frm); });
				frm.page.add_inner_button("📱 ربط واتساب المدرسة", function () {
					window.open("/whatsapp-link", "_blank");
				});
			}
			if (frm.add_custom_button) {
				frm.add_custom_button("📱 ربط واتساب المدرسة", function () {
					window.open("/whatsapp-link", "_blank");
				}, "البيانات التجريبية");
			}
		} catch (e) {
			console.warn("schools_erp demo buttons", e);
		}

		// 2) لوحة ظاهرة في جسم الصفحة (تعمل حتى لو لم يظهر شريط الأدوات)
		try {
			var $wrapper = $(frm.wrapper);
			if (!$wrapper.length) $wrapper = $(document.body);
			var $old = $wrapper.find(".schools-edu-demo");
			if ($old.length) $old.remove();
			var $panel = $(panel_html());
			$panel.find(".edu-seed").on("click", function () { confirm_seed(frm); });
			$panel.find(".edu-reset").on("click", function () { confirm_reset(frm); });

			var $target = $wrapper.find(".form-dashboard").first();
			if ($target.length) {
				$panel.insertBefore($target);
			} else {
				$target = $wrapper.find(".form-layout").first();
				if (!$target.length) $target = $wrapper.find(".layout-main-section").first();
				if (!$target.length) $target = $wrapper.find(".form-page").first();
				if ($target.length) $panel.prependTo($target);
				else $panel.prependTo($wrapper);
			}
		} catch (e) {
			console.warn("schools_erp demo panel", e);
		}
	}

	function confirm_seed(frm) {
		frappe.confirm(
			"سيتم إنشاء عام دراسي وصفوف وشعب وطلاب ومعلمين ومواد ورسوم وامتحانات وحضور وقبول — " +
			"بيانات تجريبية يمكن مسحها لاحقاً. هل تريد المتابعة؟",
			function () { run("seed"); }
		);
	}

	function confirm_reset(frm) {
		frappe.confirm(
			"سيتم حذف السجلات التي أنشأها زر البيانات التجريبية فقط، ولن تُمس أي بيانات حقيقية. " +
			"هل تريد المتابعة؟",
			function () { run("reset"); }
		);
	}

	if (!allowed()) {
		// لا نضيف شيئاً للمستخدمين بدون صلاحية إدارة
	} else if (typeof frappe !== "undefined" && frappe.ui && frappe.ui.form) {
		frappe.ui.form.on("Education Settings", {
			onload: function (frm) { render(frm); },
			refresh: function (frm) { render(frm); },
		});

		// إن كانت الصفحة مفتوحة قبل تحميل هذا الملف
		if (window.cur_frm && window.cur_frm.doctype === "Education Settings") {
			setTimeout(function () { render(window.cur_frm); }, 300);
		} else if (frappe.after_ajax) {
			frappe.after_ajax(function () {
				if (window.cur_frm && window.cur_frm.doctype === "Education Settings") {
					render(window.cur_frm);
				}
			});
		}
	}
})();

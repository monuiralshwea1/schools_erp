/* ربط واتساب المدرسة — منطق الواجهة المشترك بين صفحة Desk والصفحة المستقلة */
(function () {
    "use strict";

    // الإصدار يأتي من رابط السكربت نفسه (?v=) — لا يُكرَّر في أكثر من ملف
    var VERSION = (function () {
        var script = document.currentScript ||
            document.querySelector('script[src*="whatsapp_link_panel.js"]');
        var found = script && /[?&]v=([^&]+)/.exec(script.src || "");
        return found ? found[1] : "";
    })();
    var METHOD = "/api/method/schools_erp.whatsapp_link.";
    var STATUS_CLASS = {
        queued: "pill",
        pending: "pill warn",
        sent: "pill warn",
        delivered: "pill ok",
        read: "pill ok",
        failed: "pill bad"
    };

    function defaultCsrf() {
        if (window.frappe && window.frappe.csrf_token) {
            return window.frappe.csrf_token;
        }
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function mount(root, csrf) {
        if (!root || root.getAttribute("data-wa-mounted") === "1") {
            return;
        }
        root.setAttribute("data-wa-mounted", "1");
        root.setAttribute("data-wa-version", VERSION);

        var CSRF = csrf || defaultCsrf();
        var panel = null;
        var combos = {};
        var statusTimer = null;

        function $(id) { return root.querySelector("#" + id); }

        function esc(text) {
            return String(text == null ? "" : text)
                .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;");
        }

        function notify(text, kind) {
            var box = $("msg");
            if (!box) return;
            box.textContent = text;
            box.className = "msg show " + (kind || "ok");
            window.clearTimeout(notify.timer);
            notify.timer = window.setTimeout(function () { box.className = "msg"; }, 7000);
        }

        function call(method, args, done, failed) {
            var options = {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": CSRF },
                body: JSON.stringify(args || {})
            };
            fetch(METHOD + method, options)
                .then(function (response) {
                    return response.json().then(function (data) { return { ok: response.ok, data: data }; });
                })
                .then(function (out) {
                    if (!out.ok || (out.data && out.data.exc)) {
                        var message = (out.data && out.data._server_messages) || "تعذر تنفيذ الطلب";
                        notify(String(message).replace(/[\[\]"]/g, " "), "err");
                        if (failed) failed();
                        return;
                    }
                    done(out.data.message || {});
                })
                .catch(function () {
                    notify("تعذر الاتصال بالخادم", "err");
                    if (failed) failed();
                });
        }

        function options(select, rows, first) {
            if (!select) return;
            var html = first ? '<option value="">' + esc(first) + "</option>" : "";
            (rows || []).forEach(function (row) {
                html += '<option value="' + esc(row.id) + '">' + esc(row.name) + "</option>";
            });
            select.innerHTML = html;
        }

        // ── قائمة قابلة للكتابة والبحث (combo) ──────────────────────────────
        function combify(select, multi) {
            if (!select) return null;
            if (select.__combo) return select.__combo;
            if (multi) select.multiple = true;

            var wrap = document.createElement("div");
            wrap.className = "wa-combo";
            select.parentNode.insertBefore(wrap, select);
            select.style.display = "none";

            var box = document.createElement("div");
            box.className = "wa-combo-box";
            var input = document.createElement("input");
            input.type = "text";
            input.className = "wa-combo-input";
            input.autocomplete = "off";
            input.placeholder = "اكتب للبحث…";
            var chips = document.createElement("div");
            chips.className = "wa-combo-chips";
            var list = document.createElement("div");
            list.className = "wa-combo-list";
            list.hidden = true;
            box.appendChild(input);
            box.appendChild(chips);
            wrap.appendChild(box);
            wrap.appendChild(list);

            var api = {
                select: select,
                input: input,
                multi: !!multi,
                onChange: null,
                refresh: refresh,
                set: setValues,
                get values() { return values(); }
            };
            select.__combo = api;

            function entries() {
                return Array.prototype.map.call(select.options, function (option) {
                    return {
                        option: option,
                        value: option.value,
                        label: String(option.textContent || "").trim(),
                        selected: option.selected
                    };
                });
            }

            function values() {
                return entries().filter(function (item) {
                    return item.selected && item.value;
                }).map(function (item) { return item.value; });
            }

            function emptyLabel() {
                var first = select.options[0];
                return first && !first.value ? String(first.textContent || "").trim() : "";
            }

            function findOption(value) {
                return Array.prototype.filter.call(select.options, function (option) {
                    return option.value === value;
                })[0] || null;
            }

            function selectEmpty() {
                var empty = select.options[0];
                if (empty && empty.value === "") {
                    Array.prototype.forEach.call(select.options, function (option) { option.selected = false; });
                    empty.selected = true;
                }
            }

            function renderChips() {
                chips.innerHTML = "";
                var picked = entries().filter(function (item) { return item.selected; });
                if (!api.multi) {
                    var one = picked.filter(function (item) { return item.value; })[0];
                    input.value = one ? one.label : "";
                    return;
                }
                var real = picked.filter(function (item) { return item.value; });
                if (!real.length) {
                    chips.innerHTML = '<span class="wa-chip muted">' +
                        esc(emptyLabel() || "الكل") + "</span>";
                    return;
                }
                real.forEach(function (item) {
                    var chip = document.createElement("span");
                    chip.className = "wa-chip";
                    chip.innerHTML = esc(item.label) +
                        ' <b data-drop="' + esc(item.value) + '">×</b>';
                    chips.appendChild(chip);
                });
            }

            function renderList(query) {
                var text = String(query || "").trim().toLowerCase();
                var rows = entries().filter(function (item) {
                    if (!text) return true;
                    return item.label.toLowerCase().indexOf(text) >= 0 ||
                        String(item.value).toLowerCase().indexOf(text) >= 0;
                });
                if (!rows.length) {
                    list.innerHTML = '<div class="wa-combo-empty">لا نتائج مطابقة</div>';
                    return;
                }
                list.innerHTML = rows.map(function (item) {
                    return '<div class="wa-combo-item' + (item.selected ? " on" : "") +
                        '" data-value="' + esc(item.value) + '">' +
                        (api.multi
                            ? '<span class="wa-combo-check">' + (item.selected ? "✓" : "") + "</span>"
                            : "") +
                        esc(item.label) + "</div>";
                }).join("");
            }

            function fire() {
                renderChips();
                renderList(api.multi ? input.value : "");
                if (typeof api.onChange === "function") api.onChange(values(), api);
            }

            function setValues(next) {
                var wanted = Array.isArray(next)
                    ? next.map(String)
                    : String(next || "").split(",").map(function (part) { return part.trim(); });
                wanted = wanted.filter(Boolean);
                Array.prototype.forEach.call(select.options, function (option) {
                    option.selected = option.value !== "" && wanted.indexOf(option.value) >= 0;
                });
                if (!values().length) selectEmpty();
                fire();
            }

            function refresh() {
                renderChips();
                if (!list.hidden) renderList(api.multi ? input.value : "");
            }

            input.addEventListener("focus", function () {
                if (!api.multi) input.value = "";
                list.hidden = false;
                renderList(api.multi ? input.value : "");
            });

            input.addEventListener("input", function () {
                list.hidden = false;
                renderList(input.value);
            });

            input.addEventListener("keydown", function (event) {
                if (event.key === "Escape") {
                    list.hidden = true;
                    if (!api.multi) renderChips();
                    return;
                }
                if (event.key === "Enter") {
                    event.preventDefault();
                    var first = list.querySelector("[data-value]");
                    if (first) first.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
                }
            });

            input.addEventListener("blur", function () {
                window.setTimeout(function () {
                    list.hidden = true;
                    if (api.multi) input.value = "";
                    else renderChips();
                }, 180);
            });

            list.addEventListener("mousedown", function (event) {
                var node = event.target.closest ? event.target.closest("[data-value]") : null;
                if (!node) return;
                event.preventDefault();
                var value = node.getAttribute("data-value") || "";
                if (!api.multi) {
                    var target = findOption(value);
                    if (!target) return;
                    Array.prototype.forEach.call(select.options, function (option) {
                        option.selected = false;
                    });
                    target.selected = true;
                    list.hidden = true;
                    fire();
                    return;
                }
                if (!value) {
                    selectEmpty();
                } else {
                    var option = findOption(value);
                    if (option) option.selected = !option.selected;
                    if (!values().length) selectEmpty();
                }
                input.value = "";
                list.hidden = false;
                fire();
            });

            chips.addEventListener("mousedown", function (event) {
                var node = event.target.closest ? event.target.closest("[data-drop]") : null;
                if (!node) return;
                event.preventDefault();
                var option = findOption(node.getAttribute("data-drop"));
                if (option) option.selected = false;
                if (!values().length) selectEmpty();
                fire();
            });

            renderChips();
            return api;
        }

        function comboFor(id, multi) {
            var select = $(id);
            if (!select) return null;
            if (!combos[id]) combos[id] = combify(select, multi);
            return combos[id];
        }

        var COMBO_IDS = ["filterStudent", "filterGuardian", "sendStudent", "sendGuardian"];

        function snapshot() {
            var picked = {};
            COMBO_IDS.forEach(function (id) {
                picked[id] = combos[id] ? combos[id].values : [];
            });
            return picked;
        }

        function restore(picked) {
            COMBO_IDS.forEach(function (id) {
                var combo = combos[id];
                if (!combo) return;
                if ((picked[id] || []).length) combo.set(picked[id]);
                else combo.refresh();
            });
        }

        // ── معلومات الطالب: ولي الأمر والصف والشعبة ──────────────────────────
        function studentRow(id) {
            var rows = (panel || {}).students || [];
            for (var i = 0; i < rows.length; i += 1) {
                if (rows[i].id === id) return rows[i];
            }
            return null;
        }

        function studentInfo(id) {
            var row = studentRow(id);
            if (!row) return "";
            var bits = [];
            if (row.gradeName) bits.push("الصف: " + row.gradeName);
            if (row.sectionName) bits.push("الشعبة: " + row.sectionName);
            if (row.guardianName) bits.push("ولي الأمر: " + row.guardianName);
            if (row.phones && row.phones.length) bits.push("الجوال: " + row.phones.join(" — "));
            return bits.join(" • ") || "لا يوجد ولي أمر مرتبط بأرقام لهذا الطالب";
        }

        function showInfo(box, ids) {
            if (!box) return;
            if (!ids || !ids.length) {
                box.className = "pill";
                box.textContent = "كل الطلاب — سيُرسل إلى جميع أولياء الأمور";
                return;
            }
            if (ids.length === 1) {
                box.className = "pill ok";
                box.textContent = studentInfo(ids[0]) || "—";
                return;
            }
            box.className = "pill ok";
            box.textContent = "المحددون (" + ids.length + "): " + ids.map(function (id) {
                var row = studentRow(id) || {};
                return row.name || id;
            }).join("، ");
        }

        var qrTimer = null;

        function watchQr() {
            window.clearTimeout(qrTimer);
            var bridge = (panel || {}).bridge || {};
            var qr = (panel || {}).qr || {};
            if (bridge.whatsappMode !== "bridge" || qr.linked) return;
            qrTimer = window.setTimeout(function () {
                call("refresh_qr", {}, function (data) {
                    if (data && data.qr) updateQr(data.qr);
                });
            }, 15000);
        }

        function updateQr(qr) {
            panel.qr = qr;
            var box = $("qrBox");
            if (qr && qr.image) {
                box.innerHTML = '<img alt="رمز واتساب" src="' + qr.image + '">';
            } else {
                box.innerHTML = "<span>" + esc((qr && qr.hint) || "لا يوجد رمز بعد") + "</span>";
            }
            var hint = $("qrHint");
            hint.textContent = (qr && qr.hint) || "—";
            hint.className = "pill" + (qr && qr.image ? " ok" : " warn");
            var bridge = panel.bridge || {};
            var bridgeHint = $("bridgeHint");
            var numberRow = $("numberRow");
            if (numberRow) {
                numberRow.style.display = bridge.whatsappMode === "bridge" ? "none" : "";
            }
            if (bridge.whatsappMode === "bridge") {
                bridgeHint.style.display = "";
                bridgeHint.className = "pill " + (bridge.bridgeOnline ? (bridge.bridgeLinked ? "ok" : "warn") : "bad");
                bridgeHint.textContent = bridge.bridgeOnline
                    ? (bridge.bridgeLinked
                        ? "🖥️ واتساب مربوط بالجوال" + (bridge.bridgeUser ? " (" + bridge.bridgeUser + ")" : "")
                        : "🖥️ الوسيط متصل — امسح الرمز للربط")
                    : "🖥️ الوسيط غير متصل";
            } else {
                bridgeHint.style.display = "none";
            }
            watchQr();
        }

        function renderRecipients(rows) {
            var body = $("peopleBody");
            if (!rows || !rows.length) {
                body.innerHTML = '<tr><td colspan="6" class="muted">لا توجد أرقام مطابقة</td></tr>';
                return;
            }
            body.innerHTML = rows.map(function (row) {
                return "<tr><td>" + esc(row.studentName) + "</td><td>" + esc(row.gradeName) + "</td><td>" +
                    esc(row.sectionName) + "</td><td>" + esc(row.guardianName) + '</td><td dir="ltr">' +
                    esc(row.phone) + "</td><td>" + esc(row.source) + "</td></tr>";
            }).join("");
        }

        function renderLog(rows) {
            var body = $("logBody");
            if (!rows || !rows.length) {
                body.innerHTML = '<tr><td colspan="7" class="muted">لا توجد رسائل بعد</td></tr>';
                return;
            }
            body.innerHTML = rows.map(function (row) {
                return "<tr><td>" + esc(row.createdAt) + "</td><td>" + esc(row.studentName) +
                    "</td><td>" + esc(row.guardianName) + '</td><td dir="ltr">' + esc(row.to) +
                    "</td><td>" + (row.channel === "sms" ? "SMS" : "واتساب") +
                    '</td><td><span class="' + (STATUS_CLASS[row.status] || "pill") + '">' +
                    esc(row.statusText || row.status || "—") + "</span>" +
                    (row.statusHint ? '<div class="wa-status-hint">' + esc(row.statusHint) + "</div>" : "") +
                    "</td><td>" +
                    esc(row.body) + "</td></tr>";
            }).join("");
        }

        function refreshStatus() {
            call("messages", { limit: 100 }, function (data) {
                renderLog(data.messages);
                notify("حُدّثت حالة التسليم من واتساب", "ok");
            });
        }

        function waitBridge(button, tries) {
            window.clearTimeout(waitBridge.timer);
            waitBridge.timer = window.setTimeout(function () {
                call("bridge_status", {}, function (data) {
                    if (data.online) {
                        button.disabled = false;
                        notify(data.message || "الوسيط يعمل", "ok");
                        load();
                        return;
                    }
                    if (!data.starting || tries >= 120) {
                        button.disabled = false;
                        notify(data.message || "تعذر تشغيل الوسيط", "err");
                        load();
                        return;
                    }
                    notify(data.message || "جارٍ تشغيل الوسيط المحلي…", "ok");
                    waitBridge(button, tries + 1);
                }, function () {
                    window.clearTimeout(waitBridge.timer);
                    button.disabled = false;
                });
            }, 2500);
        }

        function startBridge() {
            var button = $("bridgeStartBtn");
            if (!button || button.disabled) return;
            window.clearTimeout(waitBridge.timer);
            button.disabled = true;
            notify("جارٍ تشغيل الوسيط المحلي…", "ok");
            call("start_bridge", {}, function (data) {
                notify(data.message || (data.ok ? "الوسيط يعمل" : "تعذر تشغيل الوسيط"), data.ok ? "ok" : "err");
                if (data.ok && !data.online) {
                    waitBridge(button, 0);
                    return;
                }
                button.disabled = false;
                load();
            }, function () {
                button.disabled = false;
            });
        }

        function testConnection() {
            var button = $("bridgeTestBtn");
            if (!button || button.disabled) return;
            button.disabled = true;
            var to = ($("waTestTo") && $("waTestTo").value.trim()) || "";
            notify(to ? "جارٍ إرسال رسالة اختبار…" : "جارٍ اختبار الاتصال بالوسيط…", "ok");
            call("test_connection", { to: to }, function (data) {
                button.disabled = false;
                notify(data.message || "—", data.ok ? "ok" : "err");
                var hint = $("bridgeHint");
                if (hint) {
                    hint.style.display = "";
                    hint.className = "pill " + (data.linked ? "ok" : "bad");
                    hint.textContent = data.message || "—";
                }
                if (data.messageId) refreshStatus();
            });
        }

        function startStatusTimer() {
            window.clearInterval(statusTimer);
            statusTimer = window.setInterval(function () {
                var section = $("tab-log");
                if (section && !section.hidden) {
                    call("messages", { limit: 100 }, function (data) { renderLog(data.messages); });
                }
            }, 20000);
        }

        function fill(data) {
            var picked = snapshot();
            panel = data;
            var s = data.settings || {};
            $("waNumber").value = s.whatsappNumber || "";
            $("waCountry").value = s.whatsappCountry || "967";
            $("waMode").value = s.whatsappMode || "link";
            $("waSendMode").value = s.whatsappSendMode || "manual";
            $("waBridge").value = s.whatsappBridgeUrl || "";
            $("waPhoneId").value = s.whatsappPhoneId || "";
            $("waToken").value = "";
            $("waToken").placeholder = data.hasToken ? "محفوظ مسبقاً — اتركه فارغاً" : "اتركه فارغاً إن لم تستخدم السحابي";
            $("numberSource").value = s.parentNumberSource || "both";
            $("smsEnabled").value = s.smsEnabled ? "1" : "0";
            $("smsSender").value = s.smsSender || "";
            options($("filterGrade"), data.grades, "كل الصفوف");
            options($("sendGrade"), data.grades, "كل الصفوف");
            options($("filterSection"), data.sections, "كل الشعب");
            options($("sendSection"), data.sections, "كل الشعب");
            options($("filterStudent"), data.students, "كل الطلاب");
            options($("sendStudent"), data.students, "كل الطلاب");
            options($("filterGuardian"), data.guardians, "كل أولياء الأمور");
            options($("sendGuardian"), data.guardians, "كل أولياء الأمور");
            var html = '<option value="">بدون قالب</option>';
            (data.templates || []).forEach(function (row) {
                html += '<option value="' + esc(row.key || row.id) + '">' + esc(row.name) + "</option>";
            });
            $("template").innerHTML = html;
            var counts = data.counts || {};
            $("cStudents").textContent = counts.students != null ? counts.students : "—";
            $("cWith").textContent = counts.withNumber != null ? counts.withNumber : "—";
            $("cWithout").textContent = counts.withoutNumber != null ? counts.withoutNumber : "—";
            restore(picked);
            showInfo($("filterStudentInfo"), combos.filterStudent ? combos.filterStudent.values : []);
            showInfo($("sendStudentInfo"), combos.sendStudent ? combos.sendStudent.values : []);
            renderRecipients(data.recipients);
            renderLog(data.messages);
            updateQr(data.qr);
        }

        function save() {
            var values = {
                whatsappNumber: $("waNumber").value.trim(),
                whatsappCountry: $("waCountry").value.trim(),
                whatsappMode: $("waMode").value,
                whatsappSendMode: $("waSendMode").value,
                whatsappBridgeUrl: $("waBridge").value.trim(),
                whatsappPhoneId: $("waPhoneId").value.trim(),
                parentNumberSource: $("numberSource").value
            };
            if ($("waToken").value.trim()) values.whatsappToken = $("waToken").value.trim();
            call("save_settings", { values: values }, function (data) {
                notify(data.message || "حُفظت الإعدادات", "ok");
                if (data.qr) updateQr(data.qr);
                load();
            });
        }

        function picks(id) {
            return combos[id] ? combos[id].values.join(",") : "";
        }

        function preview() {
            call("preview_recipients", {
                grade_id: $("filterGrade").value,
                section_id: $("filterSection").value,
                source: $("numberSource").value,
                student_id: picks("filterStudent"),
                guardian_id: picks("filterGuardian")
            }, function (data) {
                renderRecipients(data.recipients);
                $("cWith").textContent = data.count;
                notify("عدد أولياء الأمور بأرقام: " + data.count, "ok");
            });
        }

        function send() {
            var button = $("sendBtn");
            button.disabled = true;
            call("send_message", {
                kind: $("kind").value,
                grade_id: $("sendGrade").value,
                section_id: $("sendSection").value,
                source: $("numberSource").value,
                channel: $("channel").value,
                template: $("template").value,
                body: $("body").value,
                dry_run: 0,
                student_id: picks("sendStudent"),
                guardian_id: picks("sendGuardian")
            }, function (data) {
                button.disabled = false;
                if (data.ok === false) { notify(data.message || "تعذر الإرسال", "err"); return; }
                notify(data.message || "تم الإرسال", "ok");
                $("sendPreview").innerHTML = (data.preview || []).map(function (line) {
                    return '<div class="pill" style="margin:4px 0">' + esc(line) + "</div>";
                }).join("");
                load();
            });
        }

        function dryRun() {
            call("send_message", {
                kind: $("kind").value,
                grade_id: $("sendGrade").value,
                section_id: $("sendSection").value,
                source: $("numberSource").value,
                channel: $("channel").value,
                template: $("template").value,
                body: $("body").value,
                dry_run: 1,
                student_id: picks("sendStudent"),
                guardian_id: picks("sendGuardian")
            }, function (data) {
                if (data.ok === false) { notify(data.message || "لا يوجد مستلمون", "err"); return; }
                notify("سيُرسل إلى " + data.count + " ولي أمر", "ok");
                $("sendPreview").innerHTML = (data.preview || []).map(function (line) {
                    return '<div class="pill" style="margin:4px 0">' + esc(line) + "</div>";
                }).join("");
            });
        }

        function saveSms() {
            call("save_settings", { values: {
                smsEnabled: $("smsEnabled").value === "1",
                smsSender: $("smsSender").value.trim()
            } }, function () {
                notify("حُفظت إعدادات SMS", "ok");
            });
        }

        function load() {
            call("get_panel", {}, fill);
        }

        function tab(name) {
            ["link", "people", "send", "log"].forEach(function (key) {
                var section = $("tab-" + key);
                if (section) section.hidden = key !== name;
            });
            Array.prototype.forEach.call(root.querySelectorAll(".tabs button"), function (button) {
                button.classList.toggle("active", button.getAttribute("data-tab") === name);
            });
            if (name === "log") {
                call("messages", { limit: 100 }, function (data) { renderLog(data.messages); });
            }
        }

        Array.prototype.forEach.call(root.querySelectorAll(".tabs button"), function (button) {
            button.addEventListener("click", function () { tab(button.getAttribute("data-tab")); });
        });

        // ربط آمن: عنصر واحد مفقود لا يمنع بقية الأزرار من العمل
        function bind(id, eventName, handler) {
            var node = $(id);
            if (!node) return null;
            node.addEventListener(eventName, handler);
            return node;
        }

        bind("saveBtn", "click", save);
        bind("smsSaveBtn", "click", saveSms);
        bind("statusBtn", "click", refreshStatus);
        bind("bridgeStartBtn", "click", startBridge);
        bind("bridgeTestBtn", "click", testConnection);
        bind("qrBtn", "click", function () {
            call("refresh_qr", {}, function (data) { updateQr(data.qr); notify("حُدّث الباركود", "ok"); });
        });
        bind("printBtn", "click", function () { window.print(); });
        bind("previewBtn", "click", preview);
        bind("dryBtn", "click", dryRun);
        bind("sendBtn", "click", send);
        bind("template", "change", function () {
            var key = $("template").value;
            var found = ((panel || {}).templates || []).filter(function (row) {
                return (row.key || row.id) === key;
            })[0];
            if (found && found.body) $("body").value = found.body;
        });
        bind("kind", "change", function () {
            var map = { fees: "💵 أقساط ورسوم مستحقة", results: "🏅 نتائج الطلاب", reports: "📄 تقارير الحضور" };
            var label = map[$("kind").value];
            if (label) $("sendHint").textContent = label;
        });

        var filterStudent = comboFor("filterStudent", false);
        var sendStudent = comboFor("sendStudent", true);
        comboFor("filterGuardian", false);
        comboFor("sendGuardian", false);
        if (filterStudent) {
            filterStudent.onChange = function (values) {
                showInfo($("filterStudentInfo"), values);
            };
        }
        if (sendStudent) {
            sendStudent.onChange = function (values) {
                showInfo($("sendStudentInfo"), values);
            };
        }
        startStatusTimer();

        var initial = (window.location.hash || "").replace("#", "");
        if (["link", "people", "send", "log"].indexOf(initial) >= 0) {
            tab(initial);
        }

        load();
    }

    window.schools_whatsapp_panel = { mount: mount };
})();

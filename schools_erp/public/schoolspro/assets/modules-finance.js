/* الشؤون المالية والمحاسبة — الرسوم والأقساط والفواتير والتحصيل والحسابات */
(function () {
  'use strict';
  var SP = window.SP;

  function sectionLabel(section) {
    if (!section) return '';
    return (SP.labelOf(SP.boot.grades, section.gradeId) || '') + ' - ' + (section.name || '');
  }

  function sectionOptions(emptyLabel) {
    return [{ value: '', label: emptyLabel || 'كل الشعب' }].concat((SP.boot.sections || []).map(function (section) {
      return { value: section.id, label: sectionLabel(section) };
    }));
  }

  function gradeOptions(emptyLabel) {
    return [{ value: '', label: emptyLabel || 'كل الصفوف' }].concat((SP.boot.grades || []).map(function (grade) {
      return { value: grade.id, label: grade.name };
    }));
  }

  function yearOptions(emptyLabel) {
    return [{ value: '', label: emptyLabel || 'كل الأعوام' }].concat((SP.boot.years || []).map(function (year) {
      return { value: year.id, label: year.name };
    }));
  }

  function accountOptions(emptyLabel) {
    return [{ value: '', label: emptyLabel || '— اختر حساباً —' }].concat((SP.boot.accounts || []).map(function (row) {
      return { value: row.id, label: (row.code || '') + ' — ' + (row.name || '') };
    }));
  }

  function cashboxOptions() {
    return (SP.boot.cashboxes || []).map(function (box) { return { value: box.id, label: box.name }; });
  }

  var studentsCache = null;
  function loadStudents(force) {
    if (studentsCache && !force) return Promise.resolve(studentsCache);
    function remember(rows) {
      studentsCache = (rows || []).map(function (row) {
        return { id: row.id, name: row.name, code: row.code,
                 sectionName: row.sectionName || '', balance: row.balance };
      }).sort(function (a, b) {
        return String(a.name || '').localeCompare(String(b.name || ''), 'ar');
      });
      return studentsCache;
    }
    return SP.api('/accounts/student-balances').then(function (result) {
      return remember(result.data);
    }).catch(function () {
      return SP.api('/students').then(function (result) { return remember(result.data); });
    });
  }

  function studentOptions(emptyLabel) {
    return [{ value: '', label: emptyLabel || '— بدون طالب —' }].concat((studentsCache || []).map(function (row) {
      return { value: row.id, label: (row.name || '') + ' — ' + (row.code || '') };
    }));
  }

  function receivableAccountIds() {
    var maps = SP.boot.accountMappings || {};
    var ids = {};
    if (maps.receivable) ids[maps.receivable] = true;
    if (maps.studentParent) ids[maps.studentParent] = true;
    (SP.boot.accounts || []).forEach(function (row) {
      if (row.studentId || (maps.studentParent && row.parentId === maps.studentParent)) ids[row.id] = true;
    });
    return ids;
  }

  function methodLabel(method) {
    return { cash: 'نقداً', bank: 'بنك', card: 'شبكة' }[method] || method || '';
  }

  function statusBadge(status, overdue) {
    var map = {
      paid: ['success', 'مدفوعة'], partial: ['warning', 'جزئية'], unpaid: ['danger', 'غير مدفوعة'],
      carried: ['info', 'مُرحّل'], void: ['', 'ملغاة']
    };
    var pair = map[status] || ['', status || '—'];
    var text = pair[1];
    if (overdue && status !== 'paid') { pair = ['danger', text + ' ومتأخرة']; }
    return '<span class="badge ' + pair[0] + '">' + text + '</span>';
  }

  function fieldValues(wrap) {
    var body = {};
    Array.prototype.forEach.call(wrap.querySelectorAll('[data-key]'), function (input) {
      var key = input.getAttribute('data-key');
      body[key] = input.type === 'checkbox' ? input.checked : input.value;
    });
    return body;
  }

  function filterField(label, key, options, value, extra) {
    var html = '<div class="field ' + (extra || '') + '"><label>' + SP.esc(label) + '</label>';
    html += '<select data-key="' + SP.esc(key) + '">' + (options || []).map(function (option) {
      return '<option value="' + SP.esc(option.value) + '"' + (String(option.value) === String(value || '') ? ' selected' : '') + '>' +
        SP.esc(option.label) + '</option>';
    }).join('') + '</select></div>';
    return html;
  }

  // ───────────────────────── الصفحة الرئيسية ─────────────────────────
  // صفحة واحدة للتبويبات المالية/المحاسبية، وكل صفحة تعرض ما يخصها فقط:
  // الشؤون المالية = الرسوم والفواتير والتحصيل والكشوف، الأستاذ العام = الحسابات والقيود والتقارير.
  var TAB_LABELS = [
    ['overview', '📊 نظرة عامة'], ['fees', '📋 الرسوم والأقساط'], ['invoices', '🧾 الفواتير'],
    ['collections', '💵 التحصيل والسندات'], ['statements', '📄 كشوف الحساب'],
    ['accounts', '📚 دليل الحسابات'], ['vouchers', '🧮 القيود والسندات'],
    ['discounts', '🎁 الخصومات والعروض'], ['reports', '📈 التقارير المالية']
  ];

  function financePage(startTab, allow) {
    return function (view) {
      var tabs = {
        overview: overviewTab, fees: feesTab, invoices: invoicesTab, collections: collectionsTab,
        statements: statementsTab, accounts: accountsTab, vouchers: vouchersTab,
        discounts: discountsTab, reports: reportsTab
      };
      var keys = TAB_LABELS.filter(function (pair) { return !allow || allow.indexOf(pair[0]) >= 0; });
      view.innerHTML =
        '<div class="tabs" id="fnTabs">' + keys.map(function (pair) {
          return '<button class="tab" data-tab="' + pair[0] + '">' + pair[1] + '</button>';
        }).join('') + '</div><div class="tab-pane" id="fnPane"></div>';
      var pane = view.querySelector('#fnPane');
      function show(name) {
        Array.prototype.forEach.call(view.querySelectorAll('#fnTabs .tab'), function (btn) {
          btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
        });
        pane.innerHTML = '';
        pane.appendChild(tabs[name]());
      }
      Array.prototype.forEach.call(view.querySelectorAll('#fnTabs .tab'), function (btn) {
        btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
      });
      var first = keys[0][0];
      show(tabs[startTab] && (!allow || allow.indexOf(startTab) >= 0) ? startTab : first);
      return Promise.resolve();
    };
  }

  // ───────────────────────── نظرة عامة ─────────────────────────
  function overviewTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML = '<div id="fnKpis" class="grid grid-auto" style="margin-bottom:14px"></div>' +
      '<div class="grid grid-2">' +
        '<div class="card"><div class="card-head"><h3>💰 التحصيل حسب الطريقة</h3></div><div class="card-pad" id="fnMethods"></div></div>' +
        '<div class="card"><div class="card-head"><h3>⏰ أقساط مستحقة قريباً</h3><div class="spacer"></div>' +
          '<button class="btn btn-sm" id="fnRemind" title="تذكيرات">🔔 تذكيرات</button></div>' +
          '<div class="card-pad" id="fnSoon"></div></div>' +
      '</div>' +
      '<div class="card" style="margin-top:14px"><div class="card-head"><h3>📅 استحقاقات الأقساط القادمة</h3></div>' +
        '<div class="card-pad" id="fnUpcoming"></div></div>';
    SP.api('/finance/summary').then(function (result) {
      var data = result.data || {};
      wrap.querySelector('#fnKpis').innerHTML =
        SP.kpi({ label: 'إجمالي الرسوم', value: SP.fmtMoney(data.billed), icon: '📋', kind: 'kpi-school' }) +
        SP.kpi({ label: 'المحصّل', value: SP.fmtMoney(data.collected), icon: '✅', kind: 'success', note: 'نسبة التحصيل ' + SP.fmtNum(data.collectionRate, 1) + '%' }) +
        SP.kpi({ label: 'المتبقي', value: SP.fmtMoney(data.due), icon: '⏳', kind: data.due > 0 ? 'warn' : '' }) +
        SP.kpi({ label: 'متأخر السداد', value: SP.fmtMoney(data.overdue), icon: '⛔', kind: data.overdue > 0 ? 'danger' : '', note: SP.fmtNum(data.overdueInstallments) + ' قسط متأخر' }) +
        SP.kpi({ label: 'الأقساط', value: SP.fmtNum(data.installments), icon: '🧮', note: SP.fmtNum(data.installmentsDue) + ' غير مسدد' }) +
        SP.kpi({ label: 'تحصيل اليوم', value: SP.fmtMoney(data.todayCollected), icon: '📅' });
      var methods = data.byMethod || [];
      wrap.querySelector('#fnMethods').innerHTML = methods.length ? methods.map(function (row) {
        var percent = data.collected ? Math.round(row.amount * 100 / data.collected) : 0;
        return '<div class="bar-row" style="margin-bottom:10px"><span>' + SP.esc(methodLabel(row.method)) + '</span>' +
          '<div class="bar-track"><div class="bar-fill" style="width:' + percent + '%"></div></div>' +
          '<span class="val">' + SP.fmtMoney(row.amount) + '</span></div>';
      }).join('') : '<div class="empty"><span class="ico">💰</span>لا توجد تحصيلات بعد</div>';
      wrap.querySelector('#fnSoon').innerHTML =
        '<div class="stat-line"><span>أقساط خلال 30 يوماً</span><strong>' + SP.fmtMoney(data.soonAmount) + '</strong></div>' +
        '<div class="stat-line"><span>عدد الأقساط</span><strong>' + SP.fmtNum(data.soonCount) + '</strong></div>' +
        '<div class="stat-line"><span>الخصومات الممنوحة</span><strong>' + SP.fmtMoney(data.discounts) + '</strong></div>' +
        '<div class="stat-line"><span>هياكل الرسوم</span><strong>' + SP.fmtNum(data.structures) + '</strong></div>';
    });
    SP.api('/fees/installments').then(function (result) {
      var rows = (result.data || []).filter(function (row) { return row.due > 0; }).slice(0, 12);
      wrap.querySelector('#fnUpcoming').innerHTML = SP.tableHtml([
        { label: 'الاستحقاق', get: function (row) { return row.dueDate; } },
        { label: 'الطالب', get: function (row) { return row.studentName; } },
        { label: 'الشعبة', get: function (row) { return row.sectionName; } },
        { label: 'القسط', get: function (row) { return row.name; } },
        { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' },
        { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.due); }, cls: 'num' },
        { label: 'الحالة', raw: true, get: function (row) { return statusBadge(row.status, row.overdue); } }
      ], rows, { empty: 'لا توجد أقساط مستحقة — ولّد فواتير من هيكل الرسوم' });
    });
    wrap.querySelector('#fnRemind').addEventListener('click', function () {
      SP.api('/fees/reminders?days=7').then(function (result) {
        var rows = result.data || [];
        SP.openModal({
          title: 'تذكيرات الأقساط المستحقة', size: 'md',
          body: rows.length ? SP.tableHtml([
            { label: 'الطالب', get: function (row) { return row.studentName; } },
            { label: 'ولي الأمر', get: function (row) { return row.guardianName || '—'; } },
            { label: 'الهاتف', get: function (row) { return row.guardianPhone || '—'; } },
            { label: 'الاستحقاق', get: function (row) { return row.dueDate; } },
            { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' }
          ], rows) + '<div class="totals" style="margin-top:10px">إجمالي المستحق: ' + SP.fmtMoney(result.total) + '</div>'
            : '<div class="empty"><span class="ico">✅</span>لا توجد أقساط مستحقة خلال الفترة</div>',
          footer: '<button class="btn" data-close>إغلاق</button>'
        });
      });
    });
    return wrap;
  }

  // ───────────────────────── هيكل الرسوم والأقساط ─────────────────────────
  function itemsText(items) {
    return (items || []).map(function (item) { return item.name + ': ' + item.amount; }).join('\n');
  }

  function parseItems(text) {
    return String(text || '').split(/\n+/).map(function (line) {
      var parts = line.split(':');
      var name = (parts[0] || '').trim();
      var amount = Number(String(parts[1] || '').replace(/[^\d.]/g, ''));
      return name ? { name: name, amount: amount || 0 } : null;
    }).filter(Boolean);
  }

  function planText(plan) {
    return (plan || []).map(function (row) {
      return row.name + ': ' + row.percent + ': ' + (row.dueDate || '');
    }).join('\n');
  }

  function parsePlan(text) {
    return String(text || '').split(/\n+/).map(function (line, index) {
      var parts = line.split(':');
      var name = (parts[0] || '').trim();
      if (!name) return null;
      var percent = Number(String(parts[1] || '').replace(/[^\d.]/g, ''));
      var date = (parts[2] || '').trim();
      return { name: name, percent: percent, dueDate: date };
    }).filter(Boolean);
  }

  function feesTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="card-head"><h3>📋 هياكل الرسوم</h3><div class="spacer"></div>' +
        (SP.can('finance', 'add') ? '<button class="btn btn-primary btn-sm" id="stAdd">＋ هيكل رسوم</button>' +
          '<button class="btn btn-sm" id="stGen">⚡ توليد فواتير</button>' +
          '<button class="btn btn-sm" id="stCarry">↪️ ترحيل الأرصدة</button>' : '') +
      '</div><div id="stBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>🧮 الأقساط</h3></div>' +
        '<div class="card-pad" style="padding-bottom:0"><div class="filters" id="inFilters">' +
          filterField('الشعبة', 'sectionId', sectionOptions()) +
          filterField('الحالة', 'status', [{ value: '', label: 'كل الأقساط' }, { value: 'unpaid', label: 'غير مسددة' },
            { value: 'partial', label: 'مسددة جزئياً' }, { value: 'paid', label: 'مسددة' },
            { value: 'overdue', label: 'متأخرة' }, { value: 'carried', label: 'مُرحّلة' }]) +
          '<div class="field"><label>من تاريخ</label><input type="date" data-key="from"></div>' +
          '<div class="field"><label>إلى تاريخ</label><input type="date" data-key="to"></div>' +
          '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="inFilterBtn">🔎 تطبيق</button></div>' +
        '</div></div><div id="inBody" class="card-pad"></div></div>';

    var structures = [];

    function load() {
      SP.api('/collections/feeStructures').then(function (result) {
        structures = result.data || [];
        wrap.querySelector('#stBody').innerHTML = SP.tableHtml([
          { label: 'الهيكل', get: function (row) { return row.name; } },
          { label: 'الصف', get: function (row) { return SP.labelOf(SP.boot.grades, row.gradeId) || 'كل الصفوف'; } },
          { label: 'العام', get: function (row) { return SP.labelOf(SP.boot.years, row.yearId) || '—'; } },
          { label: 'البنود', get: function (row) { return (row.items || []).length; } },
          { label: 'الأقساط', get: function (row) { return (row.installments || []).length || 1; } },
          { label: 'الإجمالي', get: function (row) { return SP.fmtMoney(row.total); }, cls: 'num' },
          { label: 'الاستحقاق', get: function (row) { return row.dueDate || '—'; } }
        ], structures, {
          empty: 'لا يوجد هيكل رسوم — أضف هيكلاً ثم ولّد الفواتير',
          actions: function (row) {
            return (SP.can('finance', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '') +
              (SP.can('finance', 'delete') ? SP.actionButton('🗑️', 'حذف', 'delete', row) : '');
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#stBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = structures.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'edit') return editStructure(row);
            SP.confirmBox('حذف هيكل رسوم', 'سيتم حذف الهيكل فقط دون الفواتير المولدة.', function () {
              SP.api('/collections/feeStructures/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function () { SP.toast('تم الحذف'); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
      });
    }

    function editStructure(row) {
      row = row || {};
      SP.openForm({
        title: row.id ? 'تعديل هيكل الرسوم' : 'إضافة هيكل رسوم',
        fields: [
          { key: 'name', label: 'اسم الهيكل', type: 'text', required: true, col: 2, value: row.name },
          { key: 'gradeId', label: 'الصف', type: 'select', options: gradeOptions('كل الصفوف'), value: row.gradeId },
          { key: 'yearId', label: 'العام الدراسي', type: 'select', options: yearOptions('العام الحالي'), value: row.yearId },
          { key: 'feeTypeId', label: 'نوع الرسم', type: 'select',
            options: [{ value: '', label: '— بدون —' }].concat((SP.boot.feeTypes || []).map(function (type) {
              return { value: type.id, label: type.name };
            })), value: row.feeTypeId },
          { key: 'dueDate', label: 'تاريخ أول استحقاق', type: 'date', value: row.dueDate },
          { key: 'itemsText', label: 'البنود (اسم البند: المبلغ)', type: 'textarea', col: 2,
            hint: 'بند في كل سطر، مثال: رسوم دراسية: 100000', value: itemsText(row.items) },
          { key: 'planText', label: 'خطة الأقساط (الاسم: النسبة%: تاريخ الاستحقاق)', type: 'textarea', col: 2,
            hint: 'اتركها فارغة لدفعة واحدة. مثال: القسط الأول: 40: 2026-09-10', value: planText(row.installments) }
        ],
        onSubmit: function (values) {
          var body = {
            name: values.name, gradeId: values.gradeId, yearId: values.yearId,
            feeTypeId: values.feeTypeId, dueDate: values.dueDate,
            items: parseItems(values.itemsText), installments: parsePlan(values.planText)
          };
          if (row.id) body.id = row.id;
          return SP.api('/collections/feeStructures', { method: 'POST', body: body })
            .then(function () { SP.toast('تم الحفظ'); return load(); });
        }
      });
    }

    var stAdd = wrap.querySelector('#stAdd');
    if (stAdd) stAdd.addEventListener('click', function () { editStructure(null); });

    var stGen = wrap.querySelector('#stGen');
    if (stGen) stGen.addEventListener('click', function () {
      if (!structures.length) { SP.toast('أضف هيكل رسوم أولاً', 'warning'); return; }
      SP.openForm({
        title: 'توليد فواتير من هيكل رسوم',
        fields: [
          { key: 'structureId', label: 'الهيكل', type: 'select', required: true, col: 2,
            options: structures.map(function (row) { return { value: row.id, label: row.name + ' — ' + SP.fmtMoney(row.total) }; }) },
          { key: 'sectionId', label: 'الشعبة (اختياري)', type: 'select', options: sectionOptions() },
          { key: 'dueDate', label: 'تجاوز تاريخ الاستحقاق', type: 'date' }
        ],
        submitLabel: 'توليد',
        onSubmit: function (values) {
          return SP.api('/fees/generate', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); load(); loadInstallments(); });
        }
      });
    });

    var stCarry = wrap.querySelector('#stCarry');
    if (stCarry) stCarry.addEventListener('click', function () {
      var years = SP.boot.years || [];
      if (years.length < 2) { SP.toast('أضف السنة الدراسية الجديدة أولاً من الإعدادات', 'warning'); return; }
      SP.openForm({
        title: 'ترحيل الأرصدة غير المحصّلة إلى سنة جديدة',
        fields: [
          { key: 'fromYearId', label: 'من العام', type: 'select', required: true,
            options: years.map(function (year) { return { value: year.id, label: year.name }; }) },
          { key: 'toYearId', label: 'إلى العام', type: 'select', required: true,
            options: years.map(function (year) { return { value: year.id, label: year.name }; }) },
          { key: 'dueDate', label: 'تاريخ استحقاق الرصيد', type: 'date' }
        ],
        hint: 'ينشئ فاتورة رصيد مرحّل لكل طالب عليه مبلغ متبقٍ، ويعلّم أقساطه القديمة كمُرحّلة.',
        submitLabel: 'ترحيل',
        onSubmit: function (values) {
          return SP.api('/fees/carry-forward', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); loadInstallments(); });
        }
      });
    });

    var installmentRows = [];
    function printNotice(row) {
      SP.api('/fees/statement?studentId=' + row.studentId).then(function (result) {
        var data = result.data || {};
        SP.printHtml('إشعار أقساط — ' + ((data.student || {}).name || ''), SP.installmentNoticeHtml(data));
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }
    function loadInstallments() {
      var body = fieldValues(wrap.querySelector('#inFilters'));
      var params = Object.keys(body).filter(function (key) { return body[key]; }).map(function (key) {
        return key + '=' + encodeURIComponent(body[key]);
      });
      SP.api('/fees/installments' + (params.length ? '?' + params.join('&') : '')).then(function (result) {
        installmentRows = result.data || [];
        var totals = result.totals || {};
        wrap.querySelector('#inBody').innerHTML =
          '<div class="grid grid-auto" style="margin-bottom:12px">' +
            SP.kpi({ label: 'إجمالي الأقساط', value: SP.fmtMoney(totals.amount), icon: '🧮' }) +
            SP.kpi({ label: 'المسدد', value: SP.fmtMoney(totals.paid), icon: '✅', kind: 'success' }) +
            SP.kpi({ label: 'المتبقي', value: SP.fmtMoney(totals.due), icon: '⏳', kind: totals.due > 0 ? 'warn' : '' }) +
          '</div>' + SP.tableHtml([
            { label: 'القسط', get: function (row) { return row.name; } },
            { label: 'الطالب', get: function (row) { return row.studentName; } },
            { label: 'الشعبة', get: function (row) { return row.sectionName; } },
            { label: 'الاستحقاق', get: function (row) { return row.dueDate; } },
            { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' },
            { label: 'المسدد', get: function (row) { return SP.fmtMoney(row.paid); }, cls: 'num' },
            { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.due); }, cls: 'num' },
            { label: 'الحالة', raw: true, get: function (row) { return statusBadge(row.status, row.overdue); } }
          ], installmentRows, {
            empty: 'لا توجد أقساط مطابقة',
            actions: function (row) {
              var html = SP.actionButton('🖨️', 'إشعار أقساط', 'notice', row);
              if (row.due > 0 && SP.can('finance', 'add')) html += SP.actionButton('💵', 'تحصيل القسط', 'pay', row);
              if (SP.can('finance', 'edit')) html += SP.actionButton('📅', 'تأجيل الاستحقاق', 'reschedule', row);
              return html;
            }
          });
        Array.prototype.forEach.call(wrap.querySelectorAll('#inBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = installmentRows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'notice') return printNotice(row);
            if (act === 'pay') return payForm(row.invoiceId, row.id, row.due);
            SP.openForm({
              title: 'تأجيل القسط — ' + row.studentName,
              fields: [{ key: 'dueDate', label: 'تاريخ الاستحقاق الجديد', type: 'date', required: true, value: row.dueDate }],
              onSubmit: function (values) {
                return SP.api('/fees/installments/' + row.id + '/reschedule', { method: 'POST', body: values })
                  .then(function () { SP.toast('تم تأجيل القسط'); loadInstallments(); });
              }
            });
          });
        });
      });
    }
    wrap.querySelector('#inFilterBtn').addEventListener('click', loadInstallments);
    load();
    loadInstallments();
    return wrap;
  }

  // ───────────────────────── التحصيل ─────────────────────────
  function payForm(invoiceId, installmentId, due) {
    SP.openForm({
      title: 'تحصيل دفعة',
      fields: [
        { key: 'amount', label: 'المبلغ' + (due ? ' (المتبقي ' + SP.fmtMoney(due) + ')' : ''), type: 'number',
          required: true, defaultValue: due || 0 },
        { key: 'method', label: 'طريقة الدفع', type: 'select', defaultValue: 'cash', options: [
          { value: 'cash', label: 'نقداً' }, { value: 'bank', label: 'بنك' }, { value: 'card', label: 'شبكة' }
        ] },
        { key: 'cashboxId', label: 'الخزينة', type: 'select', required: true,
          defaultValue: ((SP.boot.cashboxes || [])[0] || {}).id || '',
          options: cashboxOptions() },
        { key: 'date', label: 'التاريخ', type: 'date', defaultValue: SP.todayIso() },
        { key: 'note', label: 'ملاحظة', type: 'text', col: 2 }
      ],
      submitLabel: 'تسجيل الدفعة',
      onSubmit: function (values) {
        values.invoiceId = invoiceId;
        if (installmentId) values.installmentId = installmentId;
        return SP.api('/fees/pay', { method: 'POST', body: values }).then(function (result) {
          SP.toast(result.message);
          SP.refreshAll();
        });
      }
    });
  }

  // ───────────────────────── الفواتير ─────────────────────────
  function invoicesTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card"><div class="card-pad" style="padding-bottom:0"><div class="filters" id="ivFilters">' +
        '<div class="field"><label>بحث</label><input data-key="search" placeholder="رقم الفاتورة أو الطالب"></div>' +
        filterField('الشعبة', 'sectionId', sectionOptions()) +
        filterField('العام', 'yearId', yearOptions()) +
        filterField('الحالة', 'status', [{ value: '', label: 'كل الحالات' }, { value: 'unpaid', label: 'غير مدفوعة' },
          { value: 'partial', label: 'مدفوعة جزئياً' }, { value: 'paid', label: 'مدفوعة' }]) +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="ivApply">🔎 بحث</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="ivNew">＋ فاتورة</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="ivPrint">🖨️ طباعة</button></div>' +
      '</div></div><div id="ivBody" class="card-pad"></div></div>';
    var rows = [];
    function load() {
      var body = fieldValues(wrap.querySelector('#ivFilters'));
      var params = Object.keys(body).filter(function (key) { return body[key]; }).map(function (key) {
        return key + '=' + encodeURIComponent(body[key]);
      });
      SP.api('/fees/invoices' + (params.length ? '?' + params.join('&') : '')).then(function (result) {
        rows = result.data || [];
        wrap.querySelector('#ivBody').innerHTML = SP.tableHtml([
          { label: 'الفاتورة', get: function (row) { return row.number; } },
          { label: 'الطالب', get: function (row) { return row.studentName; } },
          { label: 'الشعبة', get: function (row) { return row.sectionName; } },
          { label: 'التاريخ', get: function (row) { return row.date; } },
          { label: 'الإجمالي', get: function (row) { return SP.fmtMoney(row.total); }, cls: 'num' },
          { label: 'الخصم', get: function (row) { return SP.fmtMoney(row.discount); }, cls: 'num' },
          { label: 'المدفوع', get: function (row) { return SP.fmtMoney(row.paid); }, cls: 'num' },
          { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.due); }, cls: 'num' },
          { label: 'الحالة', raw: true, get: function (row) { return statusBadge(row.status); } }
        ], rows, {
          empty: 'لا توجد فواتير — ولّد فواتير من هيكل الرسوم',
          actions: function (row) {
            var html = '';
            if (row.due > 0 && SP.can('finance', 'add')) html += SP.actionButton('💵', 'تحصيل دفعة', 'pay', row);
            if (SP.can('finance', 'edit')) html += SP.actionButton('🎁', 'خصم', 'discount', row);
            html += SP.actionButton('🖨️', 'طباعة الفاتورة', 'print', row);
            html += SP.actionButton('🧮', 'الأقساط', 'installments', row);
            return html;
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#ivBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'pay') return payForm(row.id, '', row.due);
            if (act === 'discount') return discountForm(row);
            if (act === 'print') return printInvoice(row);
            if (act === 'installments') return invoiceSchedule(row);
          });
        });
      });
    }
    function discountForm(row) {
      SP.openForm({
        title: 'خصم على الفاتورة ' + row.number,
        fields: [
          { key: 'percent', label: 'نسبة الخصم %', type: 'number', defaultValue: row.discountPercent || 0 },
          { key: 'amount', label: 'أو قيمة الخصم', type: 'number', defaultValue: row.discount || 0 },
          { key: 'reason', label: 'سبب الخصم / العرض', type: 'text', col: 2, defaultValue: row.discountReason }
        ],
        hint: 'إذا أدخلت نسبة تُحسب القيمة تلقائياً من إجمالي الفاتورة. يمكن ربط خصم دائم بالطالب من تبويب «الخصومات والعروض».',
        onSubmit: function (values) {
          values.invoiceId = row.id;
          return SP.api('/fees/discount', { method: 'POST', body: values })
            .then(function () { SP.toast('تم تطبيق الخصم'); load(); });
        }
      });
    }

    function newInvoiceForm() {
      loadStudents().then(function () {
        var structures = SP.boot.feeStructures || [];
        SP.openForm({
          title: 'فاتورة رسوم جديدة لطالب',
          fields: [
            { key: 'studentId', label: 'الطالب', type: 'select', required: true, col: 2,
              options: studentOptions('— اختر الطالب —') },
            { key: 'structureId', label: 'هيكل الرسوم (اختياري)', type: 'select', col: 2,
              options: [{ value: '', label: '— فاتورة ببنود يدوية —' }].concat(structures.map(function (item) {
                return { value: item.id, label: (item.name || '') + ' — ' + SP.fmtMoney(item.total || 0) };
              })) },
            { key: 'dueDate', label: 'تاريخ الاستحقاق', type: 'date', defaultValue: SP.todayIso() },
            { key: 'discountPercent', label: 'خصم %', type: 'number', defaultValue: 0 },
            { key: 'discountAmount', label: 'خصم مبلغ', type: 'number', defaultValue: 0 },
            { key: 'itemsText', label: 'البنود (اسم البند: المبلغ)', type: 'textarea', col: 2,
              hint: 'اتركها فارغة لاستخدام بنود هيكل الرسوم. مثال: رسوم دراسية: 50000' },
            { key: 'reason', label: 'سبب الخصم / العرض', type: 'text', col: 2 }
          ],
          hint: 'الفاتورة ترتبط بالطالب مباشرة وتُنشئ أقساطها وقيد الاستحقاق تلقائياً.',
          submitLabel: 'إنشاء الفاتورة',
          onSubmit: function (values) {
            var body = {
              studentId: values.studentId, structureId: values.structureId, dueDate: values.dueDate,
              discountPercent: values.discountPercent, discountAmount: values.discountAmount,
              reason: values.reason
            };
            var items = parseItems(values.itemsText);
            if (items.length) body.items = items;
            return SP.api('/fees/invoice', { method: 'POST', body: body })
              .then(function (result) { SP.toast(result.message); load(); });
          }
        });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }
    function invoiceSchedule(row) {
      SP.api('/fees/installments?invoiceId=' + row.id).then(function (result) {
        var list = result.data || [];
        SP.openModal({
          title: 'أقساط الفاتورة ' + row.number, size: 'md',
          body: SP.tableHtml([
            { label: 'القسط', get: function (item) { return item.name; } },
            { label: 'الاستحقاق', get: function (item) { return item.dueDate; } },
            { label: 'المبلغ', get: function (item) { return SP.fmtMoney(item.amount); }, cls: 'num' },
            { label: 'المسدد', get: function (item) { return SP.fmtMoney(item.paid); }, cls: 'num' },
            { label: 'المتبقي', get: function (item) { return SP.fmtMoney(item.due); }, cls: 'num' },
            { label: 'الحالة', raw: true, get: function (item) { return statusBadge(item.status, item.overdue); } }
          ], list),
          footer: '<button class="btn" data-close>إغلاق</button>'
        });
      });
    }
    function printInvoice(row) {
      SP.printHtml('فاتورة ' + row.number, '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
        '<h2>فاتورة رسوم — ' + SP.esc(row.number) + '</h2>' +
        '<table><tr><th>الطالب</th><td>' + SP.esc(row.studentName) + ' (' + SP.esc(row.studentCode) + ')</td></tr>' +
        '<tr><th>الشعبة</th><td>' + SP.esc(row.sectionName) + '</td></tr>' +
        '<tr><th>التاريخ</th><td>' + SP.esc(row.date) + '</td></tr>' +
        '<tr><th>الاستحقاق</th><td>' + SP.esc(row.dueDate) + '</td></tr></table>' +
        '<table><thead><tr><th>البند</th><th>المبلغ</th></tr></thead><tbody>' +
        (row.items || []).map(function (item) {
          return '<tr><td>' + SP.esc(item.name) + '</td><td>' + SP.fmtMoney(item.amount) + '</td></tr>';
        }).join('') + '</tbody></table>' +
        '<div class="totals">الإجمالي: ' + SP.fmtMoney(row.total) + ' — الخصم: ' + SP.fmtMoney(row.discount) +
        ' — المدفوع: ' + SP.fmtMoney(row.paid) + ' — <strong>المتبقي: ' + SP.fmtMoney(row.due) + '</strong></div>');
    }
    wrap.querySelector('#ivNew').addEventListener('click', newInvoiceForm);
    wrap.querySelector('#ivApply').addEventListener('click', load);
    wrap.querySelector('#ivFilters').addEventListener('change', load);
    wrap.querySelector('#ivFilters').addEventListener('input', function (event) {
      if (event.target.getAttribute('data-key') === 'search') {
        clearTimeout(wrap._timer);
        wrap._timer = setTimeout(load, 400);
      }
    });
    wrap.querySelector('#ivPrint').addEventListener('click', function () {
      SP.printHtml('كشف الفواتير', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>كشف الفواتير (' + rows.length + ')</h2>' +
        '<table><thead><tr><th>الفاتورة</th><th>الطالب</th><th>الإجمالي</th><th>الخصم</th><th>المدفوع</th><th>المتبقي</th></tr></thead><tbody>' +
        rows.map(function (row) {
          return '<tr><td>' + SP.esc(row.number) + '</td><td>' + SP.esc(row.studentName) + '</td><td>' +
            SP.fmtMoney(row.total) + '</td><td>' + SP.fmtMoney(row.discount) + '</td><td>' + SP.fmtMoney(row.paid) +
            '</td><td>' + SP.fmtMoney(row.due) + '</td></tr>';
        }).join('') + '</tbody></table>');
    });
    load();
    return wrap;
  }

  // ───────────────────────── التحصيل والسندات ─────────────────────────
  function collectionsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="card-pad" style="padding-bottom:0"><div class="filters" id="colFilters">' +
        '<div class="field"><label>من تاريخ</label><input type="date" data-key="from"></div>' +
        '<div class="field"><label>إلى تاريخ</label><input type="date" data-key="to"></div>' +
        filterField('الطريقة', 'method', [{ value: '', label: 'كل الطرق' }, { value: 'cash', label: 'نقداً' },
          { value: 'bank', label: 'بنك' }, { value: 'card', label: 'شبكة' }]) +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="colApply">🔎 تطبيق</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="colNew">＋ سند قبض</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="colPrint">🖨️ كشف التحصيل</button></div>' +
      '</div></div><div id="colBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>🏦 الحركة حسب الشعبة</h3></div><div id="colSections" class="card-pad"></div></div>';
    var rows = [];
    function load() {
      var body = fieldValues(wrap.querySelector('#colFilters'));
      var params = Object.keys(body).filter(function (key) { return body[key]; }).map(function (key) {
        return key + '=' + encodeURIComponent(body[key]);
      });
      SP.api('/fees/payments' + (params.length ? '?' + params.join('&') : '')).then(function (result) {
        rows = result.data || [];
        var totals = result.totals || {};
        wrap.querySelector('#colBody').innerHTML =
          '<div class="grid grid-auto" style="margin-bottom:12px">' +
            SP.kpi({ label: 'عدد السندات', value: SP.fmtNum(rows.length), icon: '🧾' }) +
            SP.kpi({ label: 'إجمالي التحصيل', value: SP.fmtMoney(totals.amount), icon: '💰', kind: 'success' }) +
          '</div>' + SP.tableHtml([
            { label: 'السند', get: function (row) { return row.number; } },
            { label: 'التاريخ', get: function (row) { return row.date; } },
            { label: 'الطالب', get: function (row) { return row.studentName; } },
            { label: 'الفاتورة', get: function (row) { return row.invoiceNumber; } },
            { label: 'الطريقة', get: function (row) { return methodLabel(row.method); } },
            { label: 'الخزينة', get: function (row) { return row.cashboxName; } },
            { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' }
          ], rows, {
            empty: 'لا توجد سندات قبض في الفترة',
            actions: function (row) { return SP.actionButton('🖨️', 'طباعة سند القبض', 'print', row); }
          });
        Array.prototype.forEach.call(wrap.querySelectorAll('#colBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (row) printReceipt(row);
          });
        });
      });
      SP.api('/fees/collections' + (params.length ? '?' + params.join('&') : '')).then(function (result) {
        wrap.querySelector('#colSections').innerHTML = SP.tableHtml([
          { label: 'الشعبة', get: function (row) { return row.sectionName; } },
          { label: 'عدد السندات', get: function (row) { return row.count; }, cls: 'num' },
          { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' }
        ], result.data || [], { empty: 'لا توجد حركة في الفترة' }) +
          '<div class="totals" style="margin-top:10px">الإجمالي: ' + SP.fmtMoney(result.total) + '</div>';
      });
    }
    function printReceipt(row) {
      var students = row.students || [];
      SP.printHtml('سند قبض ' + row.number, '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
        '<h2>سند قبض — ' + SP.esc(row.number) + '</h2>' +
        '<table><tr><th>الطالب</th><td>' + SP.esc(row.studentName) + '</td><th>التاريخ</th><td>' + SP.esc(row.date) + '</td></tr>' +
        '<tr><th>الفاتورة</th><td>' + SP.esc(row.invoiceNumber || '—') + '</td><th>طريقة الدفع</th><td>' + SP.esc(methodLabel(row.method)) + '</td></tr>' +
        '<tr><th>المبلغ</th><td colspan="3"><strong>' + SP.fmtMoney(row.amount) + '</strong></td></tr></table>' +
        (students.length ? '<table><thead><tr><th>الطالب</th><th>الرقم</th><th>المبلغ</th></tr></thead><tbody>' +
          students.map(function (item) {
            return '<tr><td>' + SP.esc(item.studentName) + '</td><td>' + SP.esc(item.studentCode || '') + '</td><td>' +
              SP.fmtMoney(item.amount) + '</td></tr>';
          }).join('') + '</tbody></table>' : '') +
        ((row.allocations || []).length ? '<table><thead><tr><th>القسط</th><th>الطالب</th><th>المبلغ المخصص</th></tr></thead><tbody>' +
          row.allocations.map(function (item) {
            return '<tr><td>' + SP.esc(item.name) + '</td><td>' + SP.esc(item.studentName || row.studentName || '') +
              '</td><td>' + SP.fmtMoney(item.amount) + '</td></tr>';
          }).join('') + '</tbody></table>' : '') +
        '<div class="foot">' + SP.esc(SP.settings().receiptFooter || '') + '</div>');
    }

    function bulkPayForm() {
      Promise.all([loadStudents(), SP.api('/fees/students-due')]).then(function (results) {
        var rows = (results[1].data || []).filter(function (row) { return row.due > 0; });
        var body = '<div class="filters" style="margin-bottom:10px">' +
          '<div class="field"><label>الخزينة</label><select id="bpCashbox">' +
            (SP.boot.cashboxes || []).map(function (box) {
              return '<option value="' + SP.esc(box.id) + '">' + SP.esc(box.name) + '</option>';
            }).join('') + '</select></div>' +
          '<div class="field"><label>طريقة الدفع</label><select id="bpMethod">' +
            '<option value="cash">نقداً</option><option value="bank">بنك</option><option value="card">شبكة</option></select></div>' +
          '<div class="field"><label>التاريخ</label><input type="date" id="bpDate" value="' + SP.todayIso() + '"></div>' +
          '<div class="field"><label>بحث</label><input id="bpSearch" placeholder="اسم أو رقم الطالب"></div>' +
          '</div>' +
          (rows.length ? '<div class="table-wrap"><table class="data"><thead><tr><th>اختيار</th><th>الطالب</th><th>الرقم</th>' +
            '<th>الشعبة</th><th>المتبقي</th><th>المبلغ المسدد</th></tr></thead><tbody>' +
            rows.map(function (row) {
              return '<tr data-row="' + SP.esc(row.id) + '" data-name="' + SP.esc((row.name || '') + ' ' + (row.code || '')) + '">' +
                '<td><input type="checkbox" data-pick="' + SP.esc(row.id) + '"></td>' +
                '<td>' + SP.esc(row.name) + '</td><td>' + SP.esc(row.code) + '</td>' +
                '<td>' + SP.esc(row.sectionName || '—') + '</td>' +
                '<td class="num">' + SP.fmtMoney(row.due) + '</td>' +
                '<td><input type="number" min="0" step="any" data-amt="' + SP.esc(row.id) +
                '" style="width:120px;padding:6px;border:1px solid var(--field-line);border-radius:8px"></td></tr>';
            }).join('') + '</tbody></table></div>'
            : '<div class="empty"><span class="ico">✅</span>لا توجد مبالغ مستحقة على الطلاب</div>');
        var modal = SP.openModal({
          title: 'سند قبض لطالب أو أكثر', size: 'lg', body: body,
          footer: '<button class="btn" data-close>إلغاء</button>' +
            '<button class="btn btn-primary" id="bpSave">💾 تسجيل القبض</button>'
        });
        modal.querySelector('#bpSearch').addEventListener('input', function () {
          var term = this.value.trim().toLowerCase();
          Array.prototype.forEach.call(modal.querySelectorAll('tr[data-row]'), function (tr) {
            var show = !term || tr.getAttribute('data-name').toLowerCase().indexOf(term) >= 0;
            tr.style.display = show ? '' : 'none';
          });
        });
        Array.prototype.forEach.call(modal.querySelectorAll('[data-pick]'), function (box) {
          box.addEventListener('change', function () {
            var id = box.getAttribute('data-pick');
            var input = modal.querySelector('[data-amt="' + id + '"]');
            if (!input) return;
            if (box.checked && !Number(input.value)) {
              var row = rows.find(function (item) { return item.id === id; }) || {};
              input.value = row.due || 0;
            }
          });
        });
        modal.querySelector('#bpSave').addEventListener('click', function () {
          var entries = [];
          Array.prototype.forEach.call(modal.querySelectorAll('[data-pick]'), function (box) {
            if (!box.checked) return;
            var id = box.getAttribute('data-pick');
            var input = modal.querySelector('[data-amt="' + id + '"]');
            var amount = Number((input && input.value) || 0);
            if (amount > 0) entries.push({ studentId: id, amount: amount });
          });
          if (!entries.length) { SP.toast('اختر طالباً واحداً على الأقل وأدخل المبلغ', 'warning'); return; }
          var button = this;
          button.disabled = true;
          SP.api('/fees/pay-students', { method: 'POST', body: {
            entries: entries, cashboxId: modal.querySelector('#bpCashbox').value,
            method: modal.querySelector('#bpMethod').value, date: modal.querySelector('#bpDate').value
          } }).then(function (result) {
            SP.closeModal();
            SP.toast(result.message);
            load();
          }).catch(function (err) {
            button.disabled = false;
            SP.toast(err.message, 'error');
          });
        });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }
    wrap.querySelector('#colApply').addEventListener('click', load);
    wrap.querySelector('#colNew').addEventListener('click', bulkPayForm);
    wrap.querySelector('#colPrint').addEventListener('click', function () {
      SP.printHtml('كشف التحصيل', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>كشف التحصيل (' + rows.length + ')</h2>' +
        '<table><thead><tr><th>السند</th><th>التاريخ</th><th>الطالب</th><th>الطريقة</th><th>المبلغ</th></tr></thead><tbody>' +
        rows.map(function (row) {
          return '<tr><td>' + SP.esc(row.number) + '</td><td>' + SP.esc(row.date) + '</td><td>' + SP.esc(row.studentName) +
            '</td><td>' + SP.esc(methodLabel(row.method)) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>';
        }).join('') + '</tbody></table><div class="totals">الإجمالي: ' +
        SP.fmtMoney(rows.reduce(function (sum, row) { return sum + Number(row.amount || 0); }, 0)) + '</div>');
    });
    load();
    return wrap;
  }

  // ───────────────────────── كشوف الحساب ─────────────────────────
  function statementsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="card-pad" style="padding-bottom:0"><div class="filters">' +
        '<div class="field"><label>كشف طالب</label><select id="stmtStudent"><option value="">— اختر طالباً —</option></select></div>' +
        '<div class="field"><label>كشف ولي أمر</label><select id="stmtGuardian"><option value="">— اختر ولي أمر —</option></select></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="stmtPrint" disabled>🖨️ طباعة الكشف</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="agingPrint">⏳ أعمار الديون</button></div>' +
      '</div></div></div>' +
      '<div id="stmtBody"></div>' +
      '<div class="card" style="margin-top:14px"><div class="card-head"><h3>📊 أعمار الديون (حسب تاريخ الاستحقاق)</h3></div>' +
        '<div id="agingBody" class="card-pad"></div></div>';
    var current = null;
    var guardianCurrent = null;

    SP.api('/students').then(function (result) {
      var students = (result.data || []).slice().sort(function (a, b) { return String(a.name || '').localeCompare(String(b.name || ''), 'ar'); });
      wrap.querySelector('#stmtStudent').innerHTML = '<option value="">— اختر طالباً —</option>' +
        students.map(function (row) {
          return '<option value="' + SP.esc(row.id) + '">' + SP.esc(row.name + ' — ' + (row.code || '')) + '</option>';
        }).join('');
    });
    var guardians = SP.boot.guardians || [];
    wrap.querySelector('#stmtGuardian').innerHTML = '<option value="">— اختر ولي أمر —</option>' +
      guardians.map(function (row) {
        return '<option value="' + SP.esc(row.id) + '">' + SP.esc((row.name || '') + (row.phone ? ' — ' + row.phone : '')) + '</option>';
      }).join('');

    function loadStudent(id) {
      SP.api('/fees/statement?studentId=' + id).then(function (result) {
        current = result.data || {};
        guardianCurrent = null;
        var totals = current.totals || {};
        wrap.querySelector('#stmtPrint').disabled = false;
        wrap.querySelector('#stmtBody').innerHTML =
          '<div class="grid grid-auto" style="margin-bottom:14px">' +
            SP.kpi({ label: 'المطلوب', value: SP.fmtMoney(totals.billed), icon: '📋' }) +
            SP.kpi({ label: 'المدفوع', value: SP.fmtMoney(totals.paid), icon: '✅', kind: 'success' }) +
            SP.kpi({ label: 'الخصومات', value: SP.fmtMoney(totals.discount), icon: '🎁' }) +
            SP.kpi({ label: 'المتبقي', value: SP.fmtMoney(totals.due), icon: '⏳', kind: totals.due > 0 ? 'warn' : '' }) +
          '</div>' +
          '<div class="grid grid-2">' +
            '<div class="card"><div class="card-head"><h3>🧮 جدول الأقساط</h3></div><div class="card-pad">' +
              SP.tableHtml([
                { label: 'القسط', get: function (row) { return row.name; } },
                { label: 'الاستحقاق', get: function (row) { return row.dueDate; } },
                { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.amount); }, cls: 'num' },
                { label: 'المسدد', get: function (row) { return SP.fmtMoney(row.paid); }, cls: 'num' },
                { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.due); }, cls: 'num' },
                { label: 'الحالة', raw: true, get: function (row) { return statusBadge(row.status, row.overdue); } }
              ], current.installments || [], { empty: 'لا توجد أقساط' }) + '</div></div>' +
            '<div class="card"><div class="card-head"><h3>📄 حركة الحساب — ' + SP.esc((current.student || {}).name || '') + '</h3></div>' +
              '<div class="card-pad">' + SP.tableHtml([
                { label: 'التاريخ', get: function (row) { return row.date; } },
                { label: 'المستند', get: function (row) { return row.ref; } },
                { label: 'البيان', get: function (row) { return row.label; } },
                { label: 'مدين', get: function (row) { return row.debit ? SP.fmtMoney(row.debit) : '—'; }, cls: 'num' },
                { label: 'دائن', get: function (row) { return row.credit ? SP.fmtMoney(row.credit) : '—'; }, cls: 'num' }
              ], current.movements || [], { empty: 'لا توجد حركات على حساب الطالب' }) + '</div></div>' +
          '</div>';
      });
    }

    function loadGuardian(id) {
      SP.api('/fees/guardian-statement?guardianId=' + id).then(function (result) {
        guardianCurrent = result.data || {};
        current = null;
        var totals = guardianCurrent.totals || {};
        wrap.querySelector('#stmtPrint').disabled = false;
        wrap.querySelector('#stmtBody').innerHTML =
          '<div class="card"><div class="card-head"><h3>👨‍👩‍👧 كشف ولي الأمر — ' +
            SP.esc((guardianCurrent.guardian || {}).name || '') + '</h3><div class="spacer"></div>' +
            '<span class="badge info">' + SP.fmtMoney(totals.due) + ' متبقي</span></div><div class="card-pad">' +
            SP.tableHtml([
              { label: 'الطالب', get: function (row) { return row.studentName; } },
              { label: 'الرقم', get: function (row) { return row.code; } },
              { label: 'الشعبة', get: function (row) { return row.sectionName; } },
              { label: 'المطلوب', get: function (row) { return SP.fmtMoney(row.billed); }, cls: 'num' },
              { label: 'المدفوع', get: function (row) { return SP.fmtMoney(row.paid); }, cls: 'num' },
              { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.due); }, cls: 'num' }
            ], guardianCurrent.children || [], { empty: 'لا يوجد أبناء مسجلون لهذا الولي' }) +
            '<div class="totals" style="margin-top:10px">الإجمالي: ' + SP.fmtMoney(totals.billed) +
            ' — المدفوع: ' + SP.fmtMoney(totals.paid) + ' — المتبقي: ' + SP.fmtMoney(totals.due) + '</div>' +
          '</div></div>';
      });
    }

    wrap.querySelector('#stmtStudent').addEventListener('change', function () {
      if (this.value) loadStudent(this.value); else { wrap.querySelector('#stmtBody').innerHTML = ''; }
    });
    wrap.querySelector('#stmtGuardian').addEventListener('change', function () {
      if (this.value) loadGuardian(this.value); else { wrap.querySelector('#stmtBody').innerHTML = ''; }
    });
    wrap.querySelector('#stmtPrint').addEventListener('click', function () {
      if (current) {
        var totals = current.totals || {};
        SP.printHtml('كشف حساب', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>كشف حساب الطالب: ' +
          SP.esc((current.student || {}).name || '') + '</h2><table><thead><tr><th>التاريخ</th><th>المستند</th><th>البيان</th>' +
          '<th>مدين</th><th>دائن</th></tr></thead><tbody>' +
          (current.movements || []).map(function (row) {
            return '<tr><td>' + SP.esc(row.date) + '</td><td>' + SP.esc(row.ref) + '</td><td>' + SP.esc(row.label) +
              '</td><td>' + (row.debit ? SP.fmtMoney(row.debit) : '') + '</td><td>' + (row.credit ? SP.fmtMoney(row.credit) : '') + '</td></tr>';
          }).join('') + '</tbody></table><div class="totals">المطلوب: ' + SP.fmtMoney(totals.billed) +
          ' — المدفوع: ' + SP.fmtMoney(totals.paid) + ' — المتبقي: ' + SP.fmtMoney(totals.due) + '</div>');
      } else if (guardianCurrent) {
        var totals2 = guardianCurrent.totals || {};
        SP.printHtml('كشف ولي أمر', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>كشف حساب ولي الأمر: ' +
          SP.esc((guardianCurrent.guardian || {}).name || '') + '</h2><table><thead><tr><th>الطالب</th><th>الشعبة</th>' +
          '<th>المطلوب</th><th>المدفوع</th><th>المتبقي</th></tr></thead><tbody>' +
          (guardianCurrent.children || []).map(function (row) {
            return '<tr><td>' + SP.esc(row.studentName) + '</td><td>' + SP.esc(row.sectionName) + '</td><td>' +
              SP.fmtMoney(row.billed) + '</td><td>' + SP.fmtMoney(row.paid) + '</td><td>' + SP.fmtMoney(row.due) + '</td></tr>';
          }).join('') + '</tbody></table><div class="totals">الإجمالي: ' + SP.fmtMoney(totals2.billed) +
          ' — المدفوع: ' + SP.fmtMoney(totals2.paid) + ' — المتبقي: ' + SP.fmtMoney(totals2.due) + '</div>');
      }
    });

    function loadAging() {
      SP.api('/fees/aging').then(function (result) {
        var buckets = result.buckets || [];
        wrap.querySelector('#agingBody').innerHTML =
          '<div class="grid grid-auto" style="margin-bottom:12px">' + buckets.map(function (bucket) {
            return SP.kpi({ label: bucket.label, value: SP.fmtMoney(bucket.amount), icon: '⏳',
              kind: bucket.amount > 0 ? 'warn' : '' });
          }).join('') + '</div>' + SP.tableHtml([
            { label: 'الطالب', get: function (row) { return row.studentName; } },
            { label: 'الرقم', get: function (row) { return row.code; } },
            { label: 'الشعبة', get: function (row) { return row.sectionName; } },
            { label: 'إجمالي المتبقي', get: function (row) { return SP.fmtMoney(row.total); }, cls: 'num' }
          ].concat(buckets.map(function (bucket) {
            return { label: bucket.label, get: function (row) { return row[bucket.label] ? SP.fmtMoney(row[bucket.label]) : '—'; }, cls: 'num' };
          })), result.data || [], { empty: 'لا توجد أرصدة متأخرة' });
      });
    }
    wrap.querySelector('#agingPrint').addEventListener('click', function () {
      SP.api('/fees/aging').then(function (result) {
        var buckets = result.buckets || [];
        SP.printHtml('أعمار الديون', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>تقرير أعمار الديون</h2>' +
          '<table><thead><tr><th>الطالب</th><th>الشعبة</th><th>الإجمالي</th>' +
          buckets.map(function (bucket) { return '<th>' + SP.esc(bucket.label) + '</th>'; }).join('') +
          '</tr></thead><tbody>' + (result.data || []).map(function (row) {
            return '<tr><td>' + SP.esc(row.studentName) + '</td><td>' + SP.esc(row.sectionName) + '</td><td>' + SP.fmtMoney(row.total) + '</td>' +
              buckets.map(function (bucket) { return '<td>' + SP.fmtMoney(row[bucket.label] || 0) + '</td>'; }).join('') + '</tr>';
          }).join('') + '</tbody></table>');
      });
    });
    loadAging();
    return wrap;
  }

  // ───────────────────────── دليل الحسابات ─────────────────────────
  function accountsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div id="accKpis" class="grid grid-auto" style="margin-bottom:14px"></div>' +
      '<div class="card" style="margin-bottom:14px"><div class="card-head"><h3>📚 شجرة الحسابات</h3><div class="spacer"></div>' +
        (SP.can('accounts', 'add') ? '<button class="btn btn-primary btn-sm" id="accAdd">＋ حساب</button>' : '') +
        '<button class="btn btn-sm" id="accTrial">⚖️ ميزان المراجعة</button>' +
      '</div><div id="accBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>⚙️ الحسابات الافتراضية للترحيل التلقائي</h3><div class="spacer"></div>' +
        (SP.can('accounts', 'edit') ? '<button class="btn btn-primary btn-sm" id="mapSave">💾 حفظ الربط</button>' : '') +
      '</div><div class="card-pad"><div class="alert info" style="margin-bottom:10px"><span class="ico">ℹ️</span>' +
        '<span>كل فاتورة ودفعة وقيد تلقائي يستخدم هذه الحسابات. يمكنك إنشاء دليل حسابات خاص بمدرستك ثم ربطه هنا.</span></div>' +
        '<div class="filters" style="margin-bottom:10px"><div class="field"><label>نمط حساب الطالب</label>' +
          '<select id="ledgerMode"><option value="general">حساب المدينون العام</option>' +
          '<option value="perStudent">حساب مخصص لكل طالب</option></select></div></div>' +
        '<div id="mapBody"><div class="muted">جارٍ التحميل…</div></div></div></div>';

    var accounts = [];
    var mapRows = [];
    var mapOptions = [];

    function load() {
      SP.api('/accounts/tree').then(function (result) {
        accounts = result.data || [];
        wrap.querySelector('#accBody').innerHTML = SP.tableHtml([
          { label: 'الكود', get: function (row) { return row.code; }, cls: 'tree-code' },
          { label: 'الحساب', raw: true, get: function (row) {
            return '<span class="tree-indent"></span>'.repeat(Math.max(0, (row.level || 1) - 1)) +
              (row.isGroup ? '<strong>' + SP.esc(row.name) + '</strong>' : SP.esc(row.name)) +
              (row.mappedKeys && row.mappedKeys.length ? ' <span class="install-chip">افتراضي</span>' : '');
          } },
          { label: 'النوع', get: function (row) { return row.typeLabel; } },
          { label: 'مدين', get: function (row) { return SP.fmtMoney(row.debit); }, cls: 'num' },
          { label: 'دائن', get: function (row) { return SP.fmtMoney(row.credit); }, cls: 'num' },
          { label: 'الرصيد', get: function (row) { return SP.fmtMoney(row.balance); }, cls: 'num' }
        ], accounts, {
          empty: 'لا توجد حسابات',
          actions: function (row) {
            var html = SP.actionButton('📄', 'كشف الحساب', 'ledger', row);
            if (!row.isGroup && SP.can('accounts', 'edit')) html += SP.actionButton('✏️', 'تعديل', 'edit', row);
            if (!row.isGroup && !row.hasMoves && !row.system && SP.can('accounts', 'delete')) html += SP.actionButton('🗑️', 'حذف', 'delete', row);
            return html;
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#accBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = accounts.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'ledger') return showLedger(row);
            if (act === 'edit') return editAccount(row);
            if (act === 'delete') {
              SP.confirmBox('حذف حساب', 'سيتم حذف «' + row.name + '».', function () {
                SP.api('/accounts/delete', { method: 'POST', body: { id: row.id } })
                  .then(function () { SP.toast('تم الحذف'); load(); })
                  .catch(function (err) { SP.toast(err.message, 'error'); });
              }, true);
            }
          });
        });
      });
      SP.api('/accounts/summary').then(function (result) {
        var data = result.data || {};
        wrap.querySelector('#accKpis').innerHTML =
          SP.kpi({ label: 'النقدية والبنك', value: SP.fmtMoney(data.cash), icon: '💰', kind: 'kpi-school' }) +
          SP.kpi({ label: 'ذمم الطلاب', value: SP.fmtMoney(data.receivable), icon: '🧑‍🎓', kind: data.receivable > 0 ? 'warn' : '' }) +
          SP.kpi({ label: 'الإيرادات', value: SP.fmtMoney(data.revenue), icon: '📈', kind: 'success' }) +
          SP.kpi({ label: 'المصروفات', value: SP.fmtMoney(data.expense), icon: '📉' }) +
          SP.kpi({ label: 'صافي الربح', value: SP.fmtMoney(data.profit), icon: '📊', kind: data.profit >= 0 ? 'success' : 'danger' }) +
          SP.kpi({ label: 'القيود', value: SP.fmtNum(data.entries), icon: '🧮' });
      });
      SP.api('/accounts/mappings').then(function (result) {
        mapRows = result.data || [];
        mapOptions = result.accounts || [];
        var mode = ((result.settings || {}).studentLedgerMode) || 'general';
        wrap.querySelector('#ledgerMode').value = mode;
        wrap.querySelector('#mapBody').innerHTML = mapRows.map(function (row) {
          return '<div class="mapping-row"><span>' + SP.esc(row.label) + '</span>' +
            '<select data-map="' + SP.esc(row.key) + '"><option value="">— غير مرتبط —</option>' +
            mapOptions.map(function (option) {
              return '<option value="' + SP.esc(option.value) + '"' + (option.value === row.accountId ? ' selected' : '') + '>' +
                SP.esc(option.label) + '</option>';
            }).join('') + '</select></div>';
        }).join('');
      });
    }

    function editAccount(row) {
      row = row || {};
      SP.openForm({
        title: row.id ? 'تعديل حساب' : 'إضافة حساب',
        fields: [
          { key: 'name', label: 'اسم الحساب', type: 'text', required: true, value: row.name },
          { key: 'code', label: 'كود الحساب', type: 'text', value: row.code },
          { key: 'type', label: 'النوع', type: 'select', required: true, value: row.type || 'asset',
            options: [{ value: 'asset', label: 'أصول' }, { value: 'liability', label: 'التزامات' },
              { value: 'equity', label: 'حقوق ملكية' }, { value: 'revenue', label: 'إيرادات' },
              { value: 'expense', label: 'مصروفات' }] },
          { key: 'parentId', label: 'الحساب الأب', type: 'select', value: row.parentId,
            options: [{ value: '', label: '— حساب رئيسي —' }].concat(accounts.filter(function (item) {
              return item.isGroup && item.id !== row.id;
            }).map(function (item) { return { value: item.id, label: item.code + ' — ' + item.name }; })) },
          { key: 'isGroup', label: 'حساب رئيسي (مجموعة)', type: 'checkbox', value: row.isGroup },
          { key: 'description', label: 'وصف', type: 'text', col: 2, value: row.description }
        ],
        onSubmit: function (values) {
          if (row.id) values.id = row.id;
          return SP.api('/accounts/save', { method: 'POST', body: values })
            .then(function () { SP.toast('تم حفظ الحساب'); load(); });
        }
      });
    }

    function showLedger(row) {
      SP.api('/accounts/ledger?accountId=' + row.id).then(function (result) {
        var data = result.data || {};
        SP.openModal({
          title: 'كشف حساب ' + row.code + ' — ' + row.name, size: 'md',
          body: SP.tableHtml([
            { label: 'التاريخ', get: function (item) { return item.date; } },
            { label: 'المستند', get: function (item) { return item.number; } },
            { label: 'البيان', get: function (item) { return item.description; } },
            { label: 'مدين', get: function (item) { return SP.fmtMoney(item.debit); }, cls: 'num' },
            { label: 'دائن', get: function (item) { return SP.fmtMoney(item.credit); }, cls: 'num' },
            { label: 'الرصيد', get: function (item) { return SP.fmtMoney(item.balance); }, cls: 'num' }
          ], data.rows || [], { empty: 'لا توجد حركة على الحساب' }) +
            '<div class="totals" style="margin-top:10px">رصيد افتتاحي: ' + SP.fmtMoney(data.opening) +
            ' — ختامي: ' + SP.fmtMoney(data.closing) + '</div>',
          footer: '<button class="btn" data-close>إغلاق</button>'
        });
      });
    }

    var addBtn = wrap.querySelector('#accAdd');
    if (addBtn) addBtn.addEventListener('click', function () { editAccount(null); });

    wrap.querySelector('#accTrial').addEventListener('click', function () {
      SP.api('/accounts/trial-balance').then(function (result) {
        var rows = result.data || [];
        SP.printHtml('ميزان المراجعة', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>ميزان المراجعة</h2>' +
          '<table><thead><tr><th>الكود</th><th>الحساب</th><th>مدين</th><th>دائن</th><th>الرصيد</th></tr></thead><tbody>' +
          rows.map(function (row) {
            return '<tr><td>' + SP.esc(row.code) + '</td><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.debit) +
              '</td><td>' + SP.fmtMoney(row.credit) + '</td><td>' + SP.fmtMoney(row.balance) + '</td></tr>';
          }).join('') + '</tbody></table>');
      });
    });

    var saveBtn = wrap.querySelector('#mapSave');
    if (saveBtn) saveBtn.addEventListener('click', function () {
      var mappings = {};
      Array.prototype.forEach.call(wrap.querySelectorAll('[data-map]'), function (select) {
        mappings[select.getAttribute('data-map')] = select.value;
      });
      saveBtn.disabled = true;
      SP.api('/accounts/mappings', { method: 'POST', body: {
        mappings: mappings, studentLedgerMode: wrap.querySelector('#ledgerMode').value
      } }).then(function (result) {
        SP.toast(result.message);
        return SP.refreshAll();
      }).catch(function (err) {
        SP.toast(err.message, 'error');
        saveBtn.disabled = false;
      });
    });
    load();
    return wrap;
  }

  // ───────────────────────── القيود والسندات ─────────────────────────
  function vouchersTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card"><div class="card-head"><h3>🧮 القيود والسندات</h3><div class="spacer"></div>' +
        (SP.can('accounts', 'add') ? '<button class="btn btn-primary btn-sm" id="vAdd">＋ سند / قيد</button>' : '') +
      '</div><div class="card-pad" style="padding-bottom:0"><div class="filters" id="vFilters">' +
        '<div class="field"><label>بحث</label><input data-key="search" placeholder="رقم أو بيان"></div>' +
        filterField('النوع', 'type', [{ value: '', label: 'كل الأنواع' }, { value: 'journal', label: 'قيد يومية' },
          { value: 'receipt', label: 'سند قبض' }, { value: 'payment', label: 'سند صرف' },
          { value: 'accrual', label: 'قيد استحقاق' }, { value: 'opening', label: 'قيد افتتاحي' }]) +
        '<div class="field"><label>من</label><input type="date" data-key="from"></div>' +
        '<div class="field"><label>إلى</label><input type="date" data-key="to"></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="vApply">🔎 تطبيق</button></div>' +
      '</div></div><div id="vBody" class="card-pad"></div></div>';
    var rows = [];
    function load() {
      var body = fieldValues(wrap.querySelector('#vFilters'));
      var params = Object.keys(body).filter(function (key) { return body[key]; }).map(function (key) {
        return key + '=' + encodeURIComponent(body[key]);
      });
      SP.api('/accounts/vouchers' + (params.length ? '?' + params.join('&') : '')).then(function (result) {
        rows = result.data || [];
        wrap.querySelector('#vBody').innerHTML = SP.tableHtml([
          { label: 'الرقم', get: function (row) { return row.number; } },
          { label: 'النوع', get: function (row) { return row.typeLabel; } },
          { label: 'التاريخ', get: function (row) { return row.date; } },
          { label: 'البيان', get: function (row) { return row.description; } },
          { label: 'المبلغ', get: function (row) { return SP.fmtMoney(row.total); }, cls: 'num' },
          { label: 'المصدر', get: function (row) { return row.source || 'يدوي'; } }
        ], rows, {
          empty: 'لا توجد قيود بعد',
          actions: function (row) {
            var html = SP.actionButton('👁️', 'تفاصيل القيد', 'view', row);
            if (SP.can('accounts', 'delete') && ['manual', 'reversal'].indexOf(row.source) >= 0) {
              html += SP.actionButton('🗑️', 'إلغاء القيد', 'void', row);
            }
            return html;
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#vBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'view') {
              var detail = SP.openModal({
                title: row.typeLabel + ' ' + row.number, size: 'md',
                body: SP.tableHtml([
                  { label: 'الحساب', get: function (line) { return line.accountCode + ' — ' + line.accountName; } },
                  { label: 'الطالب', get: function (line) { return line.studentName || '—'; } },
                  { label: 'البيان', get: function (line) { return line.description || '—'; } },
                  { label: 'مدين', get: function (line) { return line.debit ? SP.fmtMoney(line.debit) : '—'; }, cls: 'num' },
                  { label: 'دائن', get: function (line) { return line.credit ? SP.fmtMoney(line.credit) : '—'; }, cls: 'num' }
                ], row.lines || []),
                footer: '<button class="btn" data-close>إغلاق</button>' +
                  '<button class="btn btn-primary" id="vPrint">🖨️ طباعة</button>'
              });
              detail.querySelector('#vPrint').addEventListener('click', function () {
                SP.printHtml(row.typeLabel + ' ' + row.number,
                  '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>' + SP.esc(row.typeLabel) +
                  ' — ' + SP.esc(row.number) + '</h2>' +
                  '<table><tr><th>التاريخ</th><td>' + SP.esc(row.date) + '</td><th>البيان</th><td>' +
                  SP.esc(row.description || '') + '</td></tr>' +
                  '<tr><th>المستند المرجعي</th><td>' + SP.esc(row.ref || '—') + '</td><th>المبلغ</th><td>' +
                  SP.fmtMoney(row.total) + '</td></tr></table>' +
                  '<table><thead><tr><th>الحساب</th><th>الطالب</th><th>البيان</th><th>مدين</th><th>دائن</th></tr></thead><tbody>' +
                  (row.lines || []).map(function (line) {
                    return '<tr><td>' + SP.esc(line.accountCode + ' — ' + line.accountName) + '</td><td>' +
                      SP.esc(line.studentName || '') + '</td><td>' + SP.esc(line.description || '') + '</td><td>' +
                      (line.debit ? SP.fmtMoney(line.debit) : '') + '</td><td>' +
                      (line.credit ? SP.fmtMoney(line.credit) : '') + '</td></tr>';
                  }).join('') + '</tbody></table>');
              });
            } else {
              SP.confirmBox('إلغاء القيد', 'سيتم إلغاء القيد ' + row.number + ' ولن يظهر في الأرصدة.', function () {
                SP.api('/accounts/vouchers/' + row.id + '/delete', { method: 'POST', body: {} })
                  .then(function () { SP.toast('تم إلغاء القيد'); load(); })
                  .catch(function (err) { SP.toast(err.message, 'error'); });
              }, true);
            }
          });
        });
      });
    }
    wrap.querySelector('#vApply').addEventListener('click', load);
    wrap.querySelector('#vFilters').addEventListener('change', load);
    function bindStudentField(accountKey, studentKey) {
      var accountSelect = document.getElementById('f_' + accountKey);
      var studentSelect = document.getElementById('f_' + studentKey);
      if (!accountSelect || !studentSelect) return;
      var field = studentSelect.closest('.field');
      var ids = receivableAccountIds();
      function refresh() {
        var accountId = accountSelect.value;
        var isStudent = !!ids[accountId];
        if (field) field.style.display = isStudent ? '' : 'none';
        if (!isStudent) { studentSelect.value = ''; return; }
        var mapping = (SP.boot.accountMappings || {}).receivable;
        if (accountId !== mapping) {
          var account = (SP.boot.accounts || []).find(function (row) { return row.id === accountId; });
          if (account && account.studentId) studentSelect.value = account.studentId;
        }
      }
      accountSelect.addEventListener('change', refresh);
      refresh();
    }

    var addBtn = wrap.querySelector('#vAdd');
    if (addBtn) addBtn.addEventListener('click', function () {
      loadStudents().then(function () {
        SP.openForm({
          title: 'سند / قيد جديد',
          fields: [
            { key: 'type', label: 'النوع', type: 'select', defaultValue: 'journal', options: [
              { value: 'journal', label: 'قيد يومية' }, { value: 'receipt', label: 'سند قبض' },
              { value: 'payment', label: 'سند صرف' }, { value: 'opening', label: 'قيد افتتاحي' }
            ] },
            { key: 'date', label: 'التاريخ', type: 'date', required: true, defaultValue: SP.todayIso() },
            { key: 'ref', label: 'المستند المرجعي', type: 'text' },
            { key: 'description', label: 'البيان', type: 'text', required: true, col: 2 },
            { key: 'debitAccount', label: 'الحساب المدين', type: 'select', required: true, options: accountOptions() },
            { key: 'debitStudent', label: 'الطالب المرتبط — مدين', type: 'select', options: studentOptions('— بدون طالب —') },
            { key: 'creditAccount', label: 'الحساب الدائن', type: 'select', required: true, options: accountOptions() },
            { key: 'creditStudent', label: 'الطالب المرتبط — دائن', type: 'select', options: studentOptions('— بدون طالب —') },
            { key: 'amount', label: 'المبلغ', type: 'number', required: true }
          ],
          hint: 'يظهر حقل الطالب تلقائياً عند اختيار حساب مدينين الطلاب، ويُسجّل الطالب على سطر السند ويُنشئ حساباً له عند الحاجة.',
          submitLabel: 'ترحيل',
          onSubmit: function (values) {
            if (values.debitAccount === values.creditAccount) throw new Error('لا يمكن أن يكون الحساب مديناً ودائناً معاً');
            return SP.api('/accounts/vouchers', { method: 'POST', body: {
              type: values.type, date: values.date, ref: values.ref, description: values.description,
              lines: [{ accountId: values.debitAccount, debit: values.amount, credit: 0, studentId: values.debitStudent },
                      { accountId: values.creditAccount, debit: 0, credit: values.amount, studentId: values.creditStudent }]
            } }).then(function (result) { SP.toast(result.message); load(); });
          }
        });
        bindStudentField('debitAccount', 'debitStudent');
        bindStudentField('creditAccount', 'creditStudent');
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    });
    load();
    return wrap;
  }

  // ───────────────────────── الخصومات وعروض الطلاب ─────────────────────────
  function discountsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="card-head"><h3>🎁 خصومات وعروض الطلاب</h3><div class="spacer"></div>' +
        (SP.can('finance', 'add') ? '<button class="btn btn-primary btn-sm" id="dsAdd">＋ خصم / عرض</button>' : '') +
        (SP.can('finance', 'edit') ? '<button class="btn btn-sm" id="dsApply">٪ خصم بنسبة على فواتير طالب</button>' : '') +
      '</div><div class="card-pad" style="padding-bottom:0"><div class="filters" id="dsFilters">' +
        '<div class="field"><label>بحث</label><input data-key="search" placeholder="اسم الطالب أو العرض"></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="dsRefresh">🔎 تطبيق</button></div>' +
      '</div></div><div id="dsBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>ℹ️ كيف تُطبق الخصومات؟</h3></div><div class="card-pad">' +
        '<ul class="roadmap-list"><li><span class="ico">1️⃣</span><span>قاعدة الخصم مرتبطة بالطالب وتُطبق تلقائياً على كل فاتورة جديدة.</span></li>' +
        '<li><span class="ico">2️⃣</span><span>الخصم بنسبة أو بمبلغ ثابت، ويمكن قصره على نوع رسم محدد أو عام دراسي محدد.</span></li>' +
        '<li><span class="ico">3️⃣</span><span>قيد الترحيل: مدين «خصومات ومنح الرسوم» ودائن «مدينون الرسوم» فيظهر صافي المستحق على الطالب.</span></li>' +
        '<li><span class="ico">4️⃣</span><span>يمكن أيضاً تطبيق خصم بنسبة على فواتير طالب الحالية من الزر الثاني أعلى الصفحة.</span></li></ul>' +
      '</div></div>';
    var rows = [];

    function load() {
      SP.api('/fees/student-discounts').then(function (result) {
        rows = result.data || [];
        var term = String(wrap.querySelector('#dsFilters [data-key="search"]').value || '').trim().toLowerCase();
        var list = rows.filter(function (row) {
          if (!term) return true;
          return ((row.studentName || '') + ' ' + (row.name || '') + ' ' + (row.studentCode || '')).toLowerCase().indexOf(term) >= 0;
        });
        wrap.querySelector('#dsBody').innerHTML = SP.tableHtml([
          { label: 'الطالب', get: function (row) { return row.studentName; } },
          { label: 'الرقم', get: function (row) { return row.studentCode; } },
          { label: 'الشعبة', get: function (row) { return row.sectionName || '—'; } },
          { label: 'الخصم / العرض', get: function (row) { return row.name; } },
          { label: 'النوع', get: function (row) { return row.typeLabel; } },
          { label: 'القيمة', cls: 'num', get: function (row) {
            return row.type === 'percent' ? SP.fmtNum(row.value) + '%' : SP.fmtMoney(row.value);
          } },
          { label: 'على بند', get: function (row) { return row.feeTypeName; } },
          { label: 'العام', get: function (row) { return row.yearName; } },
          { label: 'الحالة', raw: true, get: function (row) {
            return row.active === false ? '<span class="badge danger">موقوف</span>' : '<span class="badge success">نشط</span>';
          } }
        ], list, {
          empty: 'لا توجد خصومات بعد — أضف خصماً أو عرضاً خاصاً لطالب',
          actions: function (row) {
            return (SP.can('finance', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '') +
              (SP.can('finance', 'delete') ? SP.actionButton('🗑️', 'حذف', 'delete', row) : '');
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#dsBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'edit') return editRule(row);
            SP.confirmBox('حذف خصم', 'سيتم حذف «' + row.name + '» للطالب ' + row.studentName + '.', function () {
              SP.api('/fees/student-discounts/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function () { SP.toast('تم الحذف'); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
      });
    }

    function editRule(row) {
      row = row || {};
      loadStudents().then(function () {
        SP.openForm({
          title: row.id ? 'تعديل خصم / عرض' : 'خصم أو عرض خاص لطالب',
          fields: [
            { key: 'studentId', label: 'الطالب', type: 'select', required: true, col: 2, value: row.studentId,
              options: studentOptions('— اختر الطالب —') },
            { key: 'name', label: 'اسم الخصم / العرض', type: 'text', required: true, value: row.name || 'خصم خاص' },
            { key: 'type', label: 'النوع', type: 'select', value: row.type || 'percent',
              options: [{ value: 'percent', label: 'نسبة مئوية %' }, { value: 'amount', label: 'مبلغ ثابت' }] },
            { key: 'value', label: 'القيمة', type: 'number', required: true, value: row.value || 0 },
            { key: 'feeTypeId', label: 'على نوع رسم', type: 'select', value: row.feeTypeId,
              options: [{ value: '', label: 'كل البنود' }].concat((SP.boot.feeTypes || []).map(function (type) {
                return { value: type.id, label: type.name };
              })) },
            { key: 'yearId', label: 'العام الدراسي', type: 'select', value: row.yearId, options: yearOptions('كل الأعوام') },
            { key: 'active', label: 'نشط', type: 'checkbox', value: row.active !== false },
            { key: 'note', label: 'ملاحظة', type: 'text', col: 2, value: row.note }
          ],
          hint: 'يُطبق الخصم تلقائياً على فاتورة الطالب ولا يمكن أن يتجاوز إجماليها. مثال عرض خاص: نسبة 15% على الرسوم الدراسية.',
          onSubmit: function (values) {
            if (row.id) values.id = row.id;
            return SP.api('/fees/student-discounts', { method: 'POST', body: values })
              .then(function (result) { SP.toast(result.message); load(); });
          }
        });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    function applyPercent() {
      loadStudents().then(function () {
        SP.openForm({
          title: 'خصم بنسبة على فواتير طالب',
          fields: [
            { key: 'studentId', label: 'الطالب', type: 'select', required: true, col: 2,
              options: studentOptions('— اختر الطالب —') },
            { key: 'percent', label: 'نسبة الخصم %', type: 'number', required: true, defaultValue: 10 },
            { key: 'reason', label: 'سبب الخصم / العرض', type: 'text', col: 2 }
          ],
          hint: 'يوزّع الخصم على كل الفواتير غير المسددة للطالب ويُنشئ قيود الخصم تلقائياً.',
          submitLabel: 'تطبيق الخصم',
          onSubmit: function (values) {
            return SP.api('/fees/discount/student', { method: 'POST', body: values })
              .then(function (result) { SP.toast(result.message); load(); });
          }
        });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    var addBtn = wrap.querySelector('#dsAdd');
    if (addBtn) addBtn.addEventListener('click', function () { editRule(null); });
    var applyBtn = wrap.querySelector('#dsApply');
    if (applyBtn) applyBtn.addEventListener('click', applyPercent);
    wrap.querySelector('#dsRefresh').addEventListener('click', load);
    wrap.querySelector('#dsFilters').addEventListener('keydown', function (event) {
      if (event.key === 'Enter') { event.preventDefault(); load(); }
    });
    load();
    return wrap;
  }

  // ───────────────────────── التقارير المالية ─────────────────────────
  function reportsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="card-pad" style="padding-bottom:0"><div class="filters">' +
        '<div class="field"><label>من تاريخ</label><input type="date" id="rpFrom"></div>' +
        '<div class="field"><label>إلى تاريخ</label><input type="date" id="rpTo" value="' + SP.todayIso() + '"></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="rpApply">🔄 تحديث</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="rpPrintIS">🖨️ قائمة الدخل</button></div>' +
        '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="rpPrintBS">🖨️ الميزانية العمومية</button></div>' +
      '</div></div></div>' +
      '<div class="grid grid-2"><div class="card"><div class="card-head"><h3>📈 قائمة الدخل</h3></div>' +
        '<div id="rpIS" class="card-pad"></div></div>' +
        '<div class="card"><div class="card-head"><h3>🏛️ الميزانية العمومية</h3></div>' +
        '<div id="rpBS" class="card-pad"></div></div></div>';
    var statement = null;
    var sheet = null;

    function load() {
      var params = '?from=' + encodeURIComponent(wrap.querySelector('#rpFrom').value) +
        '&to=' + encodeURIComponent(wrap.querySelector('#rpTo').value);
      SP.api('/accounts/income-statement' + params).then(function (result) {
        statement = result.data || {};
        wrap.querySelector('#rpIS').innerHTML =
          '<div class="stat-line"><span>إجمالي الإيرادات</span><strong>' + SP.fmtMoney(statement.totalRevenue) + '</strong></div>' +
          (statement.revenue || []).map(function (row) {
            return '<div class="stat-line"><span>' + SP.esc(row.name) + '</span><strong>' + SP.fmtMoney(row.amount) + '</strong></div>';
          }).join('') +
          '<div class="stat-line"><span>إجمالي المصروفات</span><strong>' + SP.fmtMoney(statement.totalExpense) + '</strong></div>' +
          (statement.expense || []).map(function (row) {
            return '<div class="stat-line"><span>' + SP.esc(row.name) + '</span><strong>' + SP.fmtMoney(row.amount) + '</strong></div>';
          }).join('') +
          '<div class="stat-line"><span>صافي الربح</span><strong>' + SP.fmtMoney(statement.profit) + '</strong></div>';
      });
      SP.api('/accounts/balance-sheet?to=' + encodeURIComponent(wrap.querySelector('#rpTo').value)).then(function (result) {
        sheet = result.data || {};
        function block(title, rows, total) {
          return '<div class="stat-line"><span><strong>' + title + '</strong></span><strong>' + SP.fmtMoney(total) + '</strong></div>' +
            (rows || []).map(function (row) {
              return '<div class="stat-line"><span>' + SP.esc(row.name) + '</span><strong>' + SP.fmtMoney(row.amount) + '</strong></div>';
            }).join('');
        }
        wrap.querySelector('#rpBS').innerHTML =
          block('الأصول', sheet.assets, sheet.totalAssets) +
          block('الالتزامات', sheet.liabilities, sheet.totalLiabilities) +
          block('حقوق الملكية + النتيجة', sheet.equity, sheet.totalEquity) +
          '<div class="stat-line"><span>متوازنة</span><strong>' + (sheet.balanced ? '✅ نعم' : '⚠️ لا') + '</strong></div>';
      });
    }
    wrap.querySelector('#rpApply').addEventListener('click', load);
    wrap.querySelector('#rpPrintIS').addEventListener('click', function () {
      if (!statement) { SP.toast('حدّث التقرير أولاً', 'warning'); return; }
      SP.printHtml('قائمة الدخل', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>قائمة الدخل ' +
        SP.esc(statement.from || '') + ' → ' + SP.esc(statement.to || '') + '</h2>' +
        '<table><thead><tr><th>البند</th><th>المبلغ</th></tr></thead><tbody>' +
        (statement.revenue || []).map(function (row) {
          return '<tr><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>';
        }).join('') + '<tr><th>إجمالي الإيرادات</th><th>' + SP.fmtMoney(statement.totalRevenue) + '</th></tr>' +
        (statement.expense || []).map(function (row) {
          return '<tr><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>';
        }).join('') + '<tr><th>إجمالي المصروفات</th><th>' + SP.fmtMoney(statement.totalExpense) + '</th></tr>' +
        '<tr><th>صافي الربح</th><th>' + SP.fmtMoney(statement.profit) + '</th></tr></tbody></table>');
    });
    wrap.querySelector('#rpPrintBS').addEventListener('click', function () {
      if (!sheet) { SP.toast('حدّث التقرير أولاً', 'warning'); return; }
      SP.printHtml('الميزانية العمومية', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>الميزانية العمومية في ' +
        SP.esc(sheet.to || '') + '</h2><table><thead><tr><th>البند</th><th>المبلغ</th></tr></thead><tbody>' +
        (sheet.assets || []).map(function (row) { return '<tr><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>'; }).join('') +
        '<tr><th>إجمالي الأصول</th><th>' + SP.fmtMoney(sheet.totalAssets) + '</th></tr>' +
        (sheet.liabilities || []).map(function (row) { return '<tr><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>'; }).join('') +
        '<tr><th>إجمالي الالتزامات</th><th>' + SP.fmtMoney(sheet.totalLiabilities) + '</th></tr>' +
        (sheet.equity || []).map(function (row) { return '<tr><td>' + SP.esc(row.name) + '</td><td>' + SP.fmtMoney(row.amount) + '</td></tr>'; }).join('') +
        '<tr><th>حقوق الملكية والنتيجة</th><th>' + SP.fmtMoney(sheet.totalEquity) + '</th></tr></tbody></table>');
    });
    load();
    return wrap;
  }

  SP.register('finance', financePage('overview'));
  SP.register('accounts', financePage('accounts', ['accounts', 'vouchers', 'reports']));
})();

/* شؤون العاملين — الملفات والحضور والرواتب والإجازات */
(function () {
  'use strict';
  var SP = window.SP;

  var TYPE_LABELS = { teacher: 'معلم', admin: 'إداري', worker: 'عامل' };

  function staffOptions() {
    return (SP.boot.staff || []).map(function (row) {
      return { value: row.id, label: (row.name || '') + ' — ' + (row.jobTitle || TYPE_LABELS[row.type] || '') };
    });
  }

  function staffPage(view) {
    view.innerHTML =
      '<div class="tabs" id="sfTabs">' +
        '<button class="tab active" data-tab="list">👥 العاملون</button>' +
        '<button class="tab" data-tab="attendance">🗓️ الحضور</button>' +
        '<button class="tab" data-tab="biometric">🖐️ البصمة والأجهزة</button>' +
        '<button class="tab" data-tab="payroll">💵 الرواتب</button>' +
        '<button class="tab" data-tab="leaves">🌴 الإجازات</button>' +
      '</div><div class="tab-pane" id="sfPane"></div>';
    var pane = document.getElementById('sfPane');
    var tabs = { list: staffList, attendance: staffAttendance, biometric: biometricTab,
                 payroll: payrollTab, leaves: leavesTab };
    function show(name) {
      Array.prototype.forEach.call(document.querySelectorAll('#sfTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
      pane.innerHTML = '';
      pane.appendChild(tabs[name]());
    }
    Array.prototype.forEach.call(document.querySelectorAll('#sfTabs .tab'), function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show('list');
    return Promise.resolve();
  }

  function staffList() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'staff', module: 'staff', title: 'العاملون', icon: '👥', addLabel: 'موظف',
      hint: 'يشمل المعلمين والإداريين والعمال. الراتب والبدلات تُستخدم في كشف الرواتب الشهري.',
      rowActions: [{
        act: 'archive',
        render: function (row) { return SP.can('archive', 'view') ? SP.actionButton('🗂️', 'أرشيف الموظف', 'archive', row) : ''; },
        handler: function (row) {
          sessionStorage.setItem('sp_archive_entity', JSON.stringify({ type: 'staff', id: row.id, name: row.name }));
          SP.navigate('archive');
        }
      }],
      columns: [
        { label: 'الرقم', get: function (row) { return row.code; } },
        { label: 'الاسم', get: function (row) { return row.name; } },
        { label: 'الوظيفة', get: function (row) { return row.jobTitle || '—'; } },
        { label: 'النوع', get: function (row) { return TYPE_LABELS[row.type] || row.type; } },
        { label: 'الهاتف', get: function (row) { return row.phone || '—'; } },
        { label: 'الراتب', get: function (row) { return SP.fmtMoney(row.salary); }, cls: 'num' },
        { label: 'الحالة', raw: true, get: function (row) {
          return '<span class="badge ' + (row.status === 'inactive' ? 'danger' : 'success') + '">' +
            (row.status === 'inactive' ? 'موقوف' : 'نشط') + '</span>';
        } }
      ],
      fields: [
        { key: 'name', label: 'الاسم الكامل', type: 'text', required: true, col: 2 },
        { key: 'jobTitle', label: 'الوظيفة', type: 'text' },
        { key: 'type', label: 'النوع', type: 'select', defaultValue: 'teacher', options: [
          { value: 'teacher', label: 'معلم' }, { value: 'admin', label: 'إداري' }, { value: 'worker', label: 'عامل' }
        ] },
        { key: 'phone', label: 'الهاتف', type: 'text' },
        { key: 'email', label: 'البريد', type: 'text' },
        { key: 'salary', label: 'الراتب الأساسي', type: 'number', defaultValue: 0 },
        { key: 'allowances', label: 'البدلات', type: 'number', defaultValue: 0 },
        { key: 'deductions', label: 'الخصومات الثابتة', type: 'number', defaultValue: 0 },
        { key: 'hireDate', label: 'تاريخ التعيين', type: 'date' },
        { key: 'nationalId', label: 'الرقم الوطني', type: 'text' },
        { key: 'biometricId', label: 'رقم البصمة بالجهاز', type: 'text', hint: 'نفس الرقم المسجل في جهاز البصمة' },
        { key: 'status', label: 'الحالة', type: 'select', defaultValue: 'active', options: [
          { value: 'active', label: 'نشط' }, { value: 'inactive', label: 'موقوف' }
        ] }
      ]
    }));
    return wrap;
  }

  function staffAttendance() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card"><div class="toolbar">' +
        '<div class="field" style="margin:0"><label>التاريخ</label><input type="date" id="saDate" value="' + SP.todayIso() + '"></div>' +
        '<div class="grow"></div>' +
        '<button class="btn btn-primary btn-sm" id="saSave" title="حفظ الحضور">💾 حفظ الحضور</button>' +
      '</div><div id="saBody" class="card-pad" style="padding-top:12px"></div></div>';
    function load() {
      SP.api('/staff/attendance/sheet?date=' + wrap.querySelector('#saDate').value).then(function (result) {
        var rows = (result.data && result.data.staff) || [];
        if (!rows.length) {
          wrap.querySelector('#saBody').innerHTML = '<div class="empty"><span class="ico">👥</span>لا يوجد موظفون — أضفهم من تبويب العاملين</div>';
          return;
        }
        wrap.querySelector('#saBody').innerHTML = SP.tableHtml([
          { label: 'الرقم', get: function (row) { return row.code; } },
          { label: 'الاسم', get: function (row) { return row.name; } },
          { label: 'الوظيفة', get: function (row) { return row.jobTitle || '—'; } },
          { label: 'دخول (بصمة)', get: function (row) { return row.checkIn || '—'; } },
          { label: 'انصراف (بصمة)', get: function (row) { return row.checkOut || '—'; } },
          { label: 'المصدر', get: function (row) { return row.source === 'biometric' ? 'بصمة' : 'يدوي'; } },
          { label: 'الحالة', raw: true, get: function (row) {
            return '<select data-staff="' + SP.esc(row.id) + '" class="ss-trigger" style="min-width:110px">' +
              [['present', 'حاضر'], ['absent', 'غائب'], ['late', 'متأخر'], ['excused', 'بعذر']].map(function (pair) {
                return '<option value="' + pair[0] + '"' + (row.status === pair[0] ? ' selected' : '') + '>' + pair[1] + '</option>';
              }).join('') + '</select>';
          } },
          { label: 'دقائق التأخير', raw: true, get: function (row) {
            return '<input type="number" min="0" data-late="' + SP.esc(row.id) + '" value="' + (row.minutesLate || 0) + '" style="width:90px;padding:6px;border:1px solid var(--field-line);border-radius:8px">';
          } }
        ], rows);
      });
    }
    wrap.querySelector('#saDate').addEventListener('change', load);
    wrap.querySelector('#saSave').addEventListener('click', function () {
      var entries = Array.prototype.map.call(wrap.querySelectorAll('[data-staff]'), function (select) {
        var late = wrap.querySelector('[data-late="' + select.getAttribute('data-staff') + '"]');
        return { staffId: select.getAttribute('data-staff'), status: select.value,
                 minutesLate: late ? Number(late.value || 0) : 0 };
      });
      SP.api('/attendance/staff/bulk', { method: 'POST', body: {
        date: wrap.querySelector('#saDate').value, entries: entries
      } }).then(function (result) { SP.toast(result.message); load(); })
        .catch(function (err) { SP.toast(err.message, 'error'); });
    });
    load();
    return wrap;
  }

  function payrollTab() {
    var wrap = document.createElement('div');
    var now = new Date();
    var month = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0');
    wrap.innerHTML =
      '<div class="card" style="margin-bottom:14px"><div class="toolbar">' +
        '<div class="field" style="margin:0"><label>الشهر</label><input type="month" id="prMonth" value="' + month + '"></div>' +
        '<div class="grow"></div>' +
        '<button class="btn btn-primary btn-sm" id="prRun" title="إنشاء كشف الرواتب">⚙️ إنشاء كشف الرواتب</button>' +
      '</div></div>' +
      '<div class="card"><div class="card-head"><h3>📄 كشوف الرواتب</h3></div><div id="prBody" class="card-pad"></div></div>';

    function load() {
      SP.api('/payroll/runs').then(function (result) {
        var rows = (result.data) || [];
        wrap.querySelector('#prBody').innerHTML = SP.tableHtml([
          { label: 'الشهر', get: function (row) { return row.month; } },
          { label: 'الكشف', get: function (row) { return row.number; } },
          { label: 'عدد الموظفين', get: function (row) { return row.count; }, cls: 'num' },
          { label: 'إجمالي الصافي', get: function (row) { return SP.fmtMoney(row.totalNet); }, cls: 'num' }
        ], rows, {
          empty: 'لم يتم إنشاء أي كشف رواتب بعد',
          actions: function (row) {
            return SP.actionButton('👁️', 'عرض الكشف', 'view', row) + SP.actionButton('🖨️', 'طباعة', 'print', row);
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#prBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'print') {
              SP.printHtml('كشف رواتب ' + row.month, '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
                '<h2>كشف رواتب شهر ' + SP.esc(row.month) + '</h2><table><thead><tr><th>#</th><th>الموظف</th>' +
                '<th>الأساسي</th><th>البدلات</th><th>الخصومات</th><th>الصافي</th></tr></thead><tbody>' +
                (row.lines || []).map(function (line, index) {
                  return '<tr><td>' + (index + 1) + '</td><td>' + SP.esc(line.name) + '</td><td>' + SP.fmtMoney(line.basic) +
                    '</td><td>' + SP.fmtMoney(line.allowances) + '</td><td>' + SP.fmtMoney(line.deductions) +
                    '</td><td>' + SP.fmtMoney(line.net) + '</td></tr>';
                }).join('') + '</tbody><tfoot><tr><th colspan="5">الإجمالي</th><th>' + SP.fmtMoney(row.totalNet) +
                '</th></tr></tfoot></table>');
            } else {
              SP.openModal({
                title: 'كشف رواتب ' + row.month, size: 'md',
                body: SP.tableHtml([
                  { label: 'الموظف', get: function (line) { return line.name; } },
                  { label: 'الأساسي', get: function (line) { return SP.fmtMoney(line.basic); } },
                  { label: 'البدلات', get: function (line) { return SP.fmtMoney(line.allowances); } },
                  { label: 'الخصومات', get: function (line) { return SP.fmtMoney(line.deductions); } },
                  { label: 'الصافي', get: function (line) { return SP.fmtMoney(line.net); } }
                ], row.lines || []) + '<div class="totals" style="margin-top:12px">إجمالي الصافي: <strong>' +
                  SP.fmtMoney(row.totalNet) + '</strong></div>',
                footer: '<button class="btn" data-close>إغلاق</button>'
              });
            }
          });
        });
      });
    }
    wrap.querySelector('#prRun').addEventListener('click', function () {
      var button = this;
      button.disabled = true;
      SP.api('/payroll/run', { method: 'POST', body: { month: wrap.querySelector('#prMonth').value } })
        .then(function (result) { SP.toast(result.message); load(); })
        .catch(function (err) {
          if (err.message.indexOf('موجود') >= 0 && confirm('كشف هذا الشهر موجود — هل تريد إعادة إنشائه؟')) {
            return SP.api('/payroll/run', { method: 'POST', body: {
              month: wrap.querySelector('#prMonth').value, force: true } })
              .then(function (result) { SP.toast(result.message); load(); })
              .catch(function (inner) { SP.toast(inner.message, 'error'); });
          }
          SP.toast(err.message, 'error');
        }).then(function () { button.disabled = false; });
    });
    load();
    return wrap;
  }

  function leavesTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'leaves', module: 'staff', title: 'الإجازات', icon: '🌴', addLabel: 'طلب إجازة',
      hint: 'تُعتمد الطلبات من هنا وتظهر في ملخص العاملين.',
      columns: [
        { label: 'الموظف', get: function (row) {
          var staff = (SP.boot.staff || []).find(function (item) { return item.id === row.staffId; });
          return staff ? staff.name : '';
        } },
        { label: 'النوع', get: function (row) { return row.type || '—'; } },
        { label: 'من', get: function (row) { return row.from; } },
        { label: 'إلى', get: function (row) { return row.to; } },
        { label: 'السبب', get: function (row) { return row.reason || '—'; } },
        { label: 'الحالة', raw: true, get: function (row) {
          var map = { pending: ['warning', 'بانتظار'], approved: ['success', 'معتمدة'], rejected: ['danger', 'مرفوضة'] };
          var pair = map[row.status] || map.pending;
          return '<span class="badge ' + pair[0] + '">' + pair[1] + '</span>';
        } }
      ],
      fields: [
        { key: 'staffId', label: 'الموظف', type: 'select', required: true, options: staffOptions() },
        { key: 'type', label: 'نوع الإجازة', type: 'select', options: [
          { value: 'annual', label: 'سنوية' }, { value: 'sick', label: 'مرضية' },
          { value: 'unpaid', label: 'بدون راتب' }, { value: 'emergency', label: 'طارئة' }
        ], defaultValue: 'annual' },
        { key: 'from', label: 'من تاريخ', type: 'date', required: true },
        { key: 'to', label: 'إلى تاريخ', type: 'date', required: true },
        { key: 'reason', label: 'السبب', type: 'textarea', col: 2 },
        { key: 'status', label: 'الحالة', type: 'select', defaultValue: 'pending', options: [
          { value: 'pending', label: 'بانتظار الاعتماد' }, { value: 'approved', label: 'معتمدة' },
          { value: 'rejected', label: 'مرفوضة' }
        ] }
      ],
      rowActions: [{
        act: 'approve', render: function (row) {
          return row.status === 'pending' && SP.can('staff', 'edit')
            ? SP.actionButton('✅', 'اعتماد الطلب', 'approve', row) : '';
        },
        handler: function (row, reload) {
          SP.api('/leaves/' + row.id + '/status', { method: 'POST', body: { status: 'approved' } })
            .then(function (result) { SP.toast(result.message); return reload(); })
            .catch(function (err) { SP.toast(err.message, 'error'); });
        }
      }]
    }));
    return wrap;
  }

  // ───────────────────────── البصمة والأجهزة ─────────────────────────
  function biometricTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div id="bmKpis" class="grid grid-auto" style="margin-bottom:14px"></div>' +
      '<div class="card" style="margin-bottom:14px"><div class="card-head"><h3>🖐️ أجهزة البصمة</h3><div class="spacer"></div>' +
        (SP.can('staff', 'add') ? '<button class="btn btn-primary btn-sm" id="bmAdd">＋ جهاز</button>' : '') +
      '</div><div id="bmDevices" class="card-pad"></div></div>' +
      '<div class="card" style="margin-bottom:14px"><div class="card-head"><h3>🔄 مزامنة البصمات إلى الحضور</h3></div>' +
        '<div class="card-pad"><div class="filters">' +
          '<div class="field"><label>تاريخ البصمات</label><input type="date" id="bmDate" value="' + SP.todayIso() + '"></div>' +
          '<div class="field"><label>&nbsp;</label><button class="btn btn-sm btn-primary" id="bmSync">🔄 ترحيل البصمات للحضور</button></div>' +
          '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="bmMap">🔗 ربط أرقام الموظفين</button></div>' +
          '<div class="field"><label>&nbsp;</label><button class="btn btn-sm" id="bmRefresh">🔄 تحديث</button></div>' +
        '</div><div class="alert info" style="margin-top:10px"><span class="ico">ℹ️</span><span>' +
          'يرسل وسيط الفرع البصمات إلى هذا النظام بمفتاح الجهاز، ثم يُحوّلها زر الترحيل إلى حضور وانصراف مع احتساب التأخير حسب وقت بدء الدوام وإجازة السماح في الإعدادات.</span></div>' +
        '</div></div>' +
      '<div class="card"><div class="card-head"><h3>📋 البصمات الواردة</h3><div class="spacer"></div>' +
        '<span class="badge info" id="bmCount"></span></div>' +
        '<div class="card-pad" style="padding-bottom:0"><div class="filters" id="bmFilters">' +
          '<div class="field"><label>الجهاز</label><select data-key="deviceId"><option value="">كل الأجهزة</option></select></div>' +
          '<div class="field"><label>الحالة</label><select data-key="status"><option value="">كل البصمات</option>' +
            '<option value="unmapped">غير مرتبطة بموظف</option><option value="mapped">مرتبطة بموظف</option></select></div>' +
        '</div></div><div id="bmBody" class="card-pad"></div></div>';

    var devices = [];
    var punches = [];

    function loadSummary() {
      SP.api('/biometric/summary').then(function (result) {
        var data = result.data || {};
        wrap.querySelector('#bmKpis').innerHTML =
          SP.kpi({ label: 'أجهزة مسجلة', value: SP.fmtNum(data.devices), icon: '🖐️', kind: 'kpi-school', note: SP.fmtNum(data.activeDevices) + ' نشط' }) +
          SP.kpi({ label: 'بصمات اليوم', value: SP.fmtNum(data.todayPunches), icon: '📥', note: data.lastPunchAt ? 'آخر بصمة ' + data.lastPunchAt : '—' }) +
          SP.kpi({ label: 'موظفون مرتبطون', value: SP.fmtNum(data.mappedStaff) + ' / ' + SP.fmtNum(data.staff), icon: '🔗' }) +
          SP.kpi({ label: 'حاضر اليوم', value: SP.fmtNum(data.present), icon: '✅', kind: 'success' }) +
          SP.kpi({ label: 'متأخر اليوم', value: SP.fmtNum(data.late), icon: '⏰', kind: data.late ? 'warn' : '' }) +
          SP.kpi({ label: 'بصمات غير مرتبطة', value: SP.fmtNum(data.unmappedPunches), icon: '⚠️', kind: data.unmappedPunches ? 'danger' : '' });
      });
    }

    function loadDevices() {
      SP.api('/biometric/devices').then(function (result) {
        devices = result.data || [];
        wrap.querySelector('#bmDevices').innerHTML = SP.tableHtml([
          { label: 'الجهاز', get: function (row) { return row.name; } },
          { label: 'الرقم التسلسلي', get: function (row) { return row.serial; } },
          { label: 'العنوان', get: function (row) { return (row.ip || '—') + (row.port ? ':' + row.port : ''); } },
          { label: 'الفرع', get: function (row) { return row.branch || '—'; } },
          { label: 'بصمات اليوم', get: function (row) { return row.todayPunches; }, cls: 'num' },
          { label: 'آخر بصمة', get: function (row) { return row.lastPunchAt || '—'; } },
          { label: 'الحالة', raw: true, get: function (row) {
            return '<span class="badge ' + (row.active ? 'success' : 'danger') + '">' + (row.active ? 'نشط' : 'موقوف') + '</span>';
          } }
        ], devices, {
          empty: 'لا توجد أجهزة — أضف جهاز البصمة ثم استخدم مفتاح الربط في وسيط الفرع',
          actions: function (row) {
            return SP.actionButton('🔑', 'مفتاح الربط', 'key', row) +
              (SP.can('staff', 'add') ? SP.actionButton('🧪', 'بصمة تجريبية', 'test', row) : '') +
              (SP.can('staff', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '');
          }
        });
        var select = wrap.querySelector('[data-key="deviceId"]');
        if (select) {
          select.innerHTML = '<option value="">كل الأجهزة</option>' + devices.map(function (device) {
            return '<option value="' + SP.esc(device.id) + '">' + SP.esc(device.name) + '</option>';
          }).join('');
        }
        Array.prototype.forEach.call(wrap.querySelectorAll('#bmDevices [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = devices.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'test') { testForm(row); return; }
            if (act === 'key') {
              SP.openModal({
                title: 'ربط الجهاز ' + row.name,
                body: '<p class="small">استخدم هذه البيانات في وسيط الفرع (BiometricBridge):</p>' +
                  '<div class="field"><label>الرقم التسلسلي</label><input readonly value="' + SP.esc(row.serial) + '"></div>' +
                  '<div class="field"><label>مفتاح الربط (API Key)</label><input readonly value="' + SP.esc(row.apiKey || '') + '"></div>' +
                  '<div class="field"><label>مسار الإرسال</label><input readonly value="/api/method/schools_erp.schoolspro.api.dispatch?path=/biometric/punch"></div>' +
                  '<div class="alert info"><span class="ico">ℹ️</span><span>يرسل الوسيط: serial و token و punches[{code, at}].</span></div>',
                footer: '<button class="btn" data-close>إغلاق</button>'
              });
            } else {
              deviceForm(row);
            }
          });
        });
      });
    }

    function testForm(device) {
      var staffRows = (SP.boot.staff || []).filter(function (row) { return row.status !== 'inactive'; });
      if (!staffRows.length) { SP.toast('أضف موظفاً أولاً من تبويب العاملين', 'warning'); return; }
      SP.openForm({
        title: 'بصمة تجريبية — ' + device.name,
        fields: [
          { key: 'staffId', label: 'الموظف', type: 'select', required: true, col: 2,
            options: staffRows.map(function (row) {
              return { value: row.id, label: (row.name || '') +
                (row.biometricId ? ' — رقم البصمة ' + row.biometricId : ' — بدون رقم بصمة') };
            }) },
          { key: 'at', label: 'وقت البصمة (YYYY-MM-DD HH:MM:SS)', type: 'text', col: 2,
            hint: 'اتركه فارغاً لاستخدام الوقت الحالي' },
          { key: 'sync', label: 'مزامنة فورية إلى الحضور', type: 'checkbox', value: true }
        ],
        hint: 'تُسجّل البصمة كأنها واردة من الجهاز وتظهر في «البصمات الواردة»، وعند المزامنة تُحوّل إلى حضور الموظف.',
        submitLabel: 'إرسال البصمة',
        onSubmit: function (values) {
          return SP.api('/biometric/devices/' + device.id + '/test', { method: 'POST', body: values })
            .then(function (result) {
              SP.toast(result.message);
              loadPunches();
              loadSummary();
              loadDevices();
            });
        }
      });
    }

    function deviceForm(row) {
      row = row || {};
      SP.openForm({
        title: row.id ? 'تعديل جهاز بصمة' : 'إضافة جهاز بصمة',
        fields: [
          { key: 'name', label: 'اسم الجهاز', type: 'text', required: true, value: row.name },
          { key: 'serial', label: 'الرقم التسلسلي', type: 'text', required: true, value: row.serial },
          { key: 'ip', label: 'عنوان IP', type: 'text', value: row.ip },
          { key: 'port', label: 'المنفذ', type: 'text', value: row.port || '4370' },
          { key: 'model', label: 'الموديل', type: 'text', value: row.model || 'ZKTeco' },
          { key: 'branch', label: 'الفرع', type: 'text', value: row.branch },
          { key: 'active', label: 'نشط', type: 'checkbox', value: row.active !== false }
        ],
        onSubmit: function (values) {
          if (row.id) values.id = row.id;
          return SP.api('/biometric/devices/save', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); loadDevices(); loadSummary(); });
        }
      });
    }

    function loadPunches() {
      var deviceId = wrap.querySelector('[data-key="deviceId"]').value;
      var status = wrap.querySelector('[data-key="status"]').value;
      var params = ['date=' + wrap.querySelector('#bmDate').value];
      if (deviceId) params.push('deviceId=' + deviceId);
      if (status) params.push('status=' + status);
      SP.api('/biometric/punches?' + params.join('&')).then(function (result) {
        punches = result.data || [];
        wrap.querySelector('#bmCount').textContent = punches.length + ' بصمة';
        wrap.querySelector('#bmBody').innerHTML = SP.tableHtml([
          { label: 'الوقت', get: function (row) { return row.at; } },
          { label: 'الموظف', get: function (row) { return row.staffName || '— غير مرتبط —'; } },
          { label: 'رقم البصمة', get: function (row) { return row.staffCode; } },
          { label: 'الجهاز', get: function (row) { return row.deviceName; } },
          { label: 'الاتجاه', get: function (row) { return { in: 'دخول', out: 'خروج' }[row.direction] || 'تلقائي'; } },
          { label: 'الحالة', raw: true, get: function (row) {
            return '<span class="badge ' + (row.staffId ? 'success' : 'warning') + '">' + (row.staffId ? 'مرتبطة' : 'تحتاج ربط') + '</span>';
          } }
        ], punches, {
          empty: 'لا توجد بصمات في هذا اليوم',
          actions: function (row) {
            return !row.staffId && SP.can('staff', 'edit') ? SP.actionButton('🔗', 'ربط بموظف', 'link', row) : '';
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#bmBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = punches.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            SP.openForm({
              title: 'ربط بصمة بالموظف',
              fields: [
                { key: 'staffId', label: 'الموظف', type: 'select', required: true, options: staffOptions() },
                { key: 'biometricId', label: 'حفظ رقم البصمة للموظف', type: 'text', defaultValue: row.staffCode }
              ],
              onSubmit: function (values) {
                return SP.api('/biometric/punches/' + row.id + '/link', { method: 'POST', body: values })
                  .then(function () { SP.toast('تم الربط'); loadPunches(); loadSummary(); });
              }
            });
          });
        });
      });
    }

    var addBtn = wrap.querySelector('#bmAdd');
    if (addBtn) addBtn.addEventListener('click', function () { deviceForm(null); });
    wrap.querySelector('#bmRefresh').addEventListener('click', function () { loadSummary(); loadDevices(); loadPunches(); });
    wrap.querySelector('#bmDate').addEventListener('change', loadPunches);
    wrap.querySelector('#bmFilters').addEventListener('change', loadPunches);
    wrap.querySelector('#bmSync').addEventListener('click', function () {
      var button = this;
      button.disabled = true;
      SP.api('/biometric/sync', { method: 'POST', body: { date: wrap.querySelector('#bmDate').value } })
        .then(function (result) { SP.toast(result.message); loadSummary(); loadPunches(); })
        .catch(function (err) { SP.toast(err.message, 'error'); })
        .then(function () { button.disabled = false; });
    });
    wrap.querySelector('#bmMap').addEventListener('click', function () {
      SP.api('/biometric/staff-map').then(function (result) {
        var rows = result.data || [];
        SP.openModal({
          title: 'ربط أرقام البصمة بالموظفين', size: 'md',
          body: rows.map(function (row) {
            return '<div class="mapping-row"><span>' + SP.esc(row.name) + ' <span class="small muted">(' + SP.esc(row.code) + ')</span></span>' +
              '<input data-staff-map="' + SP.esc(row.id) + '" value="' + SP.esc(row.biometricId) + '" placeholder="رقم البصمة"></div>';
          }).join(''),
          footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="bmMapSave">حفظ الربط</button>'
        });
        document.getElementById('bmMapSave').addEventListener('click', function () {
          var payload = Array.prototype.map.call(document.querySelectorAll('[data-staff-map]'), function (input) {
            return { id: input.getAttribute('data-staff-map'), biometricId: input.value.trim() };
          });
          SP.api('/biometric/staff-map', { method: 'POST', body: { rows: payload } })
            .then(function (response) { SP.toast(response.message); SP.closeModal(); loadSummary(); })
            .catch(function (err) { SP.toast(err.message, 'error'); });
        });
      });
    });

    loadSummary();
    loadDevices();
    loadPunches();
    return wrap;
  }

  SP.register('staff', staffPage);
})();

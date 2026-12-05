/* إعدادات النظام: بيانات المدرسة والهوية والطباعة والأعوام والحسابات الافتراضية */
(function () {
  'use strict';
  var SP = window.SP;

  function setupPage(view) {
    view.innerHTML =
      '<div class="tabs" id="setTabs">' +
        '<button class="tab active" data-tab="general">🏫 بيانات المدرسة</button>' +
        '<button class="tab" data-tab="branding">🖼️ الشعار والطباعة</button>' +
        '<button class="tab" data-tab="finance">⚙️ الإعدادات المالية</button>' +
        '<button class="tab" data-tab="mapping">📚 الحسابات الافتراضية</button>' +
        '<button class="tab" data-tab="attendance">🖐️ الحضور والبصمة</button>' +
        '<button class="tab" data-tab="years">📅 الأعوام والفترات</button>' +
        '<button class="tab" data-tab="grades">🏫 الصفوف</button>' +
        '<button class="tab" data-tab="sections">🧩 الشعب</button>' +
        '<button class="tab" data-tab="subjects">📚 المواد</button>' +
        '<button class="tab" data-tab="divisions">👫 الأقسام</button>' +
        '<button class="tab" data-tab="demo">🧪 بيانات تجريبية</button>' +
      '</div><div class="tab-pane" id="setPane"></div>';
    var pane = view.querySelector('#setPane');
    var tabs = {
      general: generalTab, branding: brandingTab, finance: financeTab, mapping: mappingTab,
      attendance: attendanceTab, years: yearsTab, grades: gradesTab, sections: sectionsTab,
      subjects: subjectsTab, divisions: divisionsTab, demo: demoTab
    };
    function show(name) {
      Array.prototype.forEach.call(view.querySelectorAll('#setTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
      pane.innerHTML = '';
      pane.appendChild(tabs[name]());
    }
    Array.prototype.forEach.call(view.querySelectorAll('#setTabs .tab'), function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show('general');
    return Promise.resolve();
  }

  function collect(wrap) {
    var body = {};
    Array.prototype.forEach.call(wrap.querySelectorAll('[data-field]'), function (input) {
      body[input.getAttribute('data-field')] = input.type === 'checkbox' ? input.checked : input.value;
    });
    return body;
  }

  function saveSettings(wrap, button) {
    var body = collect(wrap);
    button.disabled = true;
    return SP.api('/settings', { method: 'POST', body: body }).then(function (result) {
      SP.toast(result.message || 'تم الحفظ');
      return SP.refreshAll();
    }).catch(function (err) {
      SP.toast(err.message, 'error');
      button.disabled = false;
    });
  }

  function card(title, fields, note) {
    var s = SP.settings();
    var el = document.createElement('div');
    el.className = 'card';
    el.innerHTML = '<div class="card-head"><h3>' + title + '</h3><div class="spacer"></div>' +
      (SP.can('setup', 'edit') ? '<button class="btn btn-primary btn-sm" data-save>💾 حفظ</button>' : '') +
      '</div><div class="card-pad">' +
      (note ? '<div class="alert info" style="margin-bottom:12px"><span class="ico">ℹ️</span><span>' + note + '</span></div>' : '') +
      '<div class="form-grid">' + fields(s).map(function (field) {
        return SP.fieldHtml(field);
      }).join('') + '</div></div>';
    var button = el.querySelector('[data-save]');
    if (button) button.addEventListener('click', function () { saveSettings(el, button); });
    return el;
  }

  function generalTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.appendChild(card('🏫 بيانات المدرسة', function (s) {
      return [
        { key: 'schoolName', label: 'اسم المدرسة', type: 'text', required: true, value: s.schoolName },
        { key: 'schoolNameEn', label: 'الاسم بالإنجليزية', type: 'text', value: s.schoolNameEn },
        { key: 'logoText', label: 'رمز الشعار (حرفان)', type: 'text', value: s.logoText },
        { key: 'address', label: 'العنوان', type: 'text', value: s.address },
        { key: 'phone', label: 'هاتف 1', type: 'text', value: s.phone },
        { key: 'phone2', label: 'هاتف 2', type: 'text', value: s.phone2 },
        { key: 'email', label: 'البريد الإلكتروني', type: 'text', value: s.email },
        { key: 'currency', label: 'العملة (كود)', type: 'text', value: s.currency },
        { key: 'currencySymbol', label: 'رمز العملة', type: 'text', value: s.currencySymbol },
        { key: 'receiptFooter', label: 'تذييل سند القبض', type: 'text', col: 2, value: s.receiptFooter },
        { key: 'theme', label: 'المظهر الافتراضي', type: 'select', value: s.theme, options: [
          { value: 'auto', label: 'تلقائي' }, { value: 'light', label: 'فاتح' }, { value: 'dark', label: 'داكن' }
        ] },
        { key: 'smsEnabled', label: 'تفعيل SMS', type: 'checkbox', value: s.smsEnabled },
        { key: 'whatsappEnabled', label: 'تفعيل واتساب', type: 'checkbox', value: s.whatsappEnabled },
        { key: 'parentPortalEnabled', label: 'بوابة ولي الأمر', type: 'checkbox', value: s.parentPortalEnabled }
      ];
    }, 'اسم المدرسة ورمز العملة يظهران في كل الشاشات وكشوف الطباعة.'));
    wrap.appendChild(card('🎓 الإعدادات الأكاديمية', function (s) {
      return [
        { key: 'maxMark', label: 'الدرجة العظمى الافتراضية', type: 'number', value: s.maxMark },
        { key: 'passMark', label: 'درجة النجاح', type: 'number', value: s.passMark },
        { key: 'attendanceDays', label: 'أيام الدوام (0=الأحد)', type: 'text', value: s.attendanceDays },
        { key: 'lateAfterMinutes', label: 'التأخير بعد (دقائق)', type: 'number', value: s.lateAfterMinutes },
        { key: 'currentYearId', label: 'العام الدراسي الحالي', type: 'select', value: s.currentYearId,
          options: (SP.boot.years || []).map(function (year) { return { value: year.id, label: year.name }; }) }
      ];
    }));
    return wrap;
  }

  function brandingTab() {
    var s = SP.settings();
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    var el = document.createElement('div');
    el.className = 'card';
    el.innerHTML = '<div class="card-head"><h3>🖼️ شعار المدرسة وترويسة الطباعة</h3><div class="spacer"></div>' +
      (SP.can('setup', 'edit') ? '<button class="btn btn-primary btn-sm" id="brandSave">💾 حفظ الصور</button>' : '') +
      '</div><div class="card-pad">' +
      '<div class="alert info" style="margin-bottom:12px"><span class="ico">ℹ️</span><span>الشعار يظهر في القائمة الجانبية وأعلى كل كشف، وصورة الترويسة تُطبع بعرض الصفحة، والختم يظهر أسفل المستندات المالية.</span></div>' +
      '<div class="grid grid-2" id="brandPickers"></div>' +
      '<div class="form-grid" style="margin-top:12px"><div class="field full"><label>سطر إضافي في الترويسة</label>' +
        '<input data-field="printHeaderText" value="' + SP.esc(s.printHeaderText || '') + '" placeholder="مثال: سجل تجاري 1234 — الترخيص 5678"></div></div>' +
      '</div>';
    var pickers = el.querySelector('#brandPickers');
    var holder = {};
    [
      { key: 'logoData', label: 'شعار المدرسة', maxWidth: 400, value: s.logoData },
      { key: 'printHeaderData', label: 'صورة ترويسة الطباعة', maxWidth: 1200, value: s.printHeaderData },
      { key: 'printFooterData', label: 'صورة تذييل الطباعة', maxWidth: 1000, value: s.printFooterData },
      { key: 'stampData', label: 'صورة الختم', maxWidth: 400, value: s.stampData }
    ].forEach(function (cfg) {
      var picker = SP.imagePicker({
        label: cfg.label, value: cfg.value, maxWidth: cfg.maxWidth,
        hint: 'PNG أو JPG — تُصغَّر تلقائياً قبل الحفظ',
        onChange: function (value) { holder[cfg.key] = value; }
      });
      holder[cfg.key] = cfg.value || '';
      pickers.appendChild(picker.el);
    });
    var button = el.querySelector('#brandSave');
    if (button) button.addEventListener('click', function () {
      var body = {
        logoData: holder.logoData, printHeaderData: holder.printHeaderData,
        printFooterData: holder.printFooterData, stampData: holder.stampData,
        printHeaderText: el.querySelector('[data-field="printHeaderText"]').value
      };
      button.disabled = true;
      SP.api('/settings', { method: 'POST', body: body }).then(function (result) {
        SP.toast(result.message);
        return SP.refreshAll();
      }).catch(function (err) { SP.toast(err.message, 'error'); button.disabled = false; });
    });
    wrap.appendChild(el);
    var preview = document.createElement('div');
    preview.className = 'card';
    preview.innerHTML = '<div class="card-head"><h3>👁️ معاينة الترويسة</h3><div class="spacer"></div>' +
      '<button class="btn btn-sm" id="brandTest">🖨️ عينة طباعة</button></div>' +
      '<div class="card-pad">' +
        (s.printHeaderData ? '<img src="' + s.printHeaderData + '" style="max-width:100%;max-height:130px;object-fit:contain;margin-bottom:10px">' : '') +
        '<div class="flex gap" style="align-items:center"><div class="brand-mark" style="width:56px;height:56px">' +
          (s.logoData ? '<img src="' + s.logoData + '" style="width:100%;height:100%;object-fit:contain">' : SP.esc(s.logoText || 'SE')) +
        '</div><div><strong>' + SP.esc(s.schoolName || 'اسم المدرسة') + '</strong>' +
        '<div class="small muted">' + SP.esc([s.address, s.phone].filter(Boolean).join(' • ')) + '</div></div></div>' +
      '</div>';
    preview.querySelector('#brandTest').addEventListener('click', function () {
      SP.printHtml('عينة طباعة', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
        '<h2>عينة مستند — فاتورة / سند / كشف</h2>' +
        '<table><thead><tr><th>البند</th><th>المبلغ</th></tr></thead><tbody>' +
        '<tr><td>رسوم دراسية</td><td>' + SP.fmtMoney(100000) + '</td></tr>' +
        '<tr><td>رسوم مواصلات</td><td>' + SP.fmtMoney(20000) + '</td></tr></tbody></table>');
    });
    wrap.appendChild(preview);
    return wrap;
  }

  function financeTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.appendChild(card('💵 الإعدادات المالية', function (s) {
      return [
        { key: 'installmentCount', label: 'عدد الأقساط الافتراضي', type: 'number', value: s.installmentCount },
        { key: 'defaultDueDay', label: 'يوم الاستحقاق الشهري', type: 'number', value: s.defaultDueDay },
        { key: 'feeReminderDays', label: 'التذكير قبل الاستحقاق (أيام)', type: 'number', value: s.feeReminderDays },
        { key: 'lateFeePercent', label: 'غرامة التأخير %', type: 'number', value: s.lateFeePercent },
        { key: 'fiscalYearStart', label: 'بداية السنة المالية (MM-DD)', type: 'text', value: s.fiscalYearStart },
        { key: 'studentLedgerMode', label: 'نمط حساب الطالب', type: 'select', value: s.studentLedgerMode, options: [
          { value: 'general', label: 'حساب المدينون العام' }, { value: 'perStudent', label: 'حساب مخصص لكل طالب' }
        ] },
        { key: 'autoAccrual', label: 'ترحيل قيد الاستحقاق تلقائياً', type: 'checkbox', value: s.autoAccrual },
        { key: 'carryForwardDue', label: 'ترحيل الأرصدة للسنة الجديدة', type: 'checkbox', value: s.carryForwardDue }
      ];
    }, 'قيد الاستحقاق يسجل مدينون الطلاب مقابل إيرادات الرسوم عند توليد الفواتير، وكل تحصيل يسجل نقدية مقابل المدينون.'));
    return wrap;
  }

  function mappingTab() {
    var wrap = document.createElement('div');
    wrap.className = 'card';
    wrap.innerHTML = '<div class="card-head"><h3>📚 الحسابات الافتراضية</h3><div class="spacer"></div>' +
      (SP.can('accounts', 'edit') ? '<button class="btn btn-primary btn-sm" id="mapSave">💾 حفظ الربط</button>' : '') +
      '</div><div class="card-pad"><div class="alert info" style="margin-bottom:12px"><span class="ico">ℹ️</span>' +
      '<span>تُستخدم هذه الحسابات في كل القيود التلقائية: استحقاق الرسوم، التحصيل، الخصومات، الرواتب والمصروفات. أضف حساباتك من دليل الحسابات ثم اربطها هنا.</span></div>' +
      '<div id="mapBody"><div class="muted">جارٍ التحميل…</div></div></div>';
    SP.api('/accounts/mappings').then(function (result) {
      var rows = result.data || [];
      var options = result.accounts || [];
      wrap.querySelector('#mapBody').innerHTML = rows.map(function (row) {
        return '<div class="mapping-row"><span>' + SP.esc(row.label) +
          ' <span class="small muted">' + SP.esc(row.key) + '</span></span>' +
          '<select data-map="' + SP.esc(row.key) + '"><option value="">— غير مرتبط —</option>' +
          options.map(function (option) {
            return '<option value="' + SP.esc(option.value) + '"' + (option.value === row.accountId ? ' selected' : '') + '>' +
              SP.esc(option.label) + '</option>';
          }).join('') + '</select></div>';
      }).join('');
    });
    var button = wrap.querySelector('#mapSave');
    if (button) button.addEventListener('click', function () {
      var mappings = {};
      Array.prototype.forEach.call(wrap.querySelectorAll('[data-map]'), function (select) {
        mappings[select.getAttribute('data-map')] = select.value;
      });
      button.disabled = true;
      SP.api('/accounts/mappings', { method: 'POST', body: { mappings: mappings } }).then(function (response) {
        SP.toast(response.message);
        button.disabled = false;
      }).catch(function (err) { SP.toast(err.message, 'error'); button.disabled = false; });
    });
    return wrap;
  }

  function attendanceTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.appendChild(card('🖐️ الحضور والبصمة', function (s) {
      return [
        { key: 'workStart', label: 'بداية الدوام', type: 'text', value: s.workStart, placeholder: '07:30' },
        { key: 'workEnd', label: 'نهاية الدوام', type: 'text', value: s.workEnd, placeholder: '14:00' },
        { key: 'graceMinutes', label: 'دقائق السماح للتأخير', type: 'number', value: s.graceMinutes },
        { key: 'biometricEnabled', label: 'تفعيل البصمة', type: 'checkbox', value: s.biometricEnabled },
        { key: 'biometricAutoSync', label: 'مزامنة تلقائية يومياً', type: 'checkbox', value: s.biometricAutoSync }
      ];
    }, 'وقت بداية الدوام ودقائق السماح تُستخدم عند ترحيل بصمات الجهاز إلى سجل الحضور.'));
    return wrap;
  }

  function yearsTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.appendChild(SP.crudCard({
      collection: 'academicYears', module: 'setup', title: 'الأعوام الدراسية', icon: '📅', addLabel: 'عام',
      columns: [
        { label: 'العام', get: function (row) { return row.name; } },
        { label: 'من', get: function (row) { return row.from; } },
        { label: 'إلى', get: function (row) { return row.to; } },
        { label: 'الحالة', raw: true, get: function (row) {
          return row.isCurrent ? '<span class="badge success">العام الحالي</span>' : '<span class="badge">غير مفعّل</span>';
        } }
      ],
      fields: [
        { key: 'name', label: 'اسم العام', type: 'text', required: true, placeholder: '2026-2027' },
        { key: 'from', label: 'تاريخ البداية', type: 'date', required: true },
        { key: 'to', label: 'تاريخ النهاية', type: 'date', required: true },
        { key: 'isCurrent', label: 'اجعله العام الحالي', type: 'checkbox', defaultValue: true }
      ],
      rowActions: [
        { act: 'activate', render: function (row) {
          return row.isCurrent ? '' : SP.actionButton('✅', 'تفعيل كعام حالي', 'activate', row);
        }, handler: function (row, reload) {
          SP.api('/years/' + row.id + '/activate', { method: 'POST', body: {} })
            .then(function (result) { SP.toast(result.message); return SP.refreshAll(); })
            .catch(function (err) { SP.toast(err.message, 'error'); });
        } },
        { act: 'terms', render: function (row) { return SP.actionButton('📆', 'توليد فترات العام', 'terms', row); },
          handler: function (row) {
            SP.api('/years/' + row.id + '/terms', { method: 'POST', body: {} })
              .then(function (result) { SP.toast(result.message); SP.refreshAll(); })
              .catch(function (err) { SP.toast(err.message, 'error'); });
          } }
      ]
    }));
    wrap.appendChild(SP.crudCard({
      collection: 'terms', module: 'setup', title: 'الفترات الدراسية', icon: '🗓️', addLabel: 'فترة',
      columns: [
        { label: 'الفترة', get: function (row) { return row.name; } },
        { label: 'العام', get: function (row) { return SP.labelOf(SP.boot.years, row.yearId); } },
        { label: 'من', get: function (row) { return row.from; } },
        { label: 'إلى', get: function (row) { return row.to; } }
      ],
      fields: [
        { key: 'name', label: 'اسم الفترة', type: 'text', required: true },
        { key: 'yearId', label: 'العام الدراسي', type: 'select', required: true,
          options: (SP.boot.years || []).map(function (year) { return { value: year.id, label: year.name }; }) },
        { key: 'from', label: 'من', type: 'date' },
        { key: 'to', label: 'إلى', type: 'date' },
        { key: 'order', label: 'الترتيب', type: 'number', defaultValue: 1 }
      ]
    }));
    return wrap;
  }

  function gradesTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'grades', module: 'setup', title: 'الصفوف الدراسية', icon: '🏫', addLabel: 'صف',
      columns: [
        { label: 'الصف', get: function (row) { return row.name; } },
        { label: 'المرحلة', get: function (row) { return row.stage || '—'; } },
        { label: 'الترتيب', get: function (row) { return row.order; }, cls: 'num' }
      ],
      fields: [
        { key: 'name', label: 'اسم الصف', type: 'text', required: true },
        { key: 'stage', label: 'المرحلة', type: 'select', options: [
          { value: 'أساسي', label: 'أساسي' }, { value: 'ثانوي', label: 'ثانوي' }
        ] },
        { key: 'order', label: 'الترتيب', type: 'number', defaultValue: 1 }
      ]
    }));
    return wrap;
  }

  function sectionsTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'sections', module: 'setup', title: 'الشعب', icon: '🧩', addLabel: 'شعبة',
      columns: [
        { label: 'الشعبة', get: function (row) { return row.name; } },
        { label: 'الصف', get: function (row) { return SP.labelOf(SP.boot.grades, row.gradeId); } },
        { label: 'القسم', get: function (row) { return SP.labelOf(SP.boot.divisions, row.divisionId); } },
        { label: 'السعة', get: function (row) { return row.capacity || 30; }, cls: 'num' },
        { label: 'العام', get: function (row) { return SP.labelOf(SP.boot.years, row.yearId); } }
      ],
      fields: [
        { key: 'name', label: 'اسم الشعبة', type: 'text', required: true, placeholder: 'أ' },
        { key: 'gradeId', label: 'الصف', type: 'select', required: true,
          options: (SP.boot.grades || []).map(function (grade) { return { value: grade.id, label: grade.name }; }) },
        { key: 'divisionId', label: 'القسم', type: 'select',
          options: (SP.boot.divisions || []).map(function (division) { return { value: division.id, label: division.name }; }) },
        { key: 'capacity', label: 'السعة', type: 'number', defaultValue: 30 },
        { key: 'yearId', label: 'العام الدراسي', type: 'select',
          options: (SP.boot.years || []).map(function (year) { return { value: year.id, label: year.name }; }) }
      ]
    }));
    return wrap;
  }

  function subjectsTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'subjects', module: 'setup', title: 'المواد الدراسية', icon: '📚', addLabel: 'مادة',
      columns: [
        { label: 'الرمز', get: function (row) { return row.code; } },
        { label: 'المادة', get: function (row) { return row.name; } },
        { label: 'النوع', get: function (row) { return row.type || '—'; } },
        { label: 'العظمى', get: function (row) { return row.maxMark; }, cls: 'num' },
        { label: 'النجاح', get: function (row) { return row.passMark; }, cls: 'num' }
      ],
      fields: [
        { key: 'name', label: 'اسم المادة', type: 'text', required: true },
        { key: 'code', label: 'الرمز', type: 'text' },
        { key: 'type', label: 'النوع', type: 'select', options: [
          { value: 'أساسية', label: 'أساسية' }, { value: 'إثرائية', label: 'إثرائية' }
        ], defaultValue: 'أساسية' },
        { key: 'maxMark', label: 'الدرجة العظمى', type: 'number', defaultValue: 100 },
        { key: 'passMark', label: 'درجة النجاح', type: 'number', defaultValue: 50 }
      ]
    }));
    return wrap;
  }

  function divisionsTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'divisions', module: 'setup', title: 'الأقسام', icon: '👫', addLabel: 'قسم',
      columns: [
        { label: 'القسم', get: function (row) { return row.name; } },
        { label: 'الترتيب', get: function (row) { return row.order; }, cls: 'num' }
      ],
      fields: [
        { key: 'name', label: 'اسم القسم', type: 'text', required: true },
        { key: 'order', label: 'الترتيب', type: 'number', defaultValue: 1 }
      ]
    }));
    return wrap;
  }

  function demoTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    var cardEl = document.createElement('div');
    cardEl.className = 'card';
    cardEl.innerHTML = '<div class="card-head"><h3>🧪 البيانات التجريبية والصيانة</h3></div><div class="card-pad">' +
      '<div class="alert warning"><span class="ico">⚠️</span><span>البيانات التجريبية تُنشئ عاماً دراسياً وشعباً ومستخدماً تجريبياً، ويمكن حذفها في أي وقت دون المساس ببياناتك الحقيقية.</span></div>' +
      '<div class="flex gap" style="flex-wrap:wrap;margin-top:12px">' +
        (SP.can('setup', 'add') ? '<button class="btn btn-primary" id="demoSeed">🧪 إنشاء بيانات تجريبية</button>' : '') +
        (SP.can('setup', 'delete') ? '<button class="btn btn-danger" id="demoReset">🗑️ حذف البيانات التجريبية</button>' : '') +
      '</div>' +
      '<div class="grid grid-3" style="margin-top:16px">' +
        '<div><div class="small muted">الطلاب</div><strong>' + SP.fmtNum((SP.boot.counts || {}).students) + '</strong></div>' +
        '<div><div class="small muted">الفواتير</div><strong>' + SP.fmtNum((SP.boot.counts || {}).studentInvoices) + '</strong></div>' +
        '<div><div class="small muted">الأقساط</div><strong>' + SP.fmtNum((SP.boot.counts || {}).studentInstallments) + '</strong></div>' +
      '</div></div>';
    var seed = cardEl.querySelector('#demoSeed');
    if (seed) seed.addEventListener('click', function () {
      SP.api('/demo/seed', { method: 'POST', body: {} })
        .then(function (result) { SP.toast(result.message); return SP.refreshAll(); })
        .catch(function (err) { SP.toast(err.message, 'error'); });
    });
    var reset = cardEl.querySelector('#demoReset');
    if (reset) reset.addEventListener('click', function () {
      SP.confirmBox('حذف البيانات التجريبية', 'سيتم حذف كل السجلات الموسومة كتجريبية فقط.', function () {
        SP.api('/demo/reset', { method: 'POST', body: {} })
          .then(function (result) { SP.toast(result.message); return SP.refreshAll(); })
          .catch(function (err) { SP.toast(err.message, 'error'); });
      }, true);
    });
    wrap.appendChild(cardEl);
    return wrap;
  }

  SP.register('setup', setupPage);
})();

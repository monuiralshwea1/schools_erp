/* نظام المدارس الذكي — الواجهة المستقلة (Schools Pro)
   يعمل مع الباك-إند: schools_erp.schoolspro.api */
(function () {
  'use strict';

  var API = window.SCHOOLSPRO_API_BASE;
  var TOKEN_KEY = 'schoolspro.token';
  var THEME_KEY = 'schoolspro.theme';

  var App = {
    boot: null,
    token: localStorage.getItem(TOKEN_KEY) || '',
    route: 'dashboard'
  };

  var MODULE_META = {
    dashboard: { icon: '🏠', sub: 'نظرة شاملة على المدرسة اليوم' },
    students: { icon: '🎓', sub: 'الطلاب وأولياء الأمور والتسجيل' },
    staff: { icon: '👥', sub: 'المعلمون والإداريون والحضور والرواتب' },
    control: { icon: '🗂️', sub: 'الامتحانات والدرجات ولجان الكنترول' },
    activities: { icon: '🎨', sub: 'الأنشطة والاشتراكات' },
    transport: { icon: '🚌', sub: 'خطوط السير والاشتراكات' },
    finance: { icon: '💵', sub: 'الرسوم والأقساط والتحصيل' },
    accounts: { icon: '📚', sub: 'دليل الحسابات والقيود والخزائن' },
    stores: { icon: '📦', sub: 'المنهج والزي والقرطاسية' },
    sms: { icon: '✉️', sub: 'الرسائل والإشعارات لأولياء الأمور' },
    archive: { icon: '🗂️', sub: 'مستندات الطلاب والمعلمين والامتحانات بفلاتر ذكية' },
    reports: { icon: '📊', sub: 'التقارير المالية والإدارية والأكاديمية' },
    adminTools: { icon: '🛠️', sub: 'أدوات مدير النظام' },
    setup: { icon: '⚙️', sub: 'الأعوام والصفوف والشعب والمواد' },
    users: { icon: '🔐', sub: 'المستخدمون والأدوار والصلاحيات' }
  };

  var ROADMAP = {
    students: { task: 2, items: [
      'تسجيل طالب بملف كامل: بيانات شخصية، ولي أمر، صف وشعبة، وثائق، صورة، رقم جلوس.',
      'ملف أولياء الأمور الموحّد وربط عدة أبناء بالولي نفسه.',
      'استيراد الطلاب من Excel وتصدير الكشوف، وبطاقة طالب بباركود/QR.',
      'نقل بين الشعب، إيقاف وإعادة قيد، وسجل تغييرات لكل طالب.'
    ] },
    staff: { task: 3, items: [
      'ملفات المعلمين والإداريين والعمال والعقود والرواتب والبدلات.',
      'حضور وانصراف يدوي أو باستيراد جهاز البصمة، والتأخير والإجازات.',
      'كشوف الرواتب الشهرية والسلف والخصومات ونهاية الخدمة.',
      'توزيع الحصص على المعلمين واكتشاف التعارض.'
    ] },
    control: { task: 5, items: [
      'إعداد الامتحانات الشهرية والفصلية والنهائية وجداولها.',
      'لجان الامتحان وتوزيع أرقام الجلوس تلقائياً.',
      'إدخال درجات مادة كاملة لشعبة أو كل مواد طالب في شاشة واحدة.',
      'اعتماد نتيجة الفصل الأول للثاني، والترتيب والأوائل والرسوب والنجاح.'
    ] },
    activities: { task: 6, items: [
      'أنواع الأنشطة ورسومها وجدولها وطاقتها الاستيعابية.',
      'اشتراك الطالب في الأنشطة وتحصيل رسومها.'
    ] },
    transport: { task: 6, items: [
      'خطوط السير والمحطات والمركبات والسائقون والمشرفون.',
      'اشتراك يومي أو شهري أو سنوي وذهاب و/أو إياب مع احتساب الرسوم.'
    ] },
    finance: { task: 4, items: [
      'هيكل الرسوم لكل عام وصف، والأقساط والاستحقاق وترحيل غير المحصّل.',
      'فواتير الطلاب وسندات القبض والخصومات والمنح.',
      'كشف حساب طالب وولي أمر وشعبة وصف، وتحصيل يومي.',
      'تنبؤ ذكي بتعثر السداد وتذكير تلقائي قبل الاستحقاق.'
    ] },
    accounts: { task: 4, items: [
      'دليل حسابات مرن وقيود يومية مرتبطة بالرسوم والمصروفات.',
      'الخزائن والبنوك وحركة النقد، ميزان المراجعة والميزانية العمومية.'
    ] },
    stores: { task: 6, items: [
      'إدارة المنهج والزي المدرسي والقرطاسية والمستلزمات.',
      'توريد وصرف وحدود دنيا وجرد، وربط الصرف بالطلاب والشعب.'
    ] },
    sms: { task: 7, items: [
      'قوالب رسائل SMS وواتساب وإرسال جماعي بالمصفّى.',
      'رد آلي على استعلامات الأقساط والدرجات والغياب.',
      'سجل إرسال وتكلفة لكل رسالة.'
    ] },
    reports: { task: 7, items: [
      'تقارير مالية وإدارية وأكاديمية شاملة قابلة للطباعة والتصدير.',
      'أوائل الطلاب حسب القسم والصف والشعبة، وكشوف الرسوب والغياب.',
      'نماذج إشعارات المطالبة والشهادات بالعربية والإنجليزية.'
    ] },
    adminTools: { task: 10, items: [
      'أدوات صيانة البيانات وإعادة التهيئة والنسخ الاحتياطي.',
      'سجل النشاط الكامل ومراقبة العمليات الحساسة.',
      'فتح عام دراسي جديد وترحيل الأرصدة والبيانات.'
    ] }
  };

  // ───────────────────────── أدوات مساعدة ─────────────────────────
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function settings() { return (App.boot && App.boot.settings) || {}; }

  function fmtNum(value, digits) {
    var n = Number(value || 0);
    return n.toLocaleString('en-US', { minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0 });
  }

  function fmtMoney(value) {
    return fmtNum(value, 2) + ' ' + (settings().currencySymbol || '');
  }

  function todayIso() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function labelOf(list, id, key) {
    var row = (list || []).find(function (item) { return item.id === id; });
    return row ? (row[key || 'name'] || '') : '';
  }

  function can(module, action) {
    var perms = (App.boot && App.boot.permissions) || {};
    var level = perms[module] || 'none';
    if (level === 'none') return false;
    if (!action || action === 'view') return true;
    var levels = { none: 0, view: 1, add: 2, edit: 3, delete: 4, all: 5 };
    return (levels[level] || 0) >= (levels[action] || 1) && (levels[level] || 0) > 1;
  }

  // ───────────────────────── الاتصال بالخادم ─────────────────────────
  function api(path, options) {
    options = options || {};
    var headers = {
      'Content-Type': 'application/json',
      'X-Schoolspro-Token': App.token,
      'X-Frappe-CSRF-Token': window.SCHOOLSPRO_CSRF || ''
    };
    var init = { method: options.method || 'GET', headers: headers, credentials: 'same-origin' };
    if (options.body) init.body = JSON.stringify(options.body);
    return fetch(API + '?path=' + encodeURIComponent(path), init).then(function (res) {
      return res.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        if (data && data.__error) {
          if (res.status === 401) { clearSession(); showAuth(); }
          var err = new Error(data.__error);
          err.status = res.status;
          throw err;
        }
        if (!res.ok) {
          if (res.status === 401) { clearSession(); showAuth(); }
          var httpError = new Error('تعذر تنفيذ الطلب (' + res.status + ')');
          httpError.status = res.status;
          throw httpError;
        }
        return data && data.message !== undefined ? data.message : data;
      });
    });
  }

  // ───────────────────────── واجهة صغيرة ─────────────────────────
  function toast(message, kind) {
    var root = $('#toastRoot');
    var el = document.createElement('div');
    el.className = 'toast ' + (kind || 'success');
    el.innerHTML = '<span>' + (kind === 'error' ? '⚠️' : kind === 'warning' ? '🔔' : '✅') + '</span><span>' + esc(message) + '</span>';
    root.appendChild(el);
    setTimeout(function () { el.remove(); }, 4200);
  }

  function closeModal() {
    var root = $('#modalRoot');
    root.innerHTML = '';
    document.body.style.overflow = '';
  }

  function openModal(options) {
    var root = $('#modalRoot');
    root.innerHTML =
      '<div class="modal-backdrop"><div class="modal ' + (options.size || '') + '">' +
        '<div class="modal-head"><h3>' + esc(options.title) + '</h3>' +
        '<button type="button" class="close-x" data-close aria-label="إغلاق">×</button></div>' +
        '<div class="modal-body">' + (options.body || '') + '</div>' +
        (options.footer === false ? '' : '<div class="modal-foot">' + (options.footer || '') + '</div>') +
      '</div></div>';
    document.body.style.overflow = 'hidden';
    $$('[data-close]', root).forEach(function (btn) { btn.addEventListener('click', closeModal); });
    var backdrop = $('.modal-backdrop', root);
    backdrop.addEventListener('mousedown', function (event) { if (event.target === backdrop) closeModal(); });
    return root;
  }

  function confirmBox(title, message, onConfirm, danger) {
    openModal({
      title: title,
      body: '<p style="margin:0">' + esc(message) + '</p>',
      footer: '<button class="btn" data-close>إلغاء</button>' +
              '<button class="btn ' + (danger ? 'btn-danger' : 'btn-primary') + '" id="confirmYes">تأكيد</button>'
    });
    $('#confirmYes').addEventListener('click', function () {
      closeModal();
      onConfirm();
    });
  }

  function fieldHtml(field) {
    var value = field.value === undefined || field.value === null ? '' : field.value;
    var required = field.required ? 'required' : '';
    var html = '<div class="field ' + (field.col === 2 ? 'full' : '') + '">';
    if (field.type === 'checkbox') {
      return '<div class="field checkbox ' + (field.col === 2 ? 'full' : '') + '">' +
        '<input type="checkbox" id="f_' + esc(field.key) + '" ' + (value ? 'checked' : '') + '>' +
        '<label for="f_' + esc(field.key) + '">' + esc(field.label) + '</label></div>';
    }
    html += '<label for="f_' + esc(field.key) + '">' + esc(field.label) + (field.required ? ' *' : '') + '</label>';
    if (field.type === 'select') {
      html += '<select id="f_' + esc(field.key) + '" ' + required + '>' +
        '<option value="">— اختر —</option>' +
        (field.options || []).map(function (opt) {
          return '<option value="' + esc(opt.value) + '"' + (String(opt.value) === String(value) ? ' selected' : '') + '>' + esc(opt.label) + '</option>';
        }).join('') + '</select>';
    } else if (field.type === 'textarea') {
      html += '<textarea id="f_' + esc(field.key) + '" ' + required + '>' + esc(value) + '</textarea>';
    } else {
      html += '<input id="f_' + esc(field.key) + '" type="' + (field.type || 'text') + '"' +
        (field.type === 'number' ? ' step="any"' : '') + ' value="' + esc(value) + '" ' + required +
        (field.placeholder ? ' placeholder="' + esc(field.placeholder) + '"' : '') + '>';
    }
    if (field.hint) html += '<div class="help">' + esc(field.hint) + '</div>';
    return html + '</div>';
  }

  function openForm(config) {
    config = Object.assign({}, config, {
      fields: (config.fields || []).map(function (field) {
        var copy = Object.assign({}, field);
        if (copy.value === undefined && copy.defaultValue !== undefined) copy.value = copy.defaultValue;
        return copy;
      })
    });
    var body = '<form id="entityForm"><div class="form-grid">' +
      (config.fields || []).map(fieldHtml).join('') + '</div>' +
      '<div class="alert danger hidden" id="formError" style="margin-top:6px"></div></form>';
    openModal({
      title: config.title,
      size: config.size || 'form',
      body: body,
      footer: '<button class="btn" data-close>إلغاء</button>' +
              '<button class="btn btn-primary" id="formSave">' + esc(config.submitLabel || 'حفظ') + '</button>'
    });
    function collect() {
      var values = {};
      (config.fields || []).forEach(function (field) {
        var input = $('#f_' + field.key);
        if (!input) return;
        values[field.key] = field.type === 'checkbox' ? input.checked
          : field.type === 'number' ? (input.value === '' ? 0 : Number(input.value)) : input.value;
      });
      return values;
    }
    var save = function () {
      var values = collect();
      var missing = (config.fields || []).filter(function (field) {
        return field.required && (values[field.key] === '' || values[field.key] === undefined || values[field.key] === null);
      });
      var errorBox = $('#formError');
      if (missing.length) {
        errorBox.textContent = 'الحقول المطلوبة: ' + missing.map(function (f) { return f.label; }).join('، ');
        errorBox.classList.remove('hidden');
        return;
      }
      var button = $('#formSave');
      button.disabled = true;
      Promise.resolve(config.onSubmit(values)).then(function () {
        closeModal();
      }).catch(function (err) {
        errorBox.textContent = err.message || 'تعذر الحفظ';
        errorBox.classList.remove('hidden');
        button.disabled = false;
      });
    };
    $('#formSave').addEventListener('click', save);
    $('#entityForm').addEventListener('submit', function (event) { event.preventDefault(); save(); });
    var first = $('#entityForm input, #entityForm select, #entityForm textarea');
    if (first) first.focus();
  }

  // ───────────────────────── الجلسة ─────────────────────────
  function clearSession() {
    App.token = '';
    App.boot = null;
    localStorage.removeItem(TOKEN_KEY);
  }

  function saveSession(token) {
    App.token = token || '';
    localStorage.setItem(TOKEN_KEY, App.token);
  }

  function loadBoot() {
    return api('/bootstrap').then(function (boot) {
      App.boot = boot;
      return boot;
    });
  }

  function applyTheme(mode) {
    var dark = mode === 'dark' || (mode !== 'light' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.body.classList.toggle('dark', !!dark);
    var btn = $('#themeBtn');
    if (btn) btn.textContent = dark ? '☀️' : '🌙';
  }

  function toggleTheme() {
    var mode = document.body.classList.contains('dark') ? 'light' : 'dark';
    localStorage.setItem(THEME_KEY, mode);
    applyTheme(mode);
  }

  // ───────────────────────── شاشة الدخول ─────────────────────────
  function showAuth() {
    $('#boot').classList.add('hidden');
    $('#app').classList.add('hidden');
    $('#auth').classList.remove('hidden');
    var errorBox = $('#authError');
    errorBox.textContent = '';
    errorBox.classList.remove('show');
    api('/auth/setup-status').then(function (status) {
      var setupForm = $('#setupForm');
      var loginForm = $('#loginForm');
      if (status.setupRequired) {
        setupForm.classList.remove('hidden');
        loginForm.classList.add('hidden');
        $('#authTitle').textContent = 'إعداد النظام لأول مرة';
        $('#authSub').textContent = 'أنشئ حساب مدير المدرسة للبدء';
      } else {
        setupForm.classList.add('hidden');
        loginForm.classList.remove('hidden');
        $('#authTitle').textContent = 'تسجيل الدخول';
        $('#authSub').textContent = status.schoolName ? status.schoolName : 'أدخل بيانات حسابك للوصول إلى النظام';
      }
    }).catch(function () {
      errorBox.textContent = 'تعذر الاتصال بالخادم';
      errorBox.classList.add('show');
    });
  }

  function authError(message) {
    var box = $('#authError');
    box.textContent = message;
    box.classList.add('show');
  }

  function bindAuth() {
    $('#loginForm').addEventListener('submit', function (event) {
      event.preventDefault();
      var button = $('#loginBtn');
      button.disabled = true;
      api('/auth/login', { method: 'POST', body: {
        username: $('#loginUsername').value.trim(),
        password: $('#loginPassword').value
      } }).then(function (result) {
        saveSession(result.token);
        return startApp();
      }).catch(function (err) {
        authError(err.message || 'تعذر تسجيل الدخول');
      }).then(function () { button.disabled = false; });
    });

    $('#setupForm').addEventListener('submit', function (event) {
      event.preventDefault();
      var button = $('#setupBtn');
      button.disabled = true;
      api('/auth/setup', { method: 'POST', body: {
        schoolName: $('#setupSchool').value.trim(),
        name: $('#setupName').value.trim(),
        username: $('#setupUsername').value.trim(),
        password: $('#setupPassword').value
      } }).then(function (result) {
        saveSession(result.token);
        return startApp();
      }).catch(function (err) {
        authError(err.message || 'تعذر إنشاء الحساب');
      }).then(function () { button.disabled = false; });
    });
  }

  // ───────────────────────── الهيكل والتنقل ─────────────────────────
  function renderShell() {
    var boot = App.boot;
    $('#auth').classList.add('hidden');
    $('#boot').classList.add('hidden');
    $('#app').classList.remove('hidden');
    var s = settings();
    if (s.logoData) {
      $('#brandMark').innerHTML = '<img src="' + s.logoData + '" alt="شعار المدرسة">';
    } else {
      $('#brandMark').textContent = s.logoText || 'SE';
    }
    $('#brandName').textContent = s.schoolName || 'المدارس الذكي';
    $('#brandSub').textContent = s.schoolNameEn || 'نظام إدارة المدرسة';
    $('#sideFoot').innerHTML = 'Schools Pro — <span class="mono">v1.0</span>';
    $('#userName').textContent = (boot.user && boot.user.name) || '';
    var year = boot.summary && boot.summary.currentYear;
    $('#yearChip').textContent = year ? ('📅 ' + year.name) : '📅 لا يوجد عام دراسي';
    var alerts = (boot.notifications || []).length;
    $('#notifDot').classList.toggle('hidden', !alerts);
    renderNav();
  }

  function renderNav() {
    var boot = App.boot;
    var nav = $('#nav');
    var counts = boot.counts || {};
    var badges = { students: counts.students, staff: counts.staff, messages: counts.messages };
    var html = '';
    (boot.moduleGroups || []).forEach(function (group) {
      var items = group[1].filter(function (key) { return boot.modules && boot.modules[key]; });
      if (!items.length) return;
      html += '<div class="nav-label">' + esc(group[0]) + '</div>';
      items.forEach(function (key) {
        var meta = MODULE_META[key] || { icon: '•' };
        var count = badges[key];
        html += '<a class="nav-item' + (App.route === key ? ' active' : '') + '" href="#/' + key + '" data-route="' + key + '" title="' + esc(boot.modules[key]) + '">' +
          '<span class="ico">' + meta.icon + '</span><span>' + esc(boot.modules[key]) + '</span>' +
          (count ? '<span class="badge-dot">' + count + '</span>' : '') + '</a>';
      });
    });
    nav.innerHTML = html;
  }

  function setHeader(module) {
    var boot = App.boot;
    var meta = MODULE_META[module] || {};
    $('#pageTitle').textContent = (boot.modules && boot.modules[module]) || 'نبض المدرسة';
    $('#pageSub').textContent = meta.sub || '';
  }

  function routeFromHash() {
    var hash = (location.hash || '').replace(/^#\/?/, '');
    return hash.split('?')[0] || 'dashboard';
  }

  function renderRoute() {
    if (!App.boot) return;
    var module = routeFromHash();
    if (!(App.boot.modules && App.boot.modules[module])) {
      module = Object.keys(App.boot.modules || {})[0] || 'dashboard';
    }
    App.route = module;
    $$('.nav-item').forEach(function (item) {
      item.classList.toggle('active', item.getAttribute('data-route') === module);
    });
    setHeader(module);
    var view = $('#view');
    view.innerHTML = '<div class="card card-pad"><div class="muted">جارٍ التحميل…</div></div>';
    var page = pageResolve(module);
    Promise.resolve(page(view, module)).catch(function (err) {
      view.innerHTML = '<div class="alert danger">⚠️ ' + esc(err.message || 'تعذر تحميل الصفحة') + '</div>';
    });
    if (window.innerWidth < 900) document.body.classList.remove('nav-open');
  }

  // ───────────────────────── عناصر مشتركة ─────────────────────────
  function kpi(config) {
    return '<div class="kpi ' + (config.kind || '') + '">' +
      '<div class="kpi-top"><span>' + esc(config.label) + '</span><span>' + (config.icon || '') + '</span></div>' +
      '<div class="kpi-value">' + config.value + '</div>' +
      (config.note ? '<div class="kpi-note">' + esc(config.note) + '</div>' : '') + '</div>';
  }

  function tableHtml(columns, rows, options) {
    options = options || {};
    if (!rows.length) {
      return '<div class="empty"><span class="ico">' + (options.emptyIcon || '📭') + '</span>' +
        esc(options.empty || 'لا توجد بيانات بعد') + '</div>';
    }
    var head = '<tr>' + columns.map(function (col) { return '<th>' + esc(col.label) + '</th>'; }).join('') +
      (options.actions ? '<th style="width:1%">إجراءات</th>' : '') + '</tr>';
    var body = rows.map(function (row, index) {
      var cells = columns.map(function (col) {
        var value = col.get ? col.get(row, index) : row[col.key];
        return '<td' + (col.cls ? ' class="' + col.cls + '"' : '') + '>' + (col.raw ? value : esc(value)) + '</td>';
      }).join('');
      var actions = options.actions ? '<td><div class="actions-cell">' + options.actions(row, index) + '</div></td>' : '';
      return '<tr>' + cells + actions + '</tr>';
    }).join('');
    return '<div class="table-wrap"><table class="data"><thead>' + head + '</thead><tbody>' + body + '</tbody></table></div>';
  }

  function actionButton(icon, tip, act, row) {
    return '<button class="btn btn-sm btn-icon" data-act="' + act + '"' +
      (row && row.id ? ' data-id="' + esc(row.id) + '"' : '') +
      ' title="' + esc(tip) + '" aria-label="' + esc(tip) + '">' + icon + '</button>';
  }

  function emptyCard(title, message) {
    return '<div class="card card-pad"><div class="empty"><span class="ico">📋</span>' + esc(message) + '</div></div>';
  }

  /** جسم إشعار أقساط الطالب (A4) — يعتمد على دالة الطباعة الموحّدة. */
  function installmentNoticeHtml(data) {
    data = data || {};
    var student = data.student || {};
    var totals = data.totals || {};
    var labels = { paid: 'مسدد', partial: 'مسدد جزئياً', unpaid: 'غير مسدد', carried: 'مُرحّل' };
    return '<h1>' + esc(settings().schoolName || '') + '</h1>' +
      '<h2>إشعار أقساط الطالب — ' + esc(student.name || '') + '</h2>' +
      '<table><tr><th>الطالب</th><td>' + esc(student.name || '') + '</td><th>الرقم</th><td>' +
        esc(student.code || '') + '</td></tr>' +
        '<tr><th>الصف</th><td>' + esc(student.gradeName || '') + '</td><th>الشعبة</th><td>' +
        esc(student.sectionName || '') + '</td></tr>' +
        '<tr><th>ولي الأمر</th><td>' + esc(student.guardianName || '—') + '</td><th>الهاتف</th><td>' +
        esc(student.guardianPhone || '—') + '</td></tr></table>' +
      '<table><thead><tr><th>#</th><th>القسط</th><th>تاريخ الاستحقاق</th><th>المبلغ</th>' +
        '<th>المسدد</th><th>المتبقي</th><th>الحالة</th></tr></thead><tbody>' +
      (data.installments || []).map(function (row, index) {
        return '<tr><td>' + (index + 1) + '</td><td>' + esc(row.name || '') + '</td><td>' +
          esc(row.dueDate || '') + '</td><td>' + fmtMoney(row.amount) + '</td><td>' +
          fmtMoney(row.paid) + '</td><td>' + fmtMoney(row.due) + '</td><td>' +
          esc(labels[row.status] || row.status || '—') + '</td></tr>';
      }).join('') + '</tbody></table>' +
      '<div class="totals">إجمالي الأقساط: ' + fmtMoney(totals.billed) + ' — المسدد: ' +
        fmtMoney(totals.paid) + ' — <strong>المتبقي: ' + fmtMoney(totals.due) + '</strong></div>' +
      '<div class="foot">نرجو سداد كل قسط في تاريخ استحقاقه. للاستفسار تواصل مع إدارة المدرسة.</div>';
  }

  var PRINT_CSS =
    '@page{size:A4 portrait;margin:12mm 10mm}' +
    'html,body{margin:0;padding:0}body{font-family:"Segoe UI",Tahoma,sans-serif;color:#0f172a;font-size:12.5px;line-height:1.6}' +
    'h1{font-size:19px;margin:0 0 4px}h2{font-size:15px;margin:0 0 12px;color:#475569}' +
    'table{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:10px}' +
    'thead{display:table-header-group}tr{page-break-inside:avoid}' +
    'th,td{border:1px solid #64748b;padding:6px 8px;text-align:right;vertical-align:top}' +
    'th{background:#f1f5f9}.foot{margin-top:16px;font-size:10.5px;color:#64748b}' +
    '.doc-meta{display:flex;justify-content:space-between;font-size:10.5px;color:#64748b;margin-top:14px;border-top:1px solid #cbd5e1;padding-top:6px}' +
    '.totals{margin-top:10px;font-weight:700}.badge{border:1px solid #94a3b8;border-radius:6px;padding:2px 6px}' +
    '.print-head{display:flex;gap:14px;align-items:center;justify-content:space-between;' +
      'margin-bottom:12px;padding-bottom:8px;border-bottom:2px solid #0f766e;page-break-after:avoid}' +
    '.print-head .brand{display:flex;gap:12px;align-items:center}' +
    '.print-head .logo{width:66px;height:66px;object-fit:contain}' +
    '.print-head h1{font-size:18px}' +
    '.print-head .sub{font-size:11px;color:#475569}' +
    '.print-head .head-image{flex:1;min-width:0;max-width:46%;text-align:left}' +
    '.print-head .head-image img{max-width:100%;max-height:88px;object-fit:contain}' +
    '.stamp{margin-top:14px;text-align:left}.stamp img{max-height:90px;object-fit:contain}' +
    '.print-foot-img img{max-width:100%;max-height:76px;object-fit:contain;margin-top:8px}' +
    '@media print{body{padding:0}.no-print{display:none}}' +
    '-webkit-print-color-adjust:exact;print-color-adjust:exact';

  /** يبني مستند طباعة A4 كاملاً (ترويسة + شعار + ختم + تذييل) — قابل للاختبار. */
  function printDocument(title, bodyHtml) {
    var s = settings();
    var brand = '';
    if (s.logoData || s.schoolName) {
      brand = '<div class="brand">' + (s.logoData ? '<img class="logo" src="' + s.logoData + '" alt="شعار المدرسة">' : '') +
        '<div class="brand-text"><h1>' + esc(s.schoolName || '') + '</h1>' +
        (s.schoolNameEn ? '<div class="sub">' + esc(s.schoolNameEn) + '</div>' : '') +
        (s.printHeaderText ? '<div class="sub">' + esc(s.printHeaderText) + '</div>' : '') +
        '<div class="sub">' + esc([s.address, s.phone, s.email].filter(Boolean).join(' • ')) + '</div></div></div>';
    }
    var header = (brand || s.printHeaderData) ? '<header class="print-head">' + brand +
      (s.printHeaderData ? '<div class="head-image"><img src="' + s.printHeaderData + '" alt="ترويسة الطباعة"></div>' : '') +
      '</header>' : '';
    var footer = (s.stampData ? '<div class="stamp"><img src="' + s.stampData + '" alt="ختم المدرسة"></div>' : '') +
      (s.printFooterData ? '<div class="print-foot-img"><img src="' + s.printFooterData + '" alt="تذييل الطباعة"></div>' : '');
    var stamp = new Date().toLocaleString('ar-EG');
    return '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">' +
      '<title>' + esc(title) + '</title><style>' + PRINT_CSS + '</style></head><body>' +
      header + bodyHtml + footer +
      '<div class="doc-meta"><span>' + esc(s.schoolName || '') + '</span><span>' + esc(stamp) + '</span></div>' +
      '<div class="foot">' + esc(s.receiptFooter || '') + '</div>' +
      '<script>setTimeout(function(){window.print()},400)<\/script></body></html>';
  }

  function printHtml(title, bodyHtml) {
    var win = window.open('', '_blank', 'width=900,height=700');
    if (!win) { toast('اسمح بالنوافذ المنبثقة للطباعة', 'warning'); return; }
    win.document.write(printDocument(title, bodyHtml));
    win.document.close();
  }

  /** يقرأ صورة ويصغّرها ويُرجع data URL جاهزاً للحفظ في الإعدادات. */
  function readImage(file, maxWidth) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error('لم يتم اختيار صورة')); return; }
      if (!/^image\//.test(file.type)) { reject(new Error('الملف ليس صورة')); return; }
      var reader = new FileReader();
      reader.onerror = function () { reject(new Error('تعذر قراءة الملف')); };
      reader.onload = function () {
        var img = new Image();
        img.onerror = function () { reject(new Error('صورة غير صالحة')); };
        img.onload = function () {
          var limit = maxWidth || 600;
          var scale = Math.min(1, limit / img.width);
          var canvas = document.createElement('canvas');
          canvas.width = Math.round(img.width * scale);
          canvas.height = Math.round(img.height * scale);
          canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
          var type = file.type === 'image/png' ? 'image/png' : 'image/jpeg';
          var data = canvas.toDataURL(type, 0.85);
          if (data.length > 700 * 1024) { data = canvas.toDataURL('image/jpeg', 0.6); }
          resolve(data);
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  }

  /** زر اختيار صورة يعرض المعاينة ويُرجع data URL عبر callback. */
  function imagePicker(config) {
    var wrap = document.createElement('div');
    wrap.className = 'field';
    wrap.innerHTML = '<label>' + esc(config.label) + '</label>' +
      '<div class="flex gap" style="align-items:center;flex-wrap:wrap">' +
        '<input type="file" accept="image/*" style="max-width:220px">' +
        '<span class="preview">' + (config.value ? '<img src="' + config.value + '" alt="" style="max-height:44px;border-radius:6px">' : '<span class="small muted">لا صورة</span>') + '</span>' +
        (config.value ? '<button type="button" class="btn btn-sm btn-danger" data-clear>مسح</button>' : '') +
      '</div>' + (config.hint ? '<div class="help">' + esc(config.hint) + '</div>' : '');
    var input = wrap.querySelector('input[type=file]');
    var preview = wrap.querySelector('.preview');
    var clear = wrap.querySelector('[data-clear]');
    var current = config.value || '';
    input.addEventListener('change', function () {
      readImage(input.files[0], config.maxWidth || 600).then(function (data) {
        current = data;
        preview.innerHTML = '<img src="' + data + '" alt="" style="max-height:44px;border-radius:6px">';
        if (config.onChange) config.onChange(data);
      }).catch(function (err) { toast(err.message, 'error'); });
    });
    if (clear) clear.addEventListener('click', function () {
      current = '';
      preview.innerHTML = '<span class="small muted">لا صورة</span>';
      if (config.onChange) config.onChange('');
    });
    return { el: wrap, value: function () { return current; } };
  }

  var PAGES = {};
  var CORE_PAGES = {
    dashboard: pageDashboard,
    setup: pageSetup,
    users: pageUsers,
    __roadmap: pageRoadmap
  };

  window.SP = {
    get boot() { return App.boot; },
    get route() { return App.route; },
    api: api, can: can, esc: esc, fmtNum: fmtNum, fmtMoney: fmtMoney,
    settings: settings, labelOf: labelOf, tableHtml: tableHtml, crudCard: crudCard,
    openForm: openForm, openModal: openModal, closeModal: closeModal, toast: toast,
    confirmBox: confirmBox, kpi: kpi, actionButton: actionButton, emptyCard: emptyCard,
    printHtml: printHtml, printDocHtml: printDocument, installmentNoticeHtml: installmentNoticeHtml,
    refreshAll: refreshAll, fieldHtml: fieldHtml,
    todayIso: todayIso, readImage: readImage, imagePicker: imagePicker,
    register: function (module, fn) { PAGES[module] = fn; },
    navigate: function (module) { location.hash = '#/' + module; }
  };

  // ───────────────────────── صفحة: نبض المدرسة ─────────────────────────
  function pageDashboard(view) {
    var boot = App.boot;
    var summary = boot.summary || {};
    var progress = summary.progress || { checks: [], percent: 0, done: 0, total: 0 };
    var alerts = boot.notifications || [];
    var year = summary.currentYear;

    var html = '<div class="grid grid-auto" style="margin-bottom:16px">' +
      kpi({ label: 'الطلاب المسجلون', value: fmtNum(summary.studentsCount), icon: '🎓', kind: 'kpi-school', note: 'من ملفات شؤون الطلاب' }) +
      kpi({ label: 'العاملون', value: fmtNum(summary.staffCount), icon: '👥', note: 'معلمون وإداريون' }) +
      kpi({ label: 'الشعب', value: fmtNum(summary.sectionsCount), icon: '🏫', note: fmtNum(summary.gradesCount) + ' صفاً' }) +
      kpi({ label: 'المواد الدراسية', value: fmtNum(summary.subjectsCount), icon: '📚', note: 'جاهزة لإدخال الدرجات' }) +
      kpi({ label: 'المحصّل من الرسوم', value: fmtMoney(summary.feesCollected), icon: '💰', kind: 'info', note: 'إجمالي المدفوعات' }) +
      kpi({ label: 'المتأخرات', value: fmtMoney(summary.feesDue), icon: '⏳', kind: summary.feesDue > 0 ? 'warn' : '', note: 'رسوم غير محصّلة' }) +
      '</div>';

    html += '<div class="split">';

    // العمود الرئيسي
    html += '<div class="grid" style="gap:16px">';
    html += '<div class="card">' +
      '<div class="card-head"><h3>✅ جاهزية النظام</h3><div class="spacer"></div>' +
      '<span class="badge ' + (progress.percent === 100 ? 'success' : 'warning') + '">' + progress.percent + '%</span></div>' +
      '<div class="card-pad">' +
        '<div class="setup-progress" style="margin-bottom:14px"><span style="width:' + progress.percent + '%"></span></div>' +
        (progress.checks || []).map(function (check) {
          return '<div class="check-row ' + (check.done ? 'done' : '') + '">' +
            '<span class="mark">' + (check.done ? '✓' : '•') + '</span><span>' + esc(check.label) + '</span></div>';
        }).join('') +
      '</div></div>';

    if (alerts.length) {
      html += '<div class="card"><div class="card-head"><h3>🔔 تنبيهات ذكية</h3><div class="spacer"></div>' +
        '<span class="badge danger">' + alerts.length + '</span></div><div class="card-pad grid" style="gap:8px">' +
        alerts.map(function (alert) {
          return '<div class="alert ' + esc(alert.level) + '"><span class="ico">' + (alert.level === 'danger' ? '⛔' : alert.level === 'warning' ? '⚠️' : 'ℹ️') + '</span>' +
            '<div><strong>' + esc(alert.title) + '</strong><div class="small">' + esc(alert.body) + '</div></div></div>';
        }).join('') + '</div></div>';
    }

    html += '<div class="card"><div class="card-head"><h3>🚀 إجراءات سريعة</h3></div><div class="card-pad flex gap" style="flex-wrap:wrap">' +
      '<a class="btn btn-primary" href="#/students" title="شؤون الطلاب">🎓 شؤون الطلاب</a>' +
      '<a class="btn btn-soft" href="#/setup" title="تهيئة النظام">⚙️ تهيئة النظام</a>' +
      '<a class="btn" href="#/users" title="المستخدمون">🔐 المستخدمون</a>' +
      '<a class="btn" href="#/reports" title="التقارير">📊 التقارير</a>' +
      '</div></div>';
    html += '</div>';

    // العمود الجانبي
    html += '<div class="grid" style="gap:16px">';
    html += '<div class="card"><div class="card-head"><h3>📅 العام الدراسي</h3></div><div class="card-pad">' +
      (year ? '<div class="stat-line"><span>العام</span><strong>' + esc(year.name) + '</strong></div>' +
        '<div class="stat-line"><span>من</span><strong>' + esc(year.from) + '</strong></div>' +
        '<div class="stat-line"><span>إلى</span><strong>' + esc(year.to) + '</strong></div>'
        : '<div class="empty" style="padding:14px 0"><span class="ico">📅</span>لم يُفعّل عام دراسي</div>') +
      '<a class="btn btn-sm btn-soft w-full" style="margin-top:12px" href="#/setup" title="إدارة الأعوام">إدارة الأعوام</a>' +
      '</div></div>';

    html += '<div class="card"><div class="card-head"><h3>🧩 مراحل البناء</h3></div><div class="card-pad">' +
      '<div class="stat-line"><span>المهام المنجزة</span><strong>1 من 10</strong></div>' +
      '<div class="stat-line"><span>المهمة الحالية</span><strong>الأساس وتهيئة النظام</strong></div>' +
      '<div class="stat-line"><span>المهمة التالية</span><strong>شؤون الطلاب</strong></div>' +
      '<a class="btn btn-sm w-full" style="margin-top:12px" href="#/students" title="شؤون الطلاب">عرض المهمة التالية</a>' +
      '</div></div>';
    html += '</div>';

    html += '</div>';
    view.innerHTML = html;
    return Promise.resolve();
  }

  // ───────────────────────── CRUD عام ─────────────────────────
  function dataUrl(collection) { return '/collections/' + collection; }

  function fetchRows(collection) {
    return api(dataUrl(collection)).then(function (result) { return (result && result.data) || []; });
  }

  function saveRow(collection, values) {
    return api(dataUrl(collection), { method: 'POST', body: values });
  }

  function deleteRow(collection, id) {
    return api(dataUrl(collection) + '/' + encodeURIComponent(id) + '/delete', { method: 'POST', body: {} });
  }

  function refreshAll() {
    return loadBoot().then(function () {
      renderShell();
      renderRoute();
    });
  }

  /**
   * شاشة إدارة مجموعة واحدة: جدول + إضافة/تعديل/حذف.
   * cfg: { collection, module, title, icon, addLabel, columns, fields, rowActions, hint, mapValues }
   */
  function crudCard(cfg) {
    var card = document.createElement('div');
    card.className = 'card';
    var canAdd = can(cfg.module, 'add');
    var canEdit = can(cfg.module, 'edit');
    var canDelete = can(cfg.module, 'delete');

    card.innerHTML = '<div class="card-head"><h3>' + (cfg.icon || '') + ' ' + esc(cfg.title) + '</h3>' +
      '<div class="spacer"></div>' +
      (canAdd ? '<button class="btn btn-primary btn-sm" id="crudAdd" title="' + esc(cfg.addLabel || 'إضافة') + '">＋ ' + esc(cfg.addLabel || 'إضافة') + '</button>' : '') +
      '</div>' +
      (cfg.hint ? '<div class="card-pad" style="padding-bottom:0"><div class="alert info"><span class="ico">ℹ️</span><span>' + esc(cfg.hint) + '</span></div></div>' : '') +
      '<div id="crudBody" class="card-pad" style="padding-top:12px"><div class="muted">جارٍ التحميل…</div></div>';

    var rows = [];

    function draw() {
      var body = $('#crudBody', card);
      body.innerHTML = tableHtml(cfg.columns, rows, {
        empty: cfg.empty || 'لا توجد سجلات — استخدم زر الإضافة',
        actions: function (row) {
          var html = (cfg.rowActions || []).map(function (action) {
            return action.render(row);
          }).join('');
          if (canEdit) html += actionButton('✏️', 'تعديل', 'edit', row);
          if (canDelete) html += actionButton('🗑️', 'حذف', 'delete', row);
          return html;
        }
      });
      $$('[data-act]', body).forEach(function (button) {
        button.addEventListener('click', function () {
          var id = button.getAttribute('data-id');
          var row = rows.find(function (item) { return item.id === id; });
          var act = button.getAttribute('data-act');
          if (act === 'edit' && row) return editRow(row);
          if (act === 'delete' && row) return removeRow(row);
          var custom = (cfg.rowActions || []).find(function (item) { return item.act === act; });
          if (custom && row) return custom.handler(row, reload);
        });
      });
    }

    function editRow(row) {
      var fields = cfg.fields.map(function (field) {
        var copy = Object.assign({}, field);
        copy.value = row[field.key];
        return copy;
      });
      openForm({
        title: (cfg.editTitle || 'تعديل') + ' — ' + (row.name || row.username || ''),
        fields: fields,
        onSubmit: function (values) {
          values.id = row.id;
          if (cfg.mapValues) values = cfg.mapValues(values, row);
          return saveRow(cfg.collection, values).then(function () { toast('تم الحفظ'); return reload(); });
        }
      });
    }

    function removeRow(row) {
      confirmBox('تأكيد الحذف', 'سيتم حذف «' + (row.name || row.username || '') + '» نهائياً. هل تريد المتابعة؟', function () {
        deleteRow(cfg.collection, row.id).then(function () { toast('تم الحذف'); return reload(); })
          .catch(function (err) { toast(err.message, 'error'); });
      }, true);
    }

    function reload() {
      return fetchRows(cfg.collection).then(function (list) {
        rows = list.sort(function (a, b) { return (a.order || 0) - (b.order || 0) || String(a.name || '').localeCompare(String(b.name || ''), 'ar'); });
        draw();
      }).catch(function (err) {
        $('#crudBody', card).innerHTML = '<div class="alert danger">' + esc(err.message) + '</div>';
      });
    }

    var addBtn = $('#crudAdd', card);
    if (addBtn) {
      addBtn.addEventListener('click', function () {
        var fields = cfg.fields.map(function (field) {
          var copy = Object.assign({}, field);
          if (copy.defaultValue !== undefined) copy.value = copy.defaultValue;
          return copy;
        });
        openForm({
          title: cfg.addTitle || ('إضافة — ' + cfg.title),
          fields: fields,
          onSubmit: function (values) {
            if (cfg.mapValues) values = cfg.mapValues(values, null);
            return saveRow(cfg.collection, values).then(function () { toast('تمت الإضافة'); return reload(); });
          }
        });
      });
    }

    reload();
    return card;
  }

  // ───────────────────────── صفحة: تهيئة النظام ─────────────────────────
  function pageSetup(view) {
    view.innerHTML =
      '<div class="tabs" id="setupTabs">' +
        '<button class="tab active" data-tab="general" title="بيانات المدرسة">🏫 بيانات المدرسة</button>' +
        '<button class="tab" data-tab="years" title="الأعوام والفترات">📅 الأعوام والفترات</button>' +
        '<button class="tab" data-tab="grades" title="الصفوف">🏫 الصفوف</button>' +
        '<button class="tab" data-tab="sections" title="الشعب">🧩 الشعب</button>' +
        '<button class="tab" data-tab="subjects" title="المواد">📚 المواد</button>' +
        '<button class="tab" data-tab="divisions" title="الأقسام">👫 الأقسام</button>' +
        '<button class="tab" data-tab="demo" title="بيانات تجريبية">🧪 بيانات تجريبية</button>' +
      '</div>' +
      '<div class="tab-pane" id="setupPane"></div>';

    var pane = $('#setupPane');
    var tabs = { general: tabGeneral, years: tabYears, grades: tabGrades, sections: tabSections, subjects: tabSubjects, divisions: tabDivisions, demo: tabDemo };

    function show(name) {
      App.setupTab = name;
      $$('#setupTabs .tab').forEach(function (btn) { btn.classList.toggle('active', btn.getAttribute('data-tab') === name); });
      pane.innerHTML = '';
      pane.appendChild(tabs[name]());
    }
    $$('#setupTabs .tab').forEach(function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show(tabs[App.setupTab] ? App.setupTab : 'general');
    return Promise.resolve();
  }

  function tabGeneral() {
    var s = settings();
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    var canEdit = can('setup', 'edit');
    var card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = '<div class="card-head"><h3>🏫 بيانات المدرسة والإعدادات العامة</h3><div class="spacer"></div>' +
      '<button class="btn btn-primary btn-sm" id="saveSettings" title="حفظ الإعدادات"' + (canEdit ? '' : ' disabled') + '>💾 حفظ الإعدادات</button></div>' +
      '<div class="card-pad"><div class="form-grid">' +
      [
        { key: 'schoolName', label: 'اسم المدرسة', type: 'text', required: true, value: s.schoolName },
        { key: 'schoolNameEn', label: 'الاسم بالإنجليزية', type: 'text', value: s.schoolNameEn },
        { key: 'logoText', label: 'رمز الشعار (حرفان)', type: 'text', value: s.logoText },
        { key: 'address', label: 'العنوان', type: 'text', value: s.address },
        { key: 'phone', label: 'هاتف 1', type: 'text', value: s.phone },
        { key: 'phone2', label: 'هاتف 2', type: 'text', value: s.phone2 },
        { key: 'email', label: 'البريد الإلكتروني', type: 'text', value: s.email },
        { key: 'currency', label: 'العملة (كود)', type: 'text', value: s.currency },
        { key: 'currencySymbol', label: 'رمز العملة', type: 'text', value: s.currencySymbol },
        { key: 'maxMark', label: 'الدرجة العظمى', type: 'number', value: s.maxMark },
        { key: 'passMark', label: 'درجة النجاح', type: 'number', value: s.passMark },
        { key: 'installmentCount', label: 'عدد الأقساط', type: 'number', value: s.installmentCount },
        { key: 'lateAfterMinutes', label: 'التأخير بعد (دقائق)', type: 'number', value: s.lateAfterMinutes },
        { key: 'smsSender', label: 'اسم مرسل الرسائل', type: 'text', value: s.smsSender },
        { key: 'receiptFooter', label: 'تذييل سند القبض', type: 'text', col: 2, value: s.receiptFooter },
        { key: 'smsEnabled', label: 'تفعيل الرسائل النصية SMS', type: 'checkbox', value: s.smsEnabled },
        { key: 'whatsappEnabled', label: 'تفعيل واتساب', type: 'checkbox', value: s.whatsappEnabled },
        { key: 'parentPortalEnabled', label: 'تفعيل بوابة ولي الأمر', type: 'checkbox', value: s.parentPortalEnabled }
      ].map(fieldHtml).join('') +
      '</div></div>';
    wrap.appendChild(card);

    var note = document.createElement('div');
    note.className = 'alert info';
    note.innerHTML = '<span class="ico">💡</span><span>الدرجة العظمى ودرجة النجاح تُستخدم افتراضياً للمواد الجديدة وتقارير النتائج، ويمكن تعديل كل مادة على حدة من تبويب المواد.</span>';
    wrap.appendChild(note);

    var button = $('#saveSettings', card);
    if (button && canEdit) {
      button.addEventListener('click', function () {
        var body = {};
        $$('input, textarea, select', card).forEach(function (input) {
          var key = (input.id || '').replace(/^f_/, '');
          if (!key) return;
          body[key] = input.type === 'checkbox' ? input.checked : input.value;
        });
        button.disabled = true;
        api('/settings', { method: 'POST', body: body }).then(function (result) {
          toast(result.message || 'تم الحفظ');
          return refreshAll();
        }).catch(function (err) { toast(err.message, 'error'); button.disabled = false; });
      });
    }
    return wrap;
  }

  function tabYears() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';

    var years = (App.boot.years || []).slice().sort(function (a, b) { return String(b.from || '').localeCompare(String(a.from || '')); });
    var card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = '<div class="card-head"><h3>📅 الأعوام الدراسية</h3><div class="spacer"></div>' +
      (can('setup', 'add') ? '<button class="btn btn-primary btn-sm" id="addYear" title="إضافة عام دراسي">＋ عام دراسي</button>' : '') +
      '</div><div class="card-pad">' +
      tableHtml([
        { label: 'العام', get: function (row) { return row.name; } },
        { label: 'من', get: function (row) { return row.from; } },
        { label: 'إلى', get: function (row) { return row.to; } },
        { label: 'الحالة', raw: true, get: function (row) {
          return row.isCurrent ? '<span class="badge success">العام الحالي</span>' : '<span class="badge">غير مفعّل</span>';
        } }
      ], years, {
        empty: 'لا توجد أعوام دراسية — أضف العام الأول',
        actions: function (row) {
          var html = '';
          if (!row.isCurrent) html += actionButton('✅', 'تفعيل كعام حالي', 'activate', row);
          html += actionButton('📆', 'توليد فترات العام', 'terms', row);
          if (can('setup', 'edit')) html += actionButton('✏️', 'تعديل', 'edit-year', row);
          if (can('setup', 'delete')) html += actionButton('🗑️', 'حذف', 'delete-year', row);
          return html;
        }
      }) + '</div>';

    function reloadYears() { return refreshAll(); }

    $$('[data-act]', card).forEach(function (button) {
      button.addEventListener('click', function () {
        var id = button.getAttribute('data-id');
        var row = years.find(function (item) { return item.id === id; });
        if (!row) return;
        var act = button.getAttribute('data-act');
        if (act === 'activate') {
          api('/years/' + encodeURIComponent(id) + '/activate', { method: 'POST', body: {} })
            .then(function (result) { toast(result.message); return reloadYears(); })
            .catch(function (err) { toast(err.message, 'error'); });
        } else if (act === 'terms') {
          api('/years/' + encodeURIComponent(id) + '/terms', { method: 'POST', body: {} })
            .then(function (result) { toast(result.message); return reloadYears(); })
            .catch(function (err) { toast(err.message, 'error'); });
        } else if (act === 'edit-year') {
          openForm({ title: 'تعديل العام الدراسي', fields: yearFields(row), onSubmit: function (values) {
            values.id = row.id;
            return saveRow('academicYears', values).then(function () { toast('تم الحفظ'); return reloadYears(); });
          } });
        } else if (act === 'delete-year') {
          confirmBox('حذف عام دراسي', 'سيتم حذف العام «' + row.name + '».', function () {
            deleteRow('academicYears', id).then(function () { toast('تم الحذف'); return reloadYears(); })
              .catch(function (err) { toast(err.message, 'error'); });
          }, true);
        }
      });
    });

    var addYear = $('#addYear', card);
    if (addYear) {
      addYear.addEventListener('click', function () {
        openForm({ title: 'إضافة عام دراسي', submitLabel: 'إنشاء', fields: yearFields({ isCurrent: true }), onSubmit: function (values) {
          return saveRow('academicYears', values).then(function () { toast('تم إنشاء العام'); return reloadYears(); });
        } });
      });
    }
    wrap.appendChild(card);

    var year = years.find(function (row) { return row.isCurrent; }) || years[0];
    wrap.appendChild(termsCard(year));
    return wrap;
  }

  function yearFields(row) {
    return [
      { key: 'name', label: 'اسم العام', type: 'text', required: true, value: row.name, placeholder: '2026-2027' },
      { key: 'from', label: 'تاريخ البداية', type: 'date', required: true, value: row.from },
      { key: 'to', label: 'تاريخ النهاية', type: 'date', required: true, value: row.to },
      { key: 'isCurrent', label: 'اجعله العام الحالي', type: 'checkbox', value: row.isCurrent }
    ];
  }

  function termsCard(year) {
    var card = document.createElement('div');
    card.className = 'card';
    var terms = (App.boot.terms || []).filter(function (row) { return !year || row.yearId === year.id; });
    card.innerHTML = '<div class="card-head"><h3>🗓️ فترات العام ' + esc(year ? year.name : '') + '</h3><div class="spacer"></div>' +
      (year && can('setup', 'add') ? '<button class="btn btn-sm btn-soft" id="addTerm" title="إضافة فترة">＋ فترة</button>' : '') +
      '</div><div class="card-pad">' +
      tableHtml([
        { label: 'الفترة', get: function (row) { return row.name; } },
        { label: 'من', get: function (row) { return row.from; } },
        { label: 'إلى', get: function (row) { return row.to; } }
      ], terms, {
        empty: year ? 'لا توجد فترات — استخدم «توليد فترات العام»' : 'اختر عاماً دراسياً حاليًا أولاً',
        actions: function (row) {
          return (can('setup', 'edit') ? actionButton('✏️', 'تعديل', 'edit-term', row) : '') +
            (can('setup', 'delete') ? actionButton('🗑️', 'حذف', 'delete-term', row) : '');
        }
      }) + '</div>';

    $$('[data-act]', card).forEach(function (button) {
      button.addEventListener('click', function () {
        var id = button.getAttribute('data-id');
        var row = terms.find(function (item) { return item.id === id; });
        if (!row) return;
        if (button.getAttribute('data-act') === 'edit-term') {
          openForm({ title: 'تعديل الفترة', fields: [
            { key: 'name', label: 'اسم الفترة', type: 'text', required: true, value: row.name },
            { key: 'yearId', label: 'العام الدراسي', type: 'select', required: true,
              options: (App.boot.years || []).map(function (y) { return { value: y.id, label: y.name }; }), value: row.yearId },
            { key: 'from', label: 'من', type: 'date', value: row.from },
            { key: 'to', label: 'إلى', type: 'date', value: row.to }
          ], onSubmit: function (values) {
            values.id = row.id;
            return saveRow('terms', values).then(function () { toast('تم الحفظ'); return refreshAll(); });
          } });
        } else {
          confirmBox('حذف فترة', 'سيتم حذف «' + row.name + '».', function () {
            deleteRow('terms', id).then(function () { toast('تم الحذف'); return refreshAll(); })
              .catch(function (err) { toast(err.message, 'error'); });
          }, true);
        }
      });
    });

    var addTerm = $('#addTerm', card);
    if (addTerm) {
      addTerm.addEventListener('click', function () {
        openForm({ title: 'إضافة فترة', fields: [
          { key: 'name', label: 'اسم الفترة', type: 'text', required: true },
          { key: 'yearId', label: 'العام الدراسي', type: 'select', required: true, value: year.id,
            options: [{ value: year.id, label: year.name }] },
          { key: 'from', label: 'من', type: 'date' },
          { key: 'to', label: 'إلى', type: 'date' }
        ], onSubmit: function (values) {
          return saveRow('terms', values).then(function () { toast('تمت الإضافة'); return refreshAll(); });
        } });
      });
    }
    return card;
  }

  function tabGrades() {
    var wrap = document.createElement('div');
    wrap.appendChild(crudCard({
      collection: 'grades', module: 'setup', title: 'الصفوف الدراسية', icon: '🏫', addLabel: 'صف',
      hint: 'رتّب الصفوف بالحقل «الترتيب» (1 للأول). تُستخدم الصفوف لربط الشعب والطلاب والرسوم.',
      columns: [
        { label: 'الترتيب', get: function (row) { return row.order; }, cls: 'num' },
        { label: 'الصف', get: function (row) { return row.name; } },
        { label: 'المرحلة', get: function (row) { return row.stage || '—'; } },
        { label: 'الشعب', get: function (row) {
          return String((App.boot.sections || []).filter(function (s) { return s.gradeId === row.id; }).length);
        } }
      ],
      fields: [
        { key: 'name', label: 'اسم الصف', type: 'text', required: true, col: 2 },
        { key: 'stage', label: 'المرحلة', type: 'select', options: [
          { value: 'أساسي', label: 'أساسي' }, { value: 'ثانوي', label: 'ثانوي' }
        ] },
        { key: 'order', label: 'الترتيب', type: 'number', defaultValue: 1 }
      ]
    }));
    return wrap;
  }

  function tabSections() {
    var wrap = document.createElement('div');
    var gradeOptions = (App.boot.grades || []).map(function (row) { return { value: row.id, label: row.name }; });
    var divisionOptions = (App.boot.divisions || []).map(function (row) { return { value: row.id, label: row.name }; });
    wrap.appendChild(crudCard({
      collection: 'sections', module: 'setup', title: 'الشعب', icon: '🧩', addLabel: 'شعبة',
      hint: 'لكل صف عدة شعب. الشعبة هي وحدة إدخال الدرجات والحضور والرسوم.',
      columns: [
        { label: 'الشعبة', get: function (row) { return row.name; } },
        { label: 'الصف', get: function (row) { return labelOf(App.boot.grades, row.gradeId); } },
        { label: 'القسم', get: function (row) { return labelOf(App.boot.divisions, row.divisionId) || '—'; } },
        { label: 'السعة', get: function (row) { return row.capacity; }, cls: 'num' },
        { label: 'العام', get: function (row) { return labelOf(App.boot.years, row.yearId) || '—'; } }
      ],
      fields: [
        { key: 'name', label: 'اسم الشعبة', type: 'text', required: true, placeholder: 'أ' },
        { key: 'gradeId', label: 'الصف', type: 'select', required: true, options: gradeOptions },
        { key: 'divisionId', label: 'القسم', type: 'select', options: divisionOptions },
        { key: 'capacity', label: 'السعة', type: 'number', defaultValue: 30 }
      ],
      mapValues: function (values) {
        var year = (App.boot.years || []).find(function (row) { return row.isCurrent; });
        if (year) values.yearId = year.id;
        return values;
      }
    }));
    return wrap;
  }

  function tabSubjects() {
    var wrap = document.createElement('div');
    wrap.appendChild(crudCard({
      collection: 'subjects', module: 'setup', title: 'المواد الدراسية', icon: '📚', addLabel: 'مادة',
      hint: 'الدرجة العظمى ودرجة النجاح لكل مادة تُستخدم في إدخال الدرجات والنتائج.',
      columns: [
        { label: 'المادة', get: function (row) { return row.name; } },
        { label: 'الرمز', get: function (row) { return row.code || '—'; } },
        { label: 'الدرجة العظمى', get: function (row) { return row.maxMark; }, cls: 'num' },
        { label: 'درجة النجاح', get: function (row) { return row.passMark; }, cls: 'num' },
        { label: 'النوع', get: function (row) { return row.type || 'أساسية'; } }
      ],
      fields: [
        { key: 'name', label: 'اسم المادة', type: 'text', required: true },
        { key: 'code', label: 'الرمز', type: 'text', placeholder: 'MAT' },
        { key: 'maxMark', label: 'الدرجة العظمى', type: 'number', defaultValue: settings().maxMark || 100 },
        { key: 'passMark', label: 'درجة النجاح', type: 'number', defaultValue: settings().passMark || 50 },
        { key: 'type', label: 'النوع', type: 'select', options: [
          { value: 'أساسية', label: 'أساسية' }, { value: 'إثرائية', label: 'إثرائية' }
        ], defaultValue: 'أساسية' }
      ]
    }));
    return wrap;
  }

  function tabDivisions() {
    var wrap = document.createElement('div');
    wrap.appendChild(crudCard({
      collection: 'divisions', module: 'setup', title: 'الأقسام', icon: '👫', addLabel: 'قسم',
      hint: 'الأقسام تُستخدم لتقسيم الشعب (مثل بنين/بنات) ولتقارير الأوائل حسب القسم.',
      columns: [
        { label: 'القسم', get: function (row) { return row.name; } },
        { label: 'الترتيب', get: function (row) { return row.order || '—'; }, cls: 'num' }
      ],
      fields: [
        { key: 'name', label: 'اسم القسم', type: 'text', required: true },
        { key: 'order', label: 'الترتيب', type: 'number' }
      ]
    }));
    return wrap;
  }

  function tabDemo() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    var card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = '<div class="card-head"><h3>🧪 بيانات تجريبية</h3></div><div class="card-pad">' +
      '<p class="muted" style="margin-top:0">تُنشئ عاماً دراسياً 2026-2027 مع فتراته، و12 شعبة لأول ستة صفوف، واسم مدرسة تجريبي، ومستخدم «شؤون الطلاب» للتجربة. كل السجلات موسومة كتجريبية ويمكن حذفها بالكامل بزر واحد دون المساس ببياناتك الحقيقية.</p>' +
      '<div class="flex gap" style="flex-wrap:wrap">' +
      '<button class="btn btn-primary" id="seedDemo" title="إنشاء البيانات التجريبية">🧪 إنشاء البيانات التجريبية</button>' +
      '<button class="btn btn-danger" id="resetDemo" title="حذف البيانات التجريبية">🗑️ حذف البيانات التجريبية</button>' +
      '</div>' +
      '<div id="demoResult" style="margin-top:14px"></div>' +
      '</div>';
    wrap.appendChild(card);

    $('#seedDemo', card).addEventListener('click', function () {
      var button = this;
      button.disabled = true;
      api('/demo/seed', { method: 'POST', body: {} }).then(function (result) {
        $('#demoResult', card).innerHTML = '<div class="alert success"><span class="ico">✅</span><div><strong>' +
          esc(result.message) + '</strong><div class="small">' + (result.data.created || []).map(esc).join(' • ') + '</div></div></div>';
        toast(result.message);
        return refreshAll();
      }).catch(function (err) {
        $('#demoResult', card).innerHTML = '<div class="alert danger">' + esc(err.message) + '</div>';
        button.disabled = false;
      });
    });

    $('#resetDemo', card).addEventListener('click', function () {
      confirmBox('حذف البيانات التجريبية', 'سيتم حذف كل السجلات الموسومة كتجريبية فقط. بياناتك الحقيقية لن تتأثر.', function () {
        api('/demo/reset', { method: 'POST', body: {} }).then(function (result) {
          toast(result.message);
          return refreshAll();
        }).catch(function (err) { toast(err.message, 'error'); });
      }, true);
    });
    return wrap;
  }

  // ───────────────────────── صفحة: المستخدمون ─────────────────────────
  function pageUsers(view) {
    var boot = App.boot;
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';

    var roleOptions = Object.keys(boot.roles || {}).map(function (key) {
      return { value: key, label: boot.roles[key].label };
    });

    wrap.appendChild(crudCard({
      collection: 'users', module: 'users', title: 'مستخدمو النظام', icon: '👤', addLabel: 'مستخدم',
      hint: 'كل مستخدم له دور يحدد الصلاحيات. كلمات المرور مشفّرة ولا تُعرض بعد الحفظ.',
      columns: [
        { label: 'الاسم', get: function (row) { return row.name; } },
        { label: 'اسم الدخول', get: function (row) { return row.username; } },
        { label: 'الدور', get: function (row) { return (boot.roles[row.role] || {}).label || row.role; } },
        { label: 'الهاتف', get: function (row) { return row.phone || '—'; } },
        { label: 'آخر دخول', get: function (row) { return row.lastLoginAt || '—'; } },
        { label: 'الحالة', raw: true, get: function (row) {
          return row.disabled ? '<span class="badge danger">موقوف</span>' : '<span class="badge success">نشط</span>';
        } }
      ],
      fields: [
        { key: 'name', label: 'الاسم الكامل', type: 'text', required: true, col: 2 },
        { key: 'username', label: 'اسم الدخول', type: 'text', required: true, placeholder: 'admin' },
        { key: 'role', label: 'الدور', type: 'select', required: true, options: roleOptions, defaultValue: 'viewer' },
        { key: 'phone', label: 'الهاتف', type: 'text' },
        { key: 'email', label: 'البريد', type: 'text' },
        { key: 'password', label: 'كلمة المرور', type: 'text', hint: 'اتركها فارغة عند التعديل للإبقاء على الكلمة الحالية' },
        { key: 'disabled', label: 'إيقاف الحساب', type: 'checkbox' }
      ]
    }));

    // مصفوفة الأدوار
    var rolesCard = document.createElement('div');
    rolesCard.className = 'card';
    rolesCard.innerHTML = '<div class="card-head"><h3>🔐 الأدوار والصلاحيات</h3><div class="spacer"></div>' +
      '<span class="small muted">اضغط الدور لتعديل صلاحياته</span></div><div class="card-pad" id="rolesList"></div>';
    wrap.appendChild(rolesCard);

    var list = $('#rolesList', rolesCard);
    var roles = boot.roles || {};
    list.innerHTML = Object.keys(roles).map(function (key) {
      var role = roles[key];
      var modules = role.modules === 'all' ? Object.keys(boot.modules || {}).length : Object.keys(role.modules || {}).filter(function (m) { return role.modules[m] !== 'none'; }).length;
      return '<div class="stat-line"><span><strong>' + esc(role.label) + '</strong> <span class="small muted">(' + esc(key) + ')</span></span>' +
        '<span><span class="badge info">' + (role.modules === 'all' ? 'كل الصلاحيات' : modules + ' وحدة') + '</span> ' +
        (can('users', 'edit') ? '<button class="btn btn-sm" data-role="' + esc(key) + '" title="تعديل صلاحيات الدور">✏️</button>' : '') +
        '</span></div>';
    }).join('');

    $$('[data-role]', list).forEach(function (button) {
      button.addEventListener('click', function () { editRole(button.getAttribute('data-role')); });
    });

    function editRole(key) {
      var role = roles[key] || {};
      var current = role.modules === 'all' ? null : (role.modules || {});
      var body = '<div class="field"><label>اسم الدور</label><input id="roleLabel" value="' + esc(role.label || key) + '"></div>';
      body += '<div class="field"><label><input type="checkbox" id="roleAll" ' + (current === null ? 'checked' : '') + '> منح كل الصلاحيات</label></div>';
      body += '<div class="role-grid-modules" id="roleModules">' + Object.keys(boot.modules || {}).map(function (module) {
        var level = current ? (current[module] || 'none') : 'all';
        return '<div class="field"><label>' + esc(boot.modules[module]) + '</label><select data-module="' + esc(module) + '">' +
          Object.keys(boot.levels || {}).map(function (lvl) {
            return '<option value="' + esc(lvl) + '"' + (lvl === level ? ' selected' : '') + '>' + esc(boot.levels[lvl]) + '</option>';
          }).join('') + '</select></div>';
      }).join('') + '</div>';
      openModal({
        title: 'صلاحيات الدور',
        size: 'md',
        body: body,
        footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="roleSave">حفظ الصلاحيات</button>'
      });
      $('#roleAll').addEventListener('change', function () {
        $$('#roleModules select').forEach(function (select) {
          select.disabled = this.checked;
          if (this.checked) select.value = 'all';
        }, this);
      });
      $('#roleSave').addEventListener('click', function () {
        var all = $('#roleAll').checked;
        var modules = {};
        $$('#roleModules select').forEach(function (select) {
          modules[select.getAttribute('data-module')] = all ? 'all' : select.value;
        });
        saveRow('roles', { key: key, label: $('#roleLabel').value.trim() || key, modules: all ? 'all' : modules })
          .then(function () { closeModal(); toast('تم حفظ الصلاحيات'); return refreshAll(); })
          .catch(function (err) { toast(err.message, 'error'); });
      });
    }
    view.appendChild(wrap);
    return Promise.resolve();
  }

  // ───────────────────────── صفحات المهام القادمة ─────────────────────────
  function pageRoadmap(view, module) {
    var meta = MODULE_META[module] || {};
    var roadmap = ROADMAP[module] || { task: 8, items: ['تُنجَز في مرحلة لاحقة من خطة البناء.'] };
    view.innerHTML =
      '<div class="card card-pad" style="margin-bottom:16px">' +
        '<div class="flex center gap" style="flex-wrap:wrap">' +
          '<div style="font-size:34px">' + (meta.icon || '🧩') + '</div>' +
          '<div class="grow"><h2 style="font-size:20px">' + esc(App.boot.modules[module] || '') + '</h2>' +
          '<div class="muted small">' + esc(meta.sub || '') + '</div></div>' +
          '<span class="badge warning">المهمة ' + roadmap.task + ' من خطة البناء</span>' +
        '</div>' +
      '</div>' +
      '<div class="grid grid-2">' +
        '<div class="card"><div class="card-head"><h3>📌 ما سيُبنى في هذه الوحدة</h3></div><div class="card-pad">' +
          '<ul class="roadmap-list">' + roadmap.items.map(function (item) {
            return '<li><span class="ico">✨</span><span>' + esc(item) + '</span></li>';
          }).join('') + '</ul></div></div>' +
        '<div class="card"><div class="card-head"><h3>⚙️ ما هو جاهز الآن</h3></div><div class="card-pad">' +
          '<div class="stat-line"><span>المستخدمون والصلاحيات</span><span class="badge success">جاهز</span></div>' +
          '<div class="stat-line"><span>الأعوام والفترات</span><span class="badge success">جاهز</span></div>' +
          '<div class="stat-line"><span>الصفوف والشعب والمواد</span><span class="badge success">جاهز</span></div>' +
          '<div class="stat-line"><span>' + esc(App.boot.modules[module] || '') + '</span><span class="badge warning">قيد التنفيذ</span></div>' +
          '<div class="alert info" style="margin-top:14px"><span class="ico">ℹ️</span><span>تظهر هذه الوحدة كاملة عند إنجاز مهمتها وفق الخطة، مع تجربة ببيانات تجريبية قبل الانتقال.</span></div>' +
        '</div></div>' +
      '</div>';
    return Promise.resolve();
  }

  // ───────────────────────── التوجيه والتشغيل ─────────────────────────
  function pageResolve(module) {
    return PAGES[module] || CORE_PAGES[module] || CORE_PAGES.__roadmap;
  }

  function bindShell() {
    $('#menuToggle').addEventListener('click', function () {
      if (window.innerWidth < 900) {
        document.body.classList.toggle('nav-open');
      } else {
        $('#app').classList.toggle('collapsed');
      }
    });
    $('#themeBtn').addEventListener('click', toggleTheme);
    $('#sbBackdrop').addEventListener('click', function () { document.body.classList.remove('nav-open'); });
    $('#notifBtn').addEventListener('click', function () {
      var alerts = (App.boot && App.boot.notifications) || [];
      openModal({
        title: 'الإشعارات والتنبيهات',
        body: alerts.length ? alerts.map(function (alert) {
          return '<div class="alert ' + esc(alert.level) + '" style="margin-bottom:8px"><span class="ico">' +
            (alert.level === 'danger' ? '⛔' : alert.level === 'warning' ? '⚠️' : 'ℹ️') + '</span>' +
            '<div><strong>' + esc(alert.title) + '</strong><div class="small">' + esc(alert.body) + '</div></div></div>';
        }).join('') : '<div class="empty"><span class="ico">🎉</span>لا توجد تنبيهات — كل شيء واضح</div>'
      });
    });
    $('#userBtn').addEventListener('click', function () {
      var user = (App.boot && App.boot.user) || {};
      openModal({
        title: 'حسابك',
        body: '<div class="stat-line"><span>الاسم</span><strong>' + esc(user.name) + '</strong></div>' +
              '<div class="stat-line"><span>اسم الدخول</span><strong>' + esc(user.username) + '</strong></div>' +
              '<div class="stat-line"><span>الدور</span><strong>' + esc(user.roleLabel || user.role) + '</strong></div>' +
              '<div class="form-section"><h4>🔑 تغيير كلمة المرور</h4>' +
              '<div class="field"><label>كلمة المرور الحالية</label><input type="password" id="cpCurrent"></div>' +
              '<div class="field"><label>كلمة المرور الجديدة</label><input type="password" id="cpNew"></div></div>' +
              '<div class="alert danger hidden" id="cpError"></div>',
        footer: '<button class="btn" data-close>إغلاق</button>' +
                '<button class="btn btn-danger" id="logoutBtn" title="تسجيل الخروج">🚪 خروج</button>' +
                '<button class="btn btn-primary" id="cpSave">حفظ كلمة المرور</button>'
      });
      $('#logoutBtn').addEventListener('click', function () {
        api('/auth/logout', { method: 'POST', body: {} }).catch(function () {}).then(function () {
          clearSession();
          closeModal();
          showAuth();
        });
      });
      $('#cpSave').addEventListener('click', function () {
        api('/auth/change-password', { method: 'POST', body: {
          currentPassword: $('#cpCurrent').value, newPassword: $('#cpNew').value
        } }).then(function (result) {
          toast(result.message || 'تم التحديث');
          closeModal();
        }).catch(function (err) {
          var box = $('#cpError');
          box.textContent = err.message;
          box.classList.remove('hidden');
        });
      });
    });
    window.addEventListener('hashchange', renderRoute);
  }

  function startApp() {
    return loadBoot().then(function () {
      renderShell();
      if (!location.hash) location.hash = '#/dashboard';
      renderRoute();
      $('#boot').classList.add('hidden');
    }).catch(function (err) {
      if (err && err.status === 401) { clearSession(); showAuth(); return; }
      $('#boot').innerHTML = '<div class="boot-inner"><div class="boot-logo">!</div><strong>تعذر تحميل النظام</strong>' +
        '<div class="small" style="margin-top:6px">' + esc(err.message || '') + '</div>' +
        '<button class="btn btn-primary" style="margin-top:14px" onclick="location.reload()">إعادة المحاولة</button></div>';
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    applyTheme(localStorage.getItem(THEME_KEY) || 'auto');
    bindAuth();
    bindShell();
    if (App.token) {
      startApp();
    } else {
      showAuth();
    }
  });
})();

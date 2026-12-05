/* المواصلات والأنشطة والمخازن */
(function () {
  'use strict';
  var SP = window.SP;

  var studentsCache = null;
  function withStudents(callback) {
    if (studentsCache) { callback(studentsCache); return; }
    SP.api('/students').then(function (result) {
      studentsCache = result.data || [];
      callback(studentsCache);
    }).catch(function (err) { SP.toast(err.message, 'error'); });
  }

  function opsPage(view, module) {
    var tabs = [
      ['transport', '🚌 المواصلات', transportTab],
      ['activities', '🎨 الأنشطة', activitiesTab],
      ['stores', '📦 المخازن', storesTab]
    ];
    var initial = module === 'activities' ? 'activities' : module === 'stores' ? 'stores' : 'transport';
    view.innerHTML = '<div class="tabs" id="opTabs">' + tabs.map(function (tab) {
      return '<button class="tab' + (tab[0] === initial ? ' active' : '') + '" data-tab="' + tab[0] + '">' + tab[1] + '</button>';
    }).join('') + '</div><div class="tab-pane" id="opPane"></div>';
    var pane = document.getElementById('opPane');
    var map = {};
    tabs.forEach(function (tab) { map[tab[0]] = tab[2]; });
    function show(name) {
      Array.prototype.forEach.call(document.querySelectorAll('#opTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
      pane.innerHTML = '';
      pane.appendChild(map[name]());
    }
    Array.prototype.forEach.call(document.querySelectorAll('#opTabs .tab'), function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show(initial);
    return Promise.resolve();
  }

  function transportTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';

    var routesCard = document.createElement('div');
    routesCard.innerHTML = '<div class="card"><div class="card-head"><h3>🚌 خطوط السير</h3><div class="spacer"></div>' +
      (SP.can('transport', 'add') ? '<button class="btn btn-primary btn-sm" id="rtAdd" title="إضافة خط">＋ خط</button>' : '') +
      '</div><div id="rtBody" class="card-pad"></div></div>';
    wrap.appendChild(routesCard);

    var subsCard = document.createElement('div');
    subsCard.innerHTML = '<div class="card"><div class="card-head"><h3>🎫 اشتراكات الطلاب</h3><div class="spacer"></div>' +
      (SP.can('transport', 'add') ? '<button class="btn btn-sm btn-soft" id="tsAdd" title="اشتراك جديد">＋ اشتراك</button>' : '') +
      '<button class="btn btn-sm" id="tsPrint" title="طباعة المشتركين">🖨️</button></div><div id="tsBody" class="card-pad"></div></div>';
    wrap.appendChild(subsCard);

    var routes = [];
    var subscriptions = [];

    function load() {
      SP.api('/transport/overview').then(function (result) {
        var data = result.data || {};
        routes = data.routes || [];
        subscriptions = data.subscriptions || [];
        routesCard.querySelector('#rtBody').innerHTML = SP.tableHtml([
          { label: 'الخط', get: function (row) { return row.name; } },
          { label: 'السائق', get: function (row) { return row.driver || '—'; } },
          { label: 'المركبة', get: function (row) { return row.vehicle || '—'; } },
          { label: 'المشتركون', get: function (row) { return row.subscribers + ' / ' + row.capacity; }, cls: 'num' },
          { label: 'الرسم', get: function (row) { return SP.fmtMoney(row.fee); }, cls: 'num' },
          { label: 'الإيراد', get: function (row) { return SP.fmtMoney(row.revenue); }, cls: 'num' }
        ], routes, {
          empty: 'لا توجد خطوط سير',
          actions: function (row) {
            return (SP.can('transport', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '') +
              (SP.can('transport', 'delete') ? SP.actionButton('🗑️', 'حذف', 'delete', row) : '');
          }
        });
        subsCard.querySelector('#tsBody').innerHTML = SP.tableHtml([
          { label: 'الطالب', get: function (row) { return row.studentName; } },
          { label: 'الخط', get: function (row) { return row.routeName; } },
          { label: 'الاشتراك', get: function (row) {
            return ({ daily: 'يومي', monthly: 'شهري', yearly: 'سنوي' })[row.type] || row.type;
          } },
          { label: 'الاتجاه', get: function (row) {
            return ({ both: 'ذهاب وإياب', go: 'ذهاب', return: 'إياب' })[row.direction] || row.direction;
          } },
          { label: 'الرسم', get: function (row) { return SP.fmtMoney(row.fee); }, cls: 'num' },
          { label: 'الحالة', raw: true, get: function (row) {
            return '<span class="badge ' + (row.status === 'cancelled' ? 'danger' : 'success') + '">' +
              (row.status === 'cancelled' ? 'ملغى' : 'نشط') + '</span>';
          } }
        ], subscriptions, {
          empty: 'لا توجد اشتراكات',
          actions: function (row) {
            return row.status !== 'cancelled' && SP.can('transport', 'edit')
              ? SP.actionButton('🚫', 'إلغاء الاشتراك', 'cancel', row) : '';
          }
        });
        Array.prototype.forEach.call(routesCard.querySelectorAll('[data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = routes.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'edit') return editRoute(row);
            SP.confirmBox('حذف خط', 'سيتم حذف الخط «' + row.name + '».', function () {
              SP.api('/collections/routes/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function () { SP.toast('تم الحذف'); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
        Array.prototype.forEach.call(subsCard.querySelectorAll('[data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = subscriptions.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            SP.confirmBox('إلغاء اشتراك', 'سيتم إلغاء اشتراك «' + row.studentName + '».', function () {
              SP.api('/transport/subscriptions/' + row.id + '/cancel', { method: 'POST', body: {} })
                .then(function (result) { SP.toast(result.message); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            });
          });
        });
      });
    }

    function routeFields(row) {
      row = row || {};
      return [
        { key: 'name', label: 'اسم الخط', type: 'text', required: true, col: 2, value: row.name },
        { key: 'driver', label: 'السائق', type: 'text', value: row.driver },
        { key: 'driverPhone', label: 'هاتف السائق', type: 'text', value: row.driverPhone },
        { key: 'vehicle', label: 'المركبة', type: 'text', value: row.vehicle },
        { key: 'capacity', label: 'السعة', type: 'number', defaultValue: 30, value: row.capacity },
        { key: 'fee', label: 'الرسم الشهري', type: 'number', defaultValue: 0, value: row.fee },
        { key: 'stops', label: 'المحطات (مفصولة بفاصلة)', type: 'text', col: 2,
          value: (row.stops || []).join(', ') }
      ];
    }

    function editRoute(row) {
      SP.openForm({
        title: row && row.id ? 'تعديل خط السير' : 'إضافة خط سير',
        fields: routeFields(row),
        onSubmit: function (values) {
          values.stops = String(values.stops || '').split(',').map(function (stop) { return stop.trim(); }).filter(Boolean);
          if (row && row.id) values.id = row.id;
          return SP.api('/collections/routes', { method: 'POST', body: values })
            .then(function () { SP.toast('تم الحفظ'); load(); });
        }
      });
    }

    routesCard.querySelector('#rtAdd').addEventListener('click', function () { editRoute(null); });

    subsCard.querySelector('#tsAdd').addEventListener('click', function () {
      withStudents(function (students) {
        SP.openForm({
          title: 'اشتراك مواصلات',
          fields: [
            { key: 'studentId', label: 'الطالب', type: 'select', required: true, col: 2,
              options: students.map(function (row) { return { value: row.id, label: row.name + ' — ' + (row.code || '') }; }) },
            { key: 'routeId', label: 'الخط', type: 'select', required: true,
              options: routes.map(function (row) { return { value: row.id, label: row.name + ' (' + SP.fmtMoney(row.fee) + ')' }; }) },
            { key: 'type', label: 'نوع الاشتراك', type: 'select', defaultValue: 'monthly', options: [
              { value: 'daily', label: 'يومي' }, { value: 'monthly', label: 'شهري' }, { value: 'yearly', label: 'سنوي' }
            ] },
            { key: 'direction', label: 'الاتجاه', type: 'select', defaultValue: 'both', options: [
              { value: 'both', label: 'ذهاب وإياب' }, { value: 'go', label: 'ذهاب فقط' }, { value: 'return', label: 'إياب فقط' }
            ] },
            { key: 'from', label: 'من تاريخ', type: 'date', defaultValue: SP.todayIso() },
            { key: 'to', label: 'إلى تاريخ', type: 'date' }
          ],
          onSubmit: function (values) {
            return SP.api('/transport/subscribe', { method: 'POST', body: values })
              .then(function (result) { SP.toast(result.message); load(); });
          }
        });
      });
    });

    subsCard.querySelector('#tsPrint').addEventListener('click', function () {
      SP.printHtml('مشتركو المواصلات', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>مشتركو المواصلات</h2>' +
        '<table><thead><tr><th>الطالب</th><th>الخط</th><th>النوع</th><th>الرسم</th></tr></thead><tbody>' +
        subscriptions.filter(function (row) { return row.status !== 'cancelled'; }).map(function (row) {
          return '<tr><td>' + SP.esc(row.studentName) + '</td><td>' + SP.esc(row.routeName) + '</td><td>' +
            SP.esc(row.type) + '</td><td>' + SP.fmtMoney(row.fee) + '</td></tr>';
        }).join('') + '</tbody></table>');
    });

    load();
    return wrap;
  }

  function activitiesTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.innerHTML = '<div class="card"><div class="card-head"><h3>🎨 الأنشطة</h3><div class="spacer"></div>' +
      (SP.can('activities', 'add') ? '<button class="btn btn-primary btn-sm" id="acAdd" title="إضافة نشاط">＋ نشاط</button>' : '') +
      '</div><div id="acBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>🎫 اشتراكات الأنشطة</h3><div class="spacer"></div>' +
      (SP.can('activities', 'add') ? '<button class="btn btn-sm btn-soft" id="asAdd" title="اشتراك طالب">＋ اشتراك</button>' : '') +
      '</div><div id="asBody" class="card-pad"></div></div>';
    var activities = [];
    var subscriptions = [];

    function load() {
      SP.api('/activities/overview').then(function (result) {
        var data = result.data || {};
        activities = data.activities || [];
        subscriptions = data.subscriptions || [];
        wrap.querySelector('#acBody').innerHTML = SP.tableHtml([
          { label: 'النشاط', get: function (row) { return row.name; } },
          { label: 'النوع', get: function (row) { return row.type || '—'; } },
          { label: 'الموعد', get: function (row) { return row.schedule || '—'; } },
          { label: 'المشتركون', get: function (row) { return row.subscribers + ' / ' + row.capacity; }, cls: 'num' },
          { label: 'الرسم', get: function (row) { return SP.fmtMoney(row.fee); }, cls: 'num' }
        ], activities, {
          empty: 'لا توجد أنشطة',
          actions: function (row) {
            return (SP.can('activities', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '') +
              (SP.can('activities', 'delete') ? SP.actionButton('🗑️', 'حذف', 'delete', row) : '');
          }
        });
        wrap.querySelector('#asBody').innerHTML = SP.tableHtml([
          { label: 'الطالب', get: function (row) { return row.studentName; } },
          { label: 'النشاط', get: function (row) { return row.activityName; } },
          { label: 'الرسم', get: function (row) { return SP.fmtMoney(row.fee); }, cls: 'num' },
          { label: 'المدفوع', get: function (row) { return SP.fmtMoney(row.paid); }, cls: 'num' }
        ], subscriptions, { empty: 'لا توجد اشتراكات' });

        Array.prototype.forEach.call(wrap.querySelectorAll('#acBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = activities.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'edit') return editActivity(row);
            SP.confirmBox('حذف نشاط', 'سيتم حذف «' + row.name + '».', function () {
              SP.api('/collections/activities/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function () { SP.toast('تم الحذف'); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
      });
    }

    function editActivity(row) {
      row = row || {};
      SP.openForm({
        title: row.id ? 'تعديل النشاط' : 'إضافة نشاط',
        fields: [
          { key: 'name', label: 'اسم النشاط', type: 'text', required: true, col: 2, value: row.name },
          { key: 'type', label: 'النوع', type: 'text', value: row.type },
          { key: 'schedule', label: 'الموعد', type: 'text', value: row.schedule, placeholder: 'الأحد 10:00' },
          { key: 'capacity', label: 'الطاقة', type: 'number', defaultValue: 30, value: row.capacity },
          { key: 'fee', label: 'الرسم', type: 'number', defaultValue: 0, value: row.fee },
          { key: 'supervisor', label: 'المشرف', type: 'text', value: row.supervisor }
        ],
        onSubmit: function (values) {
          if (row.id) values.id = row.id;
          return SP.api('/collections/activities', { method: 'POST', body: values })
            .then(function () { SP.toast('تم الحفظ'); load(); });
        }
      });
    }

    wrap.querySelector('#acAdd').addEventListener('click', function () { editActivity(null); });
    wrap.querySelector('#asAdd').addEventListener('click', function () {
      withStudents(function (students) {
        SP.openForm({
          title: 'اشتراك في نشاط',
          fields: [
            { key: 'studentId', label: 'الطالب', type: 'select', required: true, col: 2,
              options: students.map(function (row) { return { value: row.id, label: row.name + ' — ' + (row.code || '') }; }) },
            { key: 'activityId', label: 'النشاط', type: 'select', required: true,
              options: activities.map(function (row) { return { value: row.id, label: row.name + ' (' + SP.fmtMoney(row.fee) + ')' }; }) },
            { key: 'paid', label: 'المبلغ المدفوع', type: 'number', defaultValue: 0 }
          ],
          onSubmit: function (values) {
            return SP.api('/activities/subscribe', { method: 'POST', body: values })
              .then(function (result) { SP.toast(result.message); load(); });
          }
        });
      });
    });
    load();
    return wrap;
  }

  function storesTab() {
    var wrap = document.createElement('div');
    wrap.className = 'grid';
    wrap.style.gap = '16px';
    wrap.innerHTML = '<div class="card"><div class="card-head"><h3>📦 أرصدة المخزون</h3><div class="spacer"></div>' +
      (SP.can('stores', 'add') ? '<button class="btn btn-primary btn-sm" id="itAdd" title="إضافة صنف">＋ صنف</button>' : '') +
      (SP.can('stores', 'add') ? '<button class="btn btn-sm btn-soft" id="mvAdd" title="حركة مخزن">🔁 حركة</button>' : '') +
      '<button class="btn btn-sm" id="stPrint" title="طباعة الأرصدة">🖨️</button>' +
      '</div><div id="stBody" class="card-pad"></div></div>' +
      '<div class="card"><div class="card-head"><h3>🧾 حركات المخزن</h3></div><div id="mvBody" class="card-pad"></div></div>';
    var items = [];
    var totals = {};

    function load() {
      SP.api('/stores/stock').then(function (result) {
        items = result.data || [];
        totals = result.totals || {};
        wrap.querySelector('#stBody').innerHTML = SP.tableHtml([
          { label: 'الكود', get: function (row) { return row.code; } },
          { label: 'الصنف', get: function (row) { return row.name; } },
          { label: 'التصنيف', get: function (row) { return row.category || '—'; } },
          { label: 'الرصيد', get: function (row) { return row.qty + ' ' + (row.unit || ''); }, cls: 'num' },
          { label: 'الحد الأدنى', get: function (row) { return row.minQty; }, cls: 'num' },
          { label: 'القيمة', get: function (row) { return SP.fmtMoney(row.value); }, cls: 'num' },
          { label: 'الحالة', raw: true, get: function (row) {
            return row.status === 'low'
              ? '<span class="badge danger">بحاجة توريد</span>'
              : '<span class="badge success">جيد</span>';
          } }
        ], items, {
          empty: 'لا توجد أصناف — أضف المنهج والزي والقرطاسية',
          actions: function (row) {
            return (SP.can('stores', 'edit') ? SP.actionButton('✏️', 'تعديل', 'edit', row) : '') +
              (SP.can('stores', 'delete') ? SP.actionButton('🗑️', 'حذف', 'delete', row) : '');
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#stBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = items.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            if (button.getAttribute('data-act') === 'edit') return editItem(row);
            SP.confirmBox('حذف صنف', 'سيتم حذف «' + row.name + '».', function () {
              SP.api('/collections/items/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function () { SP.toast('تم الحذف'); load(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
      });
      SP.api('/stores/moves').then(function (result) {
        var rows = (result.data || []).slice(0, 40);
        wrap.querySelector('#mvBody').innerHTML = SP.tableHtml([
          { label: 'التاريخ', get: function (row) { return row.date; } },
          { label: 'الصنف', get: function (row) { return row.itemName; } },
          { label: 'النوع', raw: true, get: function (row) {
            return row.type === 'in' ? '<span class="badge success">توريد</span>' : '<span class="badge warning">صرف</span>';
          } },
          { label: 'الكمية', get: function (row) { return row.qty; }, cls: 'num' },
          { label: 'المخزن', get: function (row) { return row.warehouseName; } },
          { label: 'ملاحظة', get: function (row) { return row.note || '—'; } }
        ], rows, { empty: 'لا توجد حركات مخزن' });
      });
    }

    function itemFields(row) {
      row = row || {};
      return [
        { key: 'name', label: 'اسم الصنف', type: 'text', required: true, col: 2, value: row.name },
        { key: 'categoryId', label: 'التصنيف', type: 'select', value: row.categoryId,
          options: (SP.boot.itemCategories || []).map(function (row2) { return { value: row2.id, label: row2.name }; }) },
        { key: 'unitId', label: 'الوحدة', type: 'select', value: row.unitId,
          options: (SP.boot.units || []).map(function (row2) { return { value: row2.id, label: row2.name }; }) },
        { key: 'cost', label: 'سعر التكلفة', type: 'number', defaultValue: 0, value: row.cost },
        { key: 'price', label: 'سعر البيع', type: 'number', defaultValue: 0, value: row.price },
        { key: 'minQty', label: 'الحد الأدنى', type: 'number', defaultValue: 0, value: row.minQty }
      ];
    }

    function editItem(row) {
      var raw = row && row.id
        ? (SP.boot.items || []).find(function (item) { return item.id === row.id; }) || row
        : null;
      SP.openForm({
        title: row && row.id ? 'تعديل الصنف' : 'إضافة صنف',
        fields: itemFields(raw),
        onSubmit: function (values) {
          if (row && row.id) values.id = row.id;
          return SP.api('/collections/items', { method: 'POST', body: values })
            .then(function () { SP.toast('تم الحفظ'); load(); });
        }
      });
    }

    wrap.querySelector('#itAdd').addEventListener('click', function () { editItem(null); });
    wrap.querySelector('#mvAdd').addEventListener('click', function () {
      if (!items.length) { SP.toast('أضف صنفاً أولاً', 'warning'); return; }
      SP.openForm({
        title: 'حركة مخزن',
        fields: [
          { key: 'itemId', label: 'الصنف', type: 'select', required: true, col: 2,
            options: items.map(function (row) { return { value: row.id, label: row.name + ' — الرصيد ' + row.qty }; }) },
          { key: 'warehouseId', label: 'المخزن', type: 'select', defaultValue: 'w_1',
            options: (SP.boot.warehouses || []).map(function (row) { return { value: row.id, label: row.name }; }) },
          { key: 'type', label: 'نوع الحركة', type: 'select', defaultValue: 'in', options: [
            { value: 'in', label: 'توريد' }, { value: 'out', label: 'صرف' }, { value: 'adjust', label: 'جرد (تعيين الرصيد)' }
          ] },
          { key: 'qty', label: 'الكمية', type: 'number', required: true },
          { key: 'note', label: 'ملاحظة', type: 'text', col: 2 }
        ],
        onSubmit: function (values) {
          return SP.api('/stores/move', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); load(); });
        }
      });
    });
    wrap.querySelector('#stPrint').addEventListener('click', function () {
      SP.printHtml('أرصدة المخزون', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>أرصدة المخزون</h2>' +
        '<table><thead><tr><th>الكود</th><th>الصنف</th><th>الرصيد</th><th>القيمة</th></tr></thead><tbody>' +
        items.map(function (row) {
          return '<tr><td>' + SP.esc(row.code) + '</td><td>' + SP.esc(row.name) + '</td><td>' + row.qty +
            '</td><td>' + SP.fmtMoney(row.value) + '</td></tr>';
        }).join('') + '</tbody></table><div class="totals">قيمة المخزون: ' + SP.fmtMoney(totals.value) + '</div>');
    });
    load();
    return wrap;
  }

  SP.register('transport', function (view, module) { return opsPage(view, 'transport'); });
  SP.register('activities', function (view, module) { return opsPage(view, 'activities'); });
  SP.register('stores', function (view, module) { return opsPage(view, 'stores'); });
})();

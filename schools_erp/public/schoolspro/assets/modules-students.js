/* شؤون الطلاب — القائمة والملف والنقل والاستيراد والحضور */
(function () {
  'use strict';
  var SP = window.SP;

  function sectionLabel(section) {
    if (!section) return '';
    return (SP.labelOf(SP.boot.grades, section.gradeId) || '') + ' - ' + (section.name || '');
  }

  function sectionOptions() {
    return (SP.boot.sections || []).map(function (section) {
      return { value: section.id, label: sectionLabel(section) };
    });
  }

  function gradeOptions() {
    return (SP.boot.grades || []).map(function (grade) {
      return { value: grade.id, label: grade.name };
    });
  }

  var studentFields = function (row) {
    row = row || {};
    return [
      { key: 'name', label: 'اسم الطالب', type: 'text', required: true, value: row.name },
      { key: 'nameEn', label: 'الاسم بالإنجليزية', type: 'text', value: row.nameEn },
      { key: 'gender', label: 'الجنس', type: 'select', options: [
        { value: 'male', label: 'ذكر' }, { value: 'female', label: 'أنثى' }
      ], value: row.gender || 'male' },
      { key: 'dob', label: 'تاريخ الميلاد', type: 'date', value: row.dob },
      { key: 'nationalId', label: 'الرقم الوطني', type: 'text', value: row.nationalId },
      { key: 'phone', label: 'هاتف الطالب', type: 'text', value: row.phone },
      { key: 'sectionId', label: 'الشعبة', type: 'select', options: sectionOptions(), value: row.sectionId },
      { key: 'enrollDate', label: 'تاريخ التسجيل', type: 'date', value: row.enrollDate || SP.todayIso() },
      { key: 'guardianName', label: 'ولي الأمر', type: 'text', value: row.guardianName },
      { key: 'guardianPhone', label: 'هاتف ولي الأمر', type: 'text', value: row.guardianPhone },
      { key: 'address', label: 'العنوان', type: 'text', col: 2, value: row.address },
      { key: 'notes', label: 'ملاحظات', type: 'textarea', col: 2, value: row.notes }
    ];
  };

  var STATUS_LABELS = { active: 'نشط', inactive: 'موقوف', withdrawn: 'منسحب', graduated: 'متخرج' };

  function studentsPage(view) {
    view.innerHTML =
      '<div class="tabs" id="stTabs">' +
        '<button class="tab active" data-tab="list" title="قائمة الطلاب">🎓 الطلاب</button>' +
        '<button class="tab" data-tab="attendance" title="الحضور والغياب">🗓️ الحضور اليومي</button>' +
      '</div><div class="tab-pane" id="stPane"></div>';
    var pane = document.getElementById('stPane');
    var tabs = { list: studentsList, attendance: attendanceTab };
    function show(name) {
      Array.prototype.forEach.call(document.querySelectorAll('#stTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
      pane.innerHTML = '';
      pane.appendChild(tabs[name]());
    }
    Array.prototype.forEach.call(document.querySelectorAll('#stTabs .tab'), function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show('list');
    return Promise.resolve();
  }

  // ───────── قائمة الطلاب ─────────
  function studentsList() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="grid grid-auto" id="stKpis" style="margin-bottom:14px"></div>' +
      '<div class="card">' +
        '<div class="toolbar">' +
          '<div class="search-box"><span class="ico">🔎</span><input id="stSearch" placeholder="بحث بالاسم أو الرقم أو ولي الأمر"></div>' +
          '<select id="stGrade" class="ss-trigger" style="min-width:150px"></select>' +
          '<select id="stSection" class="ss-trigger" style="min-width:170px"></select>' +
          '<select id="stStatus" class="ss-trigger" style="min-width:120px">' +
            '<option value="">كل الحالات</option><option value="active">نشط</option>' +
            '<option value="inactive">موقوف</option><option value="withdrawn">منسحب</option>' +
          '</select>' +
          '<div class="grow"></div>' +
          (SP.can('students', 'add') ? '<button class="btn btn-primary btn-sm" id="stAdd" title="إضافة طالب">＋ طالب</button>' : '') +
          (SP.can('students', 'add') ? '<button class="btn btn-sm" id="stImport" title="استيراد من ملف">⬆️ استيراد</button>' : '') +
          '<button class="btn btn-sm" id="stPrint" title="طباعة الكشف">🖨️ طباعة</button>' +
        '</div>' +
        '<div id="stBody" class="card-pad" style="padding-top:12px"><div class="muted">جارٍ التحميل…</div></div>' +
      '</div>';
    var rows = [];

    var gradeSelect = wrap.querySelector('#stGrade');
    gradeSelect.innerHTML = '<option value="">كل الصفوف</option>' + gradeOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    var sectionSelect = wrap.querySelector('#stSection');
    function refreshSections() {
      var gradeId = gradeSelect.value;
      var list = (SP.boot.sections || []).filter(function (section) {
        return !gradeId || section.gradeId === gradeId;
      });
      sectionSelect.innerHTML = '<option value="">كل الشعب</option>' + list.map(function (section) {
        return '<option value="' + SP.esc(section.id) + '">' + SP.esc(sectionLabel(section)) + '</option>';
      }).join('');
    }
    refreshSections();

    function drawKpis() {
      var total = rows.length;
      var active = rows.filter(function (row) { return row.status === 'active'; }).length;
      var due = rows.reduce(function (sum, row) { return sum + (row.balance ? row.balance.due : 0); }, 0);
      var guardians = {};
      rows.forEach(function (row) { if (row.guardianPhone) guardians[row.guardianPhone] = 1; });
      wrap.querySelector('#stKpis').innerHTML =
        SP.kpi({ label: 'الطلاب', value: SP.fmtNum(total), icon: '🎓' }) +
        SP.kpi({ label: 'النشطون', value: SP.fmtNum(active), icon: '✅', kind: 'success' }) +
        SP.kpi({ label: 'أولياء الأمور', value: SP.fmtNum(Object.keys(guardians).length), icon: '👨‍👩‍👦' }) +
        SP.kpi({ label: 'متأخرات الرسوم', value: SP.fmtMoney(due), icon: '⏳', kind: due > 0 ? 'warn' : '' });
    }

    function draw() {
      drawKpis();
      var body = wrap.querySelector('#stBody');
      body.innerHTML = SP.tableHtml([
        { label: 'الرقم', get: function (row) { return row.code; } },
        { label: 'الطالب', get: function (row) { return row.name; } },
        { label: 'الصف / الشعبة', get: function (row) { return (row.gradeName || '') + ' - ' + (row.sectionName || ''); } },
        { label: 'ولي الأمر', get: function (row) { return row.guardianName || '—'; } },
        { label: 'الهاتف', get: function (row) { return row.guardianPhone || '—'; } },
        { label: 'الحالة', raw: true, get: function (row) {
          var kind = row.status === 'active' ? 'success' : row.status === 'inactive' ? 'danger' : 'warning';
          return '<span class="badge ' + kind + '">' + SP.esc(STATUS_LABELS[row.status] || row.status) + '</span>';
        } },
        { label: 'المتبقي', get: function (row) { return SP.fmtMoney(row.balance ? row.balance.due : 0); }, cls: 'num' }
      ], rows, {
        empty: 'لا يوجد طلاب مطابقون — أضف طالباً أو استورد ملفاً',
        actions: function (row) {
          var html = SP.actionButton('👁️', 'ملف الطالب', 'profile', row);
          if (SP.can('students', 'edit')) html += SP.actionButton('🔁', 'نقل بين الشعب', 'transfer', row);
          if (SP.can('students', 'edit')) html += SP.actionButton('🔁️', 'تغيير الحالة', 'status', row);
          if (SP.can('students', 'edit')) html += SP.actionButton('✏️', 'تعديل', 'edit', row);
          if (SP.can('students', 'delete')) html += SP.actionButton('🗑️', 'حذف', 'delete', row);
          return html;
        }
      });
      Array.prototype.forEach.call(body.querySelectorAll('[data-act]'), function (button) {
        button.addEventListener('click', function () {
          var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
          if (!row) return;
          var act = button.getAttribute('data-act');
          if (act === 'profile') return profile(row);
          if (act === 'edit') return editStudent(row);
          if (act === 'transfer') return transfer(row);
          if (act === 'status') return changeStatus(row);
          if (act === 'delete') return removeStudent(row);
        });
      });
    }

    function load() {
      var params = ['search=' + encodeURIComponent(wrap.querySelector('#stSearch').value.trim())];
      if (gradeSelect.value) params.push('gradeId=' + gradeSelect.value);
      if (sectionSelect.value) params.push('sectionId=' + sectionSelect.value);
      if (wrap.querySelector('#stStatus').value) params.push('status=' + wrap.querySelector('#stStatus').value);
      return SP.api('/students?' + params.join('&')).then(function (result) {
        rows = (result && result.data) || [];
        draw();
      }).catch(function (err) {
        wrap.querySelector('#stBody').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>';
      });
    }

    function editStudent(row) {
      SP.openForm({
        title: 'تعديل بيانات الطالب', size: 'md', fields: studentFields(row),
        onSubmit: function (values) {
          values.id = row.id;
          values.guardianId = row.guardianId;
          return SP.api('/collections/students', { method: 'POST', body: values })
            .then(function () { SP.toast('تم تحديث الطالب'); return load(); });
        }
      });
    }

    function transfer(row) {
      SP.openForm({
        title: 'نقل الطالب — ' + row.name,
        fields: [
          { key: 'sectionId', label: 'الشعبة الجديدة', type: 'select', required: true, options: sectionOptions(), value: row.sectionId },
          { key: 'note', label: 'سبب النقل', type: 'text', col: 2 }
        ],
        onSubmit: function (values) {
          return SP.api('/students/' + row.id + '/transfer', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); return load(); });
        }
      });
    }

    function changeStatus(row) {
      SP.openForm({
        title: 'حالة الطالب — ' + row.name,
        fields: [
          { key: 'status', label: 'الحالة', type: 'select', required: true, value: row.status, options: [
            { value: 'active', label: 'نشط' }, { value: 'inactive', label: 'موقوف' },
            { value: 'withdrawn', label: 'منسحب' }, { value: 'graduated', label: 'متخرج' }
          ] },
          { key: 'note', label: 'ملاحظة', type: 'text', col: 2 }
        ],
        onSubmit: function (values) {
          return SP.api('/students/' + row.id + '/status', { method: 'POST', body: values })
            .then(function (result) { SP.toast(result.message); return load(); });
        }
      });
    }

    function removeStudent(row) {
      SP.confirmBox('حذف طالب', 'سيتم حذف «' + row.name + '» نهائياً مع فواتيره؟', function () {
        SP.api('/collections/students/' + row.id + '/delete', { method: 'POST', body: {} })
          .then(function () { SP.toast('تم الحذف'); return load(); })
          .catch(function (err) { SP.toast(err.message, 'error'); });
      }, true);
    }

    function profile(row) {
      SP.api('/students/' + row.id).then(function (result) {
        var data = result.data || {};
        var balance = data.balance || {};
        var attendance = data.attendance || {};
        var invoices = data.invoices || [];
        var html =
          '<div class="flex gap" style="flex-wrap:wrap;align-items:center;margin-bottom:14px">' +
            '<div class="profile-avatar" style="width:58px;height:58px;font-size:20px">' + SP.esc((data.name || 'ط').slice(0, 1)) + '</div>' +
            '<div class="grow"><h2 style="font-size:18px">' + SP.esc(data.name) + '</h2>' +
            '<div class="muted small">' + SP.esc(data.code) + ' • ' + SP.esc(data.gradeName) + ' - ' + SP.esc(data.sectionName) + '</div></div>' +
            '<span class="badge ' + (data.status === 'active' ? 'success' : 'warning') + '">' + SP.esc(STATUS_LABELS[data.status] || '') + '</span>' +
          '</div>' +
          '<div class="grid grid-3" style="margin-bottom:14px">' +
            SP.kpi({ label: 'المتبقي', value: SP.fmtMoney(balance.due), icon: '💰', kind: balance.due > 0 ? 'warn' : 'success' }) +
            SP.kpi({ label: 'المدفوع', value: SP.fmtMoney(balance.paid), icon: '✅' }) +
            SP.kpi({ label: 'نسبة الحضور', value: (attendance.rate || 0) + '%', icon: '🗓️' }) +
          '</div>' +
          '<div class="info-list">' +
            '<div><span class="muted">ولي الأمر:</span> ' + SP.esc(data.guardianName || '—') + '</div>' +
            '<div><span class="muted">الهاتف:</span> ' + SP.esc(data.guardianPhone || '—') + '</div>' +
            '<div><span class="muted">تاريخ الميلاد:</span> ' + SP.esc(data.dob || '—') + '</div>' +
            '<div><span class="muted">الرقم الوطني:</span> ' + SP.esc(data.nationalId || '—') + '</div>' +
            '<div><span class="muted">العنوان:</span> ' + SP.esc(data.address || '—') + '</div>' +
            '<div><span class="muted">تاريخ التسجيل:</span> ' + SP.esc(data.enrollDate || '—') + '</div>' +
            '<div><span class="muted">الغياب:</span> ' + (attendance.absent || 0) + ' • <span class="muted">التأخير:</span> ' + (attendance.late || 0) + '</div>' +
            '<div><span class="muted">الفواتير:</span> ' + invoices.length + '</div>' +
          '</div>' +
          (invoices.length ? '<div class="form-section"><h4>📄 الفواتير</h4>' + SP.tableHtml([
            { label: 'الفاتورة', get: function (item) { return item.number; } },
            { label: 'التاريخ', get: function (item) { return item.date; } },
            { label: 'الإجمالي', get: function (item) { return SP.fmtMoney(item.total); } },
            { label: 'المدفوع', get: function (item) { return SP.fmtMoney(item.paid); } },
            { label: 'المتبقي', get: function (item) { return SP.fmtMoney(item.due); } }
          ], invoices) + '</div>' : '');
        SP.openModal({
          title: 'ملف الطالب', size: 'md', body: html,
          footer: '<button class="btn" data-close>إغلاق</button>' +
            '<button class="btn btn-soft" id="cardArchive" title="أرشيف الطالب">🗂️ الأرشيف</button>' +
            '<button class="btn btn-soft" id="cardPrint" title="طباعة بطاقة الطالب">🖨️ بطاقة الطالب</button>'
        });
        document.getElementById('cardArchive').addEventListener('click', function () {
          sessionStorage.setItem('sp_archive_entity', JSON.stringify({ type: 'student', id: data.id, name: data.name }));
          SP.closeModal();
          SP.navigate('archive');
        });
        document.getElementById('cardPrint').addEventListener('click', function () {
          SP.printHtml('بطاقة الطالب', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
            '<h2>بطاقة طالب</h2><table><tr><th>الاسم</th><td>' + SP.esc(data.name) + '</td></tr>' +
            '<tr><th>الرقم</th><td>' + SP.esc(data.code) + '</td></tr>' +
            '<tr><th>الصف</th><td>' + SP.esc(data.gradeName) + ' - ' + SP.esc(data.sectionName) + '</td></tr>' +
            '<tr><th>ولي الأمر</th><td>' + SP.esc(data.guardianName) + '</td></tr>' +
            '<tr><th>الهاتف</th><td>' + SP.esc(data.guardianPhone) + '</td></tr></table>');
        });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    function doPrint() {
      SP.printHtml('بيان الطلاب', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>بيان الطلاب (' + rows.length + ')</h2>' +
        '<table><thead><tr><th>#</th><th>الرقم</th><th>الطالب</th><th>الصف/الشعبة</th><th>ولي الأمر</th><th>الهاتف</th><th>المتبقي</th></tr></thead><tbody>' +
        rows.map(function (row, index) {
          return '<tr><td>' + (index + 1) + '</td><td>' + SP.esc(row.code) + '</td><td>' + SP.esc(row.name) + '</td><td>' +
            SP.esc(row.gradeName + ' - ' + row.sectionName) + '</td><td>' + SP.esc(row.guardianName) + '</td><td>' +
            SP.esc(row.guardianPhone) + '</td><td>' + SP.fmtMoney(row.balance ? row.balance.due : 0) + '</td></tr>';
        }).join('') + '</tbody></table>');
    }

    wrap.querySelector('#stGrade').addEventListener('change', function () { refreshSections(); load(); });
    wrap.querySelector('#stSection').addEventListener('change', load);
    wrap.querySelector('#stStatus').addEventListener('change', load);
    var searchTimer = null;
    wrap.querySelector('#stSearch').addEventListener('input', function () {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(load, 350);
    });
    wrap.querySelector('#stPrint').addEventListener('click', doPrint);
    var addBtn = wrap.querySelector('#stAdd');
    if (addBtn) {
      addBtn.addEventListener('click', function () {
        SP.openForm({
          title: 'إضافة طالب جديد', size: 'md', fields: studentFields({}),
          onSubmit: function (values) {
            return SP.api('/collections/students', { method: 'POST', body: values })
              .then(function (result) {
                SP.toast('تم تسجيل الطالب ' + (result.data && result.data.code || ''));
                return load();
              });
          }
        });
      });
    }
    var importBtn = wrap.querySelector('#stImport');
    if (importBtn) {
      importBtn.addEventListener('click', function () {
        var body = '<div class="alert info"><span class="ico">ℹ️</span><span>الصق الصفوف بصيغة: الاسم، ولي الأمر، الهاتف، الجنس (ذكر/أنثى) — صف لكل طالب، ويمكن الفصل بفاصلة أو Tab.</span></div>' +
          '<div class="field"><label>الشعبة</label><select id="impSection"><option value="">— بدون —</option>' +
          sectionOptions().map(function (option) { return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>'; }).join('') +
          '</select></div>' +
          '<div class="field"><label>الصفوف</label><textarea id="impRows" style="min-height:160px" placeholder="أحمد علي, محمد علي, 700111222, ذكر"></textarea></div>' +
          '<div class="alert danger hidden" id="impError"></div>';
        SP.openModal({
          title: 'استيراد طلاب', body: body,
          footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="impSave">استيراد</button>'
        });
        document.getElementById('impSave').addEventListener('click', function () {
          var lines = document.getElementById('impRows').value.split(/\n+/).filter(function (line) { return line.trim(); });
          var rowsPayload = lines.map(function (line) {
            var parts = line.split(/[,;\t]/).map(function (part) { return part.trim(); });
            return { name: parts[0] || '', guardianName: parts[1] || '', guardianPhone: parts[2] || '',
                     gender: (parts[3] || '').indexOf('أنث') >= 0 ? 'female' : 'male' };
          });
          SP.api('/students/import', { method: 'POST', body: {
            sectionId: document.getElementById('impSection').value, rows: rowsPayload
          } }).then(function (result) {
            SP.closeModal();
            SP.toast(result.message);
            return load();
          }).catch(function (err) {
            var box = document.getElementById('impError');
            box.textContent = err.message;
            box.classList.remove('hidden');
          });
        });
      });
    }
    load();
    return wrap;
  }

  // ───────── الحضور ─────────
  function attendanceTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="card"><div class="toolbar">' +
        '<div class="field" style="margin:0"><label>التاريخ</label><input type="date" id="attDate" value="' + SP.todayIso() + '"></div>' +
        '<div class="field" style="margin:0;min-width:220px"><label>الشعبة</label><select id="attSection"></select></div>' +
        '<div class="grow"></div>' +
        '<button class="btn btn-sm" id="attAll" title="حضور الجميع">✅ الكل حاضر</button>' +
        '<button class="btn btn-primary btn-sm" id="attSave" title="حفظ الحضور">💾 حفظ</button>' +
      '</div><div id="attBody" class="card-pad" style="padding-top:12px"><div class="muted">اختر الشعبة</div></div></div>';
    var select = wrap.querySelector('#attSection');
    select.innerHTML = '<option value="">— اختر شعبة —</option>' + sectionOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    var students = [];

    function load() {
      if (!select.value) return;
      SP.api('/attendance/sheet?sectionId=' + select.value + '&date=' + wrap.querySelector('#attDate').value)
        .then(function (result) {
          students = (result.data && result.data.students) || [];
          draw();
        }).catch(function (err) { wrap.querySelector('#attBody').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    }

    function draw() {
      if (!students.length) {
        wrap.querySelector('#attBody').innerHTML = '<div class="empty"><span class="ico">🎓</span>لا يوجد طلاب في هذه الشعبة</div>';
        return;
      }
      wrap.querySelector('#attBody').innerHTML = SP.tableHtml([
        { label: 'الرقم', get: function (row) { return row.code; } },
        { label: 'الطالب', get: function (row) { return row.name; } },
        { label: 'الحالة', raw: true, get: function (row) {
          var options = [['present', 'حاضر'], ['absent', 'غائب'], ['late', 'متأخر'], ['excused', 'بعذر']];
          return '<select data-student="' + SP.esc(row.id) + '" class="ss-trigger" style="min-width:110px">' +
            options.map(function (pair) {
              return '<option value="' + pair[0] + '"' + (row.status === pair[0] ? ' selected' : '') + '>' + pair[1] + '</option>';
            }).join('') + '</select>';
        } }
      ], students);
      var summary = { present: 0, absent: 0 };
      students.forEach(function (row) { summary[row.status] = (summary[row.status] || 0) + 1; });
    }

    select.addEventListener('change', load);
    wrap.querySelector('#attDate').addEventListener('change', load);
    wrap.querySelector('#attAll').addEventListener('click', function () {
      Array.prototype.forEach.call(wrap.querySelectorAll('[data-student]'), function (input) { input.value = 'present'; });
      SP.toast('تم تعيين الجميع حاضرين — اضغط حفظ');
    });
    wrap.querySelector('#attSave').addEventListener('click', function () {
      if (!select.value) { SP.toast('اختر الشعبة أولاً', 'warning'); return; }
      var entries = Array.prototype.map.call(wrap.querySelectorAll('[data-student]'), function (input) {
        return { studentId: input.getAttribute('data-student'), status: input.value };
      });
      SP.api('/attendance/bulk', { method: 'POST', body: {
        date: wrap.querySelector('#attDate').value, sectionId: select.value, entries: entries
      } }).then(function (result) { SP.toast(result.message); load(); })
        .catch(function (err) { SP.toast(err.message, 'error'); });
    });
    return wrap;
  }

  SP.register('students', studentsPage);
})();

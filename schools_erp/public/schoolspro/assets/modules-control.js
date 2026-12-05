/* الكنترول والامتحانات والنتائج */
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

  function subjectOptions() {
    return (SP.boot.subjects || []).map(function (subject) {
      return { value: subject.id, label: subject.name };
    });
  }

  function examOptions() {
    return (SP.boot.exams || []).map(function (exam) {
      return { value: exam.id, label: exam.name + ' (' + exam.type + ')' };
    });
  }

  var TYPE_LABELS = { monthly: 'شهري', term: 'فصلي', final: 'نهائي', quiz: 'قصير' };

  function controlPage(view) {
    view.innerHTML =
      '<div class="tabs" id="ctTabs">' +
        '<button class="tab active" data-tab="exams">🗂️ الامتحانات</button>' +
        '<button class="tab" data-tab="schedule">📅 الجدول وأرقام الجلوس</button>' +
        '<button class="tab" data-tab="marks">✏️ إدخال الدرجات</button>' +
        '<button class="tab" data-tab="results">🏆 النتائج والشهادات</button>' +
      '</div><div class="tab-pane" id="ctPane"></div>';
    var pane = document.getElementById('ctPane');
    var tabs = { exams: examsTab, schedule: scheduleTab, marks: marksTab, results: resultsTab };
    function show(name) {
      Array.prototype.forEach.call(document.querySelectorAll('#ctTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
      pane.innerHTML = '';
      pane.appendChild(tabs[name]());
    }
    Array.prototype.forEach.call(document.querySelectorAll('#ctTabs .tab'), function (btn) {
      btn.addEventListener('click', function () { show(btn.getAttribute('data-tab')); });
    });
    show('exams');
    return Promise.resolve();
  }

  function examsTab() {
    var wrap = document.createElement('div');
    wrap.appendChild(SP.crudCard({
      collection: 'exams', module: 'control', title: 'الامتحانات', icon: '🗂️', addLabel: 'امتحان',
      hint: 'أنشئ الامتحان ثم أضف جدوله من التبويب التالي، ثم رصد الدرجات.',
      columns: [
        { label: 'الامتحان', get: function (row) { return row.name; } },
        { label: 'النوع', get: function (row) { return TYPE_LABELS[row.type] || row.type; } },
        { label: 'من', get: function (row) { return row.from || '—'; } },
        { label: 'إلى', get: function (row) { return row.to || '—'; } },
        { label: 'الحالة', raw: true, get: function (row) {
          var map = { draft: ['info', 'مسودة'], open: ['success', 'مفتوح'], closed: ['danger', 'مغلق'] };
          var pair = map[row.status] || map.open;
          return '<span class="badge ' + pair[0] + '">' + pair[1] + '</span>';
        } }
      ],
      fields: [
        { key: 'name', label: 'اسم الامتحان', type: 'text', required: true, col: 2 },
        { key: 'type', label: 'النوع', type: 'select', defaultValue: 'monthly', options: [
          { value: 'monthly', label: 'شهري' }, { value: 'term', label: 'فصلي' },
          { value: 'final', label: 'نهائي' }, { value: 'quiz', label: 'قصير' }
        ] },
        { key: 'status', label: 'الحالة', type: 'select', defaultValue: 'open', options: [
          { value: 'draft', label: 'مسودة' }, { value: 'open', label: 'مفتوح' }, { value: 'closed', label: 'مغلق' }
        ] },
        { key: 'from', label: 'من تاريخ', type: 'date' },
        { key: 'to', label: 'إلى تاريخ', type: 'date' }
      ]
    }));
    return wrap;
  }

  function scheduleTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML = '<div class="card"><div class="toolbar">' +
      '<select id="schExam" class="ss-trigger" style="min-width:240px"><option value="">— اختر الامتحان —</option></select>' +
      '<div class="grow"></div>' +
      '<button class="btn btn-sm" id="schAdd" title="إضافة مادة للجدول">＋ مادة</button>' +
      '<button class="btn btn-sm" id="schSeats" title="توزيع أرقام الجلوس">🎫 أرقام الجلوس</button>' +
      '</div><div id="schBody" class="card-pad" style="padding-top:12px"><div class="muted">اختر امتحاناً</div></div></div>';
    var rows = [];
    var select = wrap.querySelector('#schExam');
    select.innerHTML = '<option value="">— اختر الامتحان —</option>' + examOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');

    function load() {
      if (!select.value) return;
      SP.api('/exams/' + select.value + '/schedule').then(function (result) {
        rows = result.data || [];
        wrap.querySelector('#schBody').innerHTML = SP.tableHtml([
          { label: 'المادة', get: function (row) { return row.subjectName; } },
          { label: 'الشعبة', get: function (row) { return row.sectionName || 'كل الشعب'; } },
          { label: 'التاريخ', get: function (row) { return row.date; } },
          { label: 'الوقت', get: function (row) { return row.time || '—'; } },
          { label: 'القاعة', get: function (row) { return row.room || '—'; } },
          { label: 'الدرجة', get: function (row) { return row.maxMark; }, cls: 'num' }
        ], rows, {
          empty: 'لم تُضف مواد للجدول بعد',
          actions: function (row) {
            return SP.actionButton('🖨️', 'طباعة الجدول', 'print', row);
          }
        });
        Array.prototype.forEach.call(wrap.querySelectorAll('#schBody [data-act]'), function (button) {
          button.addEventListener('click', function () { printSchedule(); });
        });
      });
    }

    function printSchedule() {
      SP.printHtml('جدول الامتحان', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1>' +
        '<h2>' + SP.esc(select.options[select.selectedIndex].textContent) + '</h2>' +
        '<table><thead><tr><th>المادة</th><th>الشعبة</th><th>التاريخ</th><th>الوقت</th><th>القاعة</th></tr></thead><tbody>' +
        rows.map(function (row) {
          return '<tr><td>' + SP.esc(row.subjectName) + '</td><td>' + SP.esc(row.sectionName) + '</td><td>' +
            SP.esc(row.date) + '</td><td>' + SP.esc(row.time) + '</td><td>' + SP.esc(row.room) + '</td></tr>';
        }).join('') + '</tbody></table>');
    }

    wrap.querySelector('#schAdd').addEventListener('click', function () {
      if (!select.value) { SP.toast('اختر الامتحان أولاً', 'warning'); return; }
      SP.openForm({
        title: 'إضافة مادة للجدول',
        fields: [
          { key: 'subjectId', label: 'المادة', type: 'select', required: true, options: subjectOptions(), col: 2 },
          { key: 'sectionId', label: 'الشعبة', type: 'select', options: sectionOptions() },
          { key: 'date', label: 'التاريخ', type: 'date', defaultValue: SP.todayIso() },
          { key: 'time', label: 'الوقت', type: 'text', placeholder: '09:00' },
          { key: 'room', label: 'القاعة', type: 'text' },
          { key: 'maxMark', label: 'الدرجة العظمى', type: 'number', defaultValue: SP.settings().maxMark || 100 }
        ],
        onSubmit: function (values) {
          var payload = rows.map(function (row) {
            return { subjectId: row.subjectId, sectionId: row.sectionId, date: row.date,
                     time: row.time, room: row.room, maxMark: row.maxMark };
          });
          payload.push(values);
          return SP.api('/exams/' + select.value + '/schedule', { method: 'POST', body: { rows: payload } })
            .then(function (result) { SP.toast(result.message); load(); });
        }
      });
    });

    wrap.querySelector('#schSeats').addEventListener('click', function () {
      if (!select.value) { SP.toast('اختر الامتحان أولاً', 'warning'); return; }
      SP.openForm({
        title: 'توزيع أرقام الجلوس',
        fields: [
          { key: 'sectionId', label: 'الشعبة', type: 'select', required: true, options: sectionOptions() },
          { key: 'rooms', label: 'القاعات (مفصولة بفاصلة)', type: 'text', defaultValue: 'قاعة 1', col: 2 },
          { key: 'perRoom', label: 'عدد الطلاب في القاعة', type: 'number', defaultValue: 30 }
        ],
        submitLabel: 'توزيع',
        onSubmit: function (values) {
          return SP.api('/exams/' + select.value + '/seats', { method: 'POST', body: {
            sectionId: values.sectionId,
            rooms: String(values.rooms || '').split(',').map(function (room) { return room.trim(); }).filter(Boolean),
            perRoom: values.perRoom
          } }).then(function (result) {
            SP.toast(result.message);
            SP.openModal({
              title: 'أرقام الجلوس', size: 'md',
              body: SP.tableHtml([
                { label: 'الطالب', get: function (row) { return row.name; } },
                { label: 'رقم الجلوس', get: function (row) { return row.seatNumber; } }
              ], result.data || []),
              footer: '<button class="btn" data-close>إغلاق</button><button class="btn btn-primary" id="seatPrint" title="طباعة">🖨️ طباعة</button>'
            });
            document.getElementById('seatPrint').addEventListener('click', function () {
              SP.printHtml('أرقام الجلوس', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>أرقام الجلوس</h2>' +
                '<table><thead><tr><th>#</th><th>الطالب</th><th>رقم الجلوس</th></tr></thead><tbody>' +
                (result.data || []).map(function (row, index) {
                  return '<tr><td>' + (index + 1) + '</td><td>' + SP.esc(row.name) + '</td><td>' + SP.esc(row.seatNumber) + '</td></tr>';
                }).join('') + '</tbody></table>');
            });
          }).catch(function (err) { SP.toast(err.message, 'error'); });
        }
      });
    });
    select.addEventListener('change', load);
    return wrap;
  }

  function marksTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML = '<div class="card" style="margin-bottom:14px"><div class="toolbar">' +
      '<select id="mkExam" class="ss-trigger" style="min-width:200px"><option value="">— الامتحان —</option></select>' +
      '<select id="mkSubject" class="ss-trigger" style="min-width:170px"><option value="">— المادة —</option></select>' +
      '<select id="mkSection" class="ss-trigger" style="min-width:180px"><option value="">— الشعبة —</option></select>' +
      '<div class="grow"></div><button class="btn btn-primary btn-sm" id="mkSave" title="حفظ الدرجات">💾 حفظ الدرجات</button>' +
      '</div></div><div class="card"><div id="mkBody" class="card-pad"><div class="muted">اختر الامتحان والمادة والشعبة</div></div></div>';
    wrap.querySelector('#mkExam').innerHTML += examOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    wrap.querySelector('#mkSubject').innerHTML += subjectOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    wrap.querySelector('#mkSection').innerHTML += sectionOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    var maxMark = 100;

    function load() {
      var exam = wrap.querySelector('#mkExam').value;
      var subject = wrap.querySelector('#mkSubject').value;
      var section = wrap.querySelector('#mkSection').value;
      if (!exam || !subject || !section) return;
      SP.api('/marks/sheet?examId=' + exam + '&subjectId=' + subject + '&sectionId=' + section)
        .then(function (result) {
          var data = result.data || {};
          maxMark = (data.subject || {}).maxMark || 100;
          var rows = data.students || [];
          wrap.querySelector('#mkBody').innerHTML = SP.tableHtml([
            { label: 'الرقم', get: function (row) { return row.code; } },
            { label: 'الطالب', get: function (row) { return row.name; } },
            { label: 'الدرجة (من ' + maxMark + ')', raw: true, get: function (row) {
              return '<input type="number" min="0" max="' + maxMark + '" step="any" data-mark="' + SP.esc(row.id) + '" value="' +
                (row.mark === null || row.mark === undefined ? '' : row.mark) +
                '" style="width:100px;padding:6px;border:1px solid var(--field-line);border-radius:8px">';
            } }
          ], rows, { empty: 'لا يوجد طلاب في هذه الشعبة' });
        }).catch(function (err) { wrap.querySelector('#mkBody').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    }
    wrap.querySelector('#mkSave').addEventListener('click', function () {
      var exam = wrap.querySelector('#mkExam').value;
      var subject = wrap.querySelector('#mkSubject').value;
      var section = wrap.querySelector('#mkSection').value;
      if (!exam || !subject || !section) { SP.toast('اختر الامتحان والمادة والشعبة', 'warning'); return; }
      var entries = Array.prototype.map.call(wrap.querySelectorAll('[data-mark]'), function (input) {
        return { studentId: input.getAttribute('data-mark'), mark: input.value === '' ? null : Number(input.value) };
      });
      SP.api('/marks/bulk', { method: 'POST', body: {
        examId: exam, subjectId: subject, sectionId: section, entries: entries
      } }).then(function (result) { SP.toast(result.message); load(); })
        .catch(function (err) { SP.toast(err.message, 'error'); });
    });
    Array.prototype.forEach.call(wrap.querySelectorAll('#mkExam,#mkSubject,#mkSection'), function (select) {
      select.addEventListener('change', load);
    });
    return wrap;
  }

  function resultsTab() {
    var wrap = document.createElement('div');
    wrap.innerHTML = '<div class="card" style="margin-bottom:14px"><div class="toolbar">' +
      '<select id="rsExam" class="ss-trigger" style="min-width:210px"><option value="">— الامتحان —</option></select>' +
      '<select id="rsSection" class="ss-trigger" style="min-width:180px"><option value="">كل الشعب</option></select>' +
      '<div class="grow"></div><button class="btn btn-sm" id="rsPrint" title="طباعة النتائج">🖨️ طباعة</button>' +
      '</div></div><div id="rsBody"></div>';
    wrap.querySelector('#rsExam').innerHTML += examOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    wrap.querySelector('#rsSection').innerHTML += sectionOptions().map(function (option) {
      return '<option value="' + SP.esc(option.value) + '">' + SP.esc(option.label) + '</option>';
    }).join('');
    var rows = [];
    var summary = {};

    function load() {
      var exam = wrap.querySelector('#rsExam').value;
      if (!exam) { wrap.querySelector('#rsBody').innerHTML = ''; return; }
      var params = ['examId=' + exam];
      if (wrap.querySelector('#rsSection').value) params.push('sectionId=' + wrap.querySelector('#rsSection').value);
      SP.api('/results?' + params.join('&')).then(function (result) {
        rows = (result.data && result.data.rows) || [];
        summary = (result.data && result.data.summary) || {};
        wrap.querySelector('#rsBody').innerHTML =
          '<div class="grid grid-auto" style="margin-bottom:14px">' +
            SP.kpi({ label: 'الطلاب المرصودون', value: SP.fmtNum(summary.graded), icon: '🧑‍🎓' }) +
            SP.kpi({ label: 'الناجحون', value: SP.fmtNum(summary.passed), icon: '✅', kind: 'success' }) +
            SP.kpi({ label: 'الراسبون', value: SP.fmtNum(summary.failed), icon: '⚠️', kind: summary.failed ? 'danger' : '' }) +
            SP.kpi({ label: 'المتوسط', value: (summary.average || 0) + '%', icon: '📊' }) +
            SP.kpi({ label: 'نسبة النجاح', value: (summary.passRate || 0) + '%', icon: '🏆' }) +
          '</div><div class="card"><div class="card-head"><h3>🏆 النتائج</h3></div><div class="card-pad">' +
          SP.tableHtml([
            { label: 'الترتيب', get: function (row) { return row.rank; } },
            { label: 'الطالب', get: function (row) { return row.name; } },
            { label: 'الشعبة', get: function (row) { return row.sectionName; } },
            { label: 'المجموع', get: function (row) { return row.total; }, cls: 'num' },
            { label: 'من', get: function (row) { return row.max; }, cls: 'num' },
            { label: 'النسبة', get: function (row) { return row.percent + '%'; }, cls: 'num' },
            { label: 'التقدير', get: function (row) { return row.grade; } },
            { label: 'النتيجة', raw: true, get: function (row) {
              if (row.status === 'pass') return '<span class="badge success">ناجح</span>';
              if (row.status === 'fail') return '<span class="badge danger">راسب</span>';
              return '<span class="badge">بانتظار</span>';
            } }
          ], rows, {
            empty: 'لا توجد درجات مرصودة لهذا الامتحان',
            actions: function (row) {
              return row.subjects ? SP.actionButton('🖨️', 'شهادة الطالب', 'report', row) : '';
            }
          }) + '</div></div>';
        Array.prototype.forEach.call(wrap.querySelectorAll('#rsBody [data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (row) certificate(row);
          });
        });
      });
    }

    function certificate(row) {
      var exam = wrap.querySelector('#rsExam').value;
      SP.api('/results/student?examId=' + exam + '&studentId=' + row.id).then(function (result) {
        var data = result.data || {};
        var html = '<h1>' + SP.esc(data.school || '') + '</h1><h2>كشف درجات — ' + SP.esc(data.exam || '') + '</h2>' +
          '<table><tr><th>الطالب</th><td>' + SP.esc((data.student || {}).name) + '</td><th>الرقم</th><td>' +
          SP.esc((data.student || {}).code) + '</td></tr><tr><th>الصف</th><td>' + SP.esc((data.student || {}).gradeName) +
          '</td><th>الشعبة</th><td>' + SP.esc((data.student || {}).sectionName) + '</td></tr></table>' +
          '<table><thead><tr><th>المادة</th><th>الدرجة</th><th>من</th><th>النسبة</th><th>النتيجة</th></tr></thead><tbody>' +
          (data.lines || []).map(function (line) {
            return '<tr><td>' + SP.esc(line.subject) + '</td><td>' + line.mark + '</td><td>' + line.maxMark +
              '</td><td>' + line.percent + '%</td><td>' + (line.status === 'pass' ? 'ناجح' : 'راسب') + '</td></tr>';
          }).join('') + '</tbody></table>' +
          '<div class="totals">المجموع: ' + data.total + ' من ' + data.max + ' — النسبة: ' + data.percent +
          '% — التقدير: ' + data.grade + ' — النتيجة: ' + (data.status === 'pass' ? 'ناجح' : 'راسب') + '</div>';
        SP.printHtml('كشف درجات', html);
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    function printAll() {
      SP.printHtml('النتائج', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>نتائج الامتحان</h2>' +
        '<table><thead><tr><th>الترتيب</th><th>الطالب</th><th>الشعبة</th><th>المجموع</th><th>النسبة</th><th>التقدير</th><th>النتيجة</th></tr></thead><tbody>' +
        rows.map(function (row) {
          return '<tr><td>' + row.rank + '</td><td>' + SP.esc(row.name) + '</td><td>' + SP.esc(row.sectionName) + '</td><td>' +
            row.total + '</td><td>' + row.percent + '%</td><td>' + row.grade + '</td><td>' +
            (row.status === 'pass' ? 'ناجح' : row.status === 'fail' ? 'راسب' : '—') + '</td></tr>';
        }).join('') + '</tbody></table>');
    }

    wrap.querySelector('#rsExam').addEventListener('change', load);
    wrap.querySelector('#rsSection').addEventListener('change', load);
    wrap.querySelector('#rsPrint').addEventListener('click', function () {
      if (!rows.length) { SP.toast('لا توجد نتائج للطباعة', 'warning'); return; }
      printAll();
    });
    return wrap;
  }

  SP.register('control', controlPage);
})();

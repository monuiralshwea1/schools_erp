/* التقارير والمساعد الذكي والرسائل والأدوات الإدارية */
(function () {
  'use strict';
  var SP = window.SP;

  var REPORTS = [
    { key: 'students', icon: '🎓', title: 'بيان الطلاب', note: 'كل الطلاب مع الصف والشعبة وولي الأمر' },
    { key: 'unpaid', icon: '⏳', title: 'الرسوم غير المحصّلة', note: 'الفواتير المتبقية حسب الاستحقاق' },
    { key: 'payments', icon: '💵', title: 'سندات القبض', note: 'كل التحصيلات مع طريقة الدفع' },
    { key: 'attendance', icon: '🗓️', title: 'ملخص الحضور', note: 'حضور وغياب وتأخير لكل طالب' },
    { key: 'results', icon: '🏆', title: 'النتائج والترتيب', note: 'النتائج مع الترتيب والناجح والراسب' },
    { key: 'staff', icon: '👥', title: 'بيان العاملين', note: 'المعلمون والإداريون والرواتب' },
    { key: 'payroll', icon: '📄', title: 'كشوف الرواتب', note: 'رواتب كل شهر لكل موظف' },
    { key: 'stock', icon: '📦', title: 'أرصدة المخزون', note: 'الكميات والقيمة والأصناف الناقصة' },
    { key: 'transport', icon: '🚌', title: 'مشتركو المواصلات', note: 'الخطوط والاشتراكات والرسوم' },
    { key: 'activities', icon: '🎨', title: 'مشتركو الأنشطة', note: 'اشتراكات الطلاب في الأنشطة' }
  ];

  function reportsPage(view) {
    view.innerHTML =
      '<div class="grid grid-auto" style="margin-bottom:16px">' +
        REPORTS.map(function (report) {
          return '<button class="kpi" data-report="' + report.key + '" style="text-align:right;cursor:pointer" title="' + SP.esc(report.title) + '">' +
            '<div class="kpi-top"><span>' + report.icon + ' ' + SP.esc(report.title) + '</span><span>▶</span></div>' +
            '<div class="kpi-note" style="margin-top:6px">' + SP.esc(report.note) + '</div></button>';
        }).join('') +
      '</div>' +
      '<div class="split"><div class="card"><div class="card-head"><h3 id="rpTitle">📊 معاينة التقرير</h3><div class="spacer"></div>' +
        '<button class="btn btn-sm" id="rpPrint" title="طباعة التقرير" disabled>🖨️ طباعة</button></div>' +
        '<div id="rpBody" class="card-pad"><div class="empty"><span class="ico">📊</span>اختر تقريراً من الأعلى</div></div></div>' +
        '<div class="grid" style="gap:16px">' +
          '<div class="card"><div class="card-head"><h3>🤖 المساعد الذكي</h3></div><div class="card-pad">' +
            '<div class="field"><label>اسأل عن مدرستك</label><input id="askInput" placeholder="كم عدد الطلاب؟"></div>' +
            '<button class="btn btn-primary btn-sm w-full" id="askBtn" title="إرسال السؤال">اسأل المساعد</button>' +
            '<div class="pill-list" style="margin-top:10px">' +
              ['كم عدد الطلاب؟', 'ما إجمالي المتأخرات؟', 'من أوائل الطلاب؟', 'ما حالة المخزون؟'].map(function (question) {
                return '<button class="badge info" data-ask="' + SP.esc(question) + '" style="cursor:pointer">' + SP.esc(question) + '</button>';
              }).join('') +
            '</div>' +
            '<div id="askAnswer" style="margin-top:12px"></div>' +
          '</div></div>' +
          '<div class="card"><div class="card-head"><h3>🔮 تنبؤات ذكية</h3></div><div class="card-pad" id="insightBody">' +
            '<div class="muted">جارٍ التحليل…</div></div></div>' +
        '</div>' +
      '</div>';
    var current = null;

    Array.prototype.forEach.call(view.querySelectorAll('[data-report]'), function (button) {
      button.addEventListener('click', function () { runReport(button.getAttribute('data-report')); });
    });

    function runReport(key) {
      SP.api('/reports/' + key).then(function (result) {
        current = result.data || {};
        view.querySelector('#rpTitle').textContent = '📊 ' + (current.title || '');
        view.querySelector('#rpBody').innerHTML = (current.rows || []).length ? SP.tableHtml(
          (current.columns || []).map(function (column) {
            return { label: column.label, get: function (row) {
              var value = row[column.key];
              return column.type === 'money' ? SP.fmtMoney(value) : (value === undefined || value === null ? '—' : value);
            } };
          }), current.rows) : '<div class="empty"><span class="ico">📄</span>لا توجد بيانات لهذا التقرير</div>';
        view.querySelector('#rpPrint').disabled = false;
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    view.querySelector('#rpPrint').addEventListener('click', function () {
      if (!current) return;
      SP.printHtml(current.title || 'تقرير', '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>' +
        SP.esc(current.title || '') + '</h2><table><thead><tr>' +
        (current.columns || []).map(function (column) { return '<th>' + SP.esc(column.label) + '</th>'; }).join('') +
        '</tr></thead><tbody>' + (current.rows || []).map(function (row) {
          return '<tr>' + (current.columns || []).map(function (column) {
            var value = row[column.key];
            if (column.type === 'money') return '<td>' + SP.fmtMoney(value) + '</td>';
            return '<td>' + SP.esc(value === undefined || value === null ? '' : value) + '</td>';
          }).join('') + '</tr>';
        }).join('') + '</tbody></table>');
    });

    function ask(question) {
      if (!question.trim()) return;
      var box = view.querySelector('#askAnswer');
      box.innerHTML = '<div class="muted">جارٍ التحليل…</div>';
      SP.api('/smart/ask', { method: 'POST', body: { question: question } }).then(function (result) {
        var data = result.data || {};
        box.innerHTML = '<div class="alert success"><span class="ico">🤖</span><div><strong>' + SP.esc(data.answer) + '</strong>' +
          (data.facts && data.facts.length ? '<div class="pill-list" style="margin-top:8px">' + data.facts.map(function (fact) {
            return '<span class="badge info">' + SP.esc(fact.label) + ': ' + SP.esc(fact.value) + '</span>';
          }).join('') + '</div>' : '') + '</div></div>';
      }).catch(function (err) { box.innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    }

    view.querySelector('#askBtn').addEventListener('click', function () {
      ask(view.querySelector('#askInput').value);
    });
    view.querySelector('#askInput').addEventListener('keydown', function (event) {
      if (event.key === 'Enter') { event.preventDefault(); ask(this.value); }
    });
    Array.prototype.forEach.call(view.querySelectorAll('[data-ask]'), function (button) {
      button.addEventListener('click', function () { ask(button.getAttribute('data-ask')); });
    });

    SP.api('/smart/insights').then(function (result) {
      var data = result.data || {};
      var blocks = [];
      if ((data.feeRisk || []).length) {
        blocks.push('<div class="form-section"><h4>💰 طلاب معرّضون لتعثر السداد</h4><div class="pill-list">' +
          data.feeRisk.slice(0, 6).map(function (row) {
            return '<span class="badge warning">' + SP.esc(row.name) + ' — ' + SP.fmtMoney(row.due) + '</span>';
          }).join('') + '</div></div>');
      }
      if ((data.attendanceRisk || []).length) {
        blocks.push('<div class="form-section"><h4>🗓️ غياب متكرر</h4><div class="pill-list">' +
          data.attendanceRisk.slice(0, 6).map(function (row) {
            return '<span class="badge danger">' + SP.esc(row.name) + ' — ' + row.absences + ' غياب</span>';
          }).join('') + '</div></div>');
      }
      if ((data.academicRisk || []).length) {
        blocks.push('<div class="form-section"><h4>📉 تعثر أكاديمي</h4><div class="pill-list">' +
          data.academicRisk.slice(0, 6).map(function (row) {
            return '<span class="badge warning">' + SP.esc(row.name) + ' — ' + row.failed + ' مادة</span>';
          }).join('') + '</div></div>');
      }
      if ((data.lowStock || []).length) {
        blocks.push('<div class="form-section"><h4>📦 أصناف بحاجة توريد</h4><div class="pill-list">' +
          data.lowStock.map(function (row) {
            return '<span class="badge info">' + SP.esc(row.name) + ' — ' + row.qty + '</span>';
          }).join('') + '</div></div>');
      }
      view.querySelector('#insightBody').innerHTML = blocks.length ? blocks.join('') :
        '<div class="empty" style="padding:14px"><span class="ico">✅</span>لا توجد مخاطر حالياً — كل شيء مطمئن</div>';
    }).catch(function (err) {
      view.querySelector('#insightBody').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>';
    });
    return Promise.resolve();
  }

  // ───────── الرسائل ─────────
  function smsPage(view) {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="split"><div class="grid" style="gap:16px">' +
        '<div class="card"><div class="card-head"><h3>✉️ إنشاء رسالة جماعية</h3></div><div class="card-pad">' +
          '<div class="form-grid">' +
            '<div class="field"><label>القناة</label><select id="msgChannel"><option value="sms">SMS</option>' +
              '<option value="whatsapp">واتساب</option></select></div>' +
            '<div class="field"><label>الجمهور</label><select id="msgAudience">' +
              '<option value="all">كل أولياء الأمور</option><option value="unpaid">أولياء أمور المتأخرين فقط</option>' +
            '</select></div>' +
            '<div class="field"><label>القالب</label><select id="msgTemplate"><option value="">— رسالة حرة —</option>' +
              (SP.boot.messageTemplates || []).map(function (row) {
                return '<option value="' + SP.esc(row.id) + '">' + SP.esc(row.name) + '</option>';
              }).join('') + '</select></div>' +
            '<div class="field"><label>الشعبة (اختياري)</label><select id="msgSection"><option value="">كل الشعب</option>' +
              (SP.boot.sections || []).map(function (section) {
                return '<option value="' + SP.esc(section.id) + '">' +
                  SP.esc(SP.labelOf(SP.boot.grades, section.gradeId) + ' - ' + section.name) + '</option>';
              }).join('') + '</select></div>' +
            '<div class="field full"><label>نص الرسالة</label><textarea id="msgBody" style="min-height:110px">' +
              'عزيزي ولي الأمر، نود إبلاغكم بمستجدات الطالب {student}.</textarea></div>' +
          '</div>' +
          '<div class="flex gap" style="flex-wrap:wrap"><button class="btn btn-primary" id="msgSend" title="تجهيز الرسائل">📤 تجهيز الرسائل</button>' +
          '<span class="small muted" id="msgHint">سيتم حفظ الرسائل في سجل الإرسال (يلزم ربط بوابة SMS للتسليم الفعلي).</span></div>' +
        '</div></div>' +
        '<div class="card"><div class="card-head"><h3>📜 سجل الإرسال</h3></div><div id="msgLog" class="card-pad"></div></div>' +
      '</div><div class="card"><div class="card-head"><h3>🧩 القوالب</h3></div><div id="tplBody" class="card-pad"></div></div></div>';

    var templateSelect = wrap.querySelector('#msgTemplate');
    templateSelect.addEventListener('change', function () {
      var template = (SP.boot.messageTemplates || []).find(function (row) { return row.id === this.value; }, this);
      if (template) wrap.querySelector('#msgBody').value = template.body;
    });

    var studentsCache = null;
    function loadLog() {
      SP.api('/messages').then(function (result) {
        var rows = (result.data || []).slice(0, 40);
        wrap.querySelector('#msgLog').innerHTML = SP.tableHtml([
          { label: 'إلى', get: function (row) { return row.to; } },
          { label: 'القناة', get: function (row) { return row.channel === 'whatsapp' ? 'واتساب' : 'SMS'; } },
          { label: 'الرسالة', get: function (row) { return row.body; } },
          { label: 'الحالة', raw: true, get: function (row) {
            return '<span class="badge warning">بانتظار التسليم</span>';
          } },
          { label: 'التاريخ', get: function (row) { return row.createdAt; } }
        ], rows, { empty: 'لم تُرسل رسائل بعد' });
      });
    }

    function loadTemplates() {
      wrap.querySelector('#tplBody').innerHTML = SP.tableHtml([
        { label: 'القالب', get: function (row) { return row.name; } },
        { label: 'النص', get: function (row) { return row.body; } }
      ], SP.boot.messageTemplates || [], { empty: 'لا توجد قوالب' });
    }

    function withStudents(callback) {
      if (studentsCache) return callback(studentsCache);
      SP.api('/students').then(function (result) {
        studentsCache = result.data || [];
        callback(studentsCache);
      });
    }

    wrap.querySelector('#msgSend').addEventListener('click', function () {
      var body = wrap.querySelector('#msgBody').value.trim();
      if (!body) { SP.toast('اكتب نص الرسالة', 'warning'); return; }
      withStudents(function (students) {
        var section = wrap.querySelector('#msgSection').value;
        var audience = wrap.querySelector('#msgAudience').value;
        var list = students.filter(function (row) {
          if (section && row.sectionId !== section) return false;
          if (audience === 'unpaid' && !(row.balance && row.balance.due > 0)) return false;
          return !!row.guardianPhone;
        });
        if (!list.length) { SP.toast('لا يوجد مستلمون حسب هذا التصفية', 'warning'); return; }
        var recipients = list.map(function (row) {
          return { to: row.guardianPhone, studentId: row.id };
        });
        SP.confirmBox('تجهيز الرسائل', 'سيتم تجهيز ' + recipients.length + ' رسالة. هل تريد المتابعة؟', function () {
          SP.api('/messages/send', { method: 'POST', body: {
            channel: wrap.querySelector('#msgChannel').value, body: body, recipients: recipients
          } }).then(function (result) { SP.toast(result.message); loadLog(); })
            .catch(function (err) { SP.toast(err.message, 'error'); });
        });
      });
    });

    loadLog();
    loadTemplates();
    view.innerHTML = '';
    view.appendChild(wrap);
    return Promise.resolve();
  }

  // ───────── أدوات إدارية ─────────
  function adminPage(view) {
    var wrap = document.createElement('div');
    wrap.innerHTML =
      '<div class="grid grid-auto" id="adKpis" style="margin-bottom:16px"></div>' +
      '<div class="grid grid-2">' +
        '<div class="card"><div class="card-head"><h3>🧾 سجل النشاط</h3></div><div id="adLog" class="card-pad"></div></div>' +
        '<div class="grid" style="gap:16px">' +
          '<div class="card"><div class="card-head"><h3>🧪 بيانات تجريبية</h3></div><div class="card-pad">' +
            '<p class="muted small" style="margin-top:0">تُنشئ بيانات جاهزة للتجربة (عام دراسي، شعب، مستخدم تجريبي) ويمكن حذفها بزر واحد.</p>' +
            '<div class="flex gap" style="flex-wrap:wrap">' +
              '<button class="btn btn-primary btn-sm" id="adSeed" title="إنشاء بيانات تجريبية">🧪 إنشاء</button>' +
              '<button class="btn btn-danger btn-sm" id="adReset" title="حذف البيانات التجريبية">🗑️ حذف التجريبية</button>' +
            '</div><div id="adResult" style="margin-top:12px"></div>' +
          '</div></div>' +
          '<div class="card"><div class="card-head"><h3>📊 إحصاءات النظام</h3></div><div class="card-pad" id="adStats"></div></div>' +
        '</div>' +
      '</div>';

    var counts = SP.boot.counts || {};
    wrap.querySelector('#adKpis').innerHTML =
      SP.kpi({ label: 'السجلات', value: SP.fmtNum(Object.keys(counts).reduce(function (sum, key) { return sum + counts[key]; }, 0)), icon: '🗃️' }) +
      SP.kpi({ label: 'المستخدمون', value: SP.fmtNum((SP.boot.users || []).length), icon: '👤' }) +
      SP.kpi({ label: 'الشعب', value: SP.fmtNum((SP.boot.sections || []).length), icon: '🏫' }) +
      SP.kpi({ label: 'المواد', value: SP.fmtNum((SP.boot.subjects || []).length), icon: '📚' });

    wrap.querySelector('#adStats').innerHTML = Object.keys(counts).map(function (key) {
      var labels = { students: 'الطلاب', staff: 'العاملون', guardians: 'أولياء الأمور', studentInvoices: 'الفواتير',
                     feePayments: 'المدفوعات', items: 'الأصناف', routes: 'خطوط السير', activities: 'الأنشطة',
                     exams: 'الامتحانات', messages: 'الرسائل', archiveDocuments: 'المستندات' };
      return '<div class="stat-line"><span>' + (labels[key] || key) + '</span><strong>' + counts[key] + '</strong></div>';
    }).join('');

    function loadLog() {
      SP.api('/audit/log').then(function (result) {
        var rows = (result.data || []).slice(0, 60);
        wrap.querySelector('#adLog').innerHTML = SP.tableHtml([
          { label: 'الوقت', get: function (row) { return row.at; } },
          { label: 'المستخدم', get: function (row) { return row.userName; } },
          { label: 'الإجراء', get: function (row) { return row.action; } },
          { label: 'التفاصيل', get: function (row) { return row.details; } }
        ], rows, { empty: 'لا يوجد نشاط مسجل' });
      });
    }

    wrap.querySelector('#adSeed').addEventListener('click', function () {
      SP.api('/demo/seed', { method: 'POST', body: {} }).then(function (result) {
        wrap.querySelector('#adResult').innerHTML = '<div class="alert success">' + SP.esc(result.message) + '</div>';
        SP.toast(result.message);
        SP.refreshAll();
      }).catch(function (err) { wrap.querySelector('#adResult').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    });
    wrap.querySelector('#adReset').addEventListener('click', function () {
      SP.confirmBox('حذف البيانات التجريبية', 'سيتم حذف السجلات الموسومة تجريبية فقط.', function () {
        SP.api('/demo/reset', { method: 'POST', body: {} }).then(function (result) {
          SP.toast(result.message);
          SP.refreshAll();
        }).catch(function (err) { SP.toast(err.message, 'error'); });
      }, true);
    });
    loadLog();
    view.innerHTML = '';
    view.appendChild(wrap);
    return Promise.resolve();
  }

  SP.register('reports', reportsPage);
  SP.register('sms', smsPage);
  SP.register('adminTools', adminPage);
})();

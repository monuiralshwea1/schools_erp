/* الأرشيف الإلكتروني — مجلدات ومستندات مرتبطة بالطلاب والمعلمين والموظفين والامتحانات */
(function () {
  'use strict';
  var SP = window.SP;

  var EXT_ICONS = {
    pdf: '📕', doc: '📄', docx: '📄', xls: '📊', xlsx: '📊', csv: '📊',
    ppt: '📽️', pptx: '📽️', png: '🖼️', jpg: '🖼️', jpeg: '🖼️', gif: '🖼️',
    webp: '🖼️', svg: '🖼️', zip: '🗜️', rar: '🗜️', txt: '📝', mp4: '🎬', mp3: '🎵'
  };

  function icon(ext) { return EXT_ICONS[ext] || '📎'; }

  function page(view) {
    view.innerHTML =
      '<div class="grid grid-auto" id="arKpis" style="margin-bottom:16px"></div>' +
      '<div class="card">' +
        '<div class="card-head"><h3>🗂️ الأرشيف الإلكتروني</h3><div class="spacer"></div>' +
          '<button class="btn btn-sm" id="arPrint" title="طباعة قائمة المستندات">🖨️ طباعة</button>' +
          '<button class="btn btn-sm" id="arFolderNew" title="إنشاء مجلد">📁 مجلد جديد</button>' +
          '<button class="btn btn-primary btn-sm" id="arUpload" title="أرشفة ملف">⬆️ أرشفة ملف</button>' +
        '</div>' +
        '<div class="card-pad" style="padding-bottom:0">' +
          '<div class="filters" id="arFilters">' +
            '<div class="field"><label>بحث</label><input id="arQ" placeholder="اسم، وسم، جهة، ملاحظة…"></div>' +
            '<div class="field"><label>الجهة</label><select id="arType">' +
              '<option value="">كل الجهات</option><option value="student">الطلاب</option>' +
              '<option value="staff">المعلمون والموظفون</option><option value="exam">الامتحانات</option>' +
              '<option value="general">عام</option></select></div>' +
            '<div class="field"><label>الاسم</label><select id="arEntity"><option value="">كل الأسماء</option></select></div>' +
            '<div class="field"><label>المجلد</label><select id="arFolder"><option value="">كل المجلدات</option></select></div>' +
            '<div class="field"><label>التصنيف</label><select id="arCategory"><option value="">كل التصنيفات</option></select></div>' +
            '<div class="field"><label>السنة الدراسية</label><select id="arYear"><option value="">كل السنوات</option></select></div>' +
            '<div class="field"><label>من تاريخ</label><input type="date" id="arFrom"></div>' +
            '<div class="field"><label>إلى تاريخ</label><input type="date" id="arTo"></div>' +
            '<div class="field" style="align-self:end"><button class="btn btn-sm" id="arReset">↺ إعادة ضبط</button></div>' +
          '</div>' +
          '<div id="arLinkBanner"></div>' +
        '</div>' +
        '<div class="tabs" id="arTabs" style="padding:0 16px">' +
          '<button class="tab active" data-tab="files">📄 الملفات</button>' +
          '<button class="tab" data-tab="folders">📁 المجلدات</button>' +
          '<button class="tab" data-tab="students">🎓 أرشيف الطلاب</button>' +
          '<button class="tab" data-tab="staff">👥 أرشيف الموظفين</button>' +
          '<button class="tab" data-tab="exams">🧾 أرشيف الامتحانات</button>' +
        '</div>' +
        '<div class="card-pad" id="arPane" style="padding-top:12px"><div class="muted">جارٍ التحميل…</div></div>' +
      '</div>';

    var options = { students: [], staff: [], exams: [], folders: [], categories: [], years: [], terms: [] };
    var filters = { q: '', entityType: '', entityId: '', folderId: '', category: '', yearId: '', from: '', to: '' };
    var activeTab = 'files';
    var lastRows = [];
    var lastTotal = 0;

    // ── ربط قادم من صفحة طالب/موظف ──
    var linked = null;
    try { linked = JSON.parse(sessionStorage.getItem('sp_archive_entity') || 'null'); } catch (e) { linked = null; }
    sessionStorage.removeItem('sp_archive_entity');
    if (linked && linked.type && linked.id) {
      filters.entityType = linked.type;
      filters.entityId = linked.id;
      view.querySelector('#arLinkBanner').innerHTML = '<div class="alert info"><span class="ico">🔗</span>' +
        '<div>يُعرض الآن أرشيف: <strong>' + SP.esc(linked.name || '') + '</strong>' +
        ' <button class="btn btn-sm" id="arClearLink" style="margin-inline-start:8px">عرض كل الأرشيف</button></div></div>';
    }

    function selectValue(id, value) {
      var node = view.querySelector('#' + id);
      if (node) node.value = value || '';
    }

    function yearOptions(selected) {
      return '<option value="">كل السنوات</option>' + (options.years || []).map(function (row) {
        return '<option value="' + SP.esc(row.id) + '"' + (row.id === selected ? ' selected' : '') + '>' +
          SP.esc(row.name) + '</option>';
      }).join('');
    }

    function fillStaticFilters() {
      view.querySelector('#arYear').innerHTML = yearOptions(filters.yearId);
      view.querySelector('#arFolder').innerHTML = '<option value="">كل المجلدات</option>' +
        (options.folders || []).map(function (row) {
          return '<option value="' + SP.esc(row.id) + '"' + (row.id === filters.folderId ? ' selected' : '') + '>' +
            (row.parentId ? '↳ ' : '') + SP.esc(row.name) + '</option>';
        }).join('');
      view.querySelector('#arCategory').innerHTML = '<option value="">كل التصنيفات</option>' +
        (options.categories || []).map(function (name) {
          return '<option value="' + SP.esc(name) + '"' + (name === filters.category ? ' selected' : '') + '>' + SP.esc(name) + '</option>';
        }).join('');
      selectValue('arType', filters.entityType);
      fillEntityFilter();
      selectValue('arQ', filters.q);
      selectValue('arFrom', filters.from);
      selectValue('arTo', filters.to);
    }

    function entityList(type) {
      if (type === 'student') return options.students || [];
      if (type === 'staff') return options.staff || [];
      if (type === 'exam') return options.exams || [];
      return [];
    }

    function fillEntityFilter() {
      var select = view.querySelector('#arEntity');
      var type = filters.entityType;
      select.innerHTML = '<option value="">كل الأسماء</option>' + entityList(type).map(function (row) {
        var extra = type === 'student' ? (row.gradeName ? ' — ' + row.gradeName + (row.sectionName ? ' / ' + row.sectionName : '') : '')
          : type === 'staff' ? (row.jobTitle ? ' — ' + row.jobTitle : '') : '';
        return '<option value="' + SP.esc(row.id) + '"' + (row.id === filters.entityId ? ' selected' : '') + '>' +
          SP.esc(row.name + extra) + '</option>';
      }).join('');
      select.disabled = !type;
      selectValue('arEntity', filters.entityId);
    }

    function queryString() {
      var params = [];
      Object.keys(filters).forEach(function (key) {
        if (filters[key]) params.push(key + '=' + encodeURIComponent(filters[key]));
      });
      params.push('limit=300');
      return params.join('&');
    }

    function fileActions(row) {
      var html = SP.actionButton('👁️', 'معاينة', 'preview', row) +
        SP.actionButton('⬇️', 'تنزيل', 'download', row);
      if (SP.can('archive', 'edit')) html += SP.actionButton('✏️', 'تعديل', 'edit', row);
      if (SP.can('archive', 'delete')) html += SP.actionButton('🗑️', 'حذف', 'delete', row);
      return html;
    }

    function drawFiles() {
      var body = view.querySelector('#arPane');
      body.innerHTML = '<div class="muted">جارٍ تحميل المستندات…</div>';
      SP.api('/archive/files?' + queryString()).then(function (result) {
        var data = result.data || {};
        lastRows = data.rows || [];
        lastTotal = data.total || 0;
        body.innerHTML =
          '<div class="flex gap" style="flex-wrap:wrap;align-items:center;margin-bottom:10px">' +
            '<span class="badge info">' + SP.fmtNum(lastTotal) + ' مستنداً</span>' +
            '<span class="badge">' + SP.esc(data.sizeText || '0') + '</span>' +
            (linked && filters.entityId ? '<span class="badge success">🔗 ' + SP.esc(linked.name || '') + '</span>' : '') +
          '</div>' +
          SP.tableHtml([
            { label: 'المستند', raw: true, get: function (row) {
              return '<div class="flex gap" style="align-items:center;gap:8px">' + icon(row.ext) +
                '<div><strong>' + SP.esc(row.title) + '</strong><div class="small muted">' +
                SP.esc(row.fileName) + ' • ' + SP.esc(row.ext.toUpperCase()) + '</div></div></div>';
            } },
            { label: 'الجهة المرتبطة', raw: true, get: function (row) {
              if (row.entityType === 'general') return '<span class="badge">عام</span>';
              return '<span class="badge ' + (row.entityType === 'student' ? 'success' : row.entityType === 'staff' ? 'info' : 'warning') + '">' +
                SP.esc(row.entityLabel) + '</span> ' + SP.esc(row.entityName || '') +
                (row.entityCode ? '<div class="small muted">' + SP.esc(row.entityCode) + '</div>' : '');
            } },
            { label: 'المجلد', get: function (row) { return row.folderName || '—'; } },
            { label: 'التصنيف', get: function (row) { return row.category || '—'; } },
            { label: 'السنة', get: function (row) { return row.yearName || '—'; } },
            { label: 'الحجم', get: function (row) { return row.sizeText; } },
            { label: 'التاريخ', get: function (row) { return row.date; } }
          ], lastRows, { empty: 'لا توجد مستندات مطابقة — ابدأ بأرشفة ملف', actions: fileActions });
        Array.prototype.forEach.call(body.querySelectorAll('[data-act]'), function (button) {
          button.addEventListener('click', function () {
            var row = lastRows.find(function (item) { return item.id === button.getAttribute('data-id'); });
            if (!row) return;
            var act = button.getAttribute('data-act');
            if (act === 'preview') return preview(row);
            if (act === 'download') return download(row);
            if (act === 'edit') return editFile(row);
            if (act === 'delete') return removeFile(row);
          });
        });
        if (lastTotal > lastRows.length) {
          body.insertAdjacentHTML('beforeend', '<div class="small muted" style="margin-top:8px">عرض أول ' +
            SP.fmtNum(lastRows.length) + ' من ' + SP.fmtNum(lastTotal) + ' — استخدم الفلاتر لتضييق النتائج.</div>');
        }
      }).catch(function (err) {
        body.innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>';
      });
    }

    // ── المجلدات ──
    function drawFolders() {
      var body = view.querySelector('#arPane');
      SP.api('/archive/folders').then(function (result) {
        var rows = result.data || [];
        body.innerHTML = rows.length ? '<div class="grid grid-auto">' + rows.map(function (row) {
          return '<div class="card" style="padding:14px">' +
            '<div class="flex gap" style="align-items:center;justify-content:space-between">' +
              '<strong>📁 ' + SP.esc(row.name) + '</strong><span class="badge info">' + SP.fmtNum(row.filesCount) + '</span></div>' +
            '<div class="small muted" style="margin:6px 0">' +
              (row.parentName ? 'داخل: ' + SP.esc(row.parentName) + ' • ' : '') +
              (row.entityLabel ? 'مرتبط بـ' + SP.esc(row.entityLabel) : 'غير مرتبط بجهة') + '</div>' +
            '<div class="flex gap" style="flex-wrap:wrap">' +
              '<button class="btn btn-sm" data-folder-open="' + SP.esc(row.id) + '">📄 الملفات</button>' +
              (SP.can('archive', 'edit') ? '<button class="btn btn-sm" data-folder-edit="' + SP.esc(row.id) + '">✏️</button>' : '') +
              (!row.system && SP.can('archive', 'delete') ? '<button class="btn btn-sm btn-danger" data-folder-del="' + SP.esc(row.id) + '">🗑️</button>' : '') +
            '</div></div>';
        }).join('') + '</div>' : '<div class="empty"><span class="ico">📁</span>لا توجد مجلدات — أنشئ مجلداً جديداً</div>';
        Array.prototype.forEach.call(body.querySelectorAll('[data-folder-open]'), function (button) {
          button.addEventListener('click', function () {
            filters.folderId = button.getAttribute('data-folder-open');
            selectValue('arFolder', filters.folderId);
            switchTab('files');
            drawFiles();
          });
        });
        Array.prototype.forEach.call(body.querySelectorAll('[data-folder-edit]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-folder-edit'); });
            if (row) folderForm(row);
          });
        });
        Array.prototype.forEach.call(body.querySelectorAll('[data-folder-del]'), function (button) {
          button.addEventListener('click', function () {
            var row = rows.find(function (item) { return item.id === button.getAttribute('data-folder-del'); });
            if (!row) return;
            SP.confirmBox('حذف مجلد', 'سيتم حذف المجلد «' + row.name + '» فقط إن كان فارغاً.', function () {
              SP.api('/archive/folders/' + row.id + '/delete', { method: 'POST', body: {} })
                .then(function (result) { SP.toast(result.message); return reloadAll(); })
                .catch(function (err) { SP.toast(err.message, 'error'); });
            }, true);
          });
        });
      }).catch(function (err) { body.innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    }

    // ── تجميع حسب الجهة ──
    function drawGroups(type) {
      var body = view.querySelector('#arPane');
      body.innerHTML = '<div class="muted">جارٍ التحميل…</div>';
      SP.api('/archive/groups?type=' + type).then(function (result) {
        var data = result.data || {};
        body.innerHTML = SP.tableHtml([
          { label: 'الاسم', get: function (row) { return row.entityName; } },
          { label: 'الرقم', get: function (row) { return row.entityCode || '—'; } },
          { label: 'عدد المستندات', get: function (row) { return SP.fmtNum(row.files); }, cls: 'num' },
          { label: 'الحجم', get: function (row) { return row.sizeText; } },
          { label: 'آخر تحديث', get: function (row) { return String(row.lastDate || '').slice(0, 10) || '—'; } },
          { label: 'التصنيفات', get: function (row) { return (row.categories || []).join('، ') || '—'; } }
        ], data.rows || [], {
          empty: 'لا يوجد أرشيف لهذا النوع بعد',
          actions: function (row) {
            return SP.actionButton('📄', 'عرض الملفات', 'open', row);
          }
        });
        Array.prototype.forEach.call(body.querySelectorAll('[data-act="open"]'), function (button) {
          button.addEventListener('click', function () {
            var row = (data.rows || []).find(function (item) { return item.entityId === button.getAttribute('data-id'); });
            if (!row) return;
            filters.entityType = type;
            filters.entityId = row.entityId;
            selectValue('arType', type);
            fillEntityFilter();
            switchTab('files');
            drawFiles();
          });
        });
      }).catch(function (err) { body.innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>'; });
    }

    function switchTab(name) {
      activeTab = name;
      Array.prototype.forEach.call(view.querySelectorAll('#arTabs .tab'), function (btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === name);
      });
    }

    function draw() {
      view.querySelector('#arFilters').style.display = activeTab === 'files' ? '' : 'none';
      if (activeTab === 'files') return drawFiles();
      if (activeTab === 'folders') return drawFolders();
      return drawGroups(activeTab === 'students' ? 'student' : activeTab === 'staff' ? 'staff' : 'exam');
    }

    // ── رفع ملف ──
    function entityFieldOptions(type, selected) {
      return '<option value="">— اختر —</option>' + entityList(type).map(function (row) {
        return '<option value="' + SP.esc(row.id) + '"' + (row.id === selected ? ' selected' : '') + '>' +
          SP.esc(row.name) + '</option>';
      }).join('');
    }

    function uploadForm() {
      var body =
        '<div class="form-grid">' +
          '<div class="field"><label>الجهة المرتبطة *</label><select id="upType">' +
            '<option value="student">طالب</option><option value="staff">معلم / موظف</option>' +
            '<option value="exam">امتحان</option><option value="general">عام (غير مرتبط)</option></select></div>' +
          '<div class="field"><label>الاسم المرتبط</label><select id="upEntity"></select></div>' +
          '<div class="field"><label>عنوان المستند</label><input id="upTitle" placeholder="يُؤخذ من اسم الملف إن تُرك فارغاً"></div>' +
          '<div class="field"><label>المجلد</label><select id="upFolder"><option value="">— بدون —</option>' +
            (options.folders || []).map(function (row) {
              return '<option value="' + SP.esc(row.id) + '">' + (row.parentId ? '↳ ' : '') + SP.esc(row.name) + '</option>';
            }).join('') + '</select></div>' +
          '<div class="field"><label>التصنيف</label><input id="upCategory" list="upCatList" placeholder="مثال: هويات وجوازات">' +
            '<datalist id="upCatList">' + (options.categories || []).map(function (name) {
              return '<option value="' + SP.esc(name) + '"></option>';
            }).join('') + '</datalist></div>' +
          '<div class="field"><label>السنة الدراسية</label><select id="upYear">' + yearOptions(SP.boot.settings.currentYearId || '') + '</select></div>' +
          '<div class="field"><label>تاريخ المستند</label><input type="date" id="upDate" value="' + SP.todayIso() + '"></div>' +
          '<div class="field"><label>وسوم (مفصولة بفاصلة)</label><input id="upTags" placeholder="هوية، تخرج، عقد"></div>' +
          '<div class="field full"><label>ملاحظات</label><textarea id="upNotes" style="min-height:70px"></textarea></div>' +
          '<div class="field full"><label>الملف * (حتى 4 م.ب)</label><input type="file" id="upFile" accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.svg,.txt,.csv,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.rar,.mp4,.mp3"></div>' +
        '</div>' +
        '<div class="alert danger hidden" id="upError"></div>';
      SP.openModal({
        title: 'أرشفة مستند جديد', size: 'form', body: body,
        footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="upSave">أرشفة</button>'
      });
      var typeSelect = document.getElementById('upType');
      var entitySelect = document.getElementById('upEntity');
      function syncEntities() {
        var type = typeSelect.value;
        entitySelect.innerHTML = entityFieldOptions(type, '');
        entitySelect.disabled = type === 'general';
        if (filters.entityId && type === filters.entityType) entitySelect.value = filters.entityId;
      }
      typeSelect.value = filters.entityType && filters.entityType !== 'general' ? filters.entityType : 'student';
      typeSelect.addEventListener('change', syncEntities);
      syncEntities();
      document.getElementById('upSave').addEventListener('click', function () {
        var fileInput = document.getElementById('upFile');
        var errorBox = document.getElementById('upError');
        errorBox.classList.add('hidden');
        function fail(message) { errorBox.textContent = message; errorBox.classList.remove('hidden'); }
        if (!fileInput.files || !fileInput.files.length) return fail('اختر ملفاً للرفع');
        var file = fileInput.files[0];
        if (file.size > (options.maxBytes || 4194304)) return fail('حجم الملف يتجاوز الحد المسموح (4 م.ب)');
        var type = typeSelect.value;
        if (type !== 'general' && !entitySelect.value) return fail('اختر الاسم المرتبط بالملف');
        var button = this;
        button.disabled = true;
        var reader = new FileReader();
        reader.onerror = function () { button.disabled = false; fail('تعذر قراءة الملف'); };
        reader.onload = function () {
          SP.api('/archive/files', { method: 'POST', body: {
            fileName: file.name, mime: file.type || '', data: reader.result,
            title: document.getElementById('upTitle').value,
            entityType: type, entityId: entitySelect.value,
            folderId: document.getElementById('upFolder').value,
            category: document.getElementById('upCategory').value,
            yearId: document.getElementById('upYear').value,
            date: document.getElementById('upDate').value,
            tags: document.getElementById('upTags').value,
            notes: document.getElementById('upNotes').value
          } }).then(function (result) {
            SP.closeModal();
            SP.toast(result.message);
            return reloadAll();
          }).catch(function (err) { button.disabled = false; fail(err.message); });
        };
        reader.readAsDataURL(file);
      });
    }

    function folderForm(row) {
      row = row || {};
      SP.openModal({
        title: row.id ? 'تعديل مجلد' : 'مجلد أرشيف جديد',
        body: '<div class="form-grid">' +
          '<div class="field"><label>اسم المجلد *</label><input id="fldName" value="' + SP.esc(row.name || '') + '"></div>' +
          '<div class="field"><label>المجلد الأب</label><select id="fldParent"><option value="">— رئيسي —</option>' +
            (options.folders || []).filter(function (item) { return item.id !== row.id; }).map(function (item) {
              return '<option value="' + SP.esc(item.id) + '"' + (item.id === row.parentId ? ' selected' : '') + '>' +
                SP.esc(item.name) + '</option>';
            }).join('') + '</select></div>' +
          '<div class="field"><label>مرتبط بنوع</label><select id="fldType">' +
            '<option value="">— غير مرتبط —</option><option value="student">الطلاب</option>' +
            '<option value="staff">المعلمون والموظفون</option><option value="exam">الامتحانات</option></select></div>' +
          '<div class="field full"><label>ملاحظات</label><input id="fldNotes" value="' + SP.esc(row.notes || '') + '"></div>' +
        '</div><div class="alert danger hidden" id="fldError"></div>',
        footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="fldSave">حفظ</button>'
      });
      document.getElementById('fldType').value = row.entityType || '';
      document.getElementById('fldSave').addEventListener('click', function () {
        var name = document.getElementById('fldName').value.trim();
        var errorBox = document.getElementById('fldError');
        if (!name) { errorBox.textContent = 'اسم المجلد مطلوب'; errorBox.classList.remove('hidden'); return; }
        SP.api('/archive/folders', { method: 'POST', body: {
          id: row.id || '', name: name,
          parentId: document.getElementById('fldParent').value,
          entityType: document.getElementById('fldType').value,
          notes: document.getElementById('fldNotes').value
        } }).then(function (result) {
          SP.closeModal(); SP.toast(result.message); return reloadAll();
        }).catch(function (err) { errorBox.textContent = err.message; errorBox.classList.remove('hidden'); });
      });
    }

    function editFile(row) {
      SP.openModal({
        title: 'تعديل بيانات المستند',
        body: '<div class="form-grid">' +
          '<div class="field full"><label>العنوان *</label><input id="edTitle" value="' + SP.esc(row.title) + '"></div>' +
          '<div class="field"><label>المجلد</label><select id="edFolder"><option value="">— بدون —</option>' +
            (options.folders || []).map(function (item) {
              return '<option value="' + SP.esc(item.id) + '"' + (item.id === row.folderId ? ' selected' : '') + '>' +
                SP.esc(item.name) + '</option>';
            }).join('') + '</select></div>' +
          '<div class="field"><label>التصنيف</label><input id="edCategory" value="' + SP.esc(row.category || '') + '"></div>' +
          '<div class="field"><label>السنة</label><select id="edYear">' + yearOptions(row.yearId) + '</select></div>' +
          '<div class="field"><label>التاريخ</label><input type="date" id="edDate" value="' + SP.esc(row.date || '') + '"></div>' +
          '<div class="field"><label>وسوم</label><input id="edTags" value="' + SP.esc((row.tags || []).join('، ')) + '"></div>' +
          '<div class="field full"><label>ملاحظات</label><textarea id="edNotes" style="min-height:70px">' + SP.esc(row.notes || '') + '</textarea></div>' +
        '</div>',
        footer: '<button class="btn" data-close>إلغاء</button><button class="btn btn-primary" id="edSave">حفظ</button>'
      });
      document.getElementById('edSave').addEventListener('click', function () {
        SP.api('/archive/files/' + row.id, { method: 'POST', body: {
          title: document.getElementById('edTitle').value,
          folderId: document.getElementById('edFolder').value,
          category: document.getElementById('edCategory').value,
          yearId: document.getElementById('edYear').value,
          date: document.getElementById('edDate').value,
          tags: document.getElementById('edTags').value,
          notes: document.getElementById('edNotes').value
        } }).then(function (result) {
          SP.closeModal(); SP.toast(result.message); return reloadAll();
        }).catch(function (err) { SP.toast(err.message, 'error'); });
      });
    }

    function fetchContent(row) {
      return SP.api('/archive/files/' + row.id + '/content').then(function (result) {
        return result.data || {};
      });
    }

    function preview(row) {
      fetchContent(row).then(function (data) {
        var mime = data.mime || '';
        var uri = 'data:' + mime + ';base64,' + data.data;
        var body;
        if (row.isImage) {
          body = '<div style="text-align:center"><img src="' + uri + '" alt="" style="max-width:100%;max-height:70vh;border-radius:8px"></div>';
        } else if (row.ext === 'pdf') {
          body = '<iframe src="' + uri + '" title="' + SP.esc(row.title) + '" style="width:100%;height:70vh;border:1px solid var(--line);border-radius:8px"></iframe>' +
            '<div class="small muted" style="margin-top:6px">إن لم تظهر المعاينة، استخدم زر التنزيل.</div>';
        } else if (['txt', 'csv'].indexOf(row.ext) >= 0) {
          var text = '';
          try {
            text = decodeURIComponent(escape(window.atob(data.data))).slice(0, 200000);
          } catch (e) { text = 'تعذر عرض الملف كنص.'; }
          body = '<pre style="white-space:pre-wrap;max-height:60vh;overflow:auto;background:var(--soft);padding:12px;border-radius:8px">' + SP.esc(text) + '</pre>';
        } else {
          body = '<div class="empty"><span class="ico">' + icon(row.ext) + '</span>لا تتوفر معاينة مباشرة لهذا النوع — يمكنك تنزيل الملف.</div>';
        }
        SP.openModal({
          title: row.title, size: 'form',
          body: body + '<div class="small muted" style="margin-top:10px">' +
            SP.esc(row.fileName) + ' • ' + row.sizeText + ' • ' + SP.esc(row.date) +
            (row.entityName ? ' • ' + SP.esc(row.entityLabel) + ': ' + SP.esc(row.entityName) : '') + '</div>',
          footer: '<button class="btn" data-close>إغلاق</button><button class="btn btn-primary" id="pvDownload">⬇️ تنزيل</button>'
        });
        document.getElementById('pvDownload').addEventListener('click', function () { download(row); });
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    function download(row) {
      fetchContent(row).then(function (data) {
        var uri = 'data:' + (data.mime || 'application/octet-stream') + ';base64,' + data.data;
        var link = document.createElement('a');
        link.href = uri;
        link.download = row.fileName || row.title;
        document.body.appendChild(link);
        link.click();
        link.remove();
      }).catch(function (err) { SP.toast(err.message, 'error'); });
    }

    function removeFile(row) {
      SP.confirmBox('حذف مستند', 'سيُحذف «' + row.title + '» من الأرشيف نهائياً. هل تريد المتابعة؟', function () {
        SP.api('/archive/files/' + row.id + '/delete', { method: 'POST', body: {} })
          .then(function (result) { SP.toast(result.message); return reloadAll(); })
          .catch(function (err) { SP.toast(err.message, 'error'); });
      }, true);
    }

    function printList() {
      if (!lastRows.length) { SP.toast('لا توجد مستندات للطباعة', 'warning'); return; }
      var title = 'سجل الأرشيف الإلكتروني';
      SP.printHtml(title, '<h1>' + SP.esc(SP.settings().schoolName || '') + '</h1><h2>' + title + ' (' + lastRows.length + ')</h2>' +
        '<table><thead><tr><th>#</th><th>العنوان</th><th>الجهة</th><th>المجلد</th><th>التصنيف</th><th>السنة</th><th>الحجم</th><th>التاريخ</th></tr></thead><tbody>' +
        lastRows.map(function (row, index) {
          return '<tr><td>' + (index + 1) + '</td><td>' + SP.esc(row.title) + '</td><td>' +
            SP.esc(row.entityType === 'general' ? 'عام' : row.entityLabel + ': ' + (row.entityName || '')) + '</td><td>' +
            SP.esc(row.folderName || '—') + '</td><td>' + SP.esc(row.category || '—') + '</td><td>' +
            SP.esc(row.yearName || '—') + '</td><td>' + SP.esc(row.sizeText) + '</td><td>' + SP.esc(row.date) + '</td></tr>';
        }).join('') + '</tbody></table>');
    }

    function reloadAll() {
      return Promise.all([SP.api('/archive/options'), SP.api('/archive/overview')]).then(function (results) {
        options = results[0].data || options;
        fillStaticFilters();
        refreshKpisWith(results[1].data || {});
        draw();
      }).catch(function (err) {
        view.querySelector('#arPane').innerHTML = '<div class="alert danger">' + SP.esc(err.message) + '</div>';
      });
    }

    function refreshKpisWith(data) {
      view.querySelector('#arKpis').innerHTML =
        SP.kpi({ label: 'الملفات المؤرشفة', value: SP.fmtNum(data.files || 0), icon: '🗂️', note: (data.folders || 0) + ' مجلداً' }) +
        SP.kpi({ label: 'حجم الأرشيف', value: data.sizeText || '0', icon: '💾', kind: 'info' }) +
        SP.kpi({ label: 'طلاب لديهم مستندات', value: SP.fmtNum(data.students || 0), icon: '🎓' }) +
        SP.kpi({ label: 'معلمون وموظفون', value: SP.fmtNum(data.staff || 0), icon: '👥' }) +
        SP.kpi({ label: 'امتحانات موثقة', value: SP.fmtNum(data.exams || 0), icon: '🧾' });
    }

    // ── ربط الفلاتر ──
    var searchTimer = null;
    view.querySelector('#arQ').addEventListener('input', function () {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(function () {
        filters.q = view.querySelector('#arQ').value.trim();
        drawFiles();
      }, 300);
    });
    view.querySelector('#arType').addEventListener('change', function () {
      filters.entityType = this.value;
      filters.entityId = '';
      fillEntityFilter();
      drawFiles();
    });
    view.querySelector('#arEntity').addEventListener('change', function () { filters.entityId = this.value; drawFiles(); });
    view.querySelector('#arFolder').addEventListener('change', function () { filters.folderId = this.value; drawFiles(); });
    view.querySelector('#arCategory').addEventListener('change', function () { filters.category = this.value; drawFiles(); });
    view.querySelector('#arYear').addEventListener('change', function () { filters.yearId = this.value; drawFiles(); });
    view.querySelector('#arFrom').addEventListener('change', function () { filters.from = this.value; drawFiles(); });
    view.querySelector('#arTo').addEventListener('change', function () { filters.to = this.value; drawFiles(); });
    view.querySelector('#arReset').addEventListener('click', function () {
      filters = { q: '', entityType: '', entityId: '', folderId: '', category: '', yearId: '', from: '', to: '' };
      linked = null;
      view.querySelector('#arLinkBanner').innerHTML = '';
      fillStaticFilters();
      drawFiles();
    });
    var clearLink = view.querySelector('#arClearLink');
    if (clearLink) {
      clearLink.addEventListener('click', function () {
        filters.entityType = '';
        filters.entityId = '';
        linked = null;
        view.querySelector('#arLinkBanner').innerHTML = '';
        fillStaticFilters();
        drawFiles();
      });
    }
    Array.prototype.forEach.call(view.querySelectorAll('#arTabs .tab'), function (tab) {
      tab.addEventListener('click', function () {
        switchTab(tab.getAttribute('data-tab'));
        draw();
      });
    });
    view.querySelector('#arUpload').addEventListener('click', uploadForm);
    view.querySelector('#arFolderNew').addEventListener('click', function () { folderForm(null); });
    view.querySelector('#arPrint').addEventListener('click', printList);

    return reloadAll();
  }

  SP.register('archive', page);
})();

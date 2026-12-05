/* تعريب تسمية قارئ الشاشة المخفية الخاصة بحقول الربط (awesomplete).
   لا نلمس أي حقل إدخال أو منطق بحث، بل نستبدل نص التسمية المخفية فقط.
   المراقب خفيف: يستمع لإضافة العناصر فقط (بلا characterData)، ويدمج
   التغييرات في إطار رسم واحد ثم يفحص العقد المضافة وحدها. */
(function () {
    "use strict";

    var SEL = 'span.visually-hidden[role="status"]';
    var EN = "Begin typing for results.";
    var AR = "⌨️ ابدأ الكتابة لعرض النتائج…";

    var pending = [];
    var scheduled = false;
    var raf = window.requestAnimationFrame || function (cb) { return setTimeout(cb, 16); };

    function fix(node) {
        if (node.textContent.trim() === EN) node.textContent = AR;
    }

    function scan(node) {
        if (!node || node.nodeType !== 1) return;
        if (node.matches && node.matches(SEL)) fix(node);
        if (node.querySelectorAll) node.querySelectorAll(SEL).forEach(fix);
    }

    function flush() {
        scheduled = false;
        var nodes = pending;
        pending = [];
        nodes.forEach(scan);
    }

    function schedule(node) {
        pending.push(node);
        if (!scheduled) {
            scheduled = true;
            raf(flush);
        }
    }

    function start() {
        if (!document.body) return;
        scan(document.body);
        new MutationObserver(function (records) {
            for (var i = 0; i < records.length; i++) {
                var added = records[i].addedNodes;
                for (var j = 0; j < added.length; j++) schedule(added[j]);
            }
        }).observe(document.body, { childList: true, subtree: true });
    }

    if (window.frappe && frappe.ready) frappe.ready(start);
    else document.addEventListener("DOMContentLoaded", start);
})();

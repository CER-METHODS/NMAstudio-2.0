/*
 * NMA-KIT "Download PDF": the report shown (Detailed report or KIT summary) as a PDF, through the
 * browser's own PDF engine (print dialog, "Save as PDF"): sharp text and forest plots, several pages.
 *   - every nested table of the Detailed report is opened, all its comparisons shown
 *   - table columns are fitted to the page width (no column is cut)
 *   - the info / tip / note boxes, buttons, Dr.Bot and uploads are hidden (assets/kt.css, "kt-print")
 * Afterwards the page is put back as it was (open tables, column widths).
 * window.ktPdfPrepare / window.ktPdfRestore are also used by the tests.
 */
(function () {
    var saved = null;

    function gridApi(id) {
        return (window.dash_ag_grid && dash_ag_grid.getApiAsync) ? dash_ag_grid.getApiAsync(id) : Promise.reject();
    }

    function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

    function shownReport() {
        var expert = document.getElementById('sky_expert_page');
        return expert && getComputedStyle(expert).display !== 'none' ? 'detailed' : 'summary';
    }

    // width of the printed page content (A4 landscape, 10 mm margins), in CSS pixels
    var PRINT_WIDTH = 1040;

    function cyFit() {
        ['cytoscape_skt', 'cytoscape_skt2'].forEach(function (id) {
            var el = document.getElementById(id);
            var cy = el && el._cyreg && el._cyreg.cy;
            if (cy && el.offsetParent) { cy.resize(); cy.fit(undefined, 20); }
        });
    }

    // network graphs in the PDF: a picture of the whole graph (the live canvas is sized for the screen
    // and gets cropped when the page is laid out for printing)
    function networkPictures(on) {
        document.querySelectorAll('img.kt-print-netimg').forEach(function (i) { i.remove(); });
        if (!on) { return; }
        ['cytoscape_skt', 'cytoscape_skt2'].forEach(function (id) {
            var el = document.getElementById(id);
            var cy = el && el._cyreg && el._cyreg.cy;
            if (!cy || !el.offsetParent) { return; }
            try {
                var img = document.createElement('img');
                img.className = 'kt-print-netimg';
                img.alt = 'Network graph';
                img.src = cy.png({full: true, scale: 2, bg: '#ffffff', maxWidth: 1800, maxHeight: 1800});
                el.parentNode.insertBefore(img, el.nextSibling);
            } catch (err) { /* keep the live graph */ }
        });
    }

    function fitTextareas(on) {
        document.querySelectorAll('#kt_main_content textarea').forEach(function (t) {
            if (on) { t.dataset.ktH = t.style.height || ''; t.style.height = (t.scrollHeight + 6) + 'px'; }
            else if (t.dataset.ktH !== undefined) { t.style.height = t.dataset.ktH; delete t.dataset.ktH; }
        });
    }

    // nested tables in the PDF: columns without any entry (e.g. absolute difference before a risk is
    // given, comments) are left out; the others share the page width, none narrower than its minimum
    var MIN_WIDTH = {Treatment: 110, Graph: 240, direct: 105, indirect: 105, 'p-value': 80, Certainty: 105,
                     Comments: 130, ab_difference: 115};
    var OPTIONAL = ['Comments', 'ab_difference'];

    function fitDetailGrid(api) {
        var hide = [];
        api.getColumns().forEach(function (col) {
            var f = col.getColDef().field;
            if (OPTIONAL.indexOf(f) < 0) { return; }
            var any = false;
            api.forEachNode(function (n) {
                var v = n.data && n.data[f];
                if (v != null && String(v).trim() !== '' && !/^Enter /.test(String(v))) { any = true; }
            });
            if (!any) { hide.push(col); }
        });
        if (hide.length) { api.setColumnsVisible(hide, false); }
        var limits = api.getColumns().filter(function (c) { return c.isVisible(); }).map(function (c) {
            var f = c.getColDef().field;
            return {key: c.getColId(), minWidth: MIN_WIDTH[f] || 110};
        });
        api.sizeColumnsToFit({columnLimits: limits});
        // once more after the hidden columns are gone (fill the whole width); the forest plots follow
        // the new column width by themselves (no redraw)
        setTimeout(function () { api.sizeColumnsToFit({columnLimits: limits}); }, 250);
    }

    var job = null;       // the preparation running now ({cancelled}); Stop / restore cancel it

    // the step shown on the cover ("Opening the nested tables: 5 of 20")
    function progress(text) {
        var el = document.querySelector('#kt-pdf-overlay .kt-pdf-sub');
        if (el) { el.textContent = text; }
    }

    // the steps run one after the other with short pauses, so the page stays responsive (the cover's
    // spinner turns, Stop can be clicked) and a stopped preparation ends at the next step
    window.ktPdfPrepare = async function () {
        var report = shownReport();
        var me = {cancelled: false};
        job = me;
        saved = {report: report, expanded: [], opened: [], detailState: {}, summaryState: null};
        var mine = saved;
        document.body.classList.add('kt-print', 'kt-print-' + report, 'kt-print-sizing');
        // lay the page out at the printed width first, so tables and graphs are fitted to the page
        window.dispatchEvent(new Event('resize'));
        await wait(600);
        if (me.cancelled) { return; }
        cyFit();
        fitTextareas(true);
        try {
            if (report === 'detailed') {
                var api = await gridApi('quickstart-grid');
                var masters = [];
                api.forEachNode(function (n) { if (n.master) { masters.push(n); } });
                // open the nested tables one by one; each is fitted to the page as soon as it is open, so
                // its forest plots are drawn only once, at their final width
                for (var i = 0; i < masters.length; i++) {
                    if (me.cancelled) { return; }
                    progress('Opening the nested tables: ' + (i + 1) + ' of ' + masters.length);
                    var n = masters[i];
                    if (n.expanded) { mine.expanded.push(n.id); }
                    else { n.setExpanded(true); mine.opened.push(n.id); }
                    await wait(150);
                    var info = api.getDetailGridInfo('detail_' + n.id);
                    if (info && info.api && !mine.detailState[info.id]) {
                        mine.detailState[info.id] = info.api.getColumnState();
                        fitDetailGrid(info.api);
                    }
                }
                await wait(500);
                api.sizeColumnsToFit();
                await wait(900);
            } else {
                var sapi = await gridApi('grid_treat_compare');
                mine.summaryState = sapi.getColumnState();
                await wait(700);
                if (me.cancelled) { return; }
                // the swap button column is left out; the names get room, the outcome columns share the rest
                sapi.setColumnsVisible(['switch'], false);
                // only the outcomes chosen for the PDF (asked when there are 3 or more)
                if (Array.isArray(window.ktPdfOutcomes)) {
                    var hideCols = sapi.getColumns().filter(function (c) {
                        var m = /_out(\d+)(_label)?$/.exec(c.getColDef().field || '');
                        return m && window.ktPdfOutcomes.indexOf(Number(m[1])) < 0;
                    });
                    if (hideCols.length) { sapi.setColumnsVisible(hideCols, false); }
                }
                sapi.setColumnWidths([{key: 'Treatment', newWidth: 165}, {key: 'Reference', newWidth: 165}]);
                await wait(600);
            }
            if (!me.cancelled) { cyFit(); networkPictures(true); }
        } catch (err) { /* grids not ready: print what is there */ }
    };

    window.ktPdfRestore = function () {
        if (job) { job.cancelled = true; job = null; }
        var s = saved;
        saved = null;
        document.body.classList.remove('kt-print', 'kt-print-detailed', 'kt-print-summary', 'kt-print-sizing');
        fitTextareas(false);
        networkPictures(false);
        window.dispatchEvent(new Event('resize'));
        setTimeout(cyFit, 500);
        if (!s) { return; }
        if (s.report === 'detailed') {
            gridApi('quickstart-grid').then(function (api) {
                api.forEachDetailGridInfo(function (info) {
                    var st = s.detailState[info.id];
                    if (info.api && st) { info.api.applyColumnState({state: st, applyOrder: true}); }
                });
                // close the nested tables opened for the PDF (the ones the user had open stay open)
                api.forEachNode(function (n) {
                    if (n.master && n.expanded && s.expanded.indexOf(n.id) < 0) { n.setExpanded(false); }
                });
            }).catch(function () {});
        } else if (s.summaryState) {
            gridApi('grid_treat_compare').then(function (api) {
                api.applyColumnState({state: s.summaryState, applyOrder: true});
            }).catch(function () {});
        }
    };

    window.addEventListener('afterprint', function () { window.ktPdfRestore(); });

    // while the PDF is prepared: a white cover in front of the page (the page changes are not seen) with a
    // spinning icon and a Stop button; Stop puts the page back and no save dialog opens
    var run = 0;          // number of the current preparation (a stopped one is ignored when it ends)

    function cover(on) {
        var c = document.getElementById('kt-pdf-overlay');
        if (on && !c) {
            c = document.createElement('div');
            c.id = 'kt-pdf-overlay';
            c.innerHTML = '<div class="kt-pdf-card" role="status" aria-live="polite">' +
                '<span class="kt-pdf-spinner"></span>' +
                '<div><div class="kt-pdf-title">Preparing the PDF…</div>' +
                '<div class="kt-pdf-sub">Laying out the report for the page</div></div>' +
                '<button type="button" id="kt-pdf-stop" class="kt-pdf-stop" title="Stop preparing the PDF">Stop</button>' +
                '</div>';
            document.body.appendChild(c);
        }
        if (c) { c.style.display = on ? 'flex' : 'none'; }
        var b = document.getElementById('kt-pdf-button');
        if (b) { b.disabled = on; }
    }

    document.addEventListener('click', function (e) {
        var stop = e.target.closest && e.target.closest('#kt-pdf-stop');
        if (stop) {
            e.preventDefault();
            run += 1;               // the running preparation will not open the save dialog
            window.ktPdfRestore();
            setTimeout(function () { cover(false); }, 700);   // page back first, then the cover goes
            return;
        }
        var b = e.target.closest && e.target.closest('#kt-pdf-button');
        if (!b || b.disabled) { return; }
        e.preventDefault();
        window.ktPdfOutcomes = null;
        if (shownReport() === 'summary') {
            summaryOutcomes().then(function (outs) {
                if (outs.length >= (window.ktPdfMinOutcomes || 3)) { chooseOutcomes(outs); }
                else { startPdf(); }
            });
            return;
        }
        startPdf();
    });

    // ---------- KIT summary with 3 or more outcomes: which two go in the PDF ----------
    // (two outcomes fit the width of a page; more would make the numbers unreadable)
    function summaryOutcomes() {
        return gridApi('grid_treat_compare').then(function (api) {
            var outs = [];
            (api.getColumnDefs() || []).forEach(function (g) {
                if (!g.children) { return; }
                var f = (g.children[0] || {}).field || '';
                var m = /_out(\d+)/.exec(f);
                if (m) { outs.push({index: Number(m[1]), name: g.headerName || ('Outcome ' + m[1])}); }
            });
            return outs;
        }).catch(function () { return []; });
    }

    function chooseOutcomes(outs) {
        var c = document.getElementById('kt-pdf-choose');
        if (!c) {
            c = document.createElement('div');
            c.id = 'kt-pdf-choose';
            document.body.appendChild(c);
        }
        var items = outs.map(function (o, i) {
            return '<label class="kt-pdf-out"><input type="checkbox" value="' + o.index + '"' + (i < 2 ? ' checked' : '') +
                '> <span>' + String(o.name).replace(/</g, '&lt;') + '</span></label>';
        }).join('');
        c.innerHTML = '<div class="kt-pdf-card kt-pdf-choose-card" role="dialog" aria-modal="true">' +
            '<div class="kt-pdf-title">Which outcomes should the PDF include?</div>' +
            '<div class="kt-pdf-sub">Choose two outcomes, so that the table fits the width of the page. ' +
            'For the other outcomes, download another PDF.</div>' +
            '<div class="kt-pdf-outs">' + items + '</div>' +
            '<div class="kt-pdf-choose-actions">' +
            '<button type="button" id="kt-pdf-choose-cancel" class="kt-pdf-stop">Cancel</button>' +
            '<button type="button" id="kt-pdf-choose-ok" class="kt-pdf-go">Download PDF</button></div></div>';
        c.style.display = 'flex';
        var boxes = Array.prototype.slice.call(c.querySelectorAll('input[type=checkbox]'));
        function sync() {
            var n = boxes.filter(function (x) { return x.checked; }).length;
            boxes.forEach(function (x) { x.disabled = !x.checked && n >= 2; });   // at most two
            c.querySelector('#kt-pdf-choose-ok').disabled = n === 0;
        }
        boxes.forEach(function (x) { x.addEventListener('change', sync); });
        sync();
        c.querySelector('#kt-pdf-choose-cancel').onclick = function () { c.style.display = 'none'; };
        c.querySelector('#kt-pdf-choose-ok').onclick = function () {
            window.ktPdfOutcomes = boxes.filter(function (x) { return x.checked; }).map(function (x) { return Number(x.value); });
            c.style.display = 'none';
            startPdf();
        };
    }

    function startPdf() {
        var mine = ++run;
        cover(true);
        progress('Laying out the report for the page');
        window.ktPdfPrepare().then(function () {
            if (mine !== run) { return; }   // stopped meanwhile
            cyFit();                        // network graphs centred in their boxes at the final size
            setTimeout(function () {
                if (mine !== run) { return; }
                cover(false);
                window.print();
            }, 400);
        });
    }
})();

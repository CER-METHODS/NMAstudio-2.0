// The file type of downloaded figures, chosen on the Results page ("Downloads", Figures: PNG / SVG / JPEG; a
// dropdown kept in the browser by Dash persistence): used by every figure download of the app. PNG by default.
// The file type of downloaded tables (Results page, "Downloads", Tables: CSV / Excel). CSV by default.
window.nmaTableFormat = function () {
    try {
        var v = JSON.parse(window.localStorage.getItem('_dash_persistence.download-table-format.value.true') || 'null');
        return (Array.isArray(v) && v[0] === 'xlsx') ? 'xlsx' : 'csv';
    } catch (e) {
        return 'csv';
    }
};

window.nmaFigureFormat = function () {
    try {
        var v = JSON.parse(window.localStorage.getItem('_dash_persistence.download-figure-format.value.true') || 'null');
        var f = Array.isArray(v) ? v[0] : null;
        return (f === 'svg' || f === 'jpeg' || f === 'png') ? f : 'png';
    } catch (e) {
        return 'png';
    }
};

/*
 * The same buttons for every graph (Results, NMA-KIT, pop-up windows): one "Download" button and
 * "+" / "−" to zoom in and out. Plotly's own toolbar is switched off (graph_config in
 * tools/ui_components.py). The buttons are made by zoom_buttons / graph_download_button in
 * tools/ui_components.py and find their graph through data-* attributes:
 *   data-zoom="in|out" + data-zoom-target = "box" (graphs of the box the button is in) or a CSS selector
 *   data-download-target = CSS selector of a Plotly graph, data-download-name = file name
 * The small forest plots in the cells of the NMA-KIT tables are not touched.
 */
(function () {
    var ZOOM_IN = 0.8, ZOOM_OUT = 1.25;

    function visible(el) { return !!el && el.offsetParent !== null; }

    function plotlyIn(root) {
        var list = [];
        if (!root) { return list; }
        if (root.classList && root.classList.contains('js-plotly-plot')) { list.push(root); }
        root.querySelectorAll && root.querySelectorAll('.js-plotly-plot').forEach(function (g) { list.push(g); });
        return list.filter(function (g) { return visible(g) && !g.closest('.ag-cell'); });
    }

    function cyOf(el) {
        if (!el) { return null; }
        if (el._cyreg && el._cyreg.cy) { return el._cyreg.cy; }
        var inner = el.querySelector && el.querySelector('[id]');
        return inner && inner._cyreg && inner._cyreg.cy || null;
    }

    function boxOf(btn) {
        return btn.closest('#one-half-1, #one-half-2, #one-half-3, .modal-content, .ui-card, .tab3_col, .tab3_col2');
    }

    function targets(btn, attr) {
        var sel = btn.getAttribute(attr);
        if (sel === 'box') { return [boxOf(btn)]; }
        return Array.prototype.slice.call(document.querySelectorAll(sel));
    }

    // ---------- zoom ----------
    function zoomPlotly(gd, f) {
        var fl = gd._fullLayout;
        if (!fl || !window.Plotly) { return; }
        var upd = {};
        Object.keys(fl).forEach(function (key) {
            if (!/^[xy]axis\d*$/.test(key)) { return; }
            var ax = fl[key];
            if (!ax || ax.fixedrange || !Array.isArray(ax.range) || ax.type === 'date') { return; }
            var a = Number(ax.range[0]), b = Number(ax.range[1]);
            if (!isFinite(a) || !isFinite(b)) { return; }
            var c = (a + b) / 2, h = (b - a) / 2 * f;
            upd[key + '.range'] = [c - h, c + h];
            upd[key + '.autorange'] = false;
        });
        if (Object.keys(upd).length) { window.Plotly.relayout(gd, upd).catch(function () {}); }
    }

    function zoomCy(cy, f) {
        var level = cy.zoom() / f;
        level = Math.max(cy.minZoom(), Math.min(cy.maxZoom(), level));
        cy.zoom({level: level, renderedPosition: {x: cy.width() / 2, y: cy.height() / 2}});
    }

    function zoom(btn) {
        var f = btn.getAttribute('data-zoom') === 'in' ? ZOOM_IN : ZOOM_OUT;
        targets(btn, 'data-zoom-target').forEach(function (t) {
            var cy = cyOf(t);
            if (cy) { zoomCy(cy, f); return; }
            plotlyIn(t).forEach(function (gd) { zoomPlotly(gd, f); });
        });
    }

    // ---------- download (white background, never transparent) ----------
    function download(btn) {
        var gd = plotlyIn(targets(btn, 'data-download-target')[0])[0];
        if (!gd || !window.Plotly) { return; }
        var fl = gd._fullLayout || {};
        var layout = Object.assign({}, gd.layout, {paper_bgcolor: '#ffffff', plot_bgcolor: '#ffffff'});
        // sharp images (scale 3), but within what browsers can draw: very tall figures (e.g. the CINeMA bars of
        // ~190 comparisons, 5000 px) at scale 3 were blank in some browsers (Safari: at most ~16 million pixels)
        var w = fl.width || 700, h = fl.height || 450;
        var scale = Math.max(1, Math.min(3, Math.sqrt(16e6 / (w * h)), 16000 / Math.max(w, h)));
        window.Plotly.downloadImage({data: gd.data, layout: layout},
            {format: window.nmaFigureFormat(), scale: scale,
             filename: btn.getAttribute('data-download-name') || 'nmastudio_graph', width: w, height: h});
    }

    document.addEventListener('click', function (e) {
        var z = e.target.closest && e.target.closest('[data-zoom]');
        if (z) { e.preventDefault(); zoom(z); return; }
        var d = e.target.closest && e.target.closest('[data-download-target]');
        if (d) { e.preventDefault(); download(d); }
    });

    // "box" zoom buttons: only while the box shows a graph (not for tables)
    function syncBoxButtons() {
        document.querySelectorAll('[data-zoom-group="box"]').forEach(function (g) {
            var show = plotlyIn(boxOf(g)).length > 0;
            g.style.display = show ? '' : 'none';
        });
    }
    var t = null;
    new MutationObserver(function () { clearTimeout(t); t = setTimeout(syncBoxButtons, 150); })
        .observe(document.documentElement, {childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class']});
    document.addEventListener('DOMContentLoaded', syncBoxButtons);
})();


// Double-click on a graph of a pop-up window (e.g. NMA-KIT: the large forest plot, direct and indirect
// evidence): back to the view the graph opened with. These figures set their axis ranges themselves
// (room for the value columns, the range of equivalence...); Plotly's own reset found no starting view
// after a zoom or a drag and autoscaled them instead, cutting parts off. The ranges of each new figure are
// kept and put back right after Plotly's double-click.
(function () {
    var AXES = ['xaxis', 'yaxis'];

    function remember(gd) {
        // a new figure from the server comes with a new layout object (zooming changes the same one)
        if (gd.__nmaViewLayout === gd.layout) { return; }
        gd.__nmaViewLayout = gd.layout;
        var view = {};
        AXES.forEach(function (k) {
            var ax = gd._fullLayout && gd._fullLayout[k];
            var own = gd.layout && gd.layout[k];
            // only axes with a range set by the figure (not autoscaled)
            if (ax && own && Array.isArray(own.range) && own.autorange !== true) {
                view[k + '.range'] = ax.range.slice();
                view[k + '.autorange'] = false;
            }
        });
        gd.__nmaView = Object.keys(view).length ? view : null;
    }

    function hook(gd) {
        if (gd.__nmaViewHooked || !gd.on) { return; }
        gd.__nmaViewHooked = true;
        gd.on('plotly_afterplot', function () { remember(gd); });
        gd.on('plotly_doubleclick', function () {
            if (!gd.__nmaView || !window.Plotly) { return; }
            var view = JSON.parse(JSON.stringify(gd.__nmaView));
            setTimeout(function () { window.Plotly.relayout(gd, view); }, 0);
        });
        if (gd._fullLayout) { remember(gd); }
    }

    function scan() {
        document.querySelectorAll('.nma-modal .js-plotly-plot').forEach(function (gd) {
            if (!gd.closest('.ag-cell')) { hook(gd); }
        });
    }
    setInterval(scan, 700);
})();


// CINeMA evaluation page: the network box stretches to the height of the domain boxes next to it (as on the Results
// page), which changes when their charts are drawn or a box is expanded: the graph follows its frame's size.
(function () {
    var watched = null, timer = null;
    function fit(el) {
        var cy = el && el._cyreg && el._cyreg.cy;
        if (!cy) { return; }
        cy.resize();
        cy.fit(undefined, 30);
    }
    function hook() {
        var el = document.getElementById('cytoscape_cinema');
        if (!el || el === watched || !window.ResizeObserver) { return; }
        watched = el;
        var last = 0;
        new ResizeObserver(function () {
            var h = el.getBoundingClientRect().height;
            if (Math.abs(h - last) < 4) { return; }
            last = h;
            clearTimeout(timer);
            timer = setTimeout(function () { fit(el); }, 150);
        }).observe(el);
    }
    setInterval(hook, 1000);
})();

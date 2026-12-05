/*
 * Results page and CINeMA evaluation page: drag the handle at the bottom of a box (network graph box and the
 * results / domain boxes) up or down to make the box shorter or taller, like the PICOS box of NMA-KIT. The graph (or table) shown in the
 * box is resized, so the box follows it. The height of each graph is remembered while the page is open
 * (also when the graph is drawn again). Styles: .nma-box-resize in assets/results.css.
 */
(function () {
    var BOXES = '#one-half-1, #one-half-2, #one-half-3, .cinema-page .cinema-box';
    var MIN = 180;
    var heights = {};         // graph / table id -> chosen height (px)

    function visible(el) { return !!el && el.offsetParent !== null; }

    // what a box shows: the network graph, else its largest visible graph, else its largest table
    function targetOf(box) {
        var cy = box.querySelector('#cytoscape, #cytoscape_cinema');
        if (visible(cy)) { return {kind: 'cy', el: cy, key: cy.id}; }
        // an AG Grid table with its own height (e.g. the ROB-MEN tables of the CINeMA page): the table is resized
        var grid = Array.prototype.find.call(box.querySelectorAll('.cinema-rb-grid'), visible);
        if (grid) { return {kind: 'grid', el: grid, key: 'grid:' + grid.id}; }
        var best = null, area = 0;
        box.querySelectorAll('.js-plotly-plot').forEach(function (g) {
            if (!visible(g) || g.closest('.ag-cell')) { return; }
            var r = g.getBoundingClientRect();
            if (r.width * r.height > area) { area = r.width * r.height; best = g; }
        });
        if (best) {
            // a graph in its own scroll area (e.g. long forest plots): the scroll area is resized
            for (var a = best.parentElement; a && a !== box; a = a.parentElement) {
                var oy = getComputedStyle(a).overflowY;
                if ((oy === 'auto' || oy === 'scroll') && a.clientHeight > 100) {
                    // (content: the scroll area is never made taller than the graph it shows)
                    return {kind: 'table', el: a, content: best,
                            key: 'scroll:' + ((best.parentElement && best.parentElement.id) || best.id)};
                }
            }
            return {kind: 'plot', el: best, key: (best.parentElement && best.parentElement.id) || best.id};
        }
        box.querySelectorAll('.dash-spreadsheet-container').forEach(function (t) {
            if (!visible(t)) { return; }
            var r = t.getBoundingClientRect();
            if (r.width * r.height > area) { area = r.width * r.height; best = t; }
        });
        if (best) {
            var holder = best.closest('[id]');
            return {kind: 'table', el: best, key: holder ? holder.id : 'table'};
        }
        return null;
    }

    function apply(t, h) {
        h = Math.max(MIN, Math.round(h));
        if (t.kind === 'cy') {
            // stronger than the layout rules that make the graph fill a tall box
            t.el.style.setProperty('height', h + 'px', 'important');
            t.el.style.setProperty('min-height', '0', 'important');
            t.el.style.setProperty('flex', '0 0 auto', 'important');
            var cy = t.el._cyreg && t.el._cyreg.cy;
            if (cy) { cy.resize(); }
        } else if (t.kind === 'plot') {
            // the graph containers have their own height limits (e.g. 51% of the window): lifted
            var p = t.el.parentElement;
            if (p) { p.style.height = h + 'px'; p.style.maxHeight = 'none'; p.style.minHeight = '0'; }
            t.el.style.height = h + 'px';
            t.el.style.maxHeight = 'none';
            // wrappers with a fixed height (e.g. the transitivity plot) follow the graph
            var box = t.el.closest('#one-half-1, #one-half-2, #one-half-3');
            for (var w = p && p.parentElement; w && w !== box; w = w.parentElement) {
                if (/height:\s*\d/.test(w.getAttribute('style') || '')) {
                    w.style.height = 'auto';
                    w.style.maxHeight = 'none';
                }
            }
            if (window.Plotly) { window.Plotly.relayout(t.el, {height: h}).catch(function () {}); }
        } else if (t.kind === 'grid') {
            t.el.style.height = h + 'px';
            t.el.style.maxHeight = 'none';
        } else {
            if (t.content) { h = Math.min(h, Math.max(MIN, Math.ceil(t.content.getBoundingClientRect().height) + 2)); }
            t.el.style.height = h + 'px';
            t.el.style.maxHeight = h + 'px';
            t.el.style.overflow = 'auto';
        }
    }

    function addHandle(box) {
        if (!box || box.querySelector(':scope > .nma-box-resize')) { return; }
        var hd = document.createElement('div');
        hd.className = 'nma-box-resize';
        hd.title = 'Drag up or down to make this box shorter or taller';
        hd.innerHTML = '<span></span>';
        box.appendChild(hd);
        hd.addEventListener('pointerdown', function (e) {
            var t = targetOf(box);
            if (!t) { return; }
            e.preventDefault();
            hd.setPointerCapture(e.pointerId);
            hd.classList.add('is-dragging');
            var y0 = e.clientY, h0 = t.el.getBoundingClientRect().height, frame = null, last = h0;
            function move(ev) {
                last = h0 + (ev.clientY - y0);
                if (frame) { return; }
                frame = requestAnimationFrame(function () { frame = null; apply(t, last); });
            }
            function up() {
                hd.removeEventListener('pointermove', move);
                hd.removeEventListener('pointerup', up);
                hd.removeEventListener('pointercancel', up);
                hd.classList.remove('is-dragging');
                apply(t, last);
                heights[t.key] = Math.max(MIN, Math.round(last));
            }
            hd.addEventListener('pointermove', move);
            hd.addEventListener('pointerup', up);
            hd.addEventListener('pointercancel', up);
        });
    }

    // a graph drawn again (new figure from the server) keeps the height chosen for it
    function keepHeights() {
        document.querySelectorAll('#result_page .js-plotly-plot').forEach(function (g) {
            if (g.__nmaKeepH || !g.on) { return; }
            g.__nmaKeepH = true;
            g.on('plotly_afterplot', function () {
                var key = (g.parentElement && g.parentElement.id) || g.id;
                var h = heights[key];
                var fl = g._fullLayout || {};
                if (h && Math.abs((fl.height || 0) - h) > 2) { apply({kind: 'plot', el: g, key: key}, h); }
            });
        });
    }

    function scan() {
        document.querySelectorAll(BOXES).forEach(addHandle);
        keepHeights();
    }

    new MutationObserver(scan).observe(document.documentElement, {childList: true, subtree: true});
    document.addEventListener('DOMContentLoaded', scan);
})();

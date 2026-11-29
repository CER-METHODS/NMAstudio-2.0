/*
 * NMA-KIT tables: when typing starts in an editable cell, show a blinking cursor.
 * - placeholder text stored in the cell ("Enter a number", "Enter a value for lower", ...) is cleared;
 * - otherwise the cursor goes to the end of the text instead of selecting all of it.
 * (One click starts editing: singleClickEdit in tools/kt_table_advance.py and the detail grid options.)
 */
(function () {
    document.addEventListener('focusin', function (e) {
        var el = e.target;
        if (!el || !el.closest || !el.closest('.ag-cell') || !el.closest('.nma-kt')) { return; }
        if (el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA') { return; }
        // after AG Grid has finished starting the editor (it selects the text itself)
        function fix() {
            if (/^Enter a\b/i.test(el.value || '')) {
                el.value = '';
                el.dispatchEvent(new Event('input', {bubbles: true}));
            }
            var end = (el.value || '').length;
            try { el.setSelectionRange(end, end); } catch (err) { /* number inputs */ }
        }
        setTimeout(fix, 30);
        setTimeout(fix, 120);
    });
})();

/*
 * NMA-KIT tables grow with their rows (no scrolling up and down inside them). When the mouse or
 * trackpad scrolls mostly up/down over a table, scroll the page: AG Grid would otherwise take the
 * gesture for sideways scrolling (trackpad gestures always include a little sideways movement) and
 * the page would not move. Mostly sideways gestures still scroll the table sideways.
 * (Chrome sends a gesture with any sideways part to the element that can scroll sideways.)
 */
(function () {
    document.addEventListener('wheel', function (e) {
        var grid = e.target && e.target.closest && e.target.closest('.nma-kt .ag-root-wrapper');
        if (!grid) { return; }
        // sideways (or Shift + wheel) over a header row: AG Grid does not scroll there, so scroll the table
        var sideways = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : (e.shiftKey ? e.deltaY : 0);
        if (sideways && e.target.closest('.ag-header')) {
            // this table's own scroller (an open nested table has its own one inside)
            var hv = Array.prototype.find.call(grid.querySelectorAll('.ag-body-horizontal-scroll-viewport'),
                function (v) { return v.closest('.ag-root-wrapper') === grid; });
            if (hv && hv.scrollWidth > hv.clientWidth + 2) {
                e.preventDefault();
                e.stopPropagation();
                hv.scrollLeft += sideways * (e.deltaMode === 1 ? 16 : 1);
            }
            return;
        }
        if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) { return; }  // sideways: let the table scroll
        var body = grid.querySelector('.ag-body-viewport');
        if (body && body.scrollHeight > body.clientHeight + 2) { return; }  // a table that scrolls itself
        // the browser would hand the whole gesture to the table (it can scroll sideways) and drop the
        // up/down part: scroll ourselves - first a box around the table that scrolls on its own
        // (e.g. the KIT summary table, max 1000px high), then the page
        e.preventDefault();
        e.stopPropagation();
        var factor = e.deltaMode === 1 ? 16 : (e.deltaMode === 2 ? window.innerHeight : 1);
        var dy = e.deltaY * factor;
        var box = grid.parentElement;
        while (box && box !== document.body && box !== document.documentElement) {
            var ov = getComputedStyle(box).overflowY;
            if ((ov === 'auto' || ov === 'scroll') && box.scrollHeight > box.clientHeight + 2) {
                var canMove = dy < 0 ? box.scrollTop > 0 : box.scrollTop + box.clientHeight < box.scrollHeight - 1;
                if (canMove) { box.scrollTop += dy; return; }
            }
            box = box.parentElement;
        }
        window.scrollBy(0, dy);
    }, {capture: true, passive: false});
})();

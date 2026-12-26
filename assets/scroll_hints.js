/*
 * Scroll hints: whenever a box has more content below or to the right (forest plots, tables,
 * AG Grid tables, windows), show a soft fade at that edge and a small "More below" / "More" button
 * that scrolls it. Hints disappear when the end is reached. Works on every page of the app
 * (.nma-modern) and in open windows (.modal.show). Styles: .nma-scroll-* in assets/theme.css.
 */
(function () {
    var MIN_SIZE = 80;      // ignore tiny scrollers
    var SLACK = 4;          // px of overflow that does not count
    var hints = new Map();  // element -> {down, right, fadeDown, fadeRight}
    var pending = false;

    function isScrollable(el, axis) {
        var cs = getComputedStyle(el);
        var ov = axis === 'y' ? cs.overflowY : cs.overflowX;
        if (ov !== 'auto' && ov !== 'scroll' && ov !== 'overlay') { return false; }
        return axis === 'y'
            ? el.scrollHeight > el.clientHeight + SLACK
            : el.scrollWidth > el.clientWidth + SLACK;
    }

    // AG Grid scrolls horizontally with a separate (often zero-height) scroller
    function agHorizontal(el) {
        if (!el.classList.contains('ag-body-horizontal-scroll-viewport')) { return null; }
        return el.closest('.ag-root-wrapper') || null;
    }

    function make(cls, text) {
        var d = document.createElement('div');
        d.className = cls;
        if (text) { d.innerHTML = text; }
        d.style.display = 'none';
        document.body.appendChild(d);
        return d;
    }

    function ensure(el) {
        var h = hints.get(el);
        if (h) { return h; }
        h = {
            fadeDown: make('nma-scroll-fade nma-scroll-fade-down'),
            fadeRight: make('nma-scroll-fade nma-scroll-fade-right'),
            down: make('nma-scroll-hint nma-scroll-hint-down', 'More below <span aria-hidden="true">↓</span>'),
            right: make('nma-scroll-hint nma-scroll-hint-right', 'More <span aria-hidden="true">→</span>'),
        };
        h.down.setAttribute('role', 'button');
        h.right.setAttribute('role', 'button');
        h.down.title = 'Scroll down to see more';
        h.right.title = 'Scroll right to see more';
        h.down.addEventListener('click', function () {
            el.scrollBy({top: Math.max(120, el.clientHeight * 0.8), behavior: 'smooth'});
        });
        h.right.addEventListener('click', function () {
            el.scrollBy({left: Math.max(120, el.clientWidth * 0.8), behavior: 'smooth'});
        });
        hints.set(el, h);
        return h;
    }

    function hide(h) {
        h.down.style.display = h.right.style.display = 'none';
        h.fadeDown.style.display = h.fadeRight.style.display = 'none';
    }

    function drop(el) {
        var h = hints.get(el);
        if (!h) { return; }
        [h.down, h.right, h.fadeDown, h.fadeRight].forEach(function (n) { n.remove(); });
        hints.delete(el);
    }

    function visibleBox(el) {
        if (!el.isConnected || !el.offsetParent && getComputedStyle(el).position !== 'fixed') { return null; }
        var r = el.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) { return null; }
        return r;
    }

    function place(el) {
        var h = hints.get(el);
        if (!h) { return; }
        var modal = document.querySelector('.modal.show');
        var frame = agHorizontal(el) || el;  // where the hint is drawn
        var r = visibleBox(frame);
        if (!r || (modal && !modal.contains(el))) { hide(h); return; }
        var vh = window.innerHeight, vw = window.innerWidth;
        var onScreen = r.bottom > 40 && r.top < vh - 20 && r.right > 0 && r.left < vw;
        if (!onScreen) { hide(h); return; }
        var z = modal ? 1065 : 900;

        var canDown = el.scrollHeight > el.clientHeight + SLACK &&
            el.scrollTop + el.clientHeight < el.scrollHeight - SLACK && !agHorizontal(el);
        var agInner = !!el.closest('.ag-root-wrapper') && !agHorizontal(el);
        var canRight = !agInner && el.scrollWidth > el.clientWidth + SLACK &&
            el.scrollLeft + el.clientWidth < el.scrollWidth - SLACK;

        // bottom edge (only when the bottom of the box is on screen)
        var bottomVisible = r.bottom <= vh + 2;
        if (canDown && bottomVisible) {
            var w = Math.min(r.width, el.clientWidth || r.width);
            Object.assign(h.fadeDown.style, {display: 'block', left: r.left + 'px', width: w + 'px',
                top: (r.top + Math.min(r.height, el.clientHeight || r.height) - 34) + 'px', zIndex: z});
            h.down.style.display = 'flex';
            var dw = h.down.offsetWidth || 110;
            Object.assign(h.down.style, {left: (r.left + w / 2 - dw / 2) + 'px',
                top: (r.top + Math.min(r.height, el.clientHeight || r.height) - 36) + 'px', zIndex: z + 1});
        } else {
            h.down.style.display = h.fadeDown.style.display = 'none';
        }

        // right edge
        if (canRight) {
            var top = Math.max(r.top, 0), bottom = Math.min(r.bottom, vh);
            var hgt = Math.max(0, bottom - top);
            Object.assign(h.fadeRight.style, {display: 'block', top: top + 'px', height: hgt + 'px',
                left: (r.right - 34) + 'px', zIndex: z});
            h.right.style.display = 'flex';
            var rw = h.right.offsetWidth || 70;
            // AG Grid tables: at the table's own header row, so a nested table's hint does not
            // sit on top of its parent table's hint
            var hintTop = agHorizontal(el) ? Math.max(r.top + 8, 8) : (top + hgt / 2 - 14);
            Object.assign(h.right.style, {left: (r.right - rw - 8) + 'px',
                top: hintTop + 'px', zIndex: z + 1});
        } else {
            h.right.style.display = h.fadeRight.style.display = 'none';
        }
    }

    function scan() {
        pending = false;
        var roots = document.querySelectorAll('.nma-modern, .modal.show');
        var found = new Set();
        roots.forEach(function (root) {
            root.querySelectorAll('div, ul, pre').forEach(function (el) {
                if (el.scrollHeight <= el.clientHeight + SLACK && el.scrollWidth <= el.clientWidth + SLACK) { return; }
                var ag = agHorizontal(el);
                var size = ag ? ag.getBoundingClientRect() : el.getBoundingClientRect();
                if (size.width < MIN_SIZE || size.height < (ag ? 40 : MIN_SIZE)) { return; }
                // AG Grid: sideways scrolling only through its own horizontal scroller (one hint per table)
                if (el.closest('.ag-root-wrapper') && !ag) {
                    if (isScrollable(el, 'y')) { found.add(el); }
                    return;
                }
                if (isScrollable(el, 'y') || isScrollable(el, 'x')) { found.add(el); }
            });
        });
        found.forEach(function (el) { ensure(el); place(el); });
        Array.from(hints.keys()).forEach(function (el) { if (!found.has(el)) { drop(el); } });
    }

    function schedule() {
        if (pending) { return; }
        pending = true;
        setTimeout(scan, 400);
    }

    function reposition() {
        hints.forEach(function (_h, el) { place(el); });
    }

    var frame = null;
    function onScroll() {
        if (frame) { return; }
        frame = requestAnimationFrame(function () { frame = null; reposition(); });
    }

    function isOwn(node) {
        return node && node.classList && (node.classList.contains('nma-scroll-hint') || node.classList.contains('nma-scroll-fade'));
    }
    new MutationObserver(function (mutations) {
        // ignore changes made by the hints themselves
        var relevant = mutations.some(function (m) {
            if (isOwn(m.target)) { return false; }
            if (m.type === 'childList') {
                var nodes = Array.prototype.slice.call(m.addedNodes).concat(Array.prototype.slice.call(m.removedNodes));
                if (nodes.length && nodes.every(isOwn)) { return false; }
            }
            return true;
        });
        if (relevant) { schedule(); }
    }).observe(document.documentElement, {childList: true, subtree: true, attributes: true,
                                           attributeFilter: ['style', 'class', 'open']});
    // a <details> opened or closed (e.g. "Show them"): its boxes appear or disappear without other changes
    document.addEventListener('toggle', schedule, true);
    document.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', schedule);
    document.addEventListener('DOMContentLoaded', schedule);
    setInterval(scan, 2500);
})();

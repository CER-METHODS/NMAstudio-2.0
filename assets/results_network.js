/*
 * Results page, "Forest plots" section: a clicked treatment (node) and a clicked comparison (edge)
 * stay selected together, so the network forest plot (node = reference) and the pairwise forest
 * plot (edge) can be seen at the same time. Normally a plain click selects only the clicked item.
 * Clicking the white space of the graph frame still clears everything.
 */
(function () {
    function forestSectionShown() {
        var label = document.querySelector('#result_selected .Select-value-label');
        return !!label && label.textContent.trim() === 'Forest plots';
    }

    function attach(cy) {
        if (cy.__nmaKeepPair) { return; }
        cy.__nmaKeepPair = true;
        var lastNode = null;
        var lastEdge = null;

        cy.on('tap', function (evt) {
            if (evt.target === cy) { lastNode = null; lastEdge = null; return; }   // white space: clear
            if (!forestSectionShown() || evt.originalEvent && evt.originalEvent.shiftKey) {
                lastNode = null; lastEdge = null; return;                           // normal behaviour
            }
            var t = evt.target;
            var isNode = t.isNode && t.isNode();
            var keep = isNode ? lastEdge : lastNode;
            if (isNode) { lastNode = t.id(); } else { lastEdge = t.id(); }
            if (!keep) { return; }
            // after cytoscape's own single-selection has run, re-select the other kind of item
            setTimeout(function () {
                var el = cy.getElementById(keep);
                if (el && el.length && !el.selected()) { el.select(); }
            }, 0);
        });
    }

    function scan() {
        var el = document.getElementById('cytoscape');
        var cy = el && el._cyreg && el._cyreg.cy;
        if (cy) { attach(cy); }
    }

    new MutationObserver(scan).observe(document.documentElement, {childList: true, subtree: true});
    document.addEventListener('DOMContentLoaded', scan);
})();

/*
 * All network graphs (Results and NMA-KIT): zoom with the mouse wheel in small steps
 * (dash-cytoscape 0.2 cannot set wheelSensitivity, so it is set on the graph's renderer).
 */
(function () {
    var IDS = ['cytoscape', 'modal-cytoscape', 'cytoscape_skt', 'cytoscape_skt2'];
    function tune() {
        IDS.forEach(function (id) {
            var el = document.getElementById(id);
            var cy = el && el._cyreg && el._cyreg.cy;
            if (!cy || cy.__nmaWheel) { return; }
            var r = cy.renderer && cy.renderer();
            if (r) { r.wheelSensitivity = 0.3; cy.__nmaWheel = true; }
        });
    }
    new MutationObserver(tune).observe(document.documentElement, {childList: true, subtree: true});
    document.addEventListener('DOMContentLoaded', tune);
})();

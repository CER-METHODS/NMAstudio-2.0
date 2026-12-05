// Network graphs (Results: #cytoscape, its expanded window #modal-cytoscape; NMA-KIT: #cytoscape_skt,
// #cytoscape_skt2): the node positions the user drags are kept, also after changing page or reloading.
//
// - dropping a node saves the positions of all nodes (localStorage, per set of interventions, so another
//   dataset never gets them), shared by all the graphs: a change on Results is used in NMA-KIT too, and
//   the other graph of the same page (NMA-KIT summary / detailed report) takes them at once;
// - when the graph is drawn again (page load, new outcome, resize...) the saved positions are put back;
// - choosing another layout in "Graph Options" during the visit, or "Reset graph", forgets them, so the
//   chosen layout shows.
(function () {
    var GRAPHS = ["cytoscape", "modal-cytoscape", "cytoscape_skt", "cytoscape_skt2", "cytoscape_cinema"];
    var PREFIX = "nma_graph_pos::";

    function store(fn) {
        try { return fn(window.localStorage); } catch (e) { return null; }
    }

    function signature(cy) {
        return cy.nodes().map(function (n) { return n.id(); }).sort().join("|");
    }

    // one set of positions for all the graphs of the same interventions: moving a node on Results moves it
    // in the NMA-KIT graphs too (and the other way round)
    function key(id, cy) {
        return PREFIX + signature(cy);
    }

    function save(id, cy) {
        var pos = {};
        cy.nodes().forEach(function (n) {
            var p = n.position();
            pos[n.id()] = { x: p.x, y: p.y };
        });
        store(function (ls) { ls.setItem(key(id, cy), JSON.stringify({ pos: pos })); });
    }

    function forget(id, cy) {
        store(function (ls) { ls.removeItem(key(id, cy)); });
    }

    function restore(id, cy) {
        var saved = store(function (ls) { return ls.getItem(key(id, cy)); });
        if (!saved) { return false; }
        try { saved = JSON.parse(saved); } catch (e) { return false; }
        if (!saved || !saved.pos) { return false; }
        cy.batch(function () {
            cy.nodes().forEach(function (n) {
                var p = saved.pos[n.id()];
                if (p && isFinite(p.x) && isFinite(p.y)) { n.position({ x: p.x, y: p.y }); }
            });
        });
        // a hidden graph (the other NMA-KIT report) is fitted when it is shown
        var el = document.getElementById(id);
        if (el && el.offsetParent) { cy.fit(undefined, 30); }
        return true;
    }

    // the other graphs on the page with the same interventions take the new positions at once
    // (NMA-KIT: the summary and the detailed report graphs)
    function share(id, cy) {
        GRAPHS.forEach(function (other) {
            if (other === id) { return; }
            var el = document.getElementById(other);
            var cy2 = el && el._cyreg && el._cyreg.cy;
            if (cy2 && cy2.nodes().length && signature(cy2) === signature(cy)) { restore(other, cy2); }
        });
    }

    function hook(id, el) {
        var cy = el && el._cyreg && el._cyreg.cy;
        if (!cy || cy.__nmaMemory) { return; }
        cy.__nmaMemory = { layout: null };
        cy.on("dragfree", "node", function () { save(id, cy); share(id, cy); });
        cy.on("layoutstop", function (evt) {
            var name = evt && evt.layout && evt.layout.options && evt.layout.options.name;
            var state = cy.__nmaMemory;
            // another layout chosen by the user (a "Graph Options" menu item clicked just before): show it,
            // forget the dragged positions. (Layout changes made by the page itself, e.g. the default
            // layout set right after loading, keep them.)
            var chosen = Date.now() - (window.__nmaLayoutClick || 0) < 4000;
            if (chosen && name && name !== state.layout) {
                forget(id, cy);
                state.layout = name;
                return;
            }
            state.layout = name || state.layout;
            // the same layout drawn again (new data, resize...): the dragged positions come back
            setTimeout(function () { restore(id, cy); }, 0);
        });
        // the graph may already be drawn
        if (cy.nodes().length) {
            var opts = cy.options && cy.options().layout;
            cy.__nmaMemory.layout = (opts && opts.name) || null;
            restore(id, cy);
        }
    }

    function scan() {
        GRAPHS.forEach(function (id) { hook(id, document.getElementById(id)); });
    }

    // a layout picked in a "Graph Options" menu
    document.addEventListener("click", function (e) {
        if (e.target && e.target.closest && e.target.closest(".dropdown-menu .dropdown-item")) {
            window.__nmaLayoutClick = Date.now();
        }
    }, true);

    // "Reset graph" (Results: #network-reset; NMA-KIT: #kt-network-reset, #kt2-network-reset...)
    document.addEventListener("click", function (e) {
        var btn = e.target && e.target.closest && e.target.closest("#network-reset, [id$='-network-reset']");
        if (!btn) { return; }
        GRAPHS.forEach(function (id) {
            var el = document.getElementById(id);
            var cy = el && el._cyreg && el._cyreg.cy;
            if (cy) { forget(id, cy); }
        });
    }, true);

    setInterval(scan, 800);
})();

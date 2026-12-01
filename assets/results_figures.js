/*
 * All Plotly graphs (Results, NMA-KIT, pop-up windows): common finish (font, axis lines, gridlines, hover labels,
 * white background, so downloaded images are white too).
 * Applied in the browser after a graph is drawn, so the many plotting functions in tools/ need no
 * changes. Data colours, sizes and layout choices made by those functions are left as they are.
 * A graph is restyled once per figure: a new figure from the server (no flag) is restyled again.
 */
(function () {
    var FONT = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
    var INK = '#1d2b3a';
    var MUTED = '#5b6b7b';
    var GRID = '#e8edf2';
    var LINE = '#c9d3dc';

    function axisUpdates(layout) {
        var upd = {};
        Object.keys(layout || {}).forEach(function (key) {
            if (!/^[xy]axis\d*$/.test(key)) { return; }
            upd[key + '.gridcolor'] = GRID;
            upd[key + '.zerolinecolor'] = LINE;
            upd[key + '.linecolor'] = LINE;
            upd[key + '.tickfont.color'] = MUTED;
            upd[key + '.title.font.color'] = INK;
        });
        return upd;
    }

    // base font size follows the graph width (bigger when the window is expanded)
    function fontSizeFor(gd) {
        // figures that place text by pixel (forest plots) ask for a fixed font size
        var fixed = gd.layout && gd.layout.meta && gd.layout.meta.nmaFixedFont;
        if (fixed) { return fixed; }
        var fl = gd._fullLayout || {};
        var w = fl.width || gd.clientWidth || 600;
        var size = Math.max(11, Math.min(16, Math.round(w / 55)));
        // never larger than the space per row (e.g. forest plots with many treatments)
        var ya = fl.yaxis;
        if (ya && ya.type === 'category' && ya._categories && ya._categories.length && fl._size) {
            var rows = ya._categories.length + 1;
            size = Math.min(size, Math.max(9, Math.floor(fl._size.h / rows * 0.75)));
        }
        return size;
    }

    function polish(gd) {
        if (!gd || !gd.layout || !window.Plotly) { return; }
        var meta = gd.layout.meta || {};
        if (meta.nmaPolished) {
            // already styled: only update the font size if the graph width changed
            var size = fontSizeFor(gd);
            if (meta.nmaFontSize !== size) {
                window.Plotly.relayout(gd, {'font.size': size, 'meta.nmaFontSize': size}).catch(function () {});
            }
            return;
        }
        var upd = axisUpdates(gd.layout);
        upd['font.size'] = fontSizeFor(gd);
        upd['font.family'] = FONT;
        upd['font.color'] = INK;
        upd['title.font.family'] = FONT;
        upd['legend.font.family'] = FONT;
        upd['hoverlabel.font.family'] = FONT;
        upd['hoverlabel.bgcolor'] = '#ffffff';
        upd['hoverlabel.bordercolor'] = LINE;
        upd['hoverlabel.font.color'] = INK;
        // white background (also in every downloaded image) instead of transparent
        var clear = function (c) { return !c || c === 'transparent' || /rgba\([^)]*,\s*0(\.0+)?\s*\)/.test(String(c)); };
        if (clear(gd.layout.paper_bgcolor)) { upd['paper_bgcolor'] = '#ffffff'; }
        if (clear(gd.layout.plot_bgcolor)) { upd['plot_bgcolor'] = '#ffffff'; }
        upd['meta'] = Object.assign({}, meta, {nmaPolished: true, nmaFontSize: upd['font.size']});
        window.Plotly.relayout(gd, upd).catch(function () {});
    }

    // Prompts inside empty graphs ("click a node to see ..."): shown as the same red-orange note
    // as elsewhere on the page (rounded, round "i" icon) instead of Plotly's square box.
    function syncPrompt(gd) {
        var anns = (gd.layout && gd.layout.annotations) || [];
        var idx = -1;
        anns.forEach(function (a, i) { if (a && a.name === 'nma-prompt') { idx = i; } });
        var overlay = gd.querySelector(':scope > .results-prompt-overlay');
        if (idx < 0) {
            if (overlay) { overlay.remove(); }
            return;
        }
        var raw = String(anns[idx].text || '');
        // one link in the message (e.g. "Change this choice"): shown as a link under the text
        var link = /<a\s+href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/i.exec(raw);
        if (link) { raw = raw.replace(link[0], ''); }
        var text = raw
            .replace(/<span[^>]*>[\s\S]*?<\/span>\s*/, '')
            .split(/<br\s*\/?>/i)
            .map(function (t) { return t.replace(/<[^>]+>/g, '').trim(); })
            .filter(function (t, i, arr) { return t || (i > 0 && i < arr.length - 1); });
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.className = 'results-prompt results-prompt-overlay';
            gd.appendChild(overlay);
        }
        overlay.innerHTML = '';
        var icon = document.createElement('span');
        icon.className = 'ui-note-icon';
        icon.textContent = 'i';
        var body = document.createElement('span');
        text.forEach(function (t, i) {
            if (i) { body.appendChild(document.createElement('br')); }
            body.appendChild(document.createTextNode(t));
        });
        if (link) {
            var a = document.createElement('a');
            a.href = link[1];
            a.textContent = link[2].replace(/<[^>]+>/g, '');
            a.className = 'results-prompt-link';
            body.appendChild(document.createElement('br'));
            body.appendChild(a);
        }
        overlay.appendChild(icon);
        overlay.appendChild(body);
        if (anns[idx].visible !== false) {
            var upd = {};
            upd['annotations[' + idx + '].visible'] = false;
            window.Plotly.relayout(gd, upd).catch(function () {});
        }
    }

    function hook(gd) {
        if (gd.__nmaHooked || !gd.on) { return; }
        gd.__nmaHooked = true;
        gd.on('plotly_afterplot', function () { polish(gd); syncPrompt(gd); });
        // graphs resize when a box is expanded / reduced
        if (window.ResizeObserver) {
            var t = null;
            new ResizeObserver(function () {
                clearTimeout(t);
                t = setTimeout(function () {
                    if (gd.offsetParent && window.Plotly) { window.Plotly.Plots.resize(gd).then(function () { polish(gd); }).catch(function () {}); }
                }, 250);
            }).observe(gd.parentElement || gd);
        }
        polish(gd);
        syncPrompt(gd);
    }

    function scan() {
        // Results page, plus the NMA-KIT transitivity window (same figures and prompts)
        // every graph of the app (Results, NMA-KIT and their windows), except the small forest plots in
        // the cells of the NMA-KIT tables (they have their own look)
        document.querySelectorAll('.js-plotly-plot').forEach(function (gd) {
            if (!gd.closest('.ag-cell')) { hook(gd); }
        });
    }

    new MutationObserver(function () { scan(); }).observe(document.documentElement, {childList: true, subtree: true});
    document.addEventListener('DOMContentLoaded', scan);
})();

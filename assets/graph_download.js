// Network graph downloads with the class legend: when the nodes are coloured by class ("Grouping by class"),
// the downloaded image (PNG, JPEG or SVG) has the legend of the class colours under the graph, as on the page.
// Used by the download buttons of the Results graph (pages/results.py) and the NMA-KIT graphs
// (pages/knowledge_translation.py); without a class legend those keep the plain download of dash-cytoscape.
(function () {
    var FONT = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
    var INK = '#1d2b3a';

    // the legend shown on the page: [{name, colour}], or null when hidden
    function legendItems(legendId) {
        var el = document.getElementById(legendId);
        if (!el || getComputedStyle(el).display === 'none') { return null; }
        var items = [];
        el.querySelectorAll('.results-class-item').forEach(function (it) {
            var dot = it.querySelector('.results-class-dot');
            var name = (it.textContent || '').trim();
            if (dot && name) { items.push({name: name, colour: dot.style.background || getComputedStyle(dot).backgroundColor}); }
        });
        return items.length ? items : null;
    }

    // rows of the legend for a given width: [[{name, colour, x}], ...]
    function layout(items, width, ctx, s) {
        var rows = [[]], x = 0, gap = 22 * s, dot = 14 * s, pad = 8 * s;
        items.forEach(function (it) {
            var w = dot + pad + ctx.measureText(it.name).width;
            if (x > 0 && x + w > width) { rows.push([]); x = 0; }
            rows[rows.length - 1].push({name: it.name, colour: it.colour, x: x, w: w});
            x += w + gap;
        });
        return rows;
    }

    function save(href, filename) {
        var a = document.createElement('a');
        a.href = href;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { a.remove(); }, 0);
    }

    function raster(cy, items, fmt, filename) {
        var s = 3;  // the same scale as the plain download
        var img = new Image();
        img.onload = function () {
            var margin = 24 * s, lineH = 26 * s, font = (15 * s) + 'px ' + FONT;
            var c = document.createElement('canvas');
            var ctx = c.getContext('2d');
            ctx.font = font;
            var width = Math.max(img.width, 420 * s);
            var rows = layout(items, width - 2 * margin, ctx, s);
            var titleH = 24 * s;
            c.width = width;
            c.height = img.height + margin + titleH + rows.length * lineH + margin / 2;
            ctx.fillStyle = '#ffffff';
            ctx.fillRect(0, 0, c.width, c.height);
            ctx.drawImage(img, (width - img.width) / 2, 0);
            var y = img.height + margin;
            ctx.fillStyle = INK;
            ctx.font = 'bold ' + (14 * s) + 'px ' + FONT;
            ctx.textBaseline = 'middle';
            ctx.fillText('Classes', margin, y + titleH / 2 - 4 * s);
            y += titleH;
            ctx.font = font;
            rows.forEach(function (row) {
                var x0 = margin;  // left aligned under the title
                row.forEach(function (it) {
                    var cx = x0 + it.x + 7 * s, cy_ = y + lineH / 2;
                    ctx.beginPath();
                    ctx.arc(cx, cy_, 7 * s, 0, 2 * Math.PI);
                    ctx.fillStyle = it.colour;
                    ctx.fill();
                    ctx.fillStyle = INK;
                    ctx.fillText(it.name, x0 + it.x + 22 * s, cy_);
                });
                y += lineH;
            });
            var type = fmt === 'jpg' ? 'image/jpeg' : 'image/png';
            save(c.toDataURL(type, 0.95), filename + (fmt === 'jpg' ? '.jpg' : '.png'));
        };
        img.src = cy.png({full: true, scale: s, bg: '#ffffff', output: 'base64uri'});
    }

    function esc(t) {
        return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function vector(cy, items, filename) {
        var svg = cy.svg({full: true, scale: 1, bg: '#ffffff'});
        var doc = new DOMParser().parseFromString(svg, 'image/svg+xml');
        var root = doc.documentElement;
        var w = parseFloat(root.getAttribute('width')) || 800, h = parseFloat(root.getAttribute('height')) || 600;
        var ctx = document.createElement('canvas').getContext('2d');
        ctx.font = '15px ' + FONT;
        var width = Math.max(w, 420), margin = 24, lineH = 26, titleH = 24;
        var rows = layout(items, width - 2 * margin, ctx, 1);
        var total = h + margin + titleH + rows.length * lineH + margin / 2;
        var parts = ['<g font-family=\'' + FONT.replace(/"/g, '') + '\' fill="' + INK + '">',
                     '<text x="' + margin + '" y="' + (h + margin + titleH / 2) + '" font-size="14" font-weight="bold" ' +
                     'dominant-baseline="middle">Classes</text>'];
        var y = h + margin + titleH;
        rows.forEach(function (row) {
            row.forEach(function (it) {
                var cyy = y + lineH / 2;
                parts.push('<circle cx="' + (margin + it.x + 7) + '" cy="' + cyy + '" r="7" fill="' + it.colour + '"/>');
                parts.push('<text x="' + (margin + it.x + 22) + '" y="' + cyy + '" font-size="15" dominant-baseline="middle">' +
                           esc(it.name) + '</text>');
            });
            y += lineH;
        });
        parts.push('</g>');
        var inner = svg.replace(/^[\s\S]*?<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '');
        var out = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="' + width +
                  '" height="' + total + '" viewBox="0 0 ' + width + ' ' + total + '">' +
                  '<rect width="100%" height="100%" fill="#ffffff"/>' +
                  '<g transform="translate(' + ((width - w) / 2) + ',0)">' + inner + '</g>' + parts.join('') + '</svg>';
        save(URL.createObjectURL(new Blob([out], {type: 'image/svg+xml'})), filename + '.svg');
    }

    // true when the legend was added (the caller then skips the plain download)
    window.nmaDownloadNetworkWithLegend = function (graphId, legendId, fmt, filename) {
        var items = legendItems(legendId);
        if (!items) { return false; }
        var el = document.getElementById(graphId);
        var cy = el && el._cyreg && el._cyreg.cy;
        if (!cy) { return false; }
        fmt = fmt === 'svg' ? 'svg' : (fmt === 'jpeg' || fmt === 'jpg') ? 'jpg' : 'png';
        if (fmt === 'svg' && typeof cy.svg !== 'function') { fmt = 'png'; }
        if (fmt === 'svg') { vector(cy, items, filename || 'network'); } else { raster(cy, items, fmt, filename || 'network'); }
        return true;
    };
})();

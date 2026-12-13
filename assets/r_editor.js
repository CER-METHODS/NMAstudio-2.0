/* The R editor of Set up analysis (pages/setup_analysis.py, "Directly through the R code"): the code coloured, with
   line numbers. The text box (#analysis_r_code, the Dash component) keeps the text, the typing and the selection;
   its text is transparent (assets/setup.css) and a coloured copy is drawn behind it (.analysis-r-hl), with the line
   numbers on the left (.analysis-r-gutter), both scrolled with the box. The copy is drawn again when the text
   changes: typing, or a new value from Dash (Reset, the code of the choices), checked a few times a second. */
(function () {
    "use strict";

    function esc(s) {
        return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    // one pass over the code: comments, text in quotes, numbers, TRUE / FALSE / NULL, function names (before "("),
    // argument names (before "=", not "=="), the assignment arrow, other names
    var TOKEN = new RegExp([
        "(#[^\\n]*)",                                        // 1 comment
        "(\"(?:[^\"\\\\\\n]|\\\\.)*\"?|'(?:[^'\\\\\\n]|\\\\.)*'?)", // 2 text in quotes
        "(\\b(?:TRUE|FALSE|NULL|NA|T|F)\\b)",                // 3 logical values
        "(\\b\\d+(?:\\.\\d+)?(?:[eE][-+]?\\d+)?\\b)",        // 4 numbers
        "([A-Za-z.][A-Za-z0-9._]*)(?=\\s*\\()",              // 5 function names
        "([A-Za-z.][A-Za-z0-9._]*)(?=\\s*=(?!=))",           // 6 argument names
        "(<-|->|=(?!=))",                                    // 7 assignment
        "([A-Za-z.][A-Za-z0-9._]*)"                          // 8 other names
    ].join("|"), "g");
    var CLASSES = [null, "r-com", "r-str", "r-lgl", "r-num", "r-fun", "r-arg", "r-op", "r-var"];

    function highlight(code) {
        var out = "", last = 0, m;
        TOKEN.lastIndex = 0;
        while ((m = TOKEN.exec(code)) !== null) {
            if (m[0] === "") { TOKEN.lastIndex++; continue; }
            out += esc(code.slice(last, m.index));
            for (var g = 1; g < CLASSES.length; g++) {
                if (m[g] !== undefined) {
                    out += '<span class="' + CLASSES[g] + '">' + esc(m[0]) + "</span>";
                    break;
                }
            }
            last = TOKEN.lastIndex;
        }
        out += esc(code.slice(last));
        // (a last empty line: drawn too, so that the copy is as tall as the text)
        return out + (code.endsWith("\n") ? " " : "") + "\n";
    }

    function numbers(code) {
        var n = code.split("\n").length, s = "";
        for (var i = 1; i <= n; i++) { s += i + "\n"; }
        return s;
    }

    function sync(box) {
        var wrap = box.parentElement;
        var hl = wrap.querySelector(".analysis-r-hl");
        var gutter = wrap.querySelector(".analysis-r-gutter");
        if (!hl || !gutter) { return; }
        if (box._rDrawn !== box.value) {
            hl.innerHTML = highlight(box.value);
            gutter.textContent = numbers(box.value);
            box._rDrawn = box.value;
        }
        hl.scrollTop = box.scrollTop;
        hl.scrollLeft = box.scrollLeft;
        gutter.scrollTop = box.scrollTop;
    }

    function attach(box) {
        if (box._rEditor) { return; }
        box._rEditor = true;
        box.addEventListener("input", function () { sync(box); });
        box.addEventListener("scroll", function () { sync(box); });
        // the box resized (its corner): the copy follows it (absolute, inset 0); its scroll position again
        if (window.ResizeObserver) { new ResizeObserver(function () { sync(box); }).observe(box); }
        // Tab: two spaces (not the next field)
        box.addEventListener("keydown", function (e) {
            if (e.key !== "Tab" || e.shiftKey || e.ctrlKey || e.metaKey || e.altKey) { return; }
            e.preventDefault();
            var a = box.selectionStart, b = box.selectionEnd;
            box.setRangeText("  ", a, b, "end");
            box.dispatchEvent(new Event("input", {bubbles: true}));
        });
        sync(box);
    }

    // the editor is drawn by Dash after the page loads (and again when the page is opened): found when it appears;
    // a value set by Dash (no input event): drawn again when it differs from the copy
    setInterval(function () {
        var boxes = document.querySelectorAll(".analysis-r-editor .analysis-r-code");
        for (var i = 0; i < boxes.length; i++) {
            attach(boxes[i]);
            if (boxes[i]._rDrawn !== boxes[i].value) { sync(boxes[i]); }
        }
    }, 250);
})();

// Setup (pages/setup.py): files uploaded but not imported yet ("Submit and setup analysis") are lost when the page is
// left. window.__nmaUploadPending is set by a clientside callback of the Setup page (a file in the upload box, not
// submitted). Leaving then asks first: the browser's own question when the tab is closed or reloaded (browsers do not
// show a text of the page there), and this question for the links of NMAstudio.
(function () {
    const MESSAGE = "Your uploaded files are not imported yet: they will be lost if you leave this page.\n\n" +
        "Click “Submit and setup analysis” at the end of the import to keep them. Leave anyway?";

    function pending() {
        return !!window.__nmaUploadPending && window.location.pathname.replace(/\/$/, "") === "/setup";
    }

    window.addEventListener("beforeunload", function (e) {
        if (pending()) {
            e.preventDefault();
            e.returnValue = "";
        }
    });

    // the actions that import the files or start a new project: no question
    const DONE = ["upload_modal_data2", "import_results_button", "import_r_go_analysis", "import_r_go_results",
                  "new_project_confirm"];

    document.addEventListener("click", function (e) {
        const t = e.target;
        if (!t || !t.closest) { return; }
        if (DONE.some(function (id) { return t.closest("#" + id); })) {
            window.__nmaUploadPending = false;
            return;
        }
        const a = t.closest("a[href]");
        if (!a || !pending()) { return; }
        if (a.target === "_blank" || a.hasAttribute("download")) { return; }   // (a new tab, a file)
        const url = new URL(a.href, window.location.href);
        if (url.origin !== window.location.origin) { return; }
        if (url.pathname.replace(/\/$/, "") === "/setup" || url.hash && url.pathname === window.location.pathname) {
            return;   // (the same page)
        }
        if (!window.confirm(MESSAGE)) {
            e.preventDefault();
            e.stopImmediatePropagation();
        } else {
            window.__nmaUploadPending = false;
        }
    }, true);
})();

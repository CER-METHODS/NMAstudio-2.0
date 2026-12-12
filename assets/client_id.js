// An id of this browser (cookie nma_cid), so that the server can tell whose analysis waits for R
// (tools/r_queue.py: "in the queue" in the analysis window). Random, not linked to the user.
(function () {
    if (/(?:^|;\s*)nma_cid=/.test(document.cookie)) return;
    var id = (window.crypto && crypto.randomUUID) ? crypto.randomUUID()
        : 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
    document.cookie = 'nma_cid=' + id + '; path=/; max-age=31536000; SameSite=Lax';
})();

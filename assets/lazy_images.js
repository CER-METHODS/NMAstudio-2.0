/* Images loaded only when they come into view (Dash 2.18's html.Img has no loading="lazy"): an image drawn with
   data-src instead of src (pages/homepage.py, tools/navbar.py) gets its src when it is about to be seen; hidden
   images (e.g. the NMA-KIT logo of the header on the other pages) are not loaded. The first visit downloads less. */
(function () {
    "use strict";
    function show(img) {
        if (img.dataset.src && img.getAttribute("src") !== img.dataset.src) {
            img.setAttribute("src", img.dataset.src);
        }
    }
    var io = window.IntersectionObserver ? new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
            if (e.isIntersecting) { show(e.target); io.unobserve(e.target); }
        });
    }, {rootMargin: "300px"}) : null;
    function scan() {
        var imgs = document.querySelectorAll("img[data-src]:not([data-lazy-seen])");
        for (var i = 0; i < imgs.length; i++) {
            imgs[i].setAttribute("data-lazy-seen", "1");
            if (io) { io.observe(imgs[i]); } else { show(imgs[i]); }
        }
    }
    // (the pages are drawn by Dash after the page loads, and again at each page change)
    new MutationObserver(scan).observe(document.documentElement, {childList: true, subtree: true});
    scan();
})();

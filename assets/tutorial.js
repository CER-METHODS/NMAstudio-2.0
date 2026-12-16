// tutorial videos (tools/tutorial_videos.py): the pop-up closes with Escape or a click outside the player
(function () {
    function closeOpen() {
        document.querySelectorAll('.tut-modal').forEach(function (m) {
            if (m.style.display !== 'none') {
                const b = m.querySelector('.tut-modal-close');
                if (b) b.click();
            }
        });
    }
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') closeOpen();
    });
    document.addEventListener('click', function (e) {
        if (e.target.classList && e.target.classList.contains('tut-modal')) closeOpen();
    });
})();

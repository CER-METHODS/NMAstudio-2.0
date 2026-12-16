"""Tutorial videos: a button that opens the video in a pop-up player (home page and the page of each task).

The videos: TUTORIALS. A video with a YouTube id is embedded from YouTube; otherwise the file in assets/ is played
(downloaded only when "play" is clicked).
"""
from dash import html, clientside_callback, Input, Output

TUTORIALS = {
    "import": {
        "title": "Importing your data",
        "minutes": 5,
        "file": "/assets/tutorial/videos/import_data.mp4",
        "youtube": "d-92jtzNpOY",   # the video embedded from YouTube (None: the file above is played)
    },
    "analysis": {
        "title": "Setting up the analysis",
        "minutes": 4,
        "file": "/assets/tutorial/videos/setup_analysis.mp4",
        "youtube": "1qmlb5K179A",
    },
    "results": {
        "title": "Exploring the results",
        "minutes": 7,
        "file": "/assets/tutorial/videos/results.mp4",
        "youtube": "-9ourGlEO9Y",
    },
    "cinema": {
        "title": "Evaluating the confidence with CINeMA",
        "minutes": 5,
        "file": "/assets/tutorial/videos/cinema.mp4",
        "youtube": "je2xN74uCWY",
    },
    "kit": {
        "title": "Building the NMA-KIT",
        "minutes": 7,
        "file": "/assets/tutorial/videos/nmakit.mp4",
        "youtube": "7z6Y4uF-1M4",
    },
}


def _player(key):
    t = TUTORIALS[key]
    if t.get("youtube"):
        return html.Iframe(src="", className="tut-video-frame", allow="autoplay; fullscreen; picture-in-picture",
                           **{"data-src": f"https://www.youtube-nocookie.com/embed/{t['youtube']}?autoplay=1&rel=0"})
    return html.Video(src=t["file"], controls=True, preload="none", className="tut-video-frame")


def tutorial_button(page, key, label=None, className="ui-button ui-button-secondary tut-open"):
    """The button that opens the video `key` (`page`: a short name unique to the page, for the ids)."""
    t = TUTORIALS[key]
    return html.Button(label or ["▶ ", f"Watch how ({t['minutes']} min)"], id=f"{page}_tut_open_{key}",
                       n_clicks=0, className=className, title=f"Tutorial video: {t['title']}")


def tutorial_modal(page, key):
    """The pop-up player of the video `key` (put once in the page, with its tutorial_button)."""
    t = TUTORIALS[key]
    return html.Div(
        html.Div(
            [
                html.Div([html.Span(f"Tutorial: {t['title']}", className="tut-modal-title"),
                          html.Button("×", id=f"{page}_tut_close_{key}", n_clicks=0, className="tut-modal-close",
                                      title="Close")], className="tut-modal-head"),
                html.Div(_player(key), id=f"{page}_tut_player_{key}", className="tut-modal-body"),
            ],
            className="tut-modal-box",
        ),
        id=f"{page}_tut_modal_{key}", className="tut-modal", style={"display": "none"},
    )


def register_tutorial(page, key):
    """The clientside callbacks of the button and its pop-up: open (and play), close (and stop)."""
    clientside_callback(
        """function(n_open, n_close) {
            const trig = (dash_clientside.callback_context.triggered[0] || {}).prop_id || '';
            const box = document.getElementById('%(player)s');
            const v = box && box.querySelector('video');
            const f = box && box.querySelector('iframe');
            if (trig.startsWith('%(open)s') && n_open) {
                if (v) { v.play().catch(() => {}); }
                if (f) { f.src = f.dataset.src; }
                return {display: 'flex'};
            }
            if (v) { v.pause(); }
            if (f) { f.src = ''; }
            return {display: 'none'};
        }""" % {"player": f"{page}_tut_player_{key}", "open": f"{page}_tut_open_{key}"},
        Output(f"{page}_tut_modal_{key}", "style"),
        Input(f"{page}_tut_open_{key}", "n_clicks"),
        Input(f"{page}_tut_close_{key}", "n_clicks"),
        prevent_initial_call=True,
    )

# Title     :  Dash NMA app
# Objective :  visualisation of network meta-analysis based on network interactivity
# Created by:  Silvia Metelli
# Created on: 10/11/2020
# --------------------------------------------------------------------------------------------------------------------#
# --------------------------------------------------------------------------------------------------------------------#
# --------------------------------------------------------------------------------------------------------------------#

import os

# Load environment variables from .env file
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, will use default values

# Set DEBUG_MODE from environment variable, default to False
DEBUG_MODE = os.environ.get("DEBUG_MODE", "False").lower() in ("true", "1", "yes")

from dash import dash, html, dcc, Output, Input, State, ctx
import dash_bootstrap_components as dbc
from tools.navbar import Navbar
from assets.storage import TODAY, SESSION_TYPE, get_new_session_id, STORAGE
from assets.skt_storage import SKT_STORAGE
from assets.alerts import (
    R_errors_data,
    R_errors_nma,
    R_errors_pair,
    R_errors_league,
    R_errors_funnel,
    dataupload_error,
)
from assets.modal_values import modal_checks  # Data analysis progress modal
import tools.sidde_jobs  # noqa: F401  (callbacks of the SIDDE jobs)
import tools.r_queue  # noqa: F401  (the analysis window: "in the queue" while another analysis runs)

# compress=True: the JavaScript libraries, styles and callback data sent gzip-compressed (Flask-Compress, in
# requirements.txt): the first visit loads several times less (they are cached by the browser afterwards)
app = dash.Dash(__name__, use_pages=True, suppress_callback_exceptions=True, compress=True)
# (Dash serves its JavaScript as text/javascript, not in Flask-Compress's default types)
app.server.config["COMPRESS_MIMETYPES"] = list(dict.fromkeys(
    list(app.server.config.get("COMPRESS_MIMETYPES") or []) + ["text/javascript", "application/javascript",
                                                                "application/json", "text/css", "text/html"]))

NMASTUDIO_art = "/assets/logos/nmastudio_art2.gif"
LOAD = "/assets/logos/small.gif"

server = app.server

GA_ID = "G-Y7P5T0R3ML"

app.index_string = f"""
<!DOCTYPE html>
<html>
    <head>
        <!-- Google Analytics -->
        <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
        <script>
          window.dataLayer = window.dataLayer || [];
          function gtag(){{dataLayer.push(arguments);}}
          gtag('js', new Date());

          gtag('config', '{GA_ID}');
        </script>

        {{%metas%}}
        <title>{{%title%}}</title>
        {{%favicon%}}
        {{%css%}}
    </head>
    <body>
        {{%app_entry%}}
        <footer>
            {{%config%}}
            {{%scripts%}}
            {{%renderer%}}
        </footer>
    </body>
</html>
"""


def get_new_layout():
    SESSION_ID = get_new_session_id()
    return html.Div(
        [
            dcc.Location(id="url", refresh="callback-nav"),
            Navbar(),
            dcc.Store(
                id="consts_STORAGE",
                data={"today": TODAY, "session_ID": SESSION_ID},
                storage_type=SESSION_TYPE,
            ),
            # Global STORAGE - shared across all pages (localStorage persistence)
            html.Div(STORAGE, style={"display": "none"}),
            # SKT-specific STORAGE - for Knowledge Translation page
            html.Div(SKT_STORAGE, style={"display": "none"}),
            # Global Alert modals - available on all pages for callbacks
            html.Div(
                [
                    R_errors_nma,
                    R_errors_data,
                    R_errors_pair,
                    R_errors_league,
                    R_errors_funnel,
                    dataupload_error,
                ],
                style={"display": "none"},
            ),
            # Data analysis progress modal - must be in global layout for multi-page app
            # (dbc.Modal doesn't render correctly inside page layouts)
            modal_checks,
            # Global placeholder components for setup page analysis callbacks
            # These components are updated during data analysis and need to exist globally
            # so callbacks don't fail when triggered during page transitions.
            # Must be dcc.Store (not html.Div) because callbacks use .data property
            html.Div(
                [
                    dcc.Store(id="para-check-data"),
                    dcc.Store(id="para-anls-data"),
                    dcc.Store(id="para-pairwise-data"),
                    dcc.Store(id="para-LT-data"),
                    dcc.Store(id="para-FA-data"),
                    # "step finished" signals of the analysis chain (NMA -> pairwise -> league table -> funnel),
                    # app-wide since the analysis runs from the Set up analysis page (pages/setup_analysis.py)
                    dcc.Store(id="nma_done_RUN", storage_type="memory"),
                    dcc.Store(id="pairwise_done_RUN", storage_type="memory"),
                    dcc.Store(id="league_done_RUN", storage_type="memory"),
                    # the outcomes of the two-outcome league table chosen in Setup (box 7), kept for the
                    # analysis run on the next page
                    dcc.Store(id="league_outcomes_RUN", storage_type="local"),
                    # the network graph options, shared by all graphs and kept across pages
                    # (tools/graph_settings.py)
                    dcc.Store(id="graph_settings_STORAGE", storage_type="local"),
                    # node-splitting by SIDDE in its own R process (tools/sidde_jobs.py): the jobs of the last
                    # analysis, checked every 5 seconds while one is not finished
                    dcc.Store(id="sidde_jobs_STORAGE", storage_type="local"),
                    dcc.Interval(id="sidde_poll", interval=5000, disabled=True),
                    # waiting for another user's analysis (tools/r_queue.py), checked while the analysis window is open
                    dcc.Interval(id="analysis_queue_poll", interval=2000, disabled=True),
                ],
                style={"display": "none"},
            ),
            dash.page_container,
        ]
    )


app.layout = get_new_layout()

host = os.environ.get("HOST", "0.0.0.0")
port = int(os.environ.get("PORT", 8080))

if __name__ == "__main__":
    # app._favicon = ("assets/favicon.ico")
    # app.title = 'NMAstudio' #TODO: title works fine locally, does not on Heroku
    # context = generate_ssl_perm_and_key(cert_name='cert.pem', key_name='key.pem')
    # app.run(debug=False, ssl_context=context)
    # app.run(host="0.0.0.0", port=8080, debug=True)
    app.run(host=host, port=port, debug=False)
    

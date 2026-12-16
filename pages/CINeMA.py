import dash
from dash import html, no_update
from dash import dcc
import dash_bootstrap_components as dbc
from dash import Input, Output, State, ALL, callback, clientside_callback
from dash_extensions import Download
from dash_extensions.snippets import send_file
from dash.exceptions import PreventUpdate
import pandas as pd
import base64
import io

from tools.functions_project_setup import __upload_cinema
from tools.ui_components import empty_state
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial

dash.register_page(__name__, path="/cinema", name="CINeMA")


# the six CINeMA domains (shown in the panel of the evaluation in NMAstudio)
CINEMA_DOMAINS = [
    ("Within-study bias", "risk of bias of the studies that contribute to each estimate"),
    ("Reporting bias", "studies or results that may be missing"),
    ("Indirectness", "how relevant the studies are to the question"),
    ("Imprecision", "how wide the confidence interval is compared with the range of equivalence"),
    ("Heterogeneity", "how much the prediction interval changes the conclusion"),
    ("Incoherence", "disagreement between direct and indirect evidence"),
]


def _choice_label(icon, title, text, badge=None, extra=None):
    """Rich label of one way to provide the confidence ratings (a card of the choice); extra: shown under
    the text (e.g. the link to CINeMA)."""
    return html.Span(
        [
            html.Span(icon, className="cinema-choice-icon"),
            html.Span(
                [
                    html.Span([title] + ([html.Span(badge, className="cinema-choice-badge")] if badge else []),
                              className="cinema-choice-title"),
                    html.Span(text, className="cinema-choice-text"),
                ] + ([extra] if extra else []),
                className="cinema-choice-body",
            ),
        ],
        className="cinema-choice-label",
    )


_cinema_main = html.Div(id="cinema_main_content", children=[
                    dcc.Location(id="cinema_location", refresh=True),
                    # CINeMA info header (same compact header as the setup page)
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span("Confidence in evidence", className="ui-eyebrow"),
                                    html.H2("CINeMA", className="ui-heading"),
                                    html.P(
                                        "The confidence ratings of CINeMA are shown in the league tables and in "
                                        "NMA-KIT. Choose how to provide them: upload the reports made in CINeMA, "
                                        "or evaluate the confidence here in NMAstudio.",
                                        className="ui-intro",
                                    ),
                                ],
                                className="ui-hero-text",
                            ),
                        ],
                        className="ui-hero ui-hero-compact",
                    ),
                    tutorial_modal("cinema", "cinema"),
                    # ---------- the choice: evaluate in NMAstudio / upload the reports ----------
                    html.Div(
                        dcc.RadioItems(
                            id="cinema_mode",
                            options=[
                                {"label": _choice_label(
                                    "\u2713", "Run the evaluation in NMAstudio 2",
                                    "Judge the six CINeMA domains for each comparison here, with the results of "
                                    "your analysis.",
                                    # (in the card, as "Open CINeMA" in the other one; cinema_go2 below)
                                    extra=html.Button("Go to the evaluation \u2192", id="cinema_go2", n_clicks=0,
                                                      type="button", className="ui-button cinema-open")),
                                 "value": "evaluate"},
                                {"label": _choice_label(
                                    "\u21ea", "Upload CINeMA reports",
                                    "Evaluate the confidence in the CINeMA web application and upload the report "
                                    "of each outcome.",
                                    extra=html.A("Open CINeMA \u2197", href="https://cinema.ispm.unibe.ch/",
                                                 target="_blank", title="Go to the CINeMA application",
                                                 className="ui-button cinema-open")), "value": "upload"},
                            ],
                            value="evaluate",   # the demo project: "upload" (cinema_demo_mode below)
                            persistence=True, persistence_type="local",  # the last choice is kept
                            className="cinema-choices",
                            inputClassName="cinema-choice-input",
                            labelClassName="cinema-choice",
                        ),
                        className="cinema-choice-section",
                    ),
                    # ---------- 1. upload the reports made in CINeMA ----------
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span("Reports from CINeMA", className="cinema-panel-title"),
                                ],
                                className="cinema-panel-head",
                            ),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Div(id="cinema_file", className="cinema-upload-list"),
                                            html.Div(
                                                "Load your data in Setup first: then upload here the CINeMA "
                                                "report of each outcome.",
                                                id="cinema_no_data", className="cinema-empty",
                                            ),
                                        ],
                                    ),
                                    html.Div(
                                        [
                                            html.Span("i", className="cinema-note-icon"),
                                            html.Span(
                                                "To include CINeMA confidence ratings in the league tables and the "
                                                "knowledge translation tool for multiple outcomes, upload the CINeMA "
                                                "report for each corresponding outcome here.",
                                            ),
                                        ],
                                        className="cinema-note",
                                    ),
                                ],
                                id="cinema-file-upload",
                                className="cinema-upload-section",
                            ),
                        ],
                        id="cinema_upload_panel",
                        className="cinema-panel",
                        style={"display": "none"},   # the default choice is "evaluate" (show_cinema_mode)
                    ),
                    # ---------- 2. the evaluation in NMAstudio: on its own page (pages/cinema_evaluation.py) ----------
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span("Run the evaluation in NMAstudio 2", className="cinema-panel-title"),
                                    # the tutorial video (tools/tutorial_videos.py)
                                    tutorial_button("cinema", "cinema"),
                                ],
                                className="cinema-panel-head",
                            ),
                            html.P(
                                "Judge the confidence in each comparison of every outcome in the six domains of "
                                "CINeMA, with the results of your analysis. The evaluation opens on its own page, "
                                "with the network graph next to the domain, as on the Results page.",
                                className="cinema-soon-text",
                            ),
                            html.Ul(
                                [html.Li([html.B(name), html.Span(f": {text}")]) for name, text in CINEMA_DOMAINS]
                                + [html.Li([html.B("Report"), html.Span(": the six domains and the confidence rating of "
                                                                        "every comparison, for download or for the "
                                                                        "league tables and NMA-KIT")])],
                                className="cinema-domains",
                            ),
                            # the demo project: small differences from its stored results (cinema_demo_note)
                            html.Div(id="cinema_demo_note", className="cinema-missing", style={"display": "none"}),
                        ],
                        id="cinema_evaluate_panel",
                        className="cinema-panel cinema-soon",
                    ),
                ])


# "Go to the evaluation" (in the panel of "Run the evaluation in NMAstudio"): keep this option chosen and open the
# evaluation page (pages/cinema_evaluation.py) within the app
clientside_callback(
    """
    function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        // "Run the evaluation in NMAstudio" is the first choice
        var radio = document.querySelector('#cinema_mode input[type=radio]');
        if (radio && !radio.checked) { radio.click(); }
        setTimeout(function() {
            window.dash_clientside.set_props('url', {pathname: '/cinema/evaluation'});
        }, 150);
        return window.dash_clientside.no_update;
    }
    """,
    Output("cinema_go2", "title"),
    Input("cinema_go2", "n_clicks"),
    prevent_initial_call=True,
)


# the panel of the chosen way
@callback(
    Output("cinema_upload_panel", "style"),
    Output("cinema_evaluate_panel", "style"),
    Input("cinema_mode", "value"),
)
def show_cinema_mode(mode):
    if mode == "evaluate":
        return {"display": "none"}, {}
    return {}, {"display": "none"}



@callback(
    [
        Output("cinema_file", "children"),
        Output("cinema-file-upload", "style"),
        Output("cinema_no_data", "style"),
    ],
    [
        Input("number_outcomes_STORAGE", "data"),
        Input("outcome_names_STORAGE", "data"),
    ]
)
def update_cinema_selection(
    number_outcomes, outcome_names
):
    num_outcomes = int(number_outcomes or 0)
    cards, _style = __upload_cinema(num_outcomes, outcome_names)
    # always the section (the note on the side); no data yet: a note instead of the upload cards
    return cards, {"display": "grid"}, ({"display": "none"} if num_outcomes else {})


@callback(
    [
        Output("cinema_net_data_STORAGE", "data"),
        Output({"type": "uploaded_cinema", "index": ALL}, "children",allow_duplicate=True),
        Output('cinema_filename_STORAGE', 'data'),
    ],
    Input({"type": "cinemafile", "index": ALL}, "contents"),
    State({"type": "cinemafile", "index": ALL}, "filename"),
    State("number_outcomes_STORAGE", "data"),
    State("cinema_net_data_STORAGE", "data"),
    State("cinema_filename_STORAGE", "data"),
    prevent_initial_call=True,
)
def upload_cinema_files(
    contents_list, filename_list, number_outcomes, existing_cinema_data, existing_filenames
):
    from tools.utils import parse_contents
    from tools.functions_cinema import validate_cinema_csv
    number_outcomes = int(number_outcomes or 0)
    if number_outcomes is None or number_outcomes < 1:
        raise PreventUpdate
    
    # Check if any new content was actually uploaded
    has_new_content = any(c is not None for c in contents_list)
    if not has_new_content:
        raise PreventUpdate
    
    # Initialize from existing storage or create new
    if existing_cinema_data and isinstance(existing_cinema_data, list):
        cinema_net_data = existing_cinema_data.copy()
        # Extend if needed
        while len(cinema_net_data) < number_outcomes:
            cinema_net_data.append(None)
    else:
        cinema_net_data = [None] * number_outcomes

    if existing_filenames and isinstance(existing_filenames, list):
        stored_filenames = existing_filenames.copy()
        while len(stored_filenames) < number_outcomes:
            stored_filenames.append(None)
    else:
        stored_filenames = [None] * number_outcomes

    # Initialize filename display from existing
    uploaded_labels = [""] * number_outcomes
    for idx in range(number_outcomes):
        if stored_filenames[idx]:
            uploaded_labels[idx] = f"Loaded: {stored_filenames[idx]}"

    # Process new uploads
    for idx, contents in enumerate(contents_list):
        if contents is None:
            continue

        try:
            cinema_df = parse_contents(contents, filename_list[idx])

            is_valid, error_msg = validate_cinema_csv(cinema_df)
            if not is_valid:
                print(f"CINeMA validation failed for {filename_list[idx]}: {error_msg}")
                continue

            cinema_net_data[idx] = cinema_df.to_json(orient="split")
            stored_filenames[idx] = filename_list[idx]
            uploaded_labels[idx] = f"Loaded: {filename_list[idx]}"

        except Exception as e:
            print(f"Error uploading CINeMA report for outcome {idx}: {e}")
    
    return cinema_net_data, uploaded_labels, stored_filenames



@callback(
    Output({"type": "uploaded_cinema", "index": ALL}, "children", allow_duplicate=True),
    Input("cinema_location", "pathname"),
    State("cinema_net_data_STORAGE", "data"),
    State("cinema_filename_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    prevent_initial_call='initial_duplicate'
)
def load_cinema_from_storage(pathname, stored_data, stored_filenames, number_outcomes):
    """
    Load CINeMA data from STORAGE when navigating to CINeMA page.
    This restores the filenames when the page is refreshed or a project is imported.
    """
    if pathname != "/cinema":
        raise PreventUpdate
    
    num_outcomes = int(number_outcomes or 0)
    if num_outcomes < 1:
        raise PreventUpdate
    
    # Initialize filename display list
    filename_display = [""] * num_outcomes
    
    # Check if there's stored data and filenames
    if stored_data and isinstance(stored_data, list) and stored_filenames and isinstance(stored_filenames, list):
        for idx in range(min(len(stored_filenames), num_outcomes)):
            if stored_filenames[idx]:
                filename_display[idx] = f"Loaded: {stored_filenames[idx]}"
    
    return filename_display


@callback(
    Output("cinema_demo_note", "children"),
    Output("cinema_demo_note", "style"),
    Input("cinema_mode", "value"),
    Input("forest_data_STORAGE", "data"),
)
def cinema_demo_note(mode, forest_data):
    from tools.functions_cinema_eval import is_demo_results, DEMO_NOTE
    if mode != "evaluate" or not is_demo_results(forest_data):
        return [], {"display": "none"}
    return [html.Span("!", className="cinema-missing-icon"), html.Span(DEMO_NOTE)], {}


# the demo project comes with the reports of the CINeMA software: "Upload CINeMA reports" is its choice, unless an
# evaluation has been made in NMAstudio for it
@callback(
    Output("cinema_mode", "value"),
    Input("forest_data_STORAGE", "data"),
    State("cinema_eval_STORAGE", "data"),
)
def cinema_demo_mode(forest_data, cinema):
    from tools.functions_cinema_eval import is_demo_results
    if not is_demo_results(forest_data):
        return no_update
    done = isinstance(cinema, dict) and any(cinema.get(k) for k in ("split", "est", "rb", "report", "swd", "sl",
                                                                      "ind", "imp", "het", "inc"))
    return no_update if done else "upload"



# no analysis results yet: a message instead of the page (as Results and NMA-KIT)
layout = html.Div(id="cinema-page", className="nma-modern cinema-page", children=[
    html.Div(
        id="cinema_not_ready_placeholder",
        className="nma-modern ui-empty-page",
        style={"display": "none"},
        children=empty_state(
            "CINeMA",
            "CINeMA needs analysis results",
            "The confidence in the results of each comparison is evaluated with CINeMA, here in NMAstudio or by "
            "uploading the CINeMA reports, so this page becomes available once an analysis has been run.",
            steps=[
                "Go to Setup and upload your dataset (a demonstration dataset can be downloaded there).",
                "Complete the setup steps and click Run analysis.",
                "When the analysis has finished, come back to this page.",
            ],
        ),
    ),
    _cinema_main,
])


@callback(
    Output("cinema_not_ready_placeholder", "style"),
    Output("cinema_main_content", "style"),
    Input("results_ready_STORAGE", "data"),
)
def cinema_has_data(results_ready):
    """No analysis results yet: the message only (as Results and NMA-KIT)."""
    ok = bool(results_ready)
    return ({"display": "none"}, {}) if ok else ({}, {"display": "none"})


register_tutorial("cinema", "cinema")   # the "Watch how" button of the header (tools/tutorial_videos.py)

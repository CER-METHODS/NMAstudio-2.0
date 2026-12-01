"""Set up the analysis (/setup-analysis): opened by "Submit and setup analysis" at the end of the import
(pages/setup.py). The analysis options are coming; for now "Run default analysis" opens the analysis
window (modal_data_checks in app.py), whose steps and "Go to the results" are in pages/setup.py.
(Results of an analysis run outside NMAstudio: "Import existing results", pages/import_results.py.)"""

import dash
from dash import html, dcc, Input, Output, State, callback
from dash.exceptions import PreventUpdate

dash.register_page(__name__, path="/setup-analysis", name="Set up analysis")


# example files (psoriasis demo), one per outcome and kind: assets/templates/
layout = html.Div(
    [
        # "Go to the results" in the analysis window navigates with this (finalize_analysis, pages/setup.py)
        dcc.Location(id="analysis_page_location", refresh=True),
        html.Div(
            html.Div(
                [
                    html.Span("Analysis", className="ui-eyebrow"),
                    html.H2("Setup your analysis", className="ui-heading"),
                    html.P("Choose how to analyse the dataset you imported.", className="ui-intro"),
                ],
                className="ui-hero-text",
            ),
            className="ui-hero ui-hero-compact",
        ),
        html.Div(
            [
                html.H3("Coming soon...", className="analysis-soon-title"),
                html.P("Options to set up the analysis will be available here. For now, you can run the "
                       "default analysis.", className="analysis-soon-text"),
                html.Div(id="analysis_data_status", className="analysis-soon-text"),
                html.Button("Run default analysis", id="run_default_analysis", n_clicks=0,
                            className="ui-button ui-button-accent setup-run-button"),
            ],
            className="ui-card analysis-soon",
        ),
    ],
    className="nma-modern setup-page analysis-page",
)


@callback(
    Output("run_default_analysis", "disabled"),
    Output("analysis_data_status", "children"),
    Input("analysis_page_location", "pathname"),
    State("net_data_STORAGE", "data"),
)
def analysis_data_ready(_path, net_data):
    """The analysis needs an imported dataset (Setup, "Submit and setup analysis")."""
    if net_data:
        return False, None
    return True, html.Span(["No imported dataset yet. Go to ", html.A("Setup", href="/setup"),
                            " and import your dataset first."], className="analysis-missing")


_STEPS = ["para-check-data", "para-anls-data", "para-pairwise-data", "para-LT-data", "para-FA-data"]


@callback(
    [Output("modal_data_checks", "is_open", allow_duplicate=True)]
    + [Output(s, "data", allow_duplicate=True) for s in _STEPS]
    + [Output(s + "-modal", "children", allow_duplicate=True) for s in _STEPS]
    + [Output("results_source_STORAGE", "data", allow_duplicate=True)],
    Input("run_default_analysis", "n_clicks"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def run_default_analysis(n, net_data):
    """Opens the analysis window: its steps start when it opens (pages/setup.py). The imported dataset is
    kept, so the analysis can be run again from here without importing it again; the progress of a previous
    run is cleared first."""
    if not n or not net_data:
        raise PreventUpdate
    return [True] + [None] * len(_STEPS) + [None] * len(_STEPS) + [{}]  # results of NMAstudio

import dash_bootstrap_components as dbc
from dash import Input, Output, State, callback, clientside_callback
from dash import html, dcc  # (window styles: assets/setup.css .saveload-*)
import json
import base64
from assets.storage import (
    STORAGESTATE,
    STORAGEOUTPUT,
    __load_project,
    __storage_to_dict,
)
from assets.skt_storage import SKT_EMPTY_STORAGE

def _card(title, children):
    return html.Div([html.H3(title, className="saveload-card-title")] + children, className="saveload-card")


# Save / Load Project window (Setup and Results pages). Styles: .saveload-* in assets/setup.css
saveload_modal = html.Div(
    [
        # Hidden store to trigger redirect after project upload
        dcc.Store(id="project_upload_trigger", data=None),
        dcc.Store(id="project_upload_redirect", data=None),  # (output of the redirect after loading)
        dbc.Button(
            "Save/Load Project",
            id="open_saveload",
            n_clicks=0,
            style={
                "backgroundColor": "#00ab9c",
                "height": "40px",
            },
        ),
        dbc.Modal(
            [
                dbc.ModalHeader(
                    html.Div([
                        html.Span("Project", className="ui-eyebrow"),
                        html.H2("Save or load a project", className="nma-modal-title"),
                    ]),
                    close_button=True,
                ),
                dbc.ModalBody(
                    html.Div(
                        [
                            _card("Save this project", [
                                html.P("Everything you have done so far (the data, the settings, the analysis "
                                       "results, CINeMA reports and NMA-KIT edits) is saved in one file on your "
                                       "computer. Load it later to continue where you left off.",
                                       className="saveload-text"),
                                html.Label("File name", htmlFor="input-projectname", className="saveload-label"),
                                html.Div([
                                    dcc.Input(id="input-projectname", type="text", placeholder="my_project",
                                              debounce=False, className="saveload-input"),
                                    html.Span(".nmastudio", className="saveload-ext"),
                                ], className="saveload-name"),
                                html.Button([html.Img(src="/assets/icons/download.png", alt=""), "Save project"],
                                            id="btn_json", n_clicks=0, className="saveload-button"),
                                dcc.Download(id="download-project-json"),
                                html.Div(id="output_username", className="saveload-message"),
                            ]),
                            _card("Load a saved project", [
                                html.P("Open a project saved before with NMAstudio (a .nmastudio file). It "
                                       "replaces the project now open.", className="saveload-text"),
                                dcc.Upload(
                                    id="upload-json",
                                    children=html.Div([
                                        html.Img(src="/assets/icons/download.png", alt="", className="saveload-drop-icon"),
                                        html.Span(["Drag and drop a ", html.B(".nmastudio"), " file here, or ",
                                                   html.Span("choose a file", className="saveload-drop-link")]),
                                    ], className="saveload-drop-inner"),
                                    accept=".nmastudio,.json",
                                    multiple=False,
                                    className="saveload-drop",
                                ),
                                dcc.Loading(html.Div(id="load_project_message", className="saveload-message"),
                                            type="dot", color="#1f8a8a"),
                            ]),
                        ],
                        className="saveload-grid",
                    )
                ),
                dbc.ModalFooter(
                    [
                        # (a second close button was used by the old window; kept hidden for the callbacks)
                        html.Button(id="close_saveload_2", n_clicks=0, style={"display": "none"}),
                        dbc.Button("Close", id="close_saveload", className="ms-auto", n_clicks=0),
                    ]
                ),
            ],
            id="modal_saveload",
            is_open=False,
            size="lg",
            modal_class_name="nma-modal saveload-modal",
        ),
    ],
    style={"display": "grid", "alignItems": "center"},
)


# modal Save/Load Project
@callback(
    Output("modal_saveload", "is_open"),
    [
        Input("open_saveload", "n_clicks"),
        Input("close_saveload", "n_clicks"),
        Input("close_saveload_2", "n_clicks"),
    ],
    [State("modal_saveload", "is_open")],
)
def toggle_modal(n1, n2, n2_close, is_open):
    if n1 or n2 or n2_close:
        return not is_open
    return is_open


# Download project
@callback(
    Output("download-project-json", "data"),
    Output("output_username", "children"),
    Input("btn_json", "n_clicks"),
    [STORAGESTATE],
    State("input-projectname", "value"),
    State("KT_advanced_data_STORAGE", "data"),
    State("KT_advanced_key_SKT", "data"),
    prevent_initial_call=True,
)
def export_json(n_clicks, storagium, prjname, kt_detailed=None, kt_detailed_key=None):
    import re
    project_dict = __storage_to_dict(storagium)
    # the NMA-KIT Detailed report table, with the comments and risks typed in it (its fingerprint tells
    # NMA-KIT to reuse it after loading, as the results are the same)
    project_dict["KT_advanced_data_STORAGE"] = kt_detailed
    project_dict["KT_advanced_key_SKT"] = kt_detailed_key
    json_string = json.dumps(project_dict, indent=4)
    # a safe file name; "project" when none is given (it used to be "None.nmastudio")
    name = re.sub(r"[^\w\- .]+", "_", (prjname or "").strip()).strip(" .") or "project"
    if name.lower().endswith(".nmastudio"):
        name = name[: -len(".nmastudio")] or "project"
    filename = f"{name}.nmastudio"
    return (dict(content=json_string, filename=filename, type="application/json"),
            html.Span(["\u2713 Downloading ", html.B(filename)],
                      className="saveload-ok"))


# Define callback to process uploaded file (reactivated for file processing, but output display is disabled)
@callback(
    STORAGEOUTPUT
    + [
        Output("treatment_fullnames_SKT", "data", allow_duplicate=True),
        Output("project_upload_trigger", "data"),
        Output("load_project_message", "children"),
        # the NMA-KIT Detailed report table saved with the project (comments, risks); none in older files
        Output("KT_advanced_data_STORAGE", "data", allow_duplicate=True),
        Output("KT_advanced_key_SKT", "data", allow_duplicate=True),
    ],  # Add SKT clear + trigger output + message
    Input("upload-json", "contents"),
    State("upload-json", "filename"),
    [STORAGESTATE],
    prevent_initial_call=True,
)
def update_output(contents, filename, storagium):
    # Guard: only proceed if there's actual file content (not on initial page load)
    if contents is None:
        from dash import no_update

        return [no_update] * (
            len(STORAGEOUTPUT) + 5
        )  # Don't update anything (storage + SKT + trigger + message + KIT detailed table)

    # Decode the file contents
    content_type, content_string = contents.split(",")
    decoded = base64.b64decode(content_string)

    try:
        # Parse JSON data
        prjdata = json.loads(decoded.decode("utf-8"))
        res = __load_project(storagium, prjdata)

        # Set results_ready to True
        from assets.storage import __get_state_of

        idx = __get_state_of("results_ready_STORAGE")
        res[idx] = True

        # Derive number of outcomes and outcome names from loaded data
        # First try to get from the project data directly (if it was saved)
        num_outcomes = prjdata.get("number_outcomes_STORAGE")
        outcome_names = prjdata.get("outcome_names_STORAGE")

        # If not in project, derive from forest_data_STORAGE
        if not num_outcomes:
            forest_data = prjdata.get("forest_data_STORAGE", [])
            if isinstance(forest_data, list):
                num_outcomes = len(forest_data)
            elif isinstance(forest_data, dict):
                # New format: count keys starting with "outcome"
                num_outcomes = len(
                    [k for k in forest_data.keys() if k.startswith("outcome")]
                )
            else:
                num_outcomes = 2  # Default

        # If outcome names not in project, use generic names
        if not outcome_names or not isinstance(outcome_names, list):
            outcome_names = [f"Outcome{i + 1}" for i in range(num_outcomes)]

        # Store the number of outcomes (as integer, not dict)
        idx_outcomes = __get_state_of("number_outcomes_STORAGE")
        res[idx_outcomes] = num_outcomes

        # Store outcome names (as list, not dict)
        idx_names = __get_state_of("outcome_names_STORAGE")
        res[idx_names] = outcome_names

        print(f"[DEBUG] Project loaded with {num_outcomes} outcomes")

        print(f"[DEBUG] Loaded project '{filename}' with {num_outcomes} outcomes")
        # Return storage data, clear SKT storage, and trigger redirect with timestamp
        import time

        return res + [
            SKT_EMPTY_STORAGE["treatment_fullnames_SKT"],
            time.time(),
            html.Span(["\u2713 ", html.B(filename), f" loaded ({num_outcomes} outcome"
                       f"{'s' if num_outcomes != 1 else ''}). Opening the results\u2026"], className="saveload-ok"),
            prjdata.get("KT_advanced_data_STORAGE"),
            prjdata.get("KT_advanced_key_SKT"),
        ]  # Clear SKT + timestamp triggers redirect
    except Exception as e:
        print(f"[ERROR] Failed to load project '{filename}': {e}")
        import traceback

        traceback.print_exc()
        # Return storage without changes on error, no trigger; tell the user
        from dash import no_update
        return [no_update] * len(STORAGEOUTPUT) + [no_update, no_update, html.Span(
            [html.B(filename or "This file"), " could not be loaded: it is not a project saved with NMAstudio "
             "(.nmastudio file)."], className="saveload-error"), no_update, no_update]


# a project was loaded (on any page with the Save / Load window): open Results with the loaded project
# (a full page load, so every page starts from the loaded project; a short pause lets the storage be written)
clientside_callback(
    """
    function(trigger) {
        if (!trigger) { return window.dash_clientside.no_update; }
        setTimeout(function() { window.location.href = '/results'; }, 600);
        return window.dash_clientside.no_update;
    }
    """,
    Output("project_upload_redirect", "data"),
    Input("project_upload_trigger", "data"),
    prevent_initial_call=True,
)

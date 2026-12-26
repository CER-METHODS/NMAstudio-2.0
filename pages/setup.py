###############################SETUP page###########################

import dash
import pandas as pd
import io
import json
import os
import re
import time
from urllib.parse import urlparse
from dash import Input, Output, State, callback, html, dcc, ALL
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
import dash_ag_grid as dag

from assets.alerts import (  # type: ignore
    R_errors_data,
    R_errors_nma,
    R_errors_pair,
    R_errors_league,
    R_errors_funnel,
    dataupload_error,
)
from assets.storage import (  # type: ignore
    STORAGE,
    STORAGEOUTPUT,
    STORAGESTATE,
    EMPTY_STORAGE,
    __load_project,
    __get_state_of,
)
from assets.skt_storage import SKT_EMPTY_STORAGE, SKT_STORAGE_KEYS  # type: ignore
from assets.Tabs.saveload_modal_button import saveload_modal  # type: ignore
from assets.modal_values import options_format  # type: ignore

# modal_checks moved to app.py global layout (dbc.Modal doesn't render in page layouts)
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial
import tools.multi_import_ui as multi_ui  # (more than one dataset: its callbacks)
from tools.functions_project_setup import (
    __selectbox1_options,
    __update_options,
    __primaryout_selection,
    __outcomes_type,
    __upload_cinema,
    __variable_selection,
    __effect_modifier_options,
    outcome_display_names,
    outcome_panel_label,
)  # type: ignore
from tools.functions_modal_SUBMIT_data import (
    __data_trans,
)  # type: ignore
from tools.functions_NMA_runs import (
    __modal_submit_checks_DATACHECKS,
    __modal_submit_checks_NMA_new,
    __modal_submit_checks_PAIRWISE_new,
    __modal_submit_checks_LT_new,
    __modal_submit_checks_FUNNEL_new,
)  # type: ignore


dash.register_page(__name__, path="/setup")

def __connector(element_id):
    """Thin vertical line between steps; callbacks toggle its `style`."""
    return html.Div(
        html.Span(),
        id=element_id,
        className="setup-connector",
        style={"display": "none", "justifyContent": "center"},
    )


def __note(*children, text_id=None):
    text_kwargs = {"id": text_id} if text_id else {}
    return html.Div(
        [html.Span("i", className="ui-note-icon"), html.Span(list(children), **text_kwargs)],
        className="ui-note",
    )


def __overall_variables_note(data_format):
    """Short side note for the 'Select overall variables' step, worded for the chosen format.
    Required/optional is already shown in the field labels, so it is not repeated here."""
    if data_format in ("contrast", "iv"):
        intervention = html.Li([html.B("Intervention 1 / 2"), ": the two interventions compared in each row"])
        unit = "rows"
    else:
        intervention = html.Li([html.B("Intervention"), ": the intervention of each arm"])
        unit = "arms"
    return [
        html.Ul(
            [
                html.Li([html.B("Study ID"), ": the same on all rows of a study"]),
                intervention,
                html.Li([
                    html.B("Intervention 1 / 2 class" if data_format in ("contrast", "iv") else "Intervention class"),
                    ": used to colour the nodes of the network graph by class "
                    "(Graph Options → Grouping by class). Without it, that option is not available",
                ]),
                html.Li([html.B("Study name"), ": optional; shown in the outputs instead of the study ID "
                         "(it can be the same column as the study ID, which is always used for the analysis)"]),
                html.Li([html.B("Publication year"), ": used to show the network over time"]),

            ],
            className="ui-note-list",
        ),
    ]


def __card(title, body, title_id=None):
    """Step card. The number in the badge is filled in by CSS (counter in setup.css),
    counting only the steps that are visible."""
    title_kwargs = {"id": title_id} if title_id else {}
    return html.Div(
        [
            html.Div(
                [
                    html.Span(className="ui-badge setup-step-number"),
                    html.P(title, className="ui-card-title", **title_kwargs),
                ],
                className="ui-card-header",
            ),
            *body,
        ],
        className="ui-card",
    )


layout = html.Div(
    id="upload_page",
    className="nma-modern setup-page",
    children=[
        dcc.Location(id="setup_page_location", refresh=True),
        # "Import additional data" (Results -> /setup?edit=1): the choices of the last import, used as the starting
        # values of the steps (restore_import below)
        dcc.Store(id="import_edit_RUN", storage_type="memory"),
        # STORAGE moved to app.py global layout for proper localStorage persistence
        # Alert modals moved to app.py global layout (available on all pages)
        # Hidden placeholder components for dynamic callbacks (prevent "nonexistent object" errors)
        html.Div(
            [
                dcc.Checklist(id="effect_modifier_checkbox", options=[], value=[]),
                dcc.Checklist(id="no_effect_modifier", options=[], value=[]),
            ],
            style={"display": "none"},
        ),
        # ---------- header + toolbar ----------
        html.Div(
            [
                html.Div(
                    [
                        html.Span("Project setup", className="ui-eyebrow"),
                        html.H2("Import your dataset", className="ui-heading"),
                        html.P(
                            "Each new step appears once the previous one is done.",
                            className="ui-intro",
                        ),
                    ],
                    className="ui-hero-text",
                ),
                html.Div(
                    [
                        tutorial_button("setup", "import"),   # (tools/tutorial_videos.py)
                        html.A(
                            [
                                html.Img(
                                    src="/assets/icons/reset.png",
                                    className="setup-reset-icon",
                                ),
                                "Start a new project",
                            ],
                            id="reset_project",
                            href="#",
                            className="ui-button-secondary",
                        ),
                        dbc.Tooltip(
                            "Delete the data and results of this project and start again (you can save it first)",
                            placement="top",
                            target="reset_project",
                        ),
                        saveload_modal,  # saveload_modal_button.py (at the right of Reset data)
                    ],
                    className="setup-toolbar ui-hero-actions",
                ),
                tutorial_modal("setup", "import"),
                dcc.ConfirmDialog(
                    id="confirm-reset",
                    message="All changes will be lost! Are you sure you want to continue?",
                ),
                dcc.ConfirmDialog(
                    id="confirm-project-title",
                    message="Project title saved successfully!",
                ),
                dcc.ConfirmDialog(
                    id="error-project-title",
                    message="Invalid project title. Please enter a valid title (3-200 characters, no special characters).",
                ),
                dcc.ConfirmDialog(
                    id="confirm-protocol-link",
                    message="Protocol link saved successfully!",
                ),
                dcc.ConfirmDialog(
                    id="error-protocol-link",
                    message="Invalid URL. Please enter a valid protocol link (e.g., https://example.com/protocol).",
                ),
            ],
            className="ui-hero ui-hero-compact",
        ),
        # Message shown when uploader is hidden (project loaded): at the top, under the title card
        html.Div(
            __note("Update data import: your data and the choices of your last import are filled in below. Add "
                   "outcomes, optional variables, effect modifiers or datasets, change any step, or replace a file "
                   "(the choices are kept where its columns are the same), then click \u201cSubmit and setup "
                   "analysis\u201d. Nothing changes in your project until you submit."),
            id="import_edit_note",
            className="setup-hidden-message",
            style={"display": "none"},
        ),
        html.Div(
            __note("The choices of this project were not saved with it (the demo, or a project imported or saved "
                   "with an earlier version), so they were reconstructed from the data: please check each step."),
            id="import_inferred_note",
            className="setup-hidden-message",
            style={"display": "none"},
        ),
        html.Div(
            __note("To upload a new dataset, first reset the project with the Reset data button above. To add outcomes, "
                   "variables or effect modifiers to the dataset already imported, or upload an updated file, use ",
                   html.A("Update data import", href="/setup?edit=1"), ". To run a new analysis of the dataset "
                   "already imported, use ", html.A("Setup new analysis", href="/setup-analysis?new=1"), "."),
            id="uploader-hidden-message",
            className="setup-hidden-message",
            style={"display": "none"},
        ),
        # a dataset imported ("Submit"), not analysed yet: it is kept (hide_uploader_when_results_ready)
        html.Div(
            id="import_pending_message",
            className="setup-hidden-message",
            style={"display": "none"},
        ),
        # ---------- 1. project details: title + protocol link ----------
        html.Div(
            [
                __card(
                    "Project details",
                    [
                        html.Div(
                            [
                                html.P("Project title:", id="project-title-label", className="ui-subtitle"),
                                html.Div(
                                    [
                                        dcc.Input(
                                            id="project-title",
                                            className="ui-input",
                                            placeholder="Enter your project title",
                                        ),
                                        html.Button(
                                            "Save",
                                            n_clicks=0,
                                            id="project_title_button",
                                            disabled=True,
                                            className="ui-button",
                                        ),
                                    ],
                                    className="ui-input-row",
                                ),
                            ],
                            id="project-title-input",
                        ),
                        html.Div(
                            [
                                html.P("Protocol link:", id="protocol-link-label", className="ui-subtitle"),
                                html.Div(
                                    [
                                        dcc.Input(
                                            id="protocol-link",
                                            className="ui-input",
                                            placeholder="Enter protocol URL or DOI",
                                        ),
                                        html.Button(
                                            "Save",
                                            n_clicks=0,
                                            id="protocol_link_button",
                                            disabled=True,
                                            className="ui-button",
                                        ),
                                    ],
                                    className="ui-input-row",
                                ),
                            ],
                            id="protocol-link-input",
                        ),
                    ],
                ),
                __note(
                    "Enter a descriptive title for your network meta-analysis project.\n"
                    "NMAstudio requires a link to the protocol or its DOI."
                ),
            ],
            className="setup-step setup-step-details",
        ),
        __connector("arrow_protocol"),
        # ---------- data upload and analysis steps ----------
        # a dataset imported (or analysed): the upload card kept, inactive, with the name of the file
        # (hide_uploader_when_results_ready; a new dataset: first "Reset data")
        html.Div(
            id="upload_done",
            className="setup-steps",
            style={"display": "none"},
            children=[
                html.Div(
                    [
                        __card(
                            "Upload your dataset",
                            [
                                html.Div(
                                    html.Div(
                                        [
                                            html.Span("⇪", className="ui-dropzone-icon"),
                                            html.Span("Dataset imported"),
                                            html.Span("To upload a new dataset, first reset the project (Reset data, "
                                                      "above).", className="ui-dropzone-hint"),
                                        ],
                                        className="ui-dropzone-inner",
                                    ),
                                    className="ui-dropzone setup-dropzone-done",
                                ),
                                html.P("", id="upload_done_file", className="ui-filename"),
                            ],
                        ),
                        __note("The dataset should be uploaded in CSV format."),
                    ],
                    className="setup-step",
                ),
            ],
        ),
        html.Div(
            id="uploader",
            className="setup-steps",
            style={"display": "block"},
            children=[
                # 2. upload dataset
                html.Div(
                    [
                        __card(
                            "Upload your dataset",
                            [
                                # (above the upload box, apart from the datasets uploaded) the demonstration dataset and the explanation of its variables
                                html.P(
                                    [
                                        html.Button("Download a demonstration dataset", id="setup_demodata",
                                                    n_clicks=0, className="setup-upload-link"),
                                        html.Br(),
                                        "along with ",
                                        # (opens in a new tab, as the guide to the formats)
                                        html.A("an explanation of the included variables",
                                               href="/assets/variables_explain.pdf", target="_blank",
                                               id="setup_data_explain", className="setup-upload-link"),
                                        dcc.Download(id="setup_download_demodata"),
                                    ],
                                    className="setup-upload-help",
                                ),
                                dcc.Upload(
                                    html.Div(
                                        [
                                            html.Span("⇪", className="ui-dropzone-icon"),
                                            html.Span(
                                                [
                                                    "Drag and drop or ",
                                                    html.Span("select a file", className="ui-dropzone-link"),
                                                ]
                                            ),
                                            html.Span("CSV file", className="ui-dropzone-hint"),
                                        ],
                                        className="ui-dropzone-inner",
                                    ),
                                    id="datatable-upload2",
                                    multiple=False,
                                    accept=".csv,text/csv",   # (the file chooser shows CSV files only)
                                    className="ui-dropzone",
                                ),
                                html.Div(id="upload_error", className="setup-upload-error"),
                                html.Div([html.Span(id="ds1_label", className="setup-file-label"),
                                          html.Span("", id="uploaded_datafile2",
                                                    className="ui-filename setup-file-name"),
                                          # (as for the datasets added: another file, or none)
                                          html.Span([html.Button("Replace", id="ds1_replace", n_clicks=0,
                                                                 className="setup-upload-link setup-extra-action"),
                                                     html.Button("Remove", id="ds1_remove", n_clicks=0,
                                                                 className="setup-upload-link setup-extra-action")],
                                                    id="ds1_actions", className="setup-file-actions",
                                                    style={"display": "none"})],
                                         className="setup-file-row"),
                                # more datasets (tools/multi_import_ui.py)
                                multi_ui.upload_block(),
                                html.P("The files are imported into your project when you click \u201cSubmit and "
                                       "setup analysis\u201d at the end. Until then they are kept only while this page "
                                       "is open.", id="upload_keep_note", className="setup-upload-keep",
                                       style={"display": "none"}),
                            ],
                        ),
                        __note("The dataset should be uploaded in CSV format. The data can also be in more than "
                               "one dataset, each with its own format (e.g. the outcomes in one, the effect "
                               "modifiers in another): add them with \u201cAdd another dataset\u201d. All the "
                               "datasets must belong to the same network meta-analysis (the same review, studies "
                               "and interventions): they are put together, matched by study ID and intervention "
                               "name."),
                    ],
                    className="setup-step",
                    id="upload_original_data",
                ),
                __connector("arrow_step1"),
                # 3. data format
                html.Div(
                    [
                        __card(
                            "Select the format of your dataset",
                            [
                                html.P(id="ds1_fmt_label", className="setup-extra-title"),
                                dcc.RadioItems(
                                    id="radio-format",
                                    options=options_format,
                                    className="ui-choices",
                                ),
                                html.Div(id="extra_ds_formats"),
                            ],
                        ),
                        __note(
                            "See the differences between the formats in ",
                            html.A(
                                "this guide (PDF)",
                                href="assets/data format.pdf",
                                target="_blank",
                            ),
                            ".",
                        ),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="dropdowns-DIV2",
                ),
                __connector("arrow_step_3"),
                # 4. number of outcomes
                html.Div(
                    [
                        __card(
                            "Enter the number of outcomes",
                            [
                                html.Div(
                                    [
                                        # (the next steps start by themselves shortly after the number is typed:
                                        # a short wait, so that typing "12" does not first make the steps for 1)
                                        dcc.Input(
                                            id="number-outcomes",
                                            className="ui-input setup-input-number",
                                            type="number",
                                            min=1,
                                            step=1,
                                            debounce=0.6,
                                            placeholder="e.g. 3",
                                        ),
                                        # (no longer shown: "clicked" when a number is entered, so that the steps
                                        # that start with it work as before)
                                        html.Button(
                                            "OK",
                                            n_clicks=0,
                                            id="num_outcomes_button",
                                            disabled=True,
                                            className="ui-button",
                                            style={"display": "none"},
                                        ),
                                    ],
                                    className="ui-input-row",
                                ),
                            ],
                        ),
                        __note("NMAstudio supports any number of outcomes."),
                    ],
                    id="number-outcomes-input",
                    className="setup-step",
                ),
                __connector("arrow_step_primary"),
                # ---------- how the rest of the import is specified (after the format and the number of outcomes):
                # step by step (the cards) or in R code (tools/r_import_editor.py) ----------
                html.Div([
                    html.Div(
                        __card("How to specify the data import", [
                            dcc.RadioItems(
                                id="import_input_mode",
                                options=[{"label": html.Span("Step by step", className="analysis-mode-title"),
                                          "value": "cards"},
                                         {"label": html.Span([
                                             html.Span("Directly through the R code", className="analysis-mode-title"),
                                             html.Span("(not recommended for non experienced R users)",
                                                       className="analysis-mode-sub")]), "value": "r"}],
                                value="cards",   # (step by step preselected at every import)
                                className="ui-choices analysis-mode-choices"),
                            html.Div("Both allow the same import options, but for users with experience in R the "
                                     "second option is faster.", className="analysis-option-note"),
                        ]),
                        className="setup-step"),
                    __connector("arrow_import_mode"),
                    html.Div(
                        __card("The data import in R code", [
                            # (the code coloured, with line numbers, behind the text box: assets/r_editor.js)
                            html.Div([
                                html.Div(className="analysis-r-gutter", **{"aria-hidden": "true"}),
                                html.Pre(className="analysis-r-hl", **{"aria-hidden": "true"}),
                                dcc.Textarea(id="import_r_code", value="", spellCheck=False,
                                             className="analysis-r-code"),
                            ], className="analysis-r-editor import-r-editor"),
                            html.Div([
                                html.Button("Submit", id="import_r_submit", n_clicks=0,
                                            className="ui-button ui-button-accent"),
                            ], className="analysis-r-buttons"),
                            html.Div(id="import_r_msg", className="analysis-r-msg"),
                            # the code checked: the next page (as at the end of the import step by step)
                            html.Div([
                                html.Button("Setup analysis", id="import_r_go_analysis", n_clicks=0,
                                            className="ui-button ui-button-accent setup-run-button"),
                                html.Span("or", className="setup-run-or"),
                                html.Button("Import existing results", id="import_r_go_results", n_clicks=0,
                                            className="ui-button ui-button-secondary setup-run-button"),
                            ], id="import_r_next", className="setup-run-choices", style={"display": "none"}),
                            dcc.Store(id="import_r_checked"),   # (the code checked and its choices)
                            dcc.Store(id="import_r_run"),   # (the choices of the code, read: data_trans imports)
                        ]),
                        id="import_r_step", className="setup-step", style={"display": "none"}),
                ], id="import_mode_block", style={"display": "none"}),
                html.Div([
                # 5. outcome types and names
                html.Div(
                    [
                        __card(
                            "Outcome types and names",
                            [html.Div(id="outcomes_type", className="setup-outcome-list")],
                        ),
                        __note("Select the type of each outcome (binary or continuous; also time-to-event for "
                               "inverse-variance data) and enter its name."),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="select-out-type",
                ),
                __connector("arrow_step_2"),
                # 6. study-level variables (after the outcomes)
                html.Div(
                    [
                        __card(
                            "Select overall variables",
                            [html.P(id="ds1_ovr_label", className="setup-extra-title"), html.Div(id="select-box-1"),
                             html.Div(id="extra_ds_overall"), html.Div(id="extra_ds_optional"),
                             html.P([html.Span("*", className="ui-required"), " required"], className="setup-required-legend")],
                        ),
                        __note(
                            *__overall_variables_note(None),
                            text_id="overall-variables-note",
                        ),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="select-overall",
                ),
                __connector("arrow_step_4"),
                # 7. outcomes for the league table
                html.Div(
                    [
                        __card(
                            "Select two outcomes for the main league table",
                            [html.Div(id="outcomes_primary")],
                        ),
                        __note("Select the two outcomes shown first in the league table for two outcomes: the "
                               "first one in the lower triangle, the second one in the upper triangle. \"Skip\" "
                               "uses the first two outcomes. In the Results page you can then make this table for "
                               "any other two outcomes."),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="select-out-primary",
                ),
                __connector("arrow_step_5"),
                # 8. direction and variables per outcome (the effect measure: Set up analysis)
                html.Div(
                    [
                        __card(
                            "Outcome-specific direction and variables",
                            [html.Div(id="variable_selection"), html.P([html.Span("*", className="ui-required"), " required"], className="setup-required-legend")],
                        ),
                        __note(
                            "Within one outcome, each variable needs its own column (e.g. not the same column for "
                            "the events and the participants). The same column can be used for different outcomes, "
                            'e.g. one "N" column for the participants of two outcomes. Risk of bias is optional and '
                            "can differ between outcomes (or be the same column)."
                        ),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="select_variables",
                ),
                __connector("arrow_step3"),
                # 9. effect modifiers
                html.Div(
                    [
                        __card(
                            "Select potential effect modifiers",
                            [html.P(id="ds1_mod_label", className="setup-extra-title"),
                             html.Div(id="select_effect_modifier"), html.Div(id="extra_ds_modifiers"),
                             html.Div(id="effect_modifier_skip_wrap"),   # ("Skip": after the lists of all datasets)
                             html.Div(id="extra_ds_missing", className="setup-dup-message")],
                        ),
                        __note(
                            'Select the potential effect modifiers you want to check, or tick "Skip".\n'
                            "For long-format datasets, arms of the same study should have the same "
                            "effect modifier value."
                        ),
                    ],
                    className="setup-step",
                    style={"display": "none", "justifyContent": "center"},
                    id="effect_modifier_select",
                ),
                __connector("arrow_step4"),
                # import finished: the intervention names to check, then the next page (pages/setup_analysis.py)
                html.Div(
                    [
                        html.Div(id="setup_treatment_preview", className="setup-treatments"),
                        # the dataset changed in NMAstudio (tools/import_checks.py): the data editor, another file
                        html.Div(
                            [
                                html.Div(id="imp_edited_note", className="setup-data-edited"),
                                html.Div(
                                    [
                                        html.Button("Edit the data", id="imp_edit_open", n_clicks=0,
                                                    className="ui-button ui-button-secondary setup-data-button"),
                                        html.Button("Replace the dataset", id="imp_replace", n_clicks=0,
                                                    className="ui-button ui-button-secondary setup-data-button"),
                                        html.Span(id="extra_replace_end", className="setup-data-buttons"),
                                        html.Button("Download the changed data", id="imp_download_btn",
                                                    n_clicks=0, style={"display": "none"},
                                                    className="ui-button ui-button-secondary setup-data-button"),
                                    ],
                                    className="setup-data-buttons",
                                ),
                                dcc.Download(id="imp_download"),
                            ],
                            id="setup_data_actions",
                            className="setup-data-actions",
                        ),
                        html.Div(
                            [
                                html.Button(
                                    "Submit and setup analysis",
                                    id="upload_modal_data2",
                                    disabled=True,
                                    className="ui-button ui-button-accent setup-run-button",
                                ),
                                html.Span("or", className="setup-run-or"),
                                # results of an analysis run outside NMAstudio (pages/import_results.py)
                                html.Button(
                                    "Import existing results",
                                    id="import_results_button",
                                    disabled=True,
                                    className="ui-button ui-button-secondary setup-run-button",
                                ),
                            ],
                            className="setup-run-choices",
                        ),
                    ],
                    className="setup-run",
                    style={"display": "none"},
                    id="run_button",
                ),
                ], id="import_cards_wrap"),   # (hidden when the import is specified in R code)
            ],
        ),
        # modal_checks moved to app.py global layout (dbc.Modal doesn't render in page layouts)
        # Error modals for R analysis failures
        R_errors_data,
        R_errors_nma,
        R_errors_pair,
        R_errors_league,
        R_errors_funnel,
        html.Div(id="dummy-console-logger", style={"display": "none"}),
        # ("step finished" signals of the analysis chain: app.py, as the analysis runs from /setup-analysis;
        # each holds a fresh timestamp after a successful step, so the next step always starts)
        # Set when the project is reset; a clientside callback then reloads the page so
        # every setup box (uploaded file, format, columns, outcomes...) starts empty again.
        dcc.Store(id="reset_done_RUN", storage_type="memory"),
        # corrections of the dataset in NMAstudio (tools/import_checks.py): names marked as different by the user,
        # and the number of cells changed in the file as uploaded (with the fingerprint of the file corrected)
        dcc.Store(id="imp_ignore_RUN", storage_type="session"),
        *multi_ui.stores(),
        dcc.Store(id="imp_edits_RUN", storage_type="session"),
        dbc.Modal(
            [
                dbc.ModalHeader(dbc.ModalTitle("Start a new project?")),
                dbc.ModalBody(
                    [
                        html.P("This deletes everything of the current project from NMAstudio:"),
                        html.Ul([html.Li("the imported data and the choices of the import;"),
                                 html.Li("the analysis and its results;"),
                                 html.Li("the CINeMA evaluation and the NMA-KIT.")], className="setup-confirm-list"),
                        html.P("To be able to come back to it, save the project first (a file on your computer, "
                               "which you can load again later)."),
                    ]
                ),
                dbc.ModalFooter(
                    [
                        html.Button("Save the project first", id="new_project_save", n_clicks=0,
                                    className="ui-button ui-button-secondary setup-editor-download"),
                        html.Button("Cancel", id="new_project_cancel", n_clicks=0,
                                    className="ui-button ui-button-secondary"),
                        html.Button("Delete and start a new project", id="new_project_confirm", n_clicks=0,
                                    className="ui-button setup-danger-button"),
                    ]
                ),
            ],
            id="new_project_modal",
            is_open=False,
            modal_class_name="nma-modal setup-confirm-modal",
        ),
        dbc.Modal(
            [
                dbc.ModalHeader(dbc.ModalTitle("Edit the data")),
                dbc.ModalBody(
                    [
                        dcc.RadioItems(id="imp_editor_mode", value="table", inline=True,
                                       options=[{"label": "Table", "value": "table"},
                                                {"label": html.Span([
                                                    "R code ",
                                                    html.Span("(not recommended for non experienced R users)",
                                                              className="setup-editor-mode-hint")]),
                                                 "value": "r"}],
                                       className="ui-choices setup-editor-mode"),
                        html.P("The changes are made to the copy of the dataset in NMAstudio, not to your file: "
                               "download the changed data to keep them.", className="setup-editor-note"),
                        html.Div(
                            [
                                dcc.Dropdown(id="imp_editor_ds", clearable=False, value=1,
                                             className="ui-dropdown setup-editor-ds"),
                                html.Span("Changes not saved are lost when another dataset is chosen.",
                                          className="setup-editor-note"),
                            ],
                            id="imp_editor_ds_wrap",
                            className="setup-editor-ds-row",
                            style={"display": "none"},
                        ),
                        # the data in R code (tools/data_r_editor.py): read, not run
                        html.Div([
                            html.Div([
                                html.Div(className="analysis-r-gutter", **{"aria-hidden": "true"}),
                                html.Pre(className="analysis-r-hl", **{"aria-hidden": "true"}),
                                dcc.Textarea(id="imp_r_data_code", value="", spellCheck=False,
                                             className="analysis-r-code"),
                            ], className="analysis-r-editor setup-data-r-editor"),
                            html.Div([html.Button("Apply the code", id="imp_r_data_apply", n_clicks=0,
                                                  className="ui-button ui-button-accent")],
                                     className="analysis-r-buttons"),
                            html.Div(id="imp_r_data_msg", className="analysis-r-msg"),
                        ], id="imp_editor_r_wrap", style={"display": "none"}),
                        dcc.Store(id="imp_edit_log_RUN", storage_type="memory"),   # (the changes, as R)
                        dcc.Input(id="imp_editor_search", type="text", placeholder="Search the rows...",
                                  debounce=False, className="setup-editor-search"),
                        dag.AgGrid(
                            id="imp_editor_grid",
                            rowData=[],
                            columnDefs=[],
                            defaultColDef={"minWidth": 90, "editable": True, "filter": True, "sortable": True,
                                           "resizable": True},
                            dashGridOptions={"singleClickEdit": True, "stopEditingWhenCellsLoseFocus": True,
                                             "undoRedoCellEditing": True, "animateRows": False},
                            style={"height": "62vh", "width": "100%"},
                            className="ag-theme-alpine",
                        ),
                    ]
                ),
                dbc.ModalFooter(
                    [
                        html.Button("Download this dataset", id="imp_editor_download", n_clicks=0,
                                    className="ui-button ui-button-secondary setup-editor-download"),
                        html.Button("Cancel", id="imp_edit_cancel", n_clicks=0,
                                    className="ui-button ui-button-secondary"),
                        html.Button("Save the changes", id="imp_edit_save", n_clicks=0,
                                    className="ui-button ui-button-accent"),
                    ]
                ),
            ],
            id="imp_editor",
            size="xl",
            is_open=False,
            scrollable=True,
            modal_class_name="nma-modal setup-editor-modal",
        ),
    ],
)


# Monitor function disabled in debug mode - comment out to enable
# @callback(
#     [Output("monitor_store", "children")],
#     [
#         Input("raw_data_STORAGE", "modified_timestamp"),
#     ],
#     [STORAGESTATE],
#     prevent_initial_call=True,
# )
# def project_store(_tsm, tstore):
#     if tstore:
#         mout = [
#             tstore[__get_state_of("results_ready")],
#             tstore[__get_state_of("raw_data_STORAGE")],
#         ]
#         if mout:
#             raw_table = mout
#         else:
#             raw_table = "empty"
#         res = [
#             html.Pre(
#                 f"OUR BEAUTIFUL STATE\n{json.dumps(raw_table, indent=2)}",
#                 style={"fontSize": "10px"},
#             )
#         ]
#     else:
#         res = ["nothing to see here"]
#     return res


# #Project reset
@callback(
    Output("new_project_modal", "is_open"),
    Input("reset_project", "n_clicks"),
    Input({"type": "new_project_open", "index": ALL}, "n_clicks"),
    Input("new_project_cancel", "n_clicks"),
    Input("new_project_confirm", "n_clicks"),
    Input("new_project_save", "n_clicks"),
    prevent_initial_call=True,
)
def display_confirm(*_):
    """"Start a new project": a confirmation (what is deleted, and saving the project first)."""
    trig = dash.ctx.triggered_id
    if isinstance(trig, dict) and not dash.ctx.triggered[0].get("value"):
        raise PreventUpdate
    return trig == "reset_project" or isinstance(trig, dict)


# "Save the project first": the Save / Load window (assets/Tabs/saveload_modal_button.py)
dash.clientside_callback(
    """function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        const b = document.getElementById('open_saveload');
        if (b) { setTimeout(function () { b.click(); }, 300); }
        return window.dash_clientside.no_update;
    }""",
    Output("new_project_save", "title"),
    Input("new_project_save", "n_clicks"),
    prevent_initial_call=True,
)


@callback(
    STORAGEOUTPUT
    # NMA-KIT: full names and the saved tables with the user's edits (risks, rationale...), so loading the
    # same data again starts from fresh tables
    + [Output(k, "data", allow_duplicate=True) for k in SKT_STORAGE_KEYS]
    + [
        Output("graph_settings_STORAGE", "data", allow_duplicate=True),  # network graph options (app.py)
        Output("reset_done_RUN", "data"),
    ],
    [Input("confirm-reset", "submit_n_clicks"), Input("new_project_confirm", "n_clicks")],
    [STORAGESTATE],
    prevent_initial_call=True,
)
def empty_stt(_nclicks, confirmed, storagium):
    # Guard: only proceed if user actually clicked (not on initial page load)
    if not _nclicks and not confirmed:
        return [dash.no_update] * (len(STORAGEOUTPUT) + len(SKT_STORAGE_KEYS) + 2)
    # CINeMA evaluation: the contributions and estimates of this project are computed again next time
    try:
        from tools.functions_cinema_eval import forget_project
        from tools.utils import get_net_data_json
        net = storagium[__get_state_of("net_data_STORAGE")]
        if net:
            forget_project(pd.read_json(io.StringIO(get_net_data_json(net)), orient="split"))
    except Exception as e:
        print(f"[CINeMA] reset: {e}")
    res = __load_project(storagium, EMPTY_STORAGE)
    idx = __get_state_of("results_ready_STORAGE")
    print(f"[DEBUG] empty_stt (reset): results_ready at index {idx} = {res[idx]}")
    # Also clear SKT storage and the network graph options; the reset signal reloads the page (see clientside
    # callback below, which also forgets the dragged node positions)
    return res + [SKT_EMPTY_STORAGE[k] for k in SKT_STORAGE_KEYS] + [{}, time.time()]


# After a reset, reload the setup page so the upload box and all selections are cleared too
# (they are page components, not stored data). The short delay lets the cleared stores
# be written to localStorage before the reload. The dragged node positions of the network graphs
# (assets/graph_memory.js) are forgotten too.
dash.clientside_callback(
    """
    function(resetDone) {
        if (resetDone) {
            try {
                Object.keys(window.localStorage)
                    .filter(function(k) { return k.indexOf('nma_graph_pos::') === 0; })
                    .forEach(function(k) { window.localStorage.removeItem(k); });
                // own names of the effect modifiers (NMA-KIT cards; the store is on the NMA-KIT page)
                ['kt_modifier_names', 'kt_modifier_names-timestamp']
                    .forEach(function(k) { window.localStorage.removeItem(k); });
            } catch (e) {}
            setTimeout(function() { window.location.reload(); }, 400);
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("reset_done_RUN", "modified_timestamp"),
    Input("reset_done_RUN", "data"),
    prevent_initial_call=True,
)


# "Import additional data" (Results): /setup?edit=1 reopens the import with the dataset already imported (no new
# upload needed) and the choices of the last import as starting values of every step (import_edit_RUN)
@callback(
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("datatable-upload2", "filename", allow_duplicate=True),
    Output("import_edit_RUN", "data"),
    Output("radio-format", "value", allow_duplicate=True),
    Output("number-outcomes", "value", allow_duplicate=True),
    Output("num_outcomes_button", "n_clicks", allow_duplicate=True),
    Output("import_edit_note", "style"),
    Output("import_inferred_note", "style"),
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Output("extra_ds_struct_RUN", "data", allow_duplicate=True),
    Output("imp_edit_log_RUN", "data", allow_duplicate=True),
    Input("setup_page_location", "search"),
    State("raw_data_STORAGE", "data"),
    State("import_settings_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
)
def restore_import(search, raw_data, settings, net_data, n_out, names, modifiers):
    hidden = {"display": "none"}
    if "edit=1" not in str(search or "") or not isinstance(raw_data, dict) or not raw_data.get("data"):
        return [dash.no_update] * 6 + [hidden, hidden, dash.no_update, dash.no_update, dash.no_update]
    import base64
    import io
    try:
        df = pd.read_json(io.StringIO(raw_data["data"]), orient="split")
    except ValueError:
        return [dash.no_update] * 6 + [hidden, hidden, dash.no_update, dash.no_update, dash.no_update]
    contents = "data:text/csv;base64," + base64.b64encode(df.to_csv(index=False).encode("utf-8")).decode()
    settings = settings if isinstance(settings, dict) else {}
    if not settings.get("format") and net_data:
        # no choices saved with this project: reconstructed from the analysed data
        from tools.functions_project_setup import infer_import_settings
        from tools.utils import get_net_data_json
        try:
            net_df = pd.read_json(io.StringIO(get_net_data_json(net_data)), orient="split")
            settings = infer_import_settings(df, net_df, n_out, names, modifiers)
        except Exception as e:  # keep the dataset; the steps then start empty
            print(f"[import additional data] choices could not be reconstructed: {e}")
    stem = str(settings.get("filename") or "dataset").rsplit(".", 1)[0]
    n = settings.get("n")
    # the datasets added (more than one dataset), with their choices
    extra = []
    chosen = {e.get("id"): e for e in (settings.get("extra") or []) if isinstance(e, dict)}
    for e in raw_data.get("extra") or []:
        try:
            edf = pd.read_json(io.StringIO(e["data"]), orient="split")
        except (ValueError, KeyError):
            continue
        c = chosen.get(e.get("id"), e)
        extra.append({"id": e["id"], "filename": e.get("filename"), "format": c.get("format"),
                      "overall": c.get("overall") or [], "mods": c.get("mods") or [],
                      "contents": "data:text/csv;base64," + base64.b64encode(
                          edf.to_csv(index=False).encode("utf-8")).decode()})
    return (contents, f"{stem}.csv", settings or None, settings.get("format") or dash.no_update,
            str(n) if n else dash.no_update, 1 if n else dash.no_update, {"display": "block"},
            {"display": "block"} if settings.get("inferred") else hidden,
            extra, [[d["id"], d["filename"], len(d["contents"])] for d in extra], list(settings.get("edits") or []))


# (after a project is loaded, Results opens: clientside callback in assets/Tabs/saveload_modal_button.py,
# as the Save / Load window is also on the Results and NMA-KIT pages)


### ---------------- PROJECT SETUP --------------- ###
@callback(
    Output("second-selection", "children"),
    [
        Input("dropdown-format", "value"),
        Input("dropdown-outcome1", "value"),
        Input("dropdown-outcome2", "value"),
    ],
    [
        State("datatable-upload2", "contents"),
        State("datatable-upload2", "filename"),
    ],
)
def update_options(
    search_value_format,
    search_value_outcome1,
    search_value_outcome2,
    contents,
    filename,
):
    return __update_options(
        search_value_format,
        search_value_outcome1,
        search_value_outcome2,
        contents,
        filename,
    )


# @app.callback([Output("upload_selection_second", "children"),
# Output("arrow_step2", "style")
# ],
# [Input("radio-format", "value"),
# Input("radio-outcome1", "value"),
# Input("radio-outcome2", "value")],
# [State('datatable-upload2', 'contents'),
# State('datatable-upload2', 'filename')]
# )
# def update_options(search_value_format, search_value_outcome1, search_value_outcome2, contents, filename):
# return __second_options(search_value_format, search_value_outcome1, search_value_outcome2, contents, filename)


# Step 6: outcome types and names - opens when the number of outcomes is confirmed
@callback(
    [
        Output("outcomes_type", "children"),
        Output("arrow_step_primary", "style"),
        Output("select-out-type", "style"),
    ],
    [
        Input("number-outcomes", "value"),
        Input("num_outcomes_button", "n_clicks"),
    ],
    State("import_edit_RUN", "data"),
    State("radio-format", "value"),
    State("extra_ds_RUN", "data"),
)
def update_outcomes_type(number_outcomes, click, preset=None, data_format=None, extra=None):
    # (time-to-event: effect estimates, in this dataset or in one added)
    if any(d.get("format") == "iv" for d in multi_ui.extras(extra)):
        data_format = "iv"
    return __outcomes_type(number_outcomes, click, preset, data_format)


# Step 7 (never shown): the outcomes of the league table for two outcomes, always the first two
@callback(
    [
        Output("outcomes_primary", "children"),
        Output("arrow_step_4", "style"),
        Output("select-out-primary", "style"),
    ],
    [
        Input("number-outcomes", "value"),
        Input({"type": "outcometype", "index": ALL}, "value"),
        Input({"type": "dataselectors_1", "index": ALL}, "value"),   # (after the overall variables)
    ],
    [
        State({"type": "nameoutcomes", "index": ALL}, "value"),
        State({"type": "outcomeprimary", "index": ALL}, "value"),
        State({"type": "noprimary", "index": ALL}, "value"),
        State("import_edit_RUN", "data"),
        State("radio-format", "value"),
    ],
)
def update_primary_outcomes(number_outcomes, outcometype, dataselectors, names, primary, skip, preset=None,
                            data_format=None):
    """The two outcomes of the league table for two outcomes: always the first two (the step is never shown; on the
    Results page the table can be made for any other two outcomes). The step's hidden checklists carry that choice,
    so the following steps and the analysis work as before."""
    hidden = {"display": "none", "justifyContent": "center"}
    trig = dash.callback_context.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "dataselectors_1":
        raise PreventUpdate   # (the overall variables changed: nothing to show)
    n = int(number_outcomes) if number_outcomes else 0
    # 2 or more outcomes: the first two; 1: no table for two outcomes
    primary, skip = ([[0, 1]], [[]]) if n >= 2 else ([[]], [["no"]])
    children, _, _ = __primaryout_selection(n, outcometype, names, primary, skip)
    return children, hidden, hidden


def _name_typed_or_stop(n_names):
    """The two label callbacks below only answer a name being typed. They also fire when the number of
    outcomes changes (outcome rows added or removed), at the same moment as the panels they write into
    are rebuilt (already with the names): writing into the old panels then breaks the Dash front end,
    which stops applying any later update (the page "gets stuck")."""
    ctx = dash.callback_context
    trig = ctx.triggered_id
    if not (isinstance(trig, dict) and trig.get("type") == "nameoutcomes"):
        raise PreventUpdate
    if any(int(o["id"]["index"]) >= n_names for o in ctx.outputs_list):
        raise PreventUpdate


# Show outcome names (instead of numbers) in later steps while the user types them.
# Only labels change, so selections already made are kept.
@callback(
    Output({"type": "outcomeprimary", "index": ALL}, "options"),
    Input({"type": "nameoutcomes", "index": ALL}, "value"),
    prevent_initial_call=True,
)
def update_primary_outcome_labels(names):
    _name_typed_or_stop(len(names))
    names_resolved = outcome_display_names(names, len(names))
    options = [{"label": n, "value": i} for i, n in enumerate(names_resolved)]
    return [options for _ in dash.callback_context.outputs_list]


@callback(
    Output({"type": "outcomepanel_label", "index": ALL}, "children"),
    Input({"type": "nameoutcomes", "index": ALL}, "value"),
    prevent_initial_call=True,
)
def update_outcome_panel_labels(names):
    _name_typed_or_stop(len(names))
    outputs = dash.callback_context.outputs_list
    total = len(outputs)
    names_resolved = outcome_display_names(names, total)
    labels = []
    for out in outputs:
        i = int(out["id"]["index"])
        labels.append(outcome_panel_label(names_resolved[i], i, total))
    return labels


# @callback(
#     [
#         Output("cinema_file", "children"),
#         Output("arrow_step_cinema", "style"),
#         Output("cinema-file-upload", "style"),
#     ],
#     [
#         Input("number-outcomes", "value"),
#         Input({"type": "outcometype", "index": ALL}, "value")
#     ]
# )
# def update_cinema_selection(
#     number_outcomes, outcometype
# ):
#     return __upload_cinema(
#         number_outcomes, outcometype
#     )



# Step 8: effect size, direction and variables per outcome
@callback(
    Output("variable_selection", "children"),
    [
        Input("number-outcomes", "value"),
        Input({"type": "outcometype", "index": ALL}, "value"),
        Input("radio-format", "value"),
    ],
    [
        State("datatable-upload2", "contents"),
        State("datatable-upload2", "filename"),
        State({"type": "nameoutcomes", "index": ALL}, "value"),
        State("import_edit_RUN", "data"),
        Input("extra_ds_struct_RUN", "data"),   # (a dataset added or removed: the "Dataset" choice of each outcome)
        State("extra_ds_RUN", "data"),
        State({"type": "outcome_dataset", "index": ALL}, "value"),
    ],
)
def update_variable_selection(
    number_outcomes, outcometype, data_format, contents, filename, names, preset=None, _struct=None, extra=None,
    ds_values=None
):
    return __variable_selection(
        number_outcomes, outcometype, data_format, contents, filename, names, preset, extra, ds_values
    )


# another dataset chosen for an outcome: its fields are those of that dataset (format, columns guessed)
@callback(
    Output({"type": "outcomevars", "index": dash.MATCH}, "children"),
    Input({"type": "outcome_dataset", "index": dash.MATCH}, "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State({"type": "nameoutcomes", "index": ALL}, "value"),
    State("radio-format", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def outcome_dataset_fields(k, types, names, fmt1, contents, filename, extra):
    from tools.functions_project_setup import outcome_field_names, outcome_grid, guess_outcome_variables
    from tools.utils import parse_contents
    i = int(dash.ctx.triggered_id["index"])
    if i >= len(types or []):
        raise PreventUpdate
    if k in (None, 1):
        cols, fmt = list(parse_contents(contents, filename).columns), fmt1
    else:
        d = next((d for d in multi_ui.extras(extra) if d["id"] == k), None)
        if d is None:
            raise PreventUpdate
        cols, fmt = multi_ui.columns_of(d), d.get("format")
    name = names[i] if i < len(names or []) else None
    guess = guess_outcome_variables(cols, fmt, types[i], name, len(types) == 1)
    return outcome_grid(i, outcome_field_names(fmt, types[i]), [{"label": c, "value": c} for c in cols],
                        lambda j: guess[j] if j < len(guess) else None)


# the labels "Dataset 1 (file)" in the steps of each dataset, with more than one dataset
@callback(
    Output("ds1_fmt_label", "children"),
    Output("ds1_ovr_label", "children"),
    Output("ds1_mod_label", "children"),
    Input("extra_ds_struct_RUN", "data"),
    Input("datatable-upload2", "filename"),
)
def ds1_labels(struct, filename):
    if not struct:
        return None, None, None
    lab = html.B(multi_ui.dataset_label(1, filename))
    return lab, lab, lab


@callback(
    Output({"type": "variableselectors", "index": ALL}, "value", allow_duplicate=True),
    Input({"type": "nameoutcomes", "index": ALL}, "value"),
    State({"type": "variableselectors", "index": ALL}, "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State("radio-format", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("import_edit_RUN", "data"),
    State({"type": "outcome_dataset", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def guess_variables_from_names(names, values, outcometype, data_format, contents, filename, editing, ds_values=None,
                               extra=None):
    """An outcome name typed after its variables appeared: its empty variable fields are filled with the
    columns named after it (e.g. rPASI90, nPASI90). Fields already chosen are never changed."""
    from tools.functions_project_setup import guess_outcome_variables
    from tools.utils import parse_contents
    ids = [o["id"] for o in dash.callback_context.outputs_list]
    if not ids or not contents or editing or not any(v in (None, "") for v in values):
        raise PreventUpdate
    columns = list(parse_contents(contents, filename).columns)
    out, cache = [], {}
    for id_, v in zip(ids, values):
        i, k = (int(x) for x in str(id_["index"]).split("-"))   # "outcome-field"
        if v not in (None, ""):
            out.append(dash.no_update)
            continue
        if i not in cache:
            name = names[i] if i < len(names) else None
            otype = outcometype[i] if i < len(outcometype or []) else None
            ds_k = (list(ds_values or []) + [1] * (i + 1))[i] or 1
            d = next((d for d in multi_ui.extras(extra) if d["id"] == ds_k), None)
            cols, fmt = (multi_ui.columns_of(d), d.get("format")) if d else (columns, data_format)
            cache[i] = guess_outcome_variables(cols, fmt, otype, name, len(names) == 1) if name else []
        g = cache[i][k] if k < len(cache[i]) else None
        out.append(g if g is not None else dash.no_update)
    return out


# Step 8 opens once every outcome has a type and the league-table choice is made
@callback(
    [
        Output("arrow_step_5", "style"),
        Output("select_variables", "style"),
    ],
    [
        Input({"type": "outcometype", "index": ALL}, "value"),
        Input({"type": "outcomeprimary", "index": ALL}, "value"),
        Input({"type": "noprimary", "index": ALL}, "value"),
        Input({"type": "dataselectors_1", "index": ALL}, "value"),
    ],
    State("radio-format", "value"),
)
def show_variable_selection(outcometype, primary, skip, dataselectors=None, data_format=None):
    if not _overall_ok(data_format, dataselectors):   # (after the overall variables, step 6)
        hide = {"display": "none", "justifyContent": "center"}
        return hide, hide
    types_ok = bool(outcometype) and all(outcometype)
    primary_ok = bool(primary) and primary[0] is not None and len(primary[0]) == 2
    skip_ok = bool(skip) and bool(skip[0]) and "no" in skip[0]
    if types_ok and (primary_ok or skip_ok):
        show = {"display": "grid", "justifyContent": "center"}
        return show, show
    hide = {"display": "none", "justifyContent": "center"}
    return hide, hide


# check with main
def _outcome_variable_groups(variables, outcometype, data_format):
    """The chosen columns of each outcome (variables: all outcome dropdowns in order); data_format: the format, or
    the format of the dataset of each outcome (more than one dataset)."""
    groups, k = [], 0
    for i, t in enumerate(outcometype or []):
        fmt = data_format[i] if isinstance(data_format, list) and i < len(data_format) else data_format
        if fmt == "long":
            n = 3 if t == "continuous" else 2
        elif fmt == "contrast":
            n = 6 if t == "continuous" else 4
        else:
            n = 4
        groups.append(list((variables or [])[k:k + n]))
        k += n
    return groups


def _with_optional(groups, rob, indir):
    """The columns of each outcome with its risk of bias and indirectness columns (optional), by outcome index."""
    out = []
    for i, g in enumerate(groups):
        extra = [(rob or {}).get(str(i)), (indir or {}).get(str(i))]
        out.append(list(g) + [c for c in extra if c not in (None, "")])
    return out


def _optional_by_outcome(values, ids):
    """{outcome index: column} of the risk of bias / indirectness drop-downs."""
    return {str(i["index"]): v for i, v in zip(ids or [], values or [])}


def _overall_clash(columns, overall):
    """Columns of an outcome that are already chosen as overall variables (study ID, intervention...)."""
    used = {c for c in (overall or []) if c not in (None, "")}
    out = []
    for c in columns:
        if c in used and c not in out:
            out.append(c)
    return out


def _per_outcome(data_format, overall, ds_values, extra, n):
    """(format, overall columns) of the dataset of each outcome: lists with more than one dataset, else the format
    and [the overall columns] * n."""
    n = int(n or 0)
    fmts = multi_ui.outcome_formats(data_format, ds_values, extra, n)
    if not isinstance(fmts, list):
        return data_format, [overall] * n
    by_id = {d["id"]: d.get("overall") or [] for d in multi_ui.extras(extra)}
    vals = list(ds_values or [])
    return fmts, [overall if (vals[i] if i < len(vals) else 1) in (None, 1) else by_id.get(vals[i], [])
                  for i in range(n)]


def _duplicates(columns):
    seen, dup = set(), []
    for c in columns:
        if c in (None, ""):
            continue
        if c in seen and c not in dup:
            dup.append(c)
        seen.add(c)
    return dup


@callback(
    Output({"type": "outcomedup", "index": ALL}, "children"),
    Input({"type": "variableselectors", "index": ALL}, "value"),
    Input({"type": "dataselectors_1", "index": ALL}, "value"),
    Input({"type": "robselectors", "index": ALL}, "value"),
    Input({"type": "indirselectors", "index": ALL}, "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State("radio-format", "value"),
    State("number-outcomes", "value"),
    State({"type": "robselectors", "index": ALL}, "id"),
    State({"type": "indirselectors", "index": ALL}, "id"),
    State({"type": "outcome_dataset", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
)
def outcome_duplicate_message(variables, overall, rob, indir, outcometype, data_format, number_outcomes,
                              rob_ids=None, indir_ids=None, ds_values=None, extra=None):
    """The same column for two variables of one outcome (e.g. events and participants), or a column already
    chosen in the overall variables (e.g. the study ID): a message; the outcome cannot be completed until it is
    fixed. The same column for different outcomes is fine. (With the risk of bias and indirectness columns of the
    outcome.)"""
    data_format, ovr = _per_outcome(data_format, overall, ds_values, extra, len(outcometype or []))
    groups = _with_optional(_outcome_variable_groups(variables, outcometype, data_format),
                            _optional_by_outcome(rob, rob_ids), _optional_by_outcome(indir, indir_ids))
    out = []
    for i in range(len(dash.callback_context.outputs_list)):
        dup = _duplicates(groups[i]) if i < len(groups) else []
        clash = _overall_clash(groups[i], ovr[i]) if i < len(groups) else []
        msgs = []
        if dup:
            msgs.append(f"The column \"{', '.join(dup)}\" is selected for two different variables of this "
                        "outcome. Choose a different column for each variable to continue.")
        if clash:
            msgs.append(f"The column \"{', '.join(clash)}\" is already selected in the overall variables "
                        "(step \u201cSelect overall variables\u201d). Choose a different column to continue.")
        out.append(__note(" ".join(msgs)) if msgs else None)
    return out


@callback(
    Output({"type": "outcomebutton", "index": ALL}, "disabled"),
    Input("number-outcomes", "value"),
    Input({"type": "effectselectors", "index": ALL}, "value"),
    Input({"type": "directionselectors", "index": ALL}, "value"),
    Input({"type": "variableselectors", "index": ALL}, "value"),
    Input({"type": "dataselectors_1", "index": ALL}, "value"),
    Input({"type": "robselectors", "index": ALL}, "value"),
    Input({"type": "indirselectors", "index": ALL}, "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State("radio-format", "value"),
    State({"type": "robselectors", "index": ALL}, "id"),
    State({"type": "indirselectors", "index": ALL}, "id"),
    Input({"type": "outcome_dataset", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
)
def next_outcome(
    number_outcomes, effect, direction, variables, overall, rob, indir, outcometype, data_format, rob_ids=None,
    indir_ids=None, ds_values=None, extra=None
):
    # a column twice in one outcome (with its risk of bias and indirectness), or already an overall variable: the
    # outcome is not complete
    data_format, ovr = _per_outcome(data_format, overall, ds_values, extra, len(outcometype or []))
    groups_dup = [_duplicates(g) + _overall_clash(g, ovr[i] if i < len(ovr) else overall)
                  for i, g in enumerate(_with_optional(_outcome_variable_groups(variables, outcometype, data_format),
                                                       _optional_by_outcome(rob, rob_ids),
                                                       _optional_by_outcome(indir, indir_ids)))]
    fmt_list = data_format if isinstance(data_format, list) else None
    # one value per "Next" button on the page: right after the number of outcomes changes, the page
    # still has the buttons of the previous number
    n_out = len(dash.callback_context.outputs_list)
    if not n_out:
        return []
    effect, direction = list(effect or []), list(direction or [])
    if number_outcomes and effect:
        number_outcomes = min(n_out, len(effect), len(direction), len(outcometype or []))
        if number_outcomes < n_out:
            return [True] * n_out
        disables = [True] * (number_outcomes)  # Initialize with True for all outcomes

        # Calculate how many variables each outcome needs based on type and format
        var_counts, fmts = [], []
        for i in range(number_outcomes):
            data_format = fmt_list[i] if fmt_list and i < len(fmt_list) else (data_format if not fmt_list else None)
            fmts.append(data_format)
            if not outcometype or i >= len(outcometype):
                var_counts.append(2)  # default
                continue

            if data_format == "long":
                if outcometype[i] == "continuous":
                    var_counts.append(3)  # y, sd, n
                else:  # binary
                    var_counts.append(2)  # events, participants
            elif data_format == "contrast":
                if outcometype[i] == "continuous":
                    var_counts.append(6)  # y1, sd1, y2, sd2, n1, n2
                else:  # binary
                    var_counts.append(4)  # r1, n1, r2, n2
            elif data_format == "iv":
                var_counts.append(4)  # TE, seTE, n1, n2
            else:
                var_counts.append(2)  # default

        # Check if all variables for each outcome are filled
        var_idx = 0
        for i in range(number_outcomes):
            num_vars = var_counts[i]
            # Get all variable values for this outcome
            outcome_vars = (
                variables[var_idx : var_idx + num_vars]
                if var_idx + num_vars <= len(variables)
                else []
            )
            # Check if all are filled (inverse variance: the numbers of participants are optional)
            required = outcome_vars[:2] if fmts[i] == "iv" else outcome_vars
            all_filled = len(outcome_vars) == num_vars and all(
                v is not None and v != "" for v in required
            )

            no_dup = not (i < len(groups_dup) and groups_dup[i])
            if effect[i] and direction[i] and all_filled and no_dup:
                disables[i] = (
                    False  # Enable the outcome button if all conditions are met
                )

            var_idx += num_vars

        disables[number_outcomes - 1] = True  # Keep last button disabled
        return disables
    return [True] * n_out


@callback(
    Output({"type": "displayvariable", "index": ALL}, "style"),
    Input("number-outcomes", "value"),
    Input({"type": "outcomebutton", "index": ALL}, "n_clicks"),
    Input({"type": "outcomeprevious", "index": ALL}, "n_clicks"),
    State({"type": "displayvariable", "index": ALL}, "style"),
)
def next_outcome_display(number_outcomes, click, click_previous, style):
    ctx = dash.callback_context
    changed_id = [p["prop_id"] for p in ctx.triggered][0] if ctx.triggered else ""

    # one style per outcome panel on the page (the number just typed may not match them yet)
    number_outcomes = len(ctx.outputs_list)
    click = [c or 0 for c in (click or [])] + [0] * number_outcomes
    click_previous = [c or 0 for c in (click_previous or [])] + [0] * number_outcomes
    if number_outcomes:
        if number_outcomes > 0:
            style = [
                {"display": "grid" if i == 0 else "none"}
                for i in range(number_outcomes)
            ]
            for i in range(number_outcomes - 1):
                if (
                    click[i] > 0
                    and "outcomebutton" in changed_id
                    and f"{i}" in changed_id
                ):
                    style = [{"display": "none"} for _ in range(number_outcomes)]
                    style[i] = {"display": "none"}
                    style[i + 1] = {"display": "grid"}

            for i in range(1, number_outcomes):
                if (
                    click_previous[i] > 0
                    and "outcomeprevious" in changed_id
                    and f"{i}" in changed_id
                ):
                    style = [{"display": "none"} for _ in range(number_outcomes)]
                    style[i - 1] = {"display": "grid"}
                    style[i] = {"display": "none"}
            return style

    return style

    return style


@callback(
    Output("select-box-1", "children"),
    [Input("radio-format", "value")],
    [State("datatable-upload2", "contents"), State("datatable-upload2", "filename"),
     State("import_edit_RUN", "data")],
)
def update_selectbox1_options(search_value_format, contents, filename, preset=None):
    return __selectbox1_options(search_value_format, contents, filename, preset=preset)[0]


def _shown(ok):
    return {"display": "grid" if ok else "none", "justifyContent": "center"}


def _overall_ok(data_format, dataselectors):
    """The required overall variables (study ID, interventions) chosen."""
    if data_format == "long":
        idx = {1, 3, 4}  # study name, intervention class, year (optional) for long format
    else:
        idx = {1, 4, 5, 6}  # study name, intervention 1/2 class, year (optional) for contrast/iv format
    required = [val for i, val in enumerate(dataselectors or []) if i not in idx]
    return bool(required) and all(required)


# Step 6: the overall variables, once the type of every outcome is chosen (steps 4-5: number and types of the
# outcomes, right after the format)
@callback(
    Output("arrow_step_2", "style"),
    Output("select-overall", "style"),
    Input("radio-format", "value"),
    Input({"type": "outcometype", "index": ALL}, "value"),
)
def show_overall_variables(data_format, outcometype):
    ok = data_format is not None and bool(outcometype) and all(outcometype)
    return _shown(ok), _shown(ok)


# time-to-event: an outcome type for inverse-variance data only (the format can change after the outcomes are
# entered)
@callback(
    Output({"type": "outcometype", "index": ALL}, "options"),
    Output({"type": "outcometype", "index": ALL}, "value", allow_duplicate=True),
    Input("radio-format", "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    prevent_initial_call=True,
)
def outcome_type_choices(data_format, values):
    from tools.functions_project_setup import options_outcomes
    n = len(values or [])
    if not n:
        raise PreventUpdate
    options = options_outcomes + ([dict(label="time-to-event", value="time-to-event")] if data_format == "iv" else [])
    return ([options] * n,
            [None if v == "time-to-event" and data_format != "iv" else dash.no_update for v in values])


@callback(
    Output("overall-variables-note", "children"),
    Input("radio-format", "value"),
)
def update_overall_variables_note(data_format):
    return __overall_variables_note(data_format)


# Step 4: the number of outcomes, once the format is chosen
@callback(
    [Output("number-outcomes-input", "style"), Output("arrow_step_3", "style")],
    Input("radio-format", "value"),
)
def modal_ENABLE_UPLOAD_button(format):
    return _shown(format is not None), _shown(format is not None)


# a whole number of outcomes entered: the next steps (as the "OK" button did)
dash.clientside_callback(
    """function(value, n) {
        const v = Number(value);
        if (value === null || value === undefined || value === "" || !Number.isInteger(v) || v < 1) {
            return window.dash_clientside.no_update;
        }
        return (n || 0) + 1;
    }""",
    Output("num_outcomes_button", "n_clicks", allow_duplicate=True),
    Input("number-outcomes", "value"),
    State("num_outcomes_button", "n_clicks"),
    prevent_initial_call=True,
)


@callback(Output("num_outcomes_button", "disabled"), Input("number-outcomes", "value"))
def enable_num_outcomes_button(value):
    if value:
        return False
    return True


# "Skip" cannot be combined with other choices: ticking Skip clears the other ticks,
# and ticking any other option clears Skip.
def __exclusive_skip(triggered_skip, choices, skip):
    if triggered_skip and skip:
        return [], dash.no_update
    if not triggered_skip and choices and skip:
        return dash.no_update, []
    return dash.no_update, dash.no_update


@callback(
    Output({"type": "outcomeprimary", "index": ALL}, "value", allow_duplicate=True),
    Output({"type": "noprimary", "index": ALL}, "value", allow_duplicate=True),
    Input({"type": "outcomeprimary", "index": ALL}, "value"),
    Input({"type": "noprimary", "index": ALL}, "value"),
    prevent_initial_call=True,
)
def exclusive_skip_league_table(primary, skip):
    # pattern-matching (ALL) outputs need one value per component, also for "no change"
    trig = dash.callback_context.triggered_id
    unchanged = [dash.no_update for _ in primary], [dash.no_update for _ in skip]
    if not primary or not skip:
        return unchanged
    new_primary, new_skip = __exclusive_skip(
        isinstance(trig, dict) and trig.get("type") == "noprimary", primary[0], skip[0]
    )
    return (
        unchanged[0] if new_primary is dash.no_update else [new_primary for _ in primary],
        unchanged[1] if new_skip is dash.no_update else [new_skip for _ in skip],
    )


@callback(
    Output("effect_modifier_checkbox", "value", allow_duplicate=True),
    Output("no_effect_modifier", "value", allow_duplicate=True),
    Input("effect_modifier_checkbox", "value"),
    Input("no_effect_modifier", "value"),
    prevent_initial_call=True,
)
def exclusive_skip_effect_modifiers(modifiers, skip):
    trig = dash.callback_context.triggered_id
    return __exclusive_skip(trig == "no_effect_modifier", modifiers, skip)


# Effect modifier choices: only columns not already used in earlier steps
@callback(
    Output("select_effect_modifier", "children"),
    Output("effect_modifier_skip_wrap", "children"),
    Input("radio-format", "value"),
    Input({"type": "dataselectors_1", "index": ALL}, "value"),
    Input({"type": "variableselectors", "index": ALL}, "value"),
    Input({"type": "robselectors", "index": ALL}, "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("effect_modifier_checkbox", "value"),
    State("no_effect_modifier", "value"),
    State("import_edit_RUN", "data"),
    Input({"type": "indirselectors", "index": ALL}, "value"),
)
def update_effect_modifier_options(
    search_value_format, overall_columns, outcome_columns, rob_columns, contents, filename, current, current_skip,
    preset=None, indir_columns=None,
):
    # "Import additional data": the effect modifiers (or Skip) of the last import, until the user chooses
    if preset and not current and not current_skip:
        current = preset.get("modifiers") or []
        current_skip = ["no"] if preset.get("skip") else []
    used_columns = (list(overall_columns or []) + list(outcome_columns or []) + list(rob_columns or [])
                    + list(indir_columns or []))
    block = __effect_modifier_options(
        search_value_format, contents, filename, used_columns, current, current_skip
    )
    if block is None:
        return None, None
    # (the columns of the first dataset here; "Skip" after the effect modifiers of every dataset)
    columns, skip = block.children
    return columns, skip


# Step 9 (effect modifiers) opens only when every outcome in step 8 is complete:
# effect size, outcome direction and all of its columns chosen.
@callback(
    Output("select_effect_modifier", "style"),
    Output("arrow_step3", "style"),
    Output("effect_modifier_select", "style"),
    Input({"type": "variableselectors", "index": ALL}, "value"),
    Input({"type": "effectselectors", "index": ALL}, "value"),
    Input({"type": "directionselectors", "index": ALL}, "value"),
    Input({"type": "dataselectors_1", "index": ALL}, "value"),
    Input({"type": "robselectors", "index": ALL}, "value"),
    Input({"type": "indirselectors", "index": ALL}, "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State("radio-format", "value"),
    State({"type": "robselectors", "index": ALL}, "id"),
    State({"type": "indirselectors", "index": ALL}, "id"),
    Input({"type": "outcome_dataset", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
)
def show_effect_modifier_section(variableselectors, effectselectors, directionselectors, overall, rob, indir,
                                 outcometype, data_format, rob_ids=None, indir_ids=None, ds_values=None, extra=None):
    def complete(values):
        return len(values) > 0 and all(v not in (None, "") for v in values)

    data_format, ovr = _per_outcome(data_format, overall, ds_values, extra, len(outcometype or []))
    groups = _outcome_variable_groups(variableselectors, outcometype, data_format)
    no_dup = not any(_duplicates(g) or _overall_clash(g, ovr[i] if i < len(ovr) else overall)
                     for i, g in enumerate(_with_optional(groups, _optional_by_outcome(rob, rob_ids),
                                                          _optional_by_outcome(indir, indir_ids))))
    fmt_i = lambda i: data_format[i] if isinstance(data_format, list) else data_format
    # inverse variance: the numbers of participants (3rd and 4th columns) are optional
    required = ([v for i, g in enumerate(groups) for v in (g[:2] if fmt_i(i) == "iv" else g)] if groups
                else variableselectors)
    if complete(required) and complete(effectselectors) and complete(directionselectors) and no_dup:
        show = {"display": "grid", "justifyContent": "center"}
        return show, show, show
    return (
        {"display": "none"},
        {"display": "none", "justifyContent": "center"},
        {"display": "none", "justifyContent": "center"},
    )


# the effect modifiers of the datasets added: their columns not used in the earlier steps
@callback(
    Output("extra_ds_modifiers", "children"),
    Input("extra_ds_struct_RUN", "data"),
    Input({"type": "xovr", "index": ALL}, "value"),
    Input({"type": "variableselectors", "index": ALL}, "value"),
    Input({"type": "robselectors", "index": ALL}, "value"),
    Input({"type": "indirselectors", "index": ALL}, "value"),
    Input({"type": "outcome_dataset", "index": ALL}, "value"),
    State({"type": "variableselectors", "index": ALL}, "id"),
    State({"type": "robselectors", "index": ALL}, "id"),
    State({"type": "indirselectors", "index": ALL}, "id"),
    State("extra_ds_RUN", "data"),
)
def extra_modifier_options(_struct, _ovr, variables, robs, indirs, ds_values, var_ids, rob_ids, indir_ids, extra):
    if not multi_ui.extras(extra):
        return None
    ds = list(ds_values or [])
    used = {}
    for vals, ids in ((variables, var_ids), (robs, rob_ids), (indirs, indir_ids)):
        for v, id_ in zip(vals or [], ids or []):
            i = int(str(id_["index"]).split("-")[0])
            k = (ds[i] if i < len(ds) else 1) or 1
            if v:
                used.setdefault(k, set()).add(v)
    return multi_ui.modifier_groups(extra, used)


@callback(
    Output("upload_modal_data2", "disabled"),
    Output("import_results_button", "disabled"),
    Output("run_button", "style"),
    Output("arrow_step4", "style"),
    Output("extra_ds_missing", "children"),
    Input("effect_modifier_checkbox", "value"),
    Input("no_effect_modifier", "value"),
    Input("effect_modifier_select", "style"),
    Input({"type": "xmod", "index": ALL}, "value"),
    Input("extra_ds_RUN", "data"),
)
def enable_run_analysis_button(effect_mod, no_effect_mod, modifiers_style=None, extra_mods=None, extra=None):
    # (only with the effect modifier step shown: every step before it complete, e.g. no column chosen twice)
    shown = (modifiers_style or {}).get("display") != "none"
    # the datasets added need their format, study ID and intervention columns
    missing = [d for d in multi_ui.extras(extra) if not multi_ui.complete(d)]
    note = (__note("Choose the format, the study ID and the intervention columns of "
                   + ", ".join(multi_ui.dataset_label(d["id"], d.get("filename")) for d in missing)
                   + " (steps \u201cSelect the format\u201d and \u201cSelect overall variables\u201d).")
            if missing else None)
    if (effect_mod or no_effect_mod or any(extra_mods or [])) and shown and not missing:
        return (
            False,
            False,
            {"display": "grid", "justifyContent": "center"},
            {"display": "grid", "justifyContent": "center"},
            None,
        )
    else:
        return (
            True,
            True,
            {"display": "none", "justifyContent": "center"},
            {"display": "none", "justifyContent": "center"},
            note if shown else None,
        )


# ######## second instruction icon showup############
# @app.callback(Output("queryicon-studlb","style"),
# Output("queryicon-year","style"),
# Output("queryicon-rob","style"),
# Input("dropdown-format", "value"),
# Input("dropdown-outcome1", "value"))

# def is_secondicon_show(search_value_format,search_value_outcome1):
# show_studlb={'display': 'block'}
# donotshow_studlb={'display': 'none'}
# if search_value_format and search_value_outcome1 is not None:
# return show_studlb, show_studlb, show_studlb
# else:
# return donotshow_studlb, donotshow_studlb, donotshow_studlb


# #update filename DIV and Store filename in Session
# # @app.callback([Output("queryicon-outcome2", "style"),
# #                Output("dropdowns-DIV", "style"),
# #                Output("uploaded_datafile", "children"),
# #                Output("datatable-filename-upload","data"),
# #                ],
# #                [Input('datatable-upload', 'filename')]
# #               )
# # def is_data_file_uploaded(filename):
# #     show_outcome2_icon = {'display': 'block'}
# #     show_DIV_style = {'display': 'inline-block', 'marginBottom': '0px'}
# #     donot_show_DIV_style = {'display': 'none', 'marginBottom': '0px'}
# #     donotshow_outcome2_icon = {'display': 'none'}
# #     if filename:
# #         return show_outcome2_icon, show_DIV_style, filename or '', filename
# #     else:
# #         return donotshow_outcome2_icon, donot_show_DIV_style, '', filename

# @app.callback(
# Output('protocol_link_button', 'disabled'),
# Input('protocol-link', 'value')
# )
# def enable(value):
# if value:
# return False
# return True


# @app.callback([
# Output("upload_original_data", "style"),
# Output("arrow_protocol", "style")
# ],
# [Input('protocol-link', 'value'),
# Input("protocol_link_button", "n_clicks")
# ]
# )
# def is_data_file_uploaded(value,click):
# show_DIV_style = {'display': 'grid', 'justifyContent': 'center'}
# donot_show_DIV_style = {'display': 'none', 'justifyContent': 'center'}
# arrow1_show={'display':'grid', 'justifyContent': 'center'}
# arrow1_notshow={'display':'none', 'justifyContent': 'center'}

# if value and click:
# return  show_DIV_style,  arrow1_show
# else:
# return  donot_show_DIV_style, arrow1_notshow


@callback(
    [
        Output("dropdowns-DIV2", "style"),
        Output("uploaded_datafile2", "children"),
        Output("arrow_step1", "style"),
    ],
    [Input("datatable-upload2", "filename")],
)
def is_data_file_uploaded(filename):
    show_DIV_style = {"display": "grid", "justifyContent": "center"}
    donot_show_DIV_style = {"display": "none", "justifyContent": "center"}
    arrow1_show = {"display": "grid", "justifyContent": "center"}
    arrow1_notshow = {"display": "none", "justifyContent": "center"}

    if filename:
        return show_DIV_style, filename or "", arrow1_show
    else:
        return donot_show_DIV_style, "", arrow1_notshow


def _check_datasets(data_format, overall, contents, filename, extra):
    """The datasets to check: [(dataset, format, overall columns as in the card of the first dataset, text table)]:
    the first one, and those added with their format and columns chosen."""
    from tools.import_checks import read_text
    out = []
    if contents and overall:
        df = read_text(contents, filename)
        if df is None:   # (not a CSV read as text)
            from tools.utils import parse_contents
            try:
                df = parse_contents(contents, filename).astype(str)
            except Exception:
                df = None
        if df is not None:
            out.append((1, data_format, list(overall), df))
    for d in multi_ui.extras(extra):
        if multi_ui.complete(d):
            o = list(d["overall"])
            df = read_text(d["contents"], d["filename"])
            if df is not None:
                out.append((d["id"], d["format"], [o[0], None, o[1]] if d["format"] == "long"
                            else [o[0], None, o[1], o[2]], df))
    return out


@callback(
    Output("setup_treatment_preview", "children"),
    Input("radio-format", "value"),
    Input({"type": "dataselectors_1", "index": ALL}, "value"),
    Input("datatable-upload2", "contents"),   # (also a correction made in NMAstudio)
    Input("imp_ignore_RUN", "data"),
    Input("extra_ds_RUN", "data"),
    State("datatable-upload2", "filename"),
)
def setup_treatment_preview(data_format, overall, contents, ignored, extra, filename):
    """The intervention names of the dataset(s), to check before "Submit and setup analysis", and the checks of
    tools/import_checks.py: names of interventions or study IDs possibly the same (a button to use one of them for
    all, or to mark them as different), studies with one arm (long format); with more than one dataset, the
    interventions and studies that are not in every dataset."""
    from tools.import_checks import check, columns_of, near_groups
    sets = _check_datasets(data_format, overall, contents, filename, extra)
    if not sets:
        return None
    several = len(sets) > 1
    treats, studies, values = {}, {}, {"treat": [], "study": []}
    for k, fmt, ovr, df in sets:
        study, cols = columns_of(fmt, ovr)
        tv = [v for c in cols if c in df.columns for v in df[c] if str(v).strip() and str(v) != "nan"]
        sv = [v for v in (df[study] if study in df.columns else []) if str(v).strip() and str(v) != "nan"]
        treats[k] = {str(v).strip() for v in tv}
        studies[k] = {str(v).strip() for v in sv}
        values["treat"] += tv
        values["study"] += sv
    names = sorted(set().union(*treats.values()))
    if not names:
        return None
    ks = [k for k, *_ in sets]

    def only(name, by):
        inn = [k for k in ks if name in by[k]]
        return None if len(inn) == len(ks) else inn

    def chip(n):
        inn = only(n, treats) if several else None
        tag = (" · only in dataset " + ", ".join(str(k) for k in inn)) if inn else ""
        return html.Span(n + tag, className="setup-treatment-chip" + (" setup-chip-only" if inn else ""))

    out = [
        html.P(["Please check the intervention names in your dataset" + ("s " if several else " "),
                html.Span(f"({len(names)})", className="setup-treatments-count"), ":"],
               className="setup-treatments-label"),
        html.Div([chip(n) for n in names], className="setup-treatment-chips"),
    ]
    warnings = []
    if several:   # the studies of the datasets
        def natural(x):
            return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(x))]
        all_s = set().union(*studies.values())
        both = [s_ for s_ in all_s if all(s_ in studies[k] for k in ks)]
        word = "both" if len(ks) == 2 else "all the"
        parts, details = [f"{len(both)} in {word} datasets"], []
        for k in ks:
            own = sorted((s_ for s_ in studies[k] if any(s_ not in studies[j] for j in ks if j != k)), key=natural)
            if own:
                parts.append(f"{len(own)} only in dataset {k}" if len(ks) == 2
                             else f"{len(own)} in dataset {k} but not in all the others")
                details.append(html.P([html.B(f"Dataset {k}: "), ", ".join(own)]))
        out.append(html.Div([html.Span("Studies: " + " \u00b7 ".join(parts) + ". "),
                             html.Details([html.Summary("Show them"), html.Div(details, className="setup-studies-list")])
                             if details else None],
                            className="setup-studies-line"))
        if not both:   # (nothing to put together: most likely another study ID column in one of the datasets)
            examples = "; ".join(f"dataset {k} has e.g. " + ", ".join(sorted(studies[k], key=natural)[:3])
                                 for k in ks if studies[k])
            warnings.append(html.Div(html.Div([
                html.B("No study is in all the datasets"), ", so they cannot be put together. The study IDs probably "
                "do not match (" + examples + "). Check the study ID column chosen for each dataset in "
                "\u201cSelect overall variables\u201d.",
                html.Div(html.Button("Re-define overall variables", n_clicks=0, className="setup-check-button",
                                     id={"type": "goto_card", "index": "select-overall-warning"}),
                         className="setup-check-buttons")], className="setup-check-text"), className="setup-check"))
    for kind, what in (("treat", "intervention"), ("study", "study")):
        for group in near_groups(values[kind], ignored or []):
            names_g = [g[0] for g in group]
            payload = lambda new: json.dumps({"kind": kind, "old": [x for x in names_g if x != new], "new": new})
            warnings.append(html.Div([
                html.Div([html.Span("Possibly the same " + what + ": "),
                          *[html.Span([html.Code(f"“{n}”"), f" ({k} row{'s' if k != 1 else ''})"],
                                      className="setup-check-name") for n, k in group]],
                         className="setup-check-text"),
                html.Div([*[html.Button(f"Use “{n}” for all", n_clicks=0, className="setup-check-button",
                                        id={"type": "imp_fix", "index": payload(n)}) for n in names_g],
                          html.Button("They are different", n_clicks=0, className="setup-check-button setup-check-no",
                                      id={"type": "imp_diff", "index": json.dumps(names_g)})],
                         className="setup-check-buttons"),
            ], className="setup-check"))
    for k, fmt, ovr, df in sets:
        single = check(df, fmt, ovr, ignored or [])["single"]
        if single:
            shown = ", ".join(single[:8]) + (f" and {len(single) - 8} more" if len(single) > 8 else "")
            warnings.append(html.Div(html.Div([
                html.Span((f"Dataset {k}: " if several else "")
                          + f"{len(single)} stud{'ies have' if len(single) > 1 else 'y has'} only one arm, so "
                          f"{'they are' if len(single) > 1 else 'it is'} left out of the analysis: "),
                html.B(shown),
                html.Span(". If this is not expected, the study ID may be typed differently in its other rows: "
                          "use “Edit the data” below."),
            ], className="setup-check-text"), className="setup-check"))
    if warnings:
        out.append(html.Div(warnings, className="setup-checks"))
    return out


def _edited(edits, contents):
    """The number of cells changed in NMAstudio in the dataset now uploaded (0 for another file)."""
    import hashlib
    if not isinstance(edits, dict) or not contents:
        return 0
    return int(edits.get("n") or 0) if edits.get("sig") == hashlib.md5(contents.encode("utf-8")).hexdigest() else 0


def _with_edits(edits, contents, new_contents, n):
    import hashlib
    return {"n": _edited(edits, contents) + int(n), "sig": hashlib.md5(new_contents.encode("utf-8")).hexdigest()}


# from an error of the analysis (assets/alerts.py): /setup?edit=1&editor=1&find=<study>: the data editor opened once
# the data are filled in, searching for the study concerned
dash.clientside_callback(
    """function(search) {
        const q = new URLSearchParams(search || "");
        if (q.get("editor") !== "1") { return window.dash_clientside.no_update; }
        const find = q.get("find") || "";
        let tries = 0;
        const timer = setInterval(function () {
            tries += 1;
            const file = document.getElementById('uploaded_datafile2');
            const open = document.getElementById('imp_edit_open');
            if (file && file.innerText.trim() && open) {
                clearInterval(timer);
                setTimeout(function () {
                    open.click();
                    if (find) {
                        setTimeout(function () {
                            const box = document.getElementById('imp_editor_search');
                            if (box) {
                                const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                                set.call(box, find);
                                box.dispatchEvent(new Event('input', {bubbles: true}));
                            }
                        }, 1500);
                    }
                }, 1200);
            } else if (tries > 40) {
                clearInterval(timer);
            }
        }, 500);
        return window.dash_clientside.no_update;
    }""",
    Output("imp_edit_open", "title"),
    Input("setup_page_location", "search"),
)


# from an error of the analysis: /setup?edit=1&replace=<k>: the row of dataset k in the upload card shown, its "Replace"
# highlighted (a page cannot open the file chooser by itself: one click on Replace)
dash.clientside_callback(
    """function(search) {
        const k = new URLSearchParams(search || "").get("replace");
        if (!k) { return window.dash_clientside.no_update; }
        let tries = 0;
        const timer = setInterval(function () {
            tries += 1;
            let row = null;
            if (k === "1") {
                const f = document.getElementById('uploaded_datafile2');
                row = f && f.innerText.trim() ? f.closest('.setup-file-row') : null;
            } else {
                const up = [...document.querySelectorAll('[id]')].find(function (e) {
                    return e.id.indexOf('"type":"xds_replace"') >= 0 && e.id.indexOf('"index":' + k) >= 0;
                });
                row = up ? up.closest('.setup-file-row') : null;
            }
            if (row) {
                clearInterval(timer);
                setTimeout(function () {
                    row.scrollIntoView({behavior: 'smooth', block: 'center'});
                    row.classList.add('setup-row-flash');
                    setTimeout(function () { row.classList.remove('setup-row-flash'); }, 4000);
                }, 600);
            } else if (tries > 40) {
                clearInterval(timer);
            }
        }, 500);
        return window.dash_clientside.no_update;
    }""",
    Output("upload_error", "title"),
    Input("setup_page_location", "search"),
)


# (the same, with more than one dataset: the editor opens at the dataset that has the study)
@callback(
    Output("imp_editor_ds", "value", allow_duplicate=True),
    Input("setup_page_location", "search"),
    Input("extra_ds_struct_RUN", "data"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def editor_dataset_of_study(search, _struct, extra):
    from urllib.parse import parse_qs
    from tools.import_checks import read_text
    q = parse_qs((search or "").lstrip("?"))
    find = (q.get("find") or [None])[0]
    if (q.get("editor") or [None])[0] != "1" or not find or not multi_ui.extras(extra):
        raise PreventUpdate
    for d in multi_ui.extras(extra):
        df = read_text(d["contents"], d["filename"])
        if df is not None and (df == find).any().any():
            return d["id"]
    return 1


# "Re-define overall variables": back to the card "Select overall variables" (scrolled to, highlighted)
dash.clientside_callback(
    """function(clicks) {
        if (!clicks || !clicks.some(function (c) { return c; })) { return window.dash_clientside.no_update; }
        const card = document.getElementById('select-overall');
        if (card) {
            card.scrollIntoView({behavior: 'smooth', block: 'start'});
            card.classList.add('setup-card-flash');
            setTimeout(function () { card.classList.remove('setup-card-flash'); }, 1800);
        }
        return window.dash_clientside.no_update;
    }""",
    Output("ds1_actions", "title"),
    Input({"type": "goto_card", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)


# files uploaded but not imported yet: leaving the page asks first (assets/setup_leave_guard.js); not while the import
# is changed ("Update data import": the project keeps its data) or once the files are submitted
dash.clientside_callback(
    """function(filename, search) {
        window.__nmaUploadPending = !!filename && String(search || "").indexOf("edit=1") < 0;
        return window.dash_clientside.no_update;
    }""",
    Output("upload_keep_note", "title"),
    Input("datatable-upload2", "filename"),
    Input("setup_page_location", "search"),
)


# the first dataset: Replace (the file chooser of the upload box) and Remove
@callback(Output("ds1_actions", "style"), Output("upload_keep_note", "style"), Input("datatable-upload2", "filename"))
def ds1_actions_shown(filename):
    return ({}, {}) if filename else ({"display": "none"}, {"display": "none"})


dash.clientside_callback(
    """function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        const input = document.querySelector('#datatable-upload2 input[type=file]');
        if (input) { input.click(); }
        return window.dash_clientside.no_update;
    }""",
    Output("ds1_replace", "title"),
    Input("ds1_replace", "n_clicks"),
    prevent_initial_call=True,
)


@callback(
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("datatable-upload2", "filename", allow_duplicate=True),
    Output("radio-format", "value", allow_duplicate=True),
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Output("extra_ds_struct_RUN", "data", allow_duplicate=True),
    Input("ds1_remove", "n_clicks"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def ds1_remove(n, extra):
    """The first dataset removed: the next one (if any) becomes dataset 1, the others are numbered again."""
    if not n:
        raise PreventUpdate
    rest = multi_ui.extras(extra)
    if not rest:
        return None, None, None, [], []
    first, rest = rest[0], rest[1:]
    for j, d in enumerate(rest):
        d["id"] = j + 2
    return (first["contents"], first["filename"], first.get("format"), rest,
            [[d["id"], d.get("filename"), len(d.get("contents") or "")] for d in rest])


# only CSV files: another file (e.g. a PDF dropped on the box) is refused with a message
@callback(
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("datatable-upload2", "filename", allow_duplicate=True),
    Output("upload_error", "children"),
    Input("datatable-upload2", "filename"),
    State("datatable-upload2", "contents"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def upload_csv_only(filename, contents=None, extra=None):
    if filename and str(filename).lower().endswith(".csv"):
        dup = next((d["id"] for d in multi_ui.extras(extra) if multi_ui.same_file(contents, d.get("contents"))), None)
        if dup:   # (the same dataset uploaded twice)
            return None, None, html.P(f"\u201c{filename}\u201d is already uploaded (dataset {dup}).",
                                      className="setup-upload-error")
    if not filename or str(filename).lower().endswith(".csv"):
        return dash.no_update, dash.no_update, None
    return None, None, html.P(f"\u201c{filename}\u201d is not a CSV file. Please upload the dataset as a CSV file "
                              "(in Excel: File \u2192 Save As \u2192 CSV).", className="setup-upload-error")


# a near-match corrected in one click: every cell with one of the names gets the name chosen (in every dataset)
@callback(
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("imp_edits_RUN", "data", allow_duplicate=True),
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Output("extra_ds_struct_RUN", "data", allow_duplicate=True),
    Output("imp_edit_log_RUN", "data", allow_duplicate=True),
    Input({"type": "imp_fix", "index": ALL}, "n_clicks"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("radio-format", "value"),
    State({"type": "dataselectors_1", "index": ALL}, "value"),
    State("imp_edits_RUN", "data"),
    State("extra_ds_RUN", "data"),
    State("imp_edit_log_RUN", "data"),
    prevent_initial_call=True,
)
def import_fix_name(clicks, contents, filename, data_format, overall, edits, extra, log=None):
    from tools.import_checks import to_contents, rename, columns_of
    trig = dash.ctx.triggered_id
    if not isinstance(trig, dict) or not any(clicks or []) or not dash.ctx.triggered[0].get("value"):
        raise PreventUpdate
    fix = json.loads(trig["index"])
    out = [dash.no_update, dash.no_update, dash.no_update, dash.no_update]
    from tools.data_r_editor import rename_as_r
    log = list(log or [])
    extra = multi_ui.extras(extra)
    changed = False
    for k, fmt, ovr, df in _check_datasets(data_format, overall, contents, filename, extra):
        study, treats = columns_of(fmt, ovr)
        cols_fixed = treats if fix["kind"] == "treat" else [study]
        df, n = rename(df, cols_fixed, fix["old"], fix["new"])
        if not n:
            continue
        for c in cols_fixed:
            log += rename_as_r(_log_name(k, extra), c, fix["old"], fix["new"])
        new = to_contents(df)
        if k == 1:
            out[0], out[1] = new, _with_edits(edits, contents, new, n)
        else:
            for d in extra:
                if d["id"] == k:
                    d.update(contents=new, edits=int(d.get("edits") or 0) + n)
            changed = True
    if changed:
        out[2], out[3] = extra, [[d["id"], d.get("filename"), len(d.get("contents") or "")] for d in extra]
    if out == [dash.no_update] * 4:
        raise PreventUpdate
    return out + [log]


# "They are different": the names are no longer flagged
@callback(
    Output("imp_ignore_RUN", "data"),
    Input({"type": "imp_diff", "index": ALL}, "n_clicks"),
    State("imp_ignore_RUN", "data"),
    prevent_initial_call=True,
)
def import_names_different(clicks, ignored):
    from tools.import_checks import _key
    trig = dash.ctx.triggered_id
    if not isinstance(trig, dict) or not dash.ctx.triggered[0].get("value"):
        raise PreventUpdate
    key = _key(json.loads(trig["index"])[0])
    return sorted(set(ignored or []) | {key})


# the changes made in NMAstudio: a note and the download of the corrected data
@callback(
    Output("imp_edited_note", "children"),
    Output("imp_download_btn", "style"),
    Output("imp_replace", "children"),
    Input("imp_edits_RUN", "data"),
    Input("datatable-upload2", "contents"),
    Input("extra_ds_RUN", "data"),
)
def import_edited_note(edits, contents, extra):
    n = _edited(edits, contents)
    added = multi_ui.extras(extra)
    cells = lambda m: f"{m} cell{'s' if m != 1 else ''} changed"
    parts = ([f"dataset 1: {cells(n)}"] if n and added else [cells(n)] if n else [])
    parts += [f"dataset {d['id']}: {cells(int(d['edits']))}" for d in added if d.get("edits")]
    replace = "Replace dataset 1" if added else "Replace the dataset"
    if not parts:
        return None, {"display": "none"}, replace
    files = "your files are" if added else "your file is"
    return (f"Changed in NMAstudio: {'; '.join(parts)} ({files} unchanged).",
            {} if n else {"display": "none"}, replace)


@callback(
    Output("imp_download", "data"),
    Input("imp_download_btn", "n_clicks"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    prevent_initial_call=True,
)
def import_download(n, contents, filename):
    from tools.import_checks import read_text
    df = read_text(contents, filename)
    if not n or df is None:
        raise PreventUpdate
    stem = os.path.splitext(os.path.basename(str(filename or "data")))[0]
    return dict(content=df.to_csv(index=False), filename=f"{stem}_changed.csv", type="text/csv")


# the data editor: the dataset in a table whose cells can be changed (columns as c0, c1...: any column name works)
def _editor_dataset(k, contents, filename, extra):
    """(contents, filename) of dataset k (1: the first one)."""
    if k in (None, 1):
        return contents, filename
    d = next((d for d in multi_ui.extras(extra) if d["id"] == k), None)
    return (d["contents"], d["filename"]) if d else (None, None)


@callback(
    Output("imp_editor", "is_open"),
    Output("imp_editor_grid", "rowData"),
    Output("imp_editor_grid", "columnDefs"),
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("imp_edits_RUN", "data", allow_duplicate=True),
    Output("imp_editor_search", "value"),
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Output("extra_ds_struct_RUN", "data", allow_duplicate=True),
    Output("imp_editor_ds", "options"),
    Output("imp_editor_ds_wrap", "style"),
    Output("imp_edit_log_RUN", "data", allow_duplicate=True),   # (the changes of the table, as R)
    Input("imp_edit_open", "n_clicks"),
    Input("imp_edit_cancel", "n_clicks"),
    Input("imp_edit_save", "n_clicks"),
    Input("imp_editor_ds", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("imp_editor_grid", "rowData"),
    State("imp_edits_RUN", "data"),
    State("extra_ds_RUN", "data"),
    State("imp_editor", "is_open"),
    State("imp_edit_log_RUN", "data"),
    prevent_initial_call=True,
)
def import_editor(_open, _cancel, _save, k, contents, filename, rows, edits, extra, is_open, log=None):
    from tools.import_checks import read_text, to_contents, changed_cells
    trig = dash.ctx.triggered_id
    nu = dash.no_update
    closed = (False, [], [], nu, nu, "", nu, nu, nu, nu, nu)
    if trig == "imp_edit_cancel":
        return closed
    if trig == "imp_editor_ds" and not is_open:
        raise PreventUpdate
    added = multi_ui.extras(extra)
    k = k if trig != "imp_edit_open" or added else 1
    cont, fname = _editor_dataset(k, contents, filename, extra)
    df = read_text(cont, fname)
    if trig in ("imp_edit_open", "imp_editor_ds"):
        if df is None:
            raise PreventUpdate
        options = multi_ui.dataset_choices(filename, extra) if added else []
        return (True, [{f"c{i}": v for i, v in enumerate(r)} for r in df.itertuples(index=False, name=None)],
                [{"field": f"c{i}", "headerName": str(c)} for i, c in enumerate(df.columns)],
                nu, nu, "", nu, nu, options, {} if added else {"display": "none"}, nu)
    # "Save the changes"
    if df is None or not rows or len(rows) != len(df):
        return closed
    new_df = pd.DataFrame([[("" if r.get(f"c{i}") is None else str(r.get(f"c{i}"))) for i in range(len(df.columns))]
                           for r in rows], columns=list(df.columns))
    n = changed_cells(df, new_df)
    if not n:
        return closed
    new = to_contents(new_df)
    # (the changes of the table, as R: the R code of the editor)
    from tools.data_r_editor import table_edits_as_r
    log = list(log or []) + table_edits_as_r(_log_name(k or 1, extra), df, new_df)
    if k in (None, 1):
        return False, [], [], new, _with_edits(edits, contents, new, n), "", nu, nu, nu, nu, log
    for d in added:
        if d["id"] == k:
            d.update(contents=new, edits=int(d.get("edits") or 0) + n)
    return (False, [], [], nu, nu, "", added,
            [[d["id"], d.get("filename"), len(d.get("contents") or "")] for d in added], nu, nu, log)


def _data_names(contents, filename, extra):
    """{R name: (dataset, contents, filename)}: dat (one dataset) or dat1, dat2, ... (more than one)."""
    added = multi_ui.extras(extra)
    if not added:
        return {"dat": (1, contents, filename)}
    return {"dat1": (1, contents, filename), **{f"dat{d['id']}": (d["id"], d["contents"], d["filename"]) for d in added}}


def _log_name(k, extra):
    return "dat" if not multi_ui.extras(extra) else f"dat{k}"


# the data editor: Table or R code
@callback(
    Output("imp_editor_r_wrap", "style"),
    Output("imp_editor_search", "style"),
    Output("imp_editor_grid", "style"),
    Output("imp_r_data_code", "value"),
    Output("imp_r_data_msg", "children"),
    Input("imp_editor_mode", "value"),
    Input("imp_editor", "is_open"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("extra_ds_RUN", "data"),
    State("imp_edit_log_RUN", "data"),
)
def import_editor_mode(mode, _open, contents, filename, extra, log):
    from tools.data_r_editor import template
    grid = {"height": "62vh", "width": "100%"}
    if mode == "r":
        return {}, {"display": "none"}, dict(grid, display="none"), \
            template(list(_data_names(contents, filename, extra)), log or []), None
    return {"display": "none"}, {}, grid, dash.no_update, None


# "Apply the code": the changes written in R applied to the copies of the datasets (tools/data_r_editor.py)
@callback(
    Output("datatable-upload2", "contents", allow_duplicate=True),
    Output("imp_edits_RUN", "data", allow_duplicate=True),
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Output("extra_ds_struct_RUN", "data", allow_duplicate=True),
    Output("imp_edit_log_RUN", "data", allow_duplicate=True),
    Output("imp_r_data_msg", "children", allow_duplicate=True),
    Output("imp_editor_grid", "rowData", allow_duplicate=True),
    Output("imp_editor_grid", "columnDefs", allow_duplicate=True),
    Output("imp_r_data_code", "value", allow_duplicate=True),
    Input("imp_r_data_apply", "n_clicks"),
    State("imp_r_data_code", "value"),
    State("imp_editor_ds", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("extra_ds_RUN", "data"),
    State("imp_edits_RUN", "data"),
    State("imp_edit_log_RUN", "data"),
    prevent_initial_call=True,
)
def import_r_data_apply(n, code, k, contents, filename, extra, edits, log):
    from tools.import_checks import read_text, to_contents
    from tools.data_r_editor import apply_code, template
    if not n:
        raise PreventUpdate
    names = _data_names(contents, filename, extra)
    tables = {nm: read_text(c, f) for nm, (_, c, f) in names.items()}
    if any(t is None for t in tables.values()):
        raise PreventUpdate
    new, done, errors = apply_code(code or "", tables)
    nu = dash.no_update
    if errors:
        msg = html.Div([html.Span("!", className="ui-note-icon nma-warning-icon"),
                        html.Div([html.B("Not applied, please correct:"), html.Ul([html.Li(e) for e in errors])],
                                 className="sidde-text")], className="ui-note nma-warning-note")
        return nu, nu, nu, nu, nu, msg, nu, nu, nu
    lines = [ln for ln in (code or "").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not done:
        return nu, nu, nu, nu, nu, html.Div("Nothing to apply: write the changes below the comments.",
                                            className="ui-note"), nu, nu, nu
    out_contents, out_edits = nu, nu
    added = multi_ui.extras(extra)
    changed_extra = False
    for nm, (dk, c, f) in names.items():
        if new[nm].equals(tables[nm]):
            continue
        cells = max(1, abs(new[nm].size - tables[nm].size)) if new[nm].shape != tables[nm].shape else \
            int((new[nm].values != tables[nm].values).sum()) or 1
        new_c = to_contents(new[nm])
        if dk == 1:
            out_contents, out_edits = new_c, _with_edits(edits, contents, new_c, cells)
        else:
            for d in added:
                if d["id"] == dk:
                    d.update(contents=new_c, edits=int(d.get("edits") or 0) + cells)
            changed_extra = True
    log = list(log or []) + lines
    shown_name = _log_name(k or 1, extra)
    df = new.get(shown_name) if shown_name in new else new[list(new)[0]]
    msg = html.Div([html.Span("i", className="ui-note-icon"),
                    html.Div([html.B("Applied: "), html.Ul([html.Li(x) for x in done])], className="sidde-text")],
                   className="ui-note")
    return (out_contents, out_edits, added if changed_extra else nu,
            [[d["id"], d.get("filename"), len(d.get("contents") or "")] for d in added] if changed_extra else nu,
            log, msg,
            [{f"c{i}": v for i, v in enumerate(r)} for r in df.itertuples(index=False, name=None)],
            [{"field": f"c{i}", "headerName": str(c)} for i, c in enumerate(df.columns)],
            template(list(names), log))


@callback(
    Output("imp_download", "data", allow_duplicate=True),
    Input("imp_editor_download", "n_clicks"),
    State("imp_editor_grid", "rowData"),
    State("imp_editor_grid", "columnDefs"),
    State("imp_editor_ds", "value"),
    State("datatable-upload2", "filename"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def import_editor_download(n, rows, coldefs, k, filename, extra):
    """The dataset shown in the editor, as it is now (with the changes not saved yet)."""
    if not n or not rows or not coldefs:
        raise PreventUpdate
    _, fname = _editor_dataset(k if multi_ui.extras(extra) else 1, None, filename, extra)
    df = pd.DataFrame([[r.get(c["field"], "") for c in coldefs] for r in rows],
                      columns=[c["headerName"] for c in coldefs])
    stem = os.path.splitext(os.path.basename(str(fname or filename or "data")))[0]
    return dict(content=df.to_csv(index=False), filename=f"{stem}_changed.csv", type="text/csv")


@callback(
    Output("imp_editor_grid", "dashGridOptions"),
    Input("imp_editor_search", "value"),
    State("imp_editor_grid", "dashGridOptions"),
    prevent_initial_call=True,
)
def import_editor_search(text, options):
    return dict(options or {}, quickFilterText=text or "")


# "Replace the dataset": the file chooser of the upload box (the choices are kept where the columns are the same)
dash.clientside_callback(
    """function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        const input = document.querySelector('#datatable-upload2 input[type=file]');
        if (input) { input.click(); }
        return window.dash_clientside.no_update;
    }""",
    Output("imp_replace", "title"),
    Input("imp_replace", "n_clicks"),
    prevent_initial_call=True,
)


def __treatment_names_display(treatment_options):
    """Treatment names shown in the analysis window for the user to check (one pill per name).
    treatment_options: [{"label": name, "value": name}, ...] from __data_trans."""
    if not isinstance(treatment_options, list):
        return dash.no_update
    names = [str(o.get("label", o.get("value"))) for o in treatment_options if isinstance(o, dict)]
    return [
        html.Span(f"{len(names)} treatments", className="nma-treatment-count"),
        html.Div([html.Span(n, className="nma-treatment-chip") for n in names], className="nma-treatment-chips"),
    ]


# Main callback to handle "Run Analysis" button click - opens modal for checks
@callback(
    [
        Output("modal_data_checks", "is_open"),
        Output("raw_data_STORAGE", "data", allow_duplicate=True),
        Output("net_data_STORAGE", "data", allow_duplicate=True),
        Output("Rconsole-error-data", "children"),
        Output("R-alert-data", "is_open"),
        Output("setup_page_location", "pathname", allow_duplicate=True),  # -> /setup-analysis
        Output("league_outcomes_RUN", "data"),  # box 7 choice, for the analysis on the next page
        Output("effect_modifiers_STORAGE", "data", allow_duplicate=True),
        Output("outcome_names_STORAGE", "data", allow_duplicate=True),
        Output("number_outcomes_STORAGE", "data", allow_duplicate=True),
        # Clear CINeMA and SKT stores when running new analysis
        # Output("cinema_net_data_STORAGE", "data", allow_duplicate=True),
        Output("cinema_net_data_STORAGE2", "data", allow_duplicate=True),
        Output("treatment_fullnames_SKT", "data", allow_duplicate=True),
        Output("import_settings_STORAGE", "data", allow_duplicate=True),  # for "Import additional data" (Results)
    ],
    [
        Input("upload_modal_data2", "n_clicks"),
        Input("import_results_button", "n_clicks"),
        Input("import_r_run", "data"),   # (the import specified in R code: its choices)
    ],
    [
        State("radio-format", "value"),
        State({"type": "dataselectors_1", "index": ALL}, "value"),
        State("number-outcomes", "value"),
        State({"type": "outcometype", "index": ALL}, "value"),
        State({"type": "effectselectors", "index": ALL}, "value"),
        State({"type": "directionselectors", "index": ALL}, "value"),
        State({"type": "variableselectors", "index": ALL}, "value"),
        State({"type": "nameoutcomes", "index": ALL}, "value"),
        State("modal_data_checks", "is_open"),
        State("datatable-upload2", "contents"),
        State("datatable-upload2", "filename"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("effect_modifier_checkbox", "value"),
        State("no_effect_modifier", "value"),
        State({"type": "robselectors", "index": ALL}, "value"),
        State({"type": "outcomeprimary", "index": ALL}, "value"),
        State({"type": "indirselectors", "index": ALL}, "value"),
        State({"type": "outcome_dataset", "index": ALL}, "value"),
        State({"type": "variableselectors", "index": ALL}, "id"),
        State("extra_ds_RUN", "data"),
        State({"type": "xopt_ds", "index": ALL}, "value"),
        State({"type": "xopt_ds", "index": ALL}, "id"),
        State({"type": "xopt_col", "index": ALL}, "value"),
        State({"type": "xopt_col", "index": ALL}, "id"),
        State("imp_edit_log_RUN", "data"),   # (the changes of the data made in NMAstudio, as R)
    ],
    prevent_initial_call=True,
)
def data_trans(
    upload,
    import_results,
    r_run,
    search_value_format,
    overall_variables,
    number_outcomes,
    outcome_type,
    effectselectors,
    directionselectors,
    variableselectors,
    outcome_names_input,
    modal_data_checks_is_open,
    contents,
    filename,
    net_data_STORAGE,
    raw_data_STORAGE,
    effect_modifier_checkbox,
    no_effect_modifier,
    robselectors=None,
    league_outcomes=None,
    indirselectors=None,
    ds_values=None,
    var_ids=None,
    extra=None,
    opt_ds=None,
    opt_ds_ids=None,
    opt_cols=None,
    opt_col_ids=None,
    edit_log=None,
):
    # "Submit and setup analysis" -> /setup-analysis; "Import existing results" -> /import-results (the same import)
    to_results = dash.ctx.triggered_id == "import_results_button"
    upload = import_results if to_results else upload
    if dash.ctx.triggered_id == "import_r_run":
        # the import specified in R code (tools/r_import_editor.py): its choices instead of those of the cards
        if not isinstance(r_run, dict) or not isinstance(r_run.get("settings"), dict):
            return [dash.no_update] * 13
        st = r_run["settings"]
        to_results = r_run.get("to") == "results"
        upload = 1
        search_value_format = st["format"]
        overall_variables = list(st["overall"])
        number_outcomes = st["n"]
        outcome_type = list(st["types"])
        effectselectors = list(st["effect"])
        directionselectors = list(st["direction"])
        variableselectors = [c for v in st["variables"] for c in v]
        outcome_names_input = list(st["names"])
        effect_modifier_checkbox = list(st["modifiers"])
        no_effect_modifier = ["no"] if st.get("skip") else []
        robselectors = list(st["rob"])
        indirselectors = list(st["indirect"])
        league_outcomes = list(st.get("league") or [])
        if st.get("extra"):   # more than one dataset: the choices of the code for each dataset
            ds_values = list(st.get("datasets") or [])
            var_ids = [{"index": f"{i}-{k}"} for i, g in enumerate(st["variables"]) for k in range(len(g))]
            chosen = {e["id"]: e for e in st["extra"]}
            extra = [dict(d, format=chosen[d["id"]]["format"], overall=chosen[d["id"]]["overall"],
                          mods=chosen[d["id"]]["mods"]) for d in multi_ui.extras(extra) if d["id"] in chosen]
            opt = st.get("optional") or {}
            opt_ds = [o["dataset"] for o in opt.values()]
            opt_ds_ids = [{"index": kind} for kind in opt]
            opt_cols = [c for o in opt.values() for c in o["columns"]]
            opt_col_ids = [{"index": f"{kind}|{j}"} for kind, o in opt.items() for j in range(len(o["columns"]))]
    # Guard: Check if this is a genuine button click (not from persisted session state)
    if not upload or upload == 0:
        return [dash.no_update] * 13

    # Guard: Check if file has been uploaded
    if contents is None:
        return [dash.no_update] * 13
    if not number_outcomes:  # (the import is not complete)
        return [dash.no_update] * 13

    try:
        print(f"[DEBUG data_trans] Called!")
        print(f"  upload (n_clicks): {upload}")
        print(f"  modal_data_checks_is_open (current): {modal_data_checks_is_open}")
        print(f"  filename: {filename}")
        print(f"  number_outcomes: {number_outcomes}")
        print(f"  search_value_format: {search_value_format}")
        print(
            f"  variableselectors count: {len(variableselectors) if variableselectors else 0}"
        )
        print(f"  effect_modifier_checkbox: {effect_modifier_checkbox}")
        print(f"  no_effect_modifier: {no_effect_modifier}")
    except Exception as e:
        print(f"[ERROR data_trans] Exception in debug logging: {e}")

    try:
        # Store effect modifiers as a list (or empty list if Skip, or None if not selected)
        if effect_modifier_checkbox and len(effect_modifier_checkbox) > 0:
            effect_modifiers_data = effect_modifier_checkbox
            print(f"  Storing effect modifiers: {effect_modifier_checkbox}")
        elif no_effect_modifier and len(no_effect_modifier) > 0:
            # User selected "Skip" - store empty list
            effect_modifiers_data = []
            print(f"  No effect modifiers selected (Skip was checked)")
        else:
            # No selection made yet
            effect_modifiers_data = None
            print(f"  Effect modifiers not yet selected")

        # more than one dataset (tools/multi_data.py): the outcomes of each dataset prepared with its format, then
        # put together; the effect modifiers from the dataset they were chosen in
        multi = (_multi_import(search_value_format, overall_variables, int(number_outcomes), outcome_type,
                               effectselectors, directionselectors, variableselectors, var_ids, robselectors,
                               indirselectors, contents, filename, effect_modifier_checkbox, ds_values, extra,
                               (opt_ds, opt_ds_ids, opt_cols, opt_col_ids))
                 if _uses_added(ds_values, extra) else None)
        if multi is not None and multi.get("error"):
            return (False, raw_data_STORAGE or {}, net_data_STORAGE or {}, multi["error"], True, dash.no_update,
                    dash.no_update, None, [], 0, [], SKT_EMPTY_STORAGE["treatment_fullnames_SKT"], dash.no_update)
        if multi is not None:
            effect_modifiers_data = multi["modifiers"] if (effect_modifier_checkbox or multi["modifiers"]) \
                else effect_modifiers_data
        # __data_trans returns 8 values: (modal_open, raw_data, net_data, filename_exists, error, alert_open, dropdown_options, results_ready)
        # We need: (modal_open, raw_data, net_data, error, alert_open, dropdown_options) = 6 values
        # So we remove the last 2 values: filename_exists and results_ready
        result = __data_trans(
            upload,
            None,  # filename2 - not used
            None,  # submit - not used in this callback anymore
            search_value_format,
            overall_variables,
            number_outcomes,
            outcome_type,
            effectselectors,
            directionselectors,
            variableselectors,
            modal_data_checks_is_open,
            contents,
            filename,
            net_data_STORAGE,
            raw_data_STORAGE,
            False,  # results_ready - not set here anymore
            robselectors=robselectors,
            button_id="upload_modal_data2",
            indirselectors=indirselectors,
        ) if multi is None else (False, multi["raw"], multi["net"], True, "", False, [], False)
        # Prepare outcome names storage
        # outcome_names_input is a list of outcome names from the input fields
        outcome_names_list = []
        number_outcomes_int = 0

        # First, get the number of outcomes from the input
        if number_outcomes:
            try:
                number_outcomes_int = int(number_outcomes)
            except:
                pass

        if outcome_names_input and len(outcome_names_input) > 0:
            # Filter out empty names and replace with defaults; only the outcomes chosen (fields left over from
            # a previous choice of more outcomes are ignored)
            if number_outcomes_int > 0:
                outcome_names_input = list(outcome_names_input)[:number_outcomes_int]
            outcome_names_list = []
            for i, name in enumerate(outcome_names_input):
                if name and name.strip():
                    outcome_names_list.append(name.strip())
                else:
                    # Use default name for empty entries
                    outcome_names_list.append(f"outcome {i + 1}")
            print(
                f"[DEBUG data_trans] Outcome names: {outcome_names_list}, count: {number_outcomes_int}"
            )
        else:
            # If no names provided, use generic names based on number_outcomes
            if number_outcomes_int > 0:
                outcome_names_list = [
                    f"outcome {i + 1}" for i in range(number_outcomes_int)
                ]
                print(
                    f"[DEBUG data_trans] Using generic outcome names: {outcome_names_list}"
                )

        # Return: modal_open, raw_data, net_data, error, alert_open, dropdown_options, effect_modifiers, outcome_names, number_outcomes
        # (skip filename_exists at index 3 and results_ready at index 7)
        print(f"[DEBUG data_trans] Returning:")
        print(f"  modal_open (result[0]): {result[0]}")
        print(f"  raw_data type: {type(result[1])}")
        print(f"  net_data type: {type(result[2])}")
        print(f"  effect_modifiers_data: {effect_modifiers_data}")
        print(f"  outcome_names_list: {outcome_names_list}")
        print(f"  number_outcomes_int: {number_outcomes_int}")
        converted = not result[5]  # no conversion error
        return (
            False,  # the analysis window opens on the next page ("Run default analysis")
            result[1],
            result[2],
            result[4],
            result[5],
            ("/import-results" if to_results else "/setup-analysis") if converted else dash.no_update,
            league_outcomes or [],
            effect_modifiers_data,
            outcome_names_list,
            number_outcomes_int,
            # Clear CINeMA and SKT stores when running new analysis
            # [],  # cinema_net_data_STORAGE
            [],  # cinema_net_data_STORAGE2
            SKT_EMPTY_STORAGE["treatment_fullnames_SKT"],  # treatment_fullnames_SKT
            {  # the choices of this import ("Update data import" reopens Setup with them)
                "date": time.strftime("%d %b %Y"),
                # the changes of the data made in NMAstudio (data editor, one-click corrections), as R: shown in
                # "See R code" (tools/r_code.py); "Update data import" continues the list
                "edits": list(edit_log or []),
                "filename": filename,
                "format": search_value_format,
                "overall": list(overall_variables or []),
                "n": number_outcomes_int,
                "types": list(outcome_type or []),
                "names": list(outcome_names_input or []),
                "effect": list(effectselectors or []),
                "direction": list(directionselectors or []),
                "variables": _outcome_variable_groups(variableselectors, outcome_type, search_value_format),
                "rob": list(robselectors or []),
                "indirect": list(indirselectors or []),
                "league": league_outcomes or [],
                "modifiers": list(effect_modifier_checkbox or []),
                "skip": bool(no_effect_modifier),
                # more than one dataset: the dataset and format of each outcome, the datasets added
                **({"datasets": multi["datasets"], "formats": multi["formats"], "extra": multi["extra_settings"],
                    "variables": multi["variables"], "optional": multi["optional"]} if multi else {}),
            } if converted else dash.no_update,
        )
    except Exception as e:
        print(f"[ERROR data_trans] EXCEPTION CAUGHT: {e}")
        import traceback

        traceback.print_exc()
        # Return error state
        return (
            False,  # modal not open
            raw_data_STORAGE if raw_data_STORAGE else {},  # keep current raw data
            net_data_STORAGE if net_data_STORAGE else {},  # keep current net data
            str(e),  # error message
            True,  # show alert
            dash.no_update,  # stay on the Setup page
            dash.no_update,
            None,  # no effect modifiers
            [],  # empty outcome names
            0,  # zero outcomes
            # Still clear CINeMA and SKT on error to avoid stale data
            # [],  # cinema_net_data_STORAGE
            [],  # cinema_net_data_STORAGE2
            SKT_EMPTY_STORAGE["treatment_fullnames_SKT"],  # treatment_fullnames_SKT
            dash.no_update,  # import choices unchanged
        )


def _uses_added(ds_values, extra):
    """A dataset added is used: an outcome is in it, or effect modifiers are chosen in it."""
    added = multi_ui.extras(extra)
    ids = {d["id"] for d in added}
    return bool(added) and (any(v in ids for v in (ds_values or [])) or any(d.get("mods") for d in added))


def _multi_import(fmt1, overall1, n, types, effects, directions, variables, var_ids, robs, indirs, contents,
                  filename, mods1, ds_values, extra, optional=None):
    """The import from more than one dataset: {"net": net_data, "raw": raw data, "modifiers": [names], ...}, or
    {"error": message}. Each dataset with outcomes is prepared as the import of one dataset (its outcomes numbered
    1, 2, ... in it), then the data of the analysis are put together (tools/multi_data.py)."""
    from tools.multi_data import stamp
    from tools.analysis_data import reconvert
    from tools.functions_modal_SUBMIT_data import __data_trans as prepare
    from tools.utils import parse_contents
    added = {d["id"]: d for d in multi_ui.extras(extra)}
    ds_of = [(list(ds_values or []) + [1] * n)[i] or 1 for i in range(n)]
    ds_of = [k if k == 1 or k in added else 1 for k in ds_of]
    # the columns of each outcome, by the ids of the fields ("outcome-field")
    by_outcome = {}
    for v, id_ in zip(variables or [], var_ids or []):
        i, k = (int(x) for x in str(id_["index"]).split("-"))
        by_outcome.setdefault(i, {})[k] = v
    groups = [[by_outcome.get(i, {}).get(k) for k in sorted(by_outcome.get(i, {}))] for i in range(n)]

    # the optional study-level variables (study name, intervention class, year): from the dataset chosen for each,
    # put in the data of the analysis after the datasets are put together (not those of the fields of dataset 1)
    info, opt_settings = multi_ui.optional_info(*(optional or (None, None, None, None)), contents, filename, fmt1,
                                                overall1, extra)
    o1 = list(overall1 or [])
    overall1 = ([o1[0], None, o1[2], None, None] if fmt1 == "long"
                else [o1[0], None, o1[2], o1[3], None, None, None]) if len(o1) >= 3 else o1

    def dataset(k):
        """(format, overall columns as the import of one dataset has them, contents, filename)."""
        if k == 1:
            return fmt1, list(overall1 or []), contents, filename
        d = added[k]
        o = list(d.get("overall") or [])
        overall = ([o[0], None, o[1], None, None] if d["format"] == "long"
                   else [o[0], None, o[1], o[2], None, None, None])
        return d["format"], overall, d["contents"], d["filename"]

    parts, raws, formats = [], {}, [None] * n
    for k in [1] + sorted(added):
        outs = [i for i in range(n) if ds_of[i] == k]
        fmt, overall, cont, fname = dataset(k)
        for i in outs:
            formats[i] = fmt
        if not outs:
            continue
        pick = lambda xs: [list(xs or [])[i] if i < len(xs or []) else None for i in outs]
        res = prepare(1, None, None, fmt, overall, len(outs), pick(types), pick(effects), pick(directions),
                      [c for i in outs for c in groups[i]], False, cont, fname, {}, {}, False,
                      robselectors=pick(robs), button_id="upload_modal_data2", indirselectors=pick(indirs))
        if res[4]:
            return {"error": f"{multi_ui.dataset_label(k, fname)}: {res[4]}"}
        nd = res[2] or {}
        parts.append({"dataset": k, "format": fmt, "prepared": nd.get("prepared") or nd.get("data"),
                      "outcomes": outs})
        raws[k] = (res[1] or {}).get("data")
    if not parts:
        return {"error": "No outcome is in any of the datasets."}
    # the effect modifiers, from the dataset they were chosen in (a name used in two datasets: "name (dataset k)")
    chosen = [(1, c) for c in (mods1 or [])] + [(d["id"], c) for d in added.values() for c in (d.get("mods") or [])]
    count = {}
    for _, c in chosen:
        count[c] = count.get(c, 0) + 1
    mods, names = [], []
    for k in [1] + sorted(added):
        cols = [c for kk, c in chosen if kk == k]
        if not cols:
            continue
        fmt, overall, cont, fname = dataset(k)
        study = overall[0]
        treats = [overall[2]] if fmt == "long" else [overall[2], overall[3]]
        df = parse_contents(cont, fname)
        keep = [c for c in [study] + treats + cols if c in df.columns]
        colnames = {c: (c if count[c] == 1 else f"{c} (dataset {k})") for c in cols}
        names += list(colnames.values())
        mods.append({"dataset": k, "format": fmt, "study": study, "treats": treats, "columns": colnames,
                     "data": df[list(dict.fromkeys(keep))].to_json(orient="split")})
    net = {"format": "multi", "parts": parts, "mods": mods, "info": info, "prepared": stamp(parts, mods, info),
           "n_outcomes": n}
    try:   # (the data of the analysis with the measures of the import; Set up analysis converts them again)
        net = reconvert(net, [(list(effects or []) + [None] * n)[i] for i in range(n)])
    except Exception as e:
        return {"error": f"The datasets could not be put together: {e}"}
    raw = {"data": raws.get(1) or parse_contents(contents, filename).to_json(orient="split"),
           "extra": [{"id": k, "filename": d["filename"], "format": d["format"], "overall": d.get("overall"),
                      "data": raws.get(k) or parse_contents(d["contents"], d["filename"]).to_json(orient="split")}
                     for k, d in sorted(added.items())],
           "outcome_datasets": ds_of}
    return {"net": net, "raw": raw, "modifiers": names, "datasets": ds_of, "formats": formats,
            "variables": groups, "optional": opt_settings,
            "extra_settings": [{"id": k, "filename": d["filename"], "format": d["format"],
                                "overall": d.get("overall"), "mods": d.get("mods") or []}
                               for k, d in sorted(added.items())]}


# Analysis callbacks that chain together sequentially using modified_timestamp
# This matches the pattern from NMAstudio-app-main


# Step 1: Data checks - triggered when modal opens
# Outputs to both global Store (.data for submit button) and modal display (.children)
@callback(
    [
        Output("para-check-data", "data"),
        Output("para-check-data-modal", "children"),
    ],
    Input("modal_data_checks", "is_open"),
    [State("number_outcomes_STORAGE", "data"), State("net_data_STORAGE", "data"),
     State("outcome_names_STORAGE", "data"), State("analysis_settings_STORAGE", "data")],
    prevent_initial_call=True,
)
def modal_submit_checks_DATACHECKS(
    modal_data_checks_is_open, num_outcomes, net_data_STORAGE, outcome_names=None, analysis_settings=None
):
    # Guard: Only run when modal is open (prevents errors when on results page)
    if not modal_data_checks_is_open:
        return [dash.no_update, dash.no_update]

    result = __modal_submit_checks_DATACHECKS(
        modal_data_checks_is_open, num_outcomes, net_data_STORAGE, outcome_names, analysis_settings
    )
    # result[0] = html.P element for display, result[1] = "__Para_Done__" marker
    return [result[1], result[0]]


def __step_done(alert_open):
    """Signal for the next analysis step: a new timestamp on success, nothing on error."""
    return dash.no_update if alert_open else time.time()


# Step 2: NMA analysis - triggered when modal opens (runs in parallel with data checks)
# Outputs to both global Store (.data for submit button) and modal display (.children)
@callback(
    [
        Output("R-alert-nma", "is_open"),
        Output("Rconsole-error-nma", "children"),
        Output("para-anls-data", "data"),
        Output("para-anls-data-modal", "children"),
        Output("forest_data_STORAGE", "data"),
        Output("nma_done_RUN", "data"),
    ],
    Input("modal_data_checks", "is_open"),
    [
        State("number_outcomes_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        State("forest_data_STORAGE", "data"),
        State("analysis_settings_STORAGE", "data"),   # the options of Set up analysis
    ],
    prevent_initial_call=True,
)
def modal_submit_checks_NMA_new(
    modal_data_checks_is_open, num_outcome, net_data_STORAGE, forest_data_STORAGE, analysis_settings=None
):
    # Guard: Only run when modal is open (prevents errors when on results page)
    if not modal_data_checks_is_open:
        return [dash.no_update] * 6

    result = __modal_submit_checks_NMA_new(
        modal_data_checks_is_open, num_outcome, net_data_STORAGE, forest_data_STORAGE, analysis_settings
    )
    # result is (alert_open, error_msg, children, data_marker, forest_data)
    # Output: alert, error_msg, marker to Store, children to modal, forest_data, done signal
    return [result[0], result[1], result[3], result[2], result[4], __step_done(result[0])]


# Step 3: Pairwise analysis - triggered when the NMA step succeeds (nma_done_RUN)
# Outputs to both global Store (.data for submit button) and modal display (.children)
@callback(
    [
        Output("R-alert-pair", "is_open"),
        Output("Rconsole-error-pw", "children"),
        Output("para-pairwise-data", "data"),
        Output("para-pairwise-data-modal", "children"),
        Output("forest_data_prws_STORAGE", "data"),
        Output("pairwise_done_RUN", "data"),
    ],
    Input("nma_done_RUN", "data"),
    [
        State("number_outcomes_STORAGE", "data"),
        State("modal_data_checks", "is_open"),
        State("net_data_STORAGE", "data"),
        State("forest_data_prws_STORAGE", "data"),
        State("analysis_settings_STORAGE", "data"),   # the options of Set up analysis (zero events)
    ],
    prevent_initial_call=True,
)
def modal_submit_checks_PAIRWISE(
    nma_data_ts,
    num_outcome_storage,
    modal_data_checks_is_open,
    net_data_STORAGE,
    forest_data_prws_STORAGE,
    analysis_settings=None,
):
    # Use stored number of outcomes (fallback to 1)
    num_outcome = num_outcome_storage if num_outcome_storage else 1
    # Guard: Only run when modal is open (prevents errors when on results page)
    if not modal_data_checks_is_open:
        return [dash.no_update] * 6

    result = __modal_submit_checks_PAIRWISE_new(
        nma_data_ts,
        num_outcome,
        modal_data_checks_is_open,
        net_data_STORAGE,
        forest_data_prws_STORAGE,
        analysis_settings,
    )
    # result is (alert_open, error_msg, children, data_marker, forest_prws_data)
    # Output: alert, error_msg, marker to Store, children to modal, forest_prws_data, done signal
    return [result[0], result[1], result[3], result[2], result[4], __step_done(result[0])]


# Step 4: League table - triggered when the pairwise step succeeds (pairwise_done_RUN)
# Outputs to both global Store (.data for submit button) and modal display (.children)
@callback(
    [
        Output("R-alert-league", "is_open"),
        Output("Rconsole-error-league", "children"),
        Output("para-LT-data", "data"),
        Output("para-LT-data-modal", "children"),
        Output("league_table_data_STORAGE", "data"),
        Output("ranking_data_STORAGE", "data"),
        Output("consistency_data_STORAGE", "data"),
        Output("net_split_data_STORAGE", "data"),
        Output("net_split_ALL_data_STORAGE", "data"),
        Output("league_done_RUN", "data"),
        Output("sidde_jobs_STORAGE", "data", allow_duplicate=True),   # SIDDE in its own process (tools/sidde_jobs.py)
    ],
    Input("pairwise_done_RUN", "data"),
    [
        State("number_outcomes_STORAGE", "data"),
        State("modal_data_checks", "is_open"),
        State("net_data_STORAGE", "data"),
        State("league_table_data_STORAGE", "data"),
        State("ranking_data_STORAGE", "data"),
        State("consistency_data_STORAGE", "data"),
        State("net_split_data_STORAGE", "data"),
        State("net_split_ALL_data_STORAGE", "data"),
        State("league_outcomes_RUN", "data"),  # box 7 of Setup, saved by data_trans
        State("outcome_names_STORAGE", "data"),
        State("analysis_settings_STORAGE", "data"),   # the options of Set up analysis
        State("sidde_jobs_STORAGE", "data"),          # (the SIDDE jobs of the analysis before: stopped)
    ],
    prevent_initial_call=True,
)
def modal_submit_checks_LT(
    pw_data_ts,
    num_outcome_storage,
    modal_data_checks_is_open,
    net_data_STORAGE,
    league_table_data,
    ranking_data,
    consistency_data,
    net_split_data,
    netsplit_all,
    outcome_index,
    outcome_names,
    analysis_settings=None,
    sidde_store=None,
):
    # Use stored number of outcomes (fallback to 1)
    num_outcome = num_outcome_storage if num_outcome_storage else 1
    # Guard: Only run when modal is open (prevents errors when on results page)
    if not modal_data_checks_is_open:
        return [dash.no_update] * 11

    result = __modal_submit_checks_LT_new(
        pw_data_ts,
        num_outcome,
        modal_data_checks_is_open,
        net_data_STORAGE,
        league_table_data,
        ranking_data,
        consistency_data,
        net_split_data,
        netsplit_all,
        # box 7 of Setup; none saved (e.g. a loaded project): the first two outcomes
        outcome_index if isinstance(outcome_index, list) else [],
        outcome_names,
        analysis_settings,
        sidde_store,
    )
    # result is (alert, error, children, data_marker, league, ranking, consistency, netsplit, netsplit_all)
    # Output: alert, error, marker to Store, children to modal, league, ranking, consistency, netsplit, netsplit_all
    return [
        result[0],
        result[1],
        result[3],
        result[2],
        result[4],
        result[5],
        result[6],
        result[7],
        result[8],
        __step_done(result[0]),
        result[9],
    ]


# Step 5: Funnel plot - triggered when the league table step succeeds (league_done_RUN)
# Outputs to both global Store (.data for submit button) and modal display (.children)
@callback(
    [
        Output("R-alert-funnel", "is_open"),
        Output("Rconsole-error-funnel", "children"),
        Output("para-FA-data", "data"),
        Output("para-FA-data-modal", "children"),
        Output("funnel_data_STORAGE", "data"),
    ],
    Input("league_done_RUN", "data"),
    [
        State("number_outcomes_STORAGE", "data"),
        State("modal_data_checks", "is_open"),
        State("net_data_STORAGE", "data"),
        State("funnel_data_STORAGE", "data"),
        State("analysis_settings_STORAGE", "data"),   # the options of Set up analysis
    ],
    prevent_initial_call=True,
)
def modal_submit_checks_FUNNEL(
    lt_data_ts,
    num_outcome_storage,
    modal_data_checks_is_open,
    net_data_STORAGE,
    funnel_data,
    analysis_settings=None,
):
    # Guard: Only run when modal is open (prevents errors when on results page)
    if not modal_data_checks_is_open:
        return [dash.no_update] * 5

    # Use stored number of outcomes (fallback to 1)
    num_outcome = num_outcome_storage if num_outcome_storage else 1

    result = __modal_submit_checks_FUNNEL_new(
        lt_data_ts,
        num_outcome,
        modal_data_checks_is_open,
        net_data_STORAGE,
        funnel_data,
        analysis_settings,
    )
    # result is (alert, error, children, data_marker, funnel_data)
    # Output: alert, error, marker to Store, children to modal, funnel_data
    return [result[0], result[1], result[3], result[2], result[4]]


# Collect R errors from all analysis steps and store them
@callback(
    Output("R_errors_STORAGE", "data"),
    [
        Input("R-alert-nma", "is_open"),
        Input("R-alert-pair", "is_open"),
        Input("R-alert-league", "is_open"),
        Input("R-alert-funnel", "is_open"),
    ],
    [
        State("Rconsole-error-nma", "children"),
        State("Rconsole-error-pw", "children"),
        State("Rconsole-error-league", "children"),
        State("Rconsole-error-funnel", "children"),
    ],
)
def collect_r_errors(
    nma_alert,
    pw_alert,
    lt_alert,
    funnel_alert,
    nma_error,
    pw_error,
    lt_error,
    funnel_error,
):
    """Collect all R errors from analysis steps for display in results page"""
    return {
        "nma": str(nma_error) if nma_alert else "",
        "pairwise": str(pw_error) if pw_alert else "",
        "league": str(lt_error) if lt_alert else "",
        "funnel": str(funnel_error) if funnel_alert else "",
    }


@callback(
    Output("submit_modal_data", "disabled"),
    [
        Input(id, "data")
        for id in [
            "para-check-data",
            "para-anls-data",
            "para-pairwise-data",
            "para-LT-data",
            "para-FA-data",
        ]
    ],
)
def modal_submit_button(
    para_check_data_DATA,
    para_anls_data_DATA,
    para_prw_data_DATA,
    para_LT_data_DATA,
    para_FA_data_DATA,
):
    """Enable Submit button once all analysis steps complete"""
    return not (
        para_check_data_DATA
        == para_anls_data_DATA
        == para_prw_data_DATA
        == para_LT_data_DATA
        == para_FA_data_DATA
        == "__Para_Done__"
    )


# results ready as soon as every step of the analysis has finished (also when the analysis window is closed and the
# pages are opened from the menu instead of its button)
@callback(
    Output("results_ready_STORAGE", "data", allow_duplicate=True),
    [Input(i, "data") for i in ["para-check-data", "para-anls-data", "para-pairwise-data", "para-LT-data",
                                "para-FA-data"]],
    prevent_initial_call=True,
)
def results_ready_when_done(*steps):
    if all(st == "__Para_Done__" for st in steps):
        return True
    raise PreventUpdate


# Callback to set results_ready when user clicks Submit
@callback(
    [
        Output("results_ready_STORAGE", "data"),
        Output("analysis_page_location", "pathname", allow_duplicate=True),  # pages/setup_analysis.py
        Output("modal_data_checks", "is_open", allow_duplicate=True),
    ],
    Input("submit_modal_data", "n_clicks"),
    prevent_initial_call=True,
)
def finalize_analysis(n_clicks):
    """Set results_ready flag and redirect when user clicks Submit"""
    if n_clicks and n_clicks > 0:
        return True, "/results", False  # Set results ready, redirect, close modal
    # If prevent_initial_call didn't work, don't change anything
    return dash.no_update, dash.no_update, dash.no_update


# Hide uploader when results are ready and show message
@callback(
    [
        Output("uploader", "style"),
        Output("uploader-hidden-message", "style"),
        Output("import_pending_message", "style"),
        Output("import_pending_message", "children"),
        Output("upload_done", "style"),
        Output("upload_done_file", "children"),
    ],
    [
        Input("results_ready_STORAGE", "data"),
        Input("setup_page_location", "pathname"),  # Also trigger on page navigation
    ],
    State("setup_page_location", "search"),
    State("raw_data_STORAGE", "data"),
    State("import_settings_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=False,  # Must run on initial load to check if results are already ready
)
def hide_uploader_when_results_ready(results_ready_STORAGE, pathname, search=None, raw_data=None, settings=None,
                                     names=None):
    """Data imported (Submit), analysed or not: the upload steps are hidden and "Your project data" is shown, with its
    files, outcomes and state, and what can be done next (continue, update data import, start a new project). The
    other messages and the inactive upload card are no longer used (always hidden)."""
    base_style = {"display": "block"}
    hide = {"display": "none"}
    if "edit=1" in str(search or ""):
        return base_style, hide, hide, None, hide, ""  # "Update data import": the upload steps are available
    imported = isinstance(raw_data, dict) and raw_data.get("data")
    if not results_ready_STORAGE and not (imported and isinstance(settings, dict) and settings.get("format")):
        return base_style, hide, hide, None, hide, ""  # nothing imported yet: the upload steps
    settings = settings if isinstance(settings, dict) else {}
    files = [settings.get("filename") or "your dataset"] + [str(e.get("filename")) for e in settings.get("extra") or []
                                                           if isinstance(e, dict) and e.get("filename")]
    n = int(settings.get("n") or len(names or []))
    outs = [str(x) for x in (names or [])][:n]
    state = "analysed" if results_ready_STORAGE else "not analysed yet"
    when = f"imported {settings['date']} \u00b7 " if settings.get("date") else ""
    nxt = (html.A("Go to the results", href="/results", className="ui-button ui-button-accent setup-panel-button")
           if results_ready_STORAGE else
           html.A("Continue to the analysis", href="/setup-analysis",
                  className="ui-button ui-button-accent setup-panel-button"))
    panel = html.Div([
        html.Div([html.Span("Your project data", className="setup-panel-title"),
                  html.Span(state, className="setup-panel-state" + (" setup-panel-done" if results_ready_STORAGE
                                                                     else ""))],
                 className="setup-panel-head"),
        html.Div([html.Span(f, className="ui-filename setup-panel-file") for f in files],
                 className="setup-panel-files"),
        html.P(f"{when}{len(outs)} outcome{'s' if len(outs) != 1 else ''}: {', '.join(outs)}",
               className="setup-panel-meta") if outs else None,
        html.Div([
            nxt,
            html.A("Update data import", href="/setup?edit=1", className="ui-button ui-button-secondary "
                   "setup-panel-button", title="Add outcomes, variables, effect modifiers or datasets, replace a "
                   "file or correct the data, with every choice of the import filled in"),
            html.Button("Start a new project", id={"type": "new_project_open", "index": "panel"}, n_clicks=0,
                        className="ui-button ui-button-secondary setup-panel-button"),
        ], className="setup-panel-buttons"),
    ], className="setup-project-panel")
    return hide, hide, {"display": "block"}, panel, hide, ""


# Populate project title input and label from STORAGE on page load
@callback(
    [
        Output("project-title", "value"),
        Output("project-title-label", "children"),
    ],
    Input("project_title_STORAGE", "modified_timestamp"),
    State("project_title_STORAGE", "data"),
    prevent_initial_call=False,
)
def populate_project_title_input(_ts, stored_title):
    """Populate project title input and update label from STORAGE if value exists"""
    if stored_title and isinstance(stored_title, str) and stored_title.strip():
        title = stored_title.strip()
        # Truncate label if too long
        display_title = title if len(title) <= 50 else title[:47] + "..."
        return title, f"Project title: {display_title}"
    return "", "Project title:"


# Populate protocol link input and label from STORAGE on page load
@callback(
    [
        Output("protocol-link", "value"),
        Output("protocol-link-label", "children"),
    ],
    Input("protocol_link_STORAGE", "modified_timestamp"),
    State("protocol_link_STORAGE", "data"),
    prevent_initial_call=False,
)
def populate_protocol_link_input(_ts, stored_link):
    """Populate protocol link input and update label from STORAGE if value exists"""
    if stored_link and isinstance(stored_link, str) and stored_link.strip():
        link = stored_link.strip()
        # Truncate label if too long
        display_link = link if len(link) <= 40 else link[:37] + "..."
        return link, f"Protocol link: {display_link}"
    return "", "Protocol link:"


# Enable project title button when input has value
@callback(
    Output("project_title_button", "disabled"),
    Input("project-title", "value"),
)
def enable_project_title_button(value):
    """Enable project title button when input has value"""
    return not bool(value)


# Sanitize and validate project title
def __sanitize_project_title(value):
    """
    Sanitize and validate project title.
    Returns (sanitized_value, is_valid, error_message)
    """
    if not value:
        return None, False, "Title cannot be empty"

    # Strip whitespace
    sanitized = value.strip()

    # Check length (3-200 characters)
    if len(sanitized) < 3:
        return None, False, "Title must be at least 3 characters"
    if len(sanitized) > 200:
        return None, False, "Title must be less than 200 characters"

    # Remove potentially dangerous characters (HTML/script injection)
    # Allow letters, numbers, spaces, and common punctuation
    sanitized = re.sub(r"[<>{}[\]\\]", "", sanitized)

    # Collapse multiple spaces
    sanitized = re.sub(r"\s+", " ", sanitized)

    return sanitized, True, None


# Save project title to STORAGE when OK button is clicked
@callback(
    [
        Output("project_title_STORAGE", "data"),
        Output("confirm-project-title", "displayed"),
        Output("error-project-title", "displayed"),
    ],
    Input("project_title_button", "n_clicks"),
    State("project-title", "value"),
    prevent_initial_call=True,
)
def save_project_title(n_clicks, value):
    """Save project title to STORAGE when OK button is clicked, with validation"""
    if not n_clicks:
        return dash.no_update, False, False

    sanitized, is_valid, error = __sanitize_project_title(value)

    if is_valid:
        return sanitized, True, False  # Save and show success
    else:
        return dash.no_update, False, True  # Show error dialog


# Enable protocol link button when input has value
@callback(
    Output("protocol_link_button", "disabled"),
    Input("protocol-link", "value"),
)
def enable_protocol_link_button(value):
    """Enable protocol link button when input has value"""
    return not bool(value)


# Validate and sanitize protocol link URL (shared with the publication link of NMA-KIT: tools/utils.py)
def __validate_protocol_link(value):
    from tools.utils import validate_link
    return validate_link(value)


# Save protocol link to STORAGE when OK button is clicked
@callback(
    [
        Output("protocol_link_STORAGE", "data"),
        Output("confirm-protocol-link", "displayed"),
        Output("error-protocol-link", "displayed"),
    ],
    Input("protocol_link_button", "n_clicks"),
    State("protocol-link", "value"),
    prevent_initial_call=True,
)
def save_protocol_link(n_clicks, value):
    """Save protocol link to STORAGE when OK button is clicked, with URL validation"""
    if not n_clicks:
        return dash.no_update, False, False

    sanitized_url, is_valid, error = __validate_protocol_link(value)

    if is_valid:
        return sanitized_url, True, False  # Save and show success
    else:
        return dash.no_update, False, True  # Show error dialog


# ---------- clientside console logger for _STORAGE stores only ----------
# Only enable in debug mode - check environment variable directly
# This avoids circular import issues with app.py
DEBUG_MODE = os.environ.get("DEBUG_MODE", "False").lower() in ("true", "1", "yes")


# Debug function to log all _STORAGE items in localStorage
if DEBUG_MODE:
    from dash import clientside_callback, ClientsideFunction

    # Get all storage IDs from STORAGE list
    storage_ids = [store.id for store in STORAGE if hasattr(store, "id")]

    # Create clientside callback to log localStorage changes
    clientside_callback(
        ClientsideFunction(namespace="clientside", function_name="logStorageChanges"),
        Output("dummy-console-logger", "children"),
        [Input(store_id, "modified_timestamp") for store_id in storage_ids],
        [State(store_id, "data") for store_id in storage_ids],
        prevent_initial_call=False,
    )

    # The actual JavaScript function will be in assets/clientside.js
    # It will console.log all _STORAGE items whenever any of them change


# ---------- the data import in R code (tools/r_import_editor.py): read, not run; the same choices as the cards ----------

@callback(
    Output("import_mode_block", "style"),
    Output("import_r_step", "style"),
    Output("import_cards_wrap", "style"),
    Input("datatable-upload2", "contents"),
    Input("import_input_mode", "value"),
    Input("radio-format", "value"),
    Input("num_outcomes_button", "n_clicks"),
    State("number-outcomes", "value"),
)
def import_mode_view(contents, mode, fmt, n_click, n):
    """Once the file is uploaded and its format and number of outcomes are chosen: the rest of the import step by
    step (the cards) or in R code (the editor instead of the cards)."""
    hide, show = {"display": "none"}, {}
    if not contents or not fmt or not n_click or not n:
        return hide, hide, show
    return show, (show if mode == "r" else hide), (hide if mode == "r" else show)


@callback(
    Output("import_r_code", "value"),
    Output("import_r_msg", "children", allow_duplicate=True),
    Input("import_input_mode", "value"),
    Input("datatable-upload2", "contents"),
    Input("radio-format", "value"),
    Input("num_outcomes_button", "n_clicks"),
    State("datatable-upload2", "filename"),
    State("import_r_code", "value"),
    State({"type": "dataselectors_1", "index": ALL}, "value"),
    State("number-outcomes", "value"),
    State({"type": "outcometype", "index": ALL}, "value"),
    State({"type": "nameoutcomes", "index": ALL}, "value"),
    State({"type": "directionselectors", "index": ALL}, "value"),
    State({"type": "variableselectors", "index": ALL}, "value"),
    State({"type": "robselectors", "index": ALL}, "value"),
    State({"type": "indirselectors", "index": ALL}, "value"),
    State({"type": "outcomeprimary", "index": ALL}, "value"),
    State("import_edit_RUN", "data"),
    State("effect_modifier_checkbox", "value"),
    State("no_effect_modifier", "value"),
    Input("extra_ds_struct_RUN", "data"),   # (a dataset added or removed: the code written again)
    Input({"type": "xfmt", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
    State({"type": "variableselectors", "index": ALL}, "id"),
    State({"type": "outcome_dataset", "index": ALL}, "value"),
    State({"type": "xopt_ds", "index": ALL}, "value"),
    State({"type": "xopt_ds", "index": ALL}, "id"),
    State({"type": "xopt_col", "index": ALL}, "value"),
    State({"type": "xopt_col", "index": ALL}, "id"),
    prevent_initial_call="initial_duplicate",
)
def import_r_fill(mode, contents, fmt, _n_click, filename, code, overall, n, types, names, directions,
                  variables, robs, indirs, league, preset, modifiers=None, no_modifier=None, _struct=None,
                  _xfmts=None, extra=None, var_ids=None, ds_values=None, opt_ds=None, opt_ds_ids=None,
                  opt_cols=None, opt_col_ids=None):
    """The editor (after the format and the number of outcomes): the choices made in the cards written as R (or those
    of the last import, "Import additional data", or a template with the columns guessed from their names); another
    file, format or number of outcomes: written again; the code written is kept otherwise."""
    from tools.r_import_editor import generate, template_settings, card_settings
    from tools.utils import parse_contents
    if mode != "r" or not contents or not fmt or not n:
        raise PreventUpdate
    trig = dash.ctx.triggered_id
    if trig == "import_input_mode" and code:
        raise PreventUpdate   # (the code written: kept)
    try:
        columns = list(parse_contents(contents, filename).columns)
        n = int(n)
    except Exception as e:
        return f"# The file could not be read: {e}", None
    if trig != "radio-format" and types and len(types) == n and all(types):
        st = card_settings(fmt, overall, n, types, names, directions, variables, robs, indirs,
                           modifiers or [], bool(no_modifier), league)
    elif isinstance(preset, dict) and preset.get("format") == fmt and int(preset.get("n") or 0) == n:
        st = preset
    else:
        st = template_settings(columns, fmt, n)
    added = multi_ui.extras(extra)
    if not added:
        return generate(st, columns), None
    # more than one dataset: a block for each dataset, data = dat1, dat2, ... (tools/r_import_editor.generate_multi)
    from tools.r_import_editor import generate_multi
    o1 = list(st.get("overall") or overall or [])
    datasets = [{"id": 1, "filename": filename, "columns": columns, "format": fmt,
                 "studlab": o1[0] if o1 else None,
                 "treats": ([o1[2]] if fmt == "long" else o1[2:4]) if len(o1) > 2 else []}]
    datasets += [{"id": d["id"], "filename": d["filename"], "columns": multi_ui.columns_of(d), "format": d.get("format"),
                  "studlab": (d.get("overall") or [None])[0], "treats": list(d.get("overall") or [])[1:]}
                 for d in added]
    by_outcome = {}
    for v, id_ in zip(variables or [], var_ids or []):
        i, k = (int(x) for x in str(id_["index"]).split("-"))
        by_outcome.setdefault(i, {})[k] = v
    if by_outcome and trig != "radio-format":
        st["variables"] = [[by_outcome.get(i, {}).get(k) for k in sorted(by_outcome.get(i, {}))] for i in range(n)]
    st["datasets"] = list(ds_values or []) if trig != "radio-format" else st.get("datasets")
    _, st["optional"] = multi_ui.optional_info(opt_ds, opt_ds_ids, opt_cols, opt_col_ids, contents, filename, fmt,
                                               overall, extra)
    st["mods_by"] = {1: list(modifiers or []), **{d["id"]: list(d.get("mods") or []) for d in added}}
    return generate_multi(st, datasets), None


@callback(
    Output("import_r_msg", "children", allow_duplicate=True),
    Output("import_r_checked", "data"),
    Input("import_r_submit", "n_clicks"),
    State("import_r_code", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("radio-format", "value"),
    State("number-outcomes", "value"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def import_r_submit(n, code, contents, filename, fmt=None, n_out=None, extra=None):
    """"Submit": the R code read (R parse, not run) into the choices of the import; without an error, the choice of
    the next page appears (Setup analysis or Import existing results)."""
    from tools.r_import_editor import read
    from tools.utils import parse_contents
    if not n or not contents:
        raise PreventUpdate
    try:
        columns = list(parse_contents(contents, filename).columns)
        added = multi_ui.extras(extra)
        if added:   # (more than one dataset: tools/r_import_editor.read_multi)
            from tools.r_import_editor import read_multi
            datasets = [{"id": 1, "filename": filename, "columns": columns, "format": fmt}]
            datasets += [{"id": d["id"], "filename": d["filename"], "columns": multi_ui.columns_of(d),
                          "format": d.get("format")} for d in added]
            settings, errors, notes = read_multi(code or "", datasets, n_out)
        else:
            settings, errors, notes = read(code or "", columns, filename, fmt, n_out)
    except Exception as e:
        settings, errors, notes = None, [f"The code could not be read: {e}"], []
    if errors:
        return html.Div([html.Span("!", className="ui-note-icon nma-warning-icon"),
                         html.Div([html.B("Not submitted, please correct:"),
                                   html.Ul([html.Li(e) for e in errors])], className="sidde-text")],
                        className="ui-note nma-warning-note"), None
    msg = html.Div([html.Span("i", className="ui-note-icon"),
                    html.Div([html.B("Submitted: "), "the data import is the one written in the code. Choose below "
                              "how to continue.",
                              html.Ul([html.Li(x) for x in notes]) if notes else None], className="sidde-text")],
                   className="ui-note")
    return msg, {"code": code, "settings": settings}


@callback(
    Output("import_r_next", "style"),
    Input("import_r_checked", "data"),
    Input("import_r_code", "value"),
)
def import_r_next_shown(checked, code):
    """The choice of the next page: once the code is submitted without an error, until it is changed."""
    ok = isinstance(checked, dict) and checked.get("settings") and checked.get("code") == code
    return {} if ok else {"display": "none"}


@callback(
    Output("import_r_run", "data"),
    Input("import_r_go_analysis", "n_clicks"),
    Input("import_r_go_results", "n_clicks"),
    State("import_r_checked", "data"),
    State("import_r_code", "value"),
    prevent_initial_call=True,
)
def import_r_go(_a, _r, checked, code):
    """Setup analysis or Import existing results: the choices of the code submitted imported as with the cards
    (data_trans)."""
    import time
    trig = dash.ctx.triggered_id
    if (trig not in ("import_r_go_analysis", "import_r_go_results") or not dash.ctx.triggered[0]["value"]
            or not isinstance(checked, dict) or checked.get("code") != code or not checked.get("settings")):
        raise PreventUpdate
    return {"settings": checked["settings"], "to": "results" if trig == "import_r_go_results" else "analysis",
            "ts": time.time()}



@callback(
    Output("setup_download_demodata", "data"),
    Input("setup_demodata", "n_clicks"),
    prevent_initial_call=True,
)
def download_demodata(n_clicks):
    """The demonstration dataset (upload card)"""
    return dcc.send_file("db/psoriasis_long_complete.csv")


register_tutorial("setup", "import")   # the "Watch how" button of the header (tools/tutorial_videos.py)

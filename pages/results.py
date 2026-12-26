import dash_bootstrap_components as dbc
from tools.ui_components import zoom_buttons, graph_config, empty_state, panel_action
from dash import dcc
from dash import html
from dash import Input, Output, State, ALL, callback, ctx, exceptions
from dash import clientside_callback
from dash.exceptions import PreventUpdate
from dash import ctx, no_update
from assets.dropdowns_values import *
from assets.modal_values import (
    modal,
    modal_edges,
    # modal_checks removed - only needed on setup page
    modal_data_table,
    modal_league_table,
    modal_network,
    modal_info,
)
import dash_cytoscape as cyto
from assets.cytoscape_styleesheeet import get_stylesheet
from tools.navbar import Navbar
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial
from assets.Tabs.tabdata import tab_data, raw_data
from tools.utils import get_network_new
import os
import numpy as np
import pandas as pd


from assets.Tabs.tabtransitivity import tab_trstvty

from assets.Tabs.tabforests import tab_forests
from assets.Infos.panelInfo import panel_info_button, panel_info_content, panel_info_modal

from assets.Tabs.tableaguetable import tab_league, tab_league_both
from assets.Tabs.tabfunnel import tab_funnel
from assets.Tabs.tabranking import tab_ranking
from assets.Tabs.tabconsistency import tab_consistency
from assets.alerts import (
    alert_outcome_type,
    alert_data_type,
    R_errors_data,
    R_errors_nma,
    R_errors_pair,
    R_errors_league,
    R_errors_funnel,
    dataupload_error,
)
from assets.COLORS import *
from assets.storage import STORAGE, STORAGE_SCHEMA

# from dash_extensions import Download
from assets.Tabs.saveload_modal_button import saveload_modal
import dash
from tools.r_code import r_code_modal  # "See R code" window
import time
import itertools
import json
from dash import clientside_callback
from dash_extensions.snippets import send_file
from dash_extensions import Download
from tools.utils import *
from tools.functions_modal_SUBMIT_data import (
    __modal_SUBMIT_button_new,
    __data_modal,
    __data_trans,
)
from tools.functions_NMA_runs import (
    __modal_submit_checks_DATACHECKS,
    __modal_submit_checks_NMA_new,
    __modal_submit_checks_PAIRWISE_new,
    __modal_submit_checks_LT_new,
    __modal_submit_checks_FUNNEL_new,
)

# from tools.functions_ranking_plots import __ranking_plot  # TODO: requires sklearn
from tools.functions_funnel_plot import __Tap_funnelplot, __Tap_funnelplot_normal
from tools.functions_nmaforest_plot import __TapNodeData_fig, __TapNodeData_fig_bidim
from tools.functions_pairwise_plots import __update_forest_pairwise
from tools.functions_boxplots import __update_boxplot, __update_scatter
from tools.functions_project_setup import (
    __update_options,
    __second_options,
    __effect_modifier_options,
    __selectbox1_options,
    __outcomes_type,
    __variable_selection,
    __primaryout_selection,
)
from tools.functions_netsplit import __netsplit
from tools.functions_build_league_data_table import (
    __update_output_new,
    __update_output_bothout,
)
from tools.functions_generate_stylesheet import __generate_stylesheet
from tools.functions_export import (
    __generate_xlsx_netsplit,
    __generate_xlsx_league,
    __generate_csv_consistency,
)
from tools.functions_show_forest_plot import __show_forest_plot
# from tools.functions_skt_boxplot import __show_boxplot
# from tools.functions_skt_others import __generate_skt_stylesheet, __generate_skt_stylesheet2
# --------------------------------------------------------------------------------------------------------------------#

dash.register_page(__name__, path="/results")

# Load extra layouts
cyto.load_extra_layouts()
GRAPH_INTERVAL = os.environ.get("GRAPH_INTERVAL", 5000)
# OPTIONS_results - All plot types are enabled
# Matches NMAstudio-app-main layout structure
OPTIONS_results = [
    {"label": "Data & transitivity", "value": 0},
    {"label": "Forest plots", "value": 1},
    {"label": "League tables", "value": 2},
    {"label": "Ranking", "value": 3},
    {"label": "Consistency & reporting bias", "value": 4},
]


# labelled action button, shared with the NMA-KIT page
__panel_action = panel_action

layout = html.Div(
    id="result_page",
    className="app__container nma-modern nma-results",
    children=[
        # STORAGE moved to app.py global layout for proper localStorage persistence
        # Hidden location component for redirects when results are reset
        dcc.Location(id="results_page_location", refresh=True),
        # Placeholder shown when results are not ready
        html.Div(
            id="results_not_ready_placeholder",
            className="nma-modern ui-empty-page",
            style={"display": "none"},
            children=empty_state(
                "Results",
                "No results to show yet",
                "This page shows the network meta-analysis results: network graph, forest plots, league tables, ranking, consistency and funnel plots. They appear once an analysis has been run.",
                steps=[
                    "Go to Setup and upload your dataset (a demonstration dataset can be downloaded there).",
                    "Complete the setup steps and click Run analysis.",
                    "When the analysis has finished, come back to this page.",
                ],
            ),
        ),
        # Error alerts
        html.Div(dataupload_error, style={"vertical-align": "top"}),
        html.Div(R_errors_data, style={"vertical-align": "top"}),
        html.Div(R_errors_nma, style={"vertical-align": "top"}),
        html.Div(R_errors_pair, style={"vertical-align": "top"}),
        html.Div(R_errors_league, style={"vertical-align": "top"}),
        html.Div(R_errors_funnel, style={"vertical-align": "top"}),
        # Project title, protocol link, warnings and results selector:
        # shown only when results are available (toggled with main_page)
        html.Div(
            id="results_header_block",
            style={"display": "none"},
            children=[
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span("Results", className="ui-eyebrow"),
                                html.H2("Title not provided", id="link_title", className="ui-heading"),
                                html.P(
                                    [
                                        html.Span("Protocol: ", className="results-protocol-label"),
                                        # html.A so the link can be switched off (no href) when no protocol is given
                                        html.A(
                                            children="Not provided",
                                            target="_blank",
                                            id="show_protocol_link",
                                            className="results-protocol-link",
                                        ),
                                    ],
                                    className="ui-intro",
                                ),
                            ],
                            className="ui-hero-text",
                        ),
                        # Save / Load project (assets/Tabs/saveload_modal_button.py), as on the Setup page; and the
                        # analysis page, to run a new analysis of the imported dataset (pages/setup_analysis.py)
                        html.Div([
                            # a full page load (as the header links): after an in-page switch from Results, Dash did
                            # not start the analysis steps when the analysis window opened
                            # back to the import with the dataset and choices filled in (pages/setup.py restore_import)
                            tutorial_button("results", "results"),   # the tutorial video (tools/tutorial_videos.py)
                            html.A("Update data import", href="/setup?edit=1",
                                   className="ui-button-secondary results-analysis-link",
                                   title="Add outcomes, variables, effect modifiers or datasets, replace a file or "
                                         "correct the data, with every choice of the import filled in"),
                            saveload_modal,
                        ], className="ui-hero-actions"),
                    ],
                    className="ui-hero ui-hero-compact results-hero",
                ),
                tutorial_modal("results", "results"),
                # ---------- choose results + download options (own card) ----------
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Label(
                                                    "Choose which results to see",
                                                    htmlFor="result_selected",
                                                    className="results-choose-title",
                                                ),
                                                html.Span(
                                                    "The boxes below show the section you pick here.",
                                                    className="results-choose-hint",
                                                ),
                                            ]
                                        ),
                                    ],
                                    className="results-choose-heading",
                                ),
                                dcc.Dropdown(
                                    placeholder="Select results...",
                                    options=OPTIONS_results,
                                    value=0,
                                    clearable=False,
                                    searchable=False,
                                    id="result_selected",
                                    className="ui-dropdown results-select",
                                ),
                                # the outcome of all the results shown (the two-outcome results also choose a second outcome
                                # in their own boxes)
                                html.Div(
                                    [
                                        html.Label("Outcome", htmlFor="_outcome_select",
                                                   className="results-outcome-label"),
                                        dcc.Dropdown(
                                            id="_outcome_select",
                                            searchable=False,
                                            placeholder="...",
                                            clearable=False,
                                            value=0,
                                            className="ui-dropdown results-outcome-select",
                                        ),
                                    ],
                                    className="results-outcome-field",
                                ),
                                # a new analysis of the imported dataset (pages/setup_analysis.py); here rather than in
                                # the title box, to leave room for the title. A full page load (as the header links):
                                # after an in-page switch from Results, Dash did not start the analysis steps
                                html.A("Setup new analysis", href="/setup-analysis?new=1",
                                       className="ui-button-secondary results-analysis-link results-new-analysis",
                                       title="Run a new analysis of the imported dataset (no need to import it again)"),
                            ],
                            className="results-choose",
                        ),
                        html.Div(
                            [
                                html.Span("Downloads", className="results-downloads-title"),
                                        html.Div(
                                            [
                                                html.Span("File types", className="results-select-label"),
                                                html.Label(
                                                    [
                                                        html.Span("Figures", className="results-format-label"),
                                                        dcc.Dropdown(
                                                            id="download-figure-format",
                                                            options=[
                                                                {"label": "PNG", "value": "png"},
                                                                {"label": "SVG", "value": "svg"},
                                                                {"label": "JPEG", "value": "jpeg"},
                                                            ],
                                                            value="png",
                                                            clearable=False,
                                                            searchable=False,
                                                            persistence=True,
                                                            persistence_type="local",
                                                            className="ui-dropdown results-format-select",
                                                        ),
                                                    ],
                                                    className="results-format-field",
                                                ),
                                                html.Label(
                                                    [
                                                        html.Span("Tables", className="results-format-label"),
                                                        dcc.Dropdown(
                                                            id="download-table-format",
                                                            options=[
                                                                {"label": "CSV", "value": "csv"},
                                                                {"label": "Excel", "value": "xlsx"},
                                                            ],
                                                            value="csv",
                                                            clearable=False,
                                                            searchable=False,
                                                            persistence=True,
                                                            persistence_type="local",
                                                            className="ui-dropdown results-format-select",
                                                        ),
                                                    ],
                                                    className="results-format-field",
                                                ),
                                            ],
                                            className="results-format-row",
                                            title="File types used by all Download buttons on this page",
                                        ),
                                        html.Button(
                                            "See R code",
                                            id="statsettings",
                                            className="ui-button-secondary",
                                            title="See the exact R code that was run for this analysis",
                                        ),
                                        r_code_modal(),  # tools/r_code.py
                            ],
                            className="results-downloads",
                        ),
                    ],
                    className="ui-card results-controls",
                ),
                dbc.Row(id="warning_message", className="results-warning"),
                # no potential effect modifiers chosen in Setup: transitivity cannot be evaluated
                html.Div(id="results_em_warning"),
                # node-splitting by SIDDE running in the background (tools/sidde_jobs.py)
                html.Div(id="sidde_status_results", className="sidde-status-list"),
            ],
        ),
        # output target for the clientside network refit callback (see below)
        dcc.Store(id="network_refit_RUN", storage_type="memory"),
        # one info window shared by the three boxes (see open_panel_info below)
        panel_info_modal,
        html.Div(
            id="main_page",
            ### LEFT HALF OF THE PAGE
            children=[
                html.Div(  # NMA Graph
                    [
                        panel_info_button("network"),
                        # ---- network toolbar ----
                        # pop-up windows opened from this panel (not visible in the toolbar itself)
                        html.Div(
                            [modal, modal_edges, modal_data_table,
                             html.Div(modal_league_table, id="modal_league_div"), modal_network],
                            className="network-toolbar-modals",
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        Dropdown_graphlayout,
                                        html.Button(
                                            [
                                                html.Span(
                                                    [html.I(), html.I(), html.I()],
                                                    className="results-summary-icon",
                                                ),
                                                "Network summary",
                                            ],
                                            id="info_icon",
                                            n_clicks=0,
                                            className="ui-button results-summary-button",
                                            title="Numbers of participants, studies, interventions and comparisons",
                                        ),
                                        modal_info,
                                    ],
                                    className="network-toolbar-group",
                                ),
                                html.Div(
                                    [
                                        __panel_action("/assets/icons/expand.png", "Expand window", "network-expand"),
                                        dbc.Tooltip(
                                                "Show the network graph across the full width", placement="top", target="network-expand"),
                                        __panel_action("/assets/icons/zoomout.png", "Reduce window", "network-zoomout"),
                                        dbc.Tooltip(
                                                "Back to the normal size of the network graph", placement="top", target="network-zoomout"),
                                        __panel_action("/assets/icons/download.png", "Download", "btn-get-png"),
                                        dbc.Tooltip(
                                                "Download the network graph (file type: Download as → Figures)", placement="top", target="btn-get-png"),
                                        zoom_buttons("#cytoscape"),
                                        html.Button(
                                            [html.Span("↺", className="network-reset-icon"), "Reset graph"],
                                            id="network-reset",
                                            n_clicks=0,
                                            className="ui-button-secondary network-reset-button",
                                            title="Back to the default network graph",
                                        ),
                                    ],
                                    className="network-toolbar-icons",
                                ),
                            ],
                            className="network-toolbar",
                        ),
                        html.Div(
                            [
                                html.Label(
                                    [
                                        html.Span("Font size", className="network-field-label"),
                                        dcc.Input(
                                            id="label_size_input",
                                            type="text",
                                            name="Font size",
                                            placeholder="e.g. 30px",
                                            className="network-field-input",

                                        ),
                                    ],
                                    className="network-field",
                                ),
                                html.Label(
                                    [
                                        html.Span("Node & edge size", className="network-field-label"),
                                        # overall scale of nodes and edges (applied in the stylesheet)
                                        dcc.Dropdown(
                                            id="size_scale_input",
                                            options=[{"label": f"{p}%", "value": p / 100} for p in (50, 60, 70, 80, 90, 100, 125, 150, 200)],
                                            value=1,
                                            clearable=False,
                                            searchable=False,
                                            className="ui-dropdown network-scale-select",
                                        ),
                                    ],
                                    className="network-field",
                                ),
                                html.Label(
                                    [
                                        html.Span("Search an intervention", className="network-field-label"),
                                        dcc.Input(
                                            id="treat_name_input",
                                            type="text",
                                            name="Search an intervention",
                                            placeholder="e.g. PBO",
                                            className="network-field-input",
                                        ),
                                    ],
                                    className="network-field",
                                ),
                            ],
                            className="network-toolbar-fields",
                        ),
                        html.P(
                            [
                                html.Span("Tip", className="results-network-hint-tag"),
                                "Hold ",
                                html.Kbd("Shift"),
                                " and click to select multiple network nodes/edges, and click anywhere in the white space of the graph frame to deselect all nodes/edges",
                            ],
                            className="results-network-hint",
                        ),
                        cyto.Cytoscape(
                            id="cytoscape",
                            responsive=False,
                            autoRefreshLayout=True,
                            minZoom=0.2, maxZoom=3,  # room to zoom both ways (wheel step: assets/results_network.js)

                            elements=[],
                            style={
                                "height": "50vh",   # as style_neplot (toggle_expand_views)
                                "width": "100%",
                                "margin-top": "10px",
                                "z-index": "999",
                                # 'max-width': 'calc(52vw)',
                            },
                            layout={"name": "grid", "animate": False, "fit": True},
                            stylesheet=get_stylesheet(),
                        ),
                        # info on the clicked edge/node (e.g. "GUSEL vs SECU: 1 study")
                        html.Div(id="cytoscape-mouseTapEdgeData-output", className="results-network-selection"),
                        # legend for "Grouping by class" (filled by update_class_legend)
                        html.Div(id="network-class-legend", className="results-class-legend",
                                 style={"display": "none"}),
                    ],
                    className="one-half column",
                    id="one-half-1",
                ),
                ### RIGHT HALF OF THE PAGE
                html.Div(
                    id="one-half-2",
                    className="one-half-2 column",
                    children=[
                        panel_info_button("upper"),
                        html.Div(  # Information box
                            [
                                html.Div(
                                    dbc.Col(
                                        [
                                            __panel_action("/assets/icons/expand.png", "Expand window", "data-expand", style={"display": "inline-block"}),
                                            dbc.Tooltip(
                                                "Show this box across the full width",
                                                style={
                                                    "color": "black",
                                                    "font-size": 9,
                                                    "margin-left": "10px",
                                                    "letter-spacing": "0.3rem",
                                                },
                                                placement="right",
                                                target="data-expand",
                                            ),
                                            __panel_action("/assets/icons/zoomout.png", "Reduce window", "data-zoomout", style={"display": "none"}),
                                            __panel_action("/assets/icons/download.png", "Download", "upper-download"),
                                            zoom_buttons("box"),  # shown when the box shows a graph
                                            # league tables: upload the CINeMA report (CINeMA page), next to Download
                                            dcc.Link(
                                                html.Span([html.Span("↑", className="panel-action-glyph"),
                                                           html.Span("Provide CINeMA ratings")], className="panel-action-inner"),
                                                href="/cinema", id="league-cinema-upload", className="panel-action panel-action-upload",
                                                style={"display": "none"},  # shown for the league tables (show_league_cinema_upload)
                                            ),
                                            dbc.Tooltip(
                                                "Download what this box shows: graphs as images, tables as files",
                                                placement="top", target="upper-download"),
                                            dbc.Tooltip(
                                                "Back to the normal size of this box",
                                                style={
                                                    "color": "black",
                                                    "font-size": 9,
                                                    "margin-left": "10px",
                                                    "letter-spacing": "0.3rem",
                                                },
                                                placement="right",
                                                target="data-zoomout",
                                            ),
                                        ],
                                        style={"display": "inline-block"},
                                    ),
                                ),
                            ],
                            className="info__container",
                        ),
                        # (the outcome is chosen in the "Choose which results to see" box above, for every section;
                        # the second outcome of the two-outcome results is chosen in their own boxes)
                        html.Div(
                            id="all-control-tabs",
                            style={"background-color": "white"},
                            children=[
                                dcc.Tabs(
                                    id="results_tabs",
                                    persistence=True,
                                    children=[
                                        dcc.Tab(
                                            id="data_tab",
                                            value="data_tab",
                                            style={
                                                "color": "grey",
                                                "width": "auto",
                                                "display": "none",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "font-size": "large",
                                                "width": "auto",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Data",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[
                                                    dcc.Tabs(
                                                        id="",
                                                        value="new_data",
                                                        vertical=False,
                                                        persistence=True,
                                                        children=[
                                                            dcc.Tab(
                                                                label="Converted Data",
                                                                id="new_data",
                                                                value="new_data",
                                                                className="control-tab",
                                                                children=[tab_data()],
                                                                style={
                                                                    "height": "30%",
                                                                    "display": "flex",
                                                                    "justify-content": "center",
                                                                    "align-items": "center",
                                                                    "font-size": "medium",
                                                                    "color": "black",
                                                                    "padding": "0",
                                                                },
                                                                selected_style={
                                                                    "height": "30%",
                                                                    "display": "flex",
                                                                    "justify-content": "center",
                                                                    "align-items": "center",
                                                                    "background-color": "#f5c198",
                                                                    "font-size": "medium",
                                                                    "padding": "0",
                                                                },
                                                            ),
                                                            dcc.Tab(
                                                                label="Imported Data",
                                                                id="raw_data",
                                                                value="raw_data",
                                                                className="control-tab",
                                                                children=[raw_data()],
                                                                style={
                                                                    "height": "30%",
                                                                    "display": "flex",
                                                                    "justify-content": "center",
                                                                    "align-items": "center",
                                                                    "font-size": "medium",
                                                                    "color": "black",
                                                                    "padding": "0",
                                                                },
                                                                selected_style={
                                                                    "height": "30%",
                                                                    "display": "flex",
                                                                    "justify-content": "center",
                                                                    "align-items": "center",
                                                                    "background-color": "#f5c198",
                                                                    "font-size": "medium",
                                                                    "padding": "0",
                                                                },
                                                            ),
                                                        ],
                                                    )
                                                ],
                                                style={
                                                    "overflowX": "auto",
                                                    "overflowY": "auto",
                                                    "height": "99%",
                                                },
                                            ),
                                        ),
                                        # Forest plots tab
                                        dcc.Tab(
                                            id="forest_tab",
                                            value="forest_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Forest plots of network estimates",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_forests],
                                                style={
                                                    "overflowX": "auto",
                                                    "overflowY": "auto",
                                                    "height": "99%",
                                                },
                                            ),
                                        ),
                                        dcc.Tab(
                                            id="league_tab",
                                            value="league_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="League Table with network and direct estimates (one outcome)",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_league],
                                                style={
                                                    "overflowX": "unset",
                                                    "overflowY": "unset",
                                                    "height": "99%",
                                                },
                                            ),
                                        ),
                                        # Consistency tab
                                        dcc.Tab(
                                            id="consis_tab",
                                            value="consis_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "width": "auto",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "font-size": "large",
                                                "width": "auto",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Consistency evaluation",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_consistency()],
                                                style={
                                                    "overflowX": "auto",
                                                    "overflowY": "auto",
                                                    "height": "99%",
                                                },
                                            ),
                                        ),
                                        # Ranking tab
                                        dcc.Tab(
                                            id="ranking_tab",
                                            value="ranking_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Ranking plots",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_ranking],
                                            ),
                                        ),
                                    ],
                                    colors={
                                        "border": "grey",
                                        "primary": "grey",
                                        "background": "white",
                                    },
                                )  # change border to CLR_BCKGRND to remove tabs borders
                            ],
                        ),
                    ],
                ),
                html.Br(),
                html.Div(
                    id="one-half-3",
                    className="one-half-3 column",
                    children=[
                        panel_info_button("lower"),
                        html.Div(
                            id="all-control-tabs2",
                            style={"background-color": "white"},
                            children=[
                                dbc.Col(
                                    [
                                        __panel_action("/assets/icons/expand.png", "Expand window", "data-expand1", style={"display": "inline-block"}),
                                        dbc.Tooltip(
                                                "Show this box across the full width",
                                            style={
                                                "color": "black",
                                                "font-size": 9,
                                                "margin-left": "10px",
                                                "letter-spacing": "0.3rem",
                                            },
                                            placement="right",
                                            target="data-expand1",
                                        ),
                                        __panel_action("/assets/icons/zoomout.png", "Reduce window", "data-zoomout1", style={"display": "none"}),
                                        __panel_action("/assets/icons/download.png", "Download", "lower-download"),
                                        zoom_buttons("box"),  # shown when the box shows a graph
                                        # league table of two outcomes: upload the CINeMA reports (CINeMA page)
                                        dcc.Link(
                                                html.Span([html.Span("↑", className="panel-action-glyph"),
                                                           html.Span("Provide CINeMA ratings")], className="panel-action-inner"),
                                                href="/cinema", id="league-cinema-upload-both", className="panel-action panel-action-upload",
                                                style={"display": "none"},  # shown for the league tables (show_league_cinema_upload)
                                            ),
                                        dbc.Tooltip(
                                            "Download what this box shows: graphs as images, tables as files",
                                            placement="top", target="lower-download"),
                                        dbc.Tooltip(
                                                "Make this box smaller, next to the network graph",
                                            style={
                                                "color": "black",
                                                "font-size": 9,
                                                "margin-left": "10px",
                                                "letter-spacing": "0.3rem",
                                            },
                                            placement="right",
                                            target="data-zoomout1",
                                        ),
                                    ],
                                    style={"display": "inline-block"},
                                ),
                                dcc.Tabs(
                                    id="results_tabs2",
                                    persistence=True,
                                    children=[
                                        dcc.Tab(
                                            label="Forest plots for direct estimates",
                                            id="tab2",
                                            value="tab2",
                                            className="control-tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "width": "auto",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "font-size": "large",
                                                "width": "auto",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            children=[
                                                html.Div(
                                                    [
                                                        dbc.Row(
                                                            [
                                                                dbc.Col(
                                                                    html.P(
                                                                        id="tapEdgeData-info",
                                                                        style={
                                                                            "margin-top": "0.8%",
                                                                        },
                                                                        className="box__title",
                                                                    ),
                                                                    style={
                                                                        "display": "inline-block"
                                                                    },
                                                                ),
                                                                html.Br(),
                                                            ],
                                                            className="tab_row_all",
                                                            style={
                                                                "display": "flex",
                                                                "justify-content": "center",
                                                            },
                                                        )
                                                    ],
                                                    style={"height": "35px"},
                                                ),
                                                dcc.Loading(
                                                    html.Div(
                                                        [
                                                            dcc.Graph(
                                                                id="tapEdgeData-fig-pairwise",
                                                                style={
                                                                    "height": "99%",
                                                                    # 'max-height': 'calc(52vw)',
                                                                    "width": "99%",
                                                                    # 'margin-top': '-2.5%',
                                                                    # 'max-width': 'calc(52vw)'
                                                                },
                                                                config=graph_config("pairwise_forest_plot", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': True, 'colorbarPosition': False, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True}),
                                                            )
                                                        ],
                                                        style={
                                                            "height": "450px",
                                                            "overflow": "scroll",
                                                        },
                                                    )
                                                ),
                                            ],
                                        ),
                                        # TO UNCOMMENT
                                        dcc.Tab(
                                            id="league_tab_both",
                                            value="league_tab_both",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="League Tables for two outcomes (network estimates only)",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_league_both],
                                                style={
                                                    "overflowX": "unset",
                                                    "overflowY": "unset",
                                                    "height": "99%",
                                                },
                                            ),
                                        ),
                                        dcc.Tab(
                                            id="trans_tab",
                                            value="trans_tab",
                                            style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Transitivity assessment",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_trstvty],
                                            ),
                                        ),
                                        # Funnel tab
                                        dcc.Tab(
                                            id="funnel_tab",
                                            value="funnel_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "width": "auto",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "font-size": "large",
                                                "width": "auto",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Funnel plots",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[tab_funnel],
                                            ),
                                        ),
                                        # Rankograms (Ranking section): probability of each rank, netmeta::rankogram
                                        dcc.Tab(
                                            id="rankogram_tab",
                                            value="rankogram_tab",
                                            style={
                                                "color": "grey",
                                                "display": "none",
                                                "width": "auto",
                                                "justify-content": "center",
                                                "align-items": "center",
                                            },
                                            selected_style={
                                                "color": "grey",
                                                "display": "flex",
                                                "justify-content": "center",
                                                "font-size": "large",
                                                "width": "auto",
                                                "background-color": "#f5c198",
                                                "align-items": "center",
                                            },
                                            label="Rankograms",
                                            children=html.Div(
                                                className="control-tab",
                                                children=[
                                                    dcc.Loading(dcc.Graph(
                                                        id="rankogram-fig",
                                                        style={"width": "100%"},
                                                        config=graph_config("rankograms"),
                                                    ), type="circle", color="#1f8a8a"),
                                                ],
                                            ),
                                        ),
                                    ],
                                    colors={
                                        "border": "grey",
                                        "primary": "grey",
                                        "background": "#e8eaeb",
                                    },
                                ),  # change border to CLR_BCKGRND to remove tabs borders
                            ],
                        ),
                    ],
                ),
            ],
        ),
    ],
)


### -------------------------- PAGE VISIBILITY CONTROL  ------------------------------- ###


@callback(
    [
        Output("results_not_ready_placeholder", "style"),
        Output("main_page", "style"),
        Output("results_header_block", "style"),
    ],
    Input("results_ready_STORAGE", "data"),
    prevent_initial_call=False,
)
def toggle_results_page_visibility(results_ready):
    """
    Show/hide the results page content based on results_ready_STORAGE.
    When results are not ready, show placeholder message.
    When results are ready, show the actual results page content.
    """
    if results_ready:
        # Results are ready - hide placeholder, show main page and its header rows
        return {"display": "none"}, {"display": "block"}, {"display": "block"}
    else:
        # Results not ready - show only the placeholder message
        return {"display": "block"}, {"display": "none"}, {"display": "none"}


# (Removed: redirect_on_reset used to redirect to /setup when no results were available.
#  The page now shows an explanatory message instead - see the not-ready placeholder.)


### -------------------------- PROTOCOL LINK AND PROJECT TITLE  ------------------------------- ###


@callback(
    [
        Output("show_protocol_link", "href"),
        Output("show_protocol_link", "children"),
    ],
    Input("protocol_link_STORAGE", "data"),
    prevent_initial_call=False,
)
def update_protocol_link_display(protocol_link):
    """
    Update protocol link display from STORAGE.
    Shows the link URL as both href and display text.
    """
    if protocol_link and isinstance(protocol_link, str) and protocol_link.strip():
        link = protocol_link.strip()
        # Truncate display text if too long
        display_text = link if len(link) <= 60 else link[:57] + "..."
        return link, display_text
    # no protocol: plain text, not a link
    return None, "Not provided"


@callback(
    Output("link_title", "children"),
    Input("project_title_STORAGE", "data"),
    prevent_initial_call=False,
)
def update_project_title_display(project_title):
    """
    Update project title in the results page header.
    Shows the project title or "Not provided" if not set.
    """
    if project_title and isinstance(project_title, str) and project_title.strip():
        return project_title.strip()
    return "Title not provided"


### -------------------------- ALL CYTOSCAPE CALLBACKS  ------------------------------- ###


@callback(
    Output("_outcome_select", "options"),
    [
        Input("number_outcomes_STORAGE", "data"),
        Input("outcome_names_STORAGE", "data"),
    ],
    prevent_initial_call=False,
)
def update_outcome_options(stored_num, stored_names):
    """Update outcome selector dropdowns with outcome names from STORAGE."""
    print(
        f"[DEBUG] update_outcome_options: stored_num={stored_num}, stored_names={stored_names}"
    )

    # If no data in storage, return empty options
    if not stored_num or stored_num == 0:
        print(f"[DEBUG] update_outcome_options: No data in storage, returning empty []")
        return []

    # Convert stored_num to integer
    if isinstance(stored_num, int):
        number_outcomes = stored_num
    else:
        try:
            number_outcomes = int(stored_num)
        except (ValueError, TypeError):
            print(
                f"[DEBUG] update_outcome_options: Invalid stored_num format, returning empty []"
            )
            return []

    # Use stored names or generate default names
    if (
        not stored_names
        or not isinstance(stored_names, list)
        or len(stored_names) < number_outcomes
    ):
        # Generate default names: "outcome 1", "outcome 2", etc.
        outcome_names_list = [f"outcome {i + 1}" for i in range(number_outcomes)]
        print(
            f"[DEBUG] update_outcome_options: Using default names: {outcome_names_list}"
        )
    else:
        outcome_names_list = stored_names[:number_outcomes]

    options_var = [
        {"label": outcome_names_list[i], "value": i} for i in range(number_outcomes)
    ]

    print(f"[DEBUG] update_outcome_options: Returning options={options_var}")
    return options_var


@callback(
    Output("biforest_outcome_select2", "options"),
    Output("biforest_outcome_select2", "value"),
    Output("ranking_outcome_select2", "options"),
    Output("ranking_outcome_select2", "value"),
    [
        Input("number_outcomes_STORAGE", "data"),
        Input("outcome_names_STORAGE", "data"),
    ],
)
def update_outcome2_selectors(stored_num, stored_names):
    """Update outcome 2 selector dropdowns (biforest and ranking) with outcome names from STORAGE."""
    print(
        f"[DEBUG] update_outcome2_selectors: stored_num={stored_num}, stored_names={stored_names}"
    )

    # If no data in storage, return empty options
    if not stored_num or stored_num == 0:
        print(
            f"[DEBUG] update_outcome2_selectors: No data in storage, returning empty []"
        )
        return [], None, [], None

    # Use stored number of outcomes
    if isinstance(stored_num, int):
        number_outcomes = stored_num
    else:
        try:
            number_outcomes = int(stored_num)
        except (ValueError, TypeError):
            print(
                f"[DEBUG] update_outcome2_selectors: Invalid stored_num format, returning empty []"
            )
            return [], None, [], None

    # Get outcome names
    if not stored_names or not isinstance(stored_names, list):
        outcome_names_list = [f"Outcome {i + 1}" for i in range(number_outcomes)]
    else:
        # stored_names is a list, use it directly
        if len(stored_names) >= number_outcomes:
            outcome_names_list = stored_names[:number_outcomes]
        else:
            # Fallback if not enough names
            outcome_names_list = [f"Outcome {i + 1}" for i in range(number_outcomes)]

    # Create dropdown options
    options_var = [
        {"label": outcome_names_list[i], "value": i} for i in range(number_outcomes)
    ]

    # Set default value to 1 if there are at least 2 outcomes, otherwise 0
    default_value = 1 if number_outcomes >= 2 else 0

    print(
        f"[DEBUG] update_outcome2_selectors: Returning options={options_var}, value={default_value}"
    )
    return options_var, default_value, options_var, default_value


### --- update graph layout with dropdown: graph layout --- ###
@callback(
    [Output("cytoscape", "layout"), Output("modal-cytoscape", "layout")],
    [
        Input("graph-layout-dropdown", "children"),
    ],
    prevent_initial_call=False,
)
def update_cytoscape_layout(layout):
    ctx = dash.callback_context
    if layout:
        return {"name": layout.lower(), "fit": True}, {
            "name": layout.lower(),
            "fit": True,
        }

    return {"name": "circle", "fit": True}, {"name": "circle", "fit": True}


### ----- update graph layout on node click ------ ###
@callback(
    [
        Output("cytoscape", "stylesheet"),
        Output("modal-cytoscape", "stylesheet"),
    ],
    [
        Input("cytoscape", "tapNode"),
        Input("cytoscape", "selectedNodeData"),
        Input("cytoscape", "elements"),
        Input("cytoscape", "selectedEdgeData"),
        Input("dd_nclr", "children"),
        Input("dd_eclr", "children"),
        Input("node_color_input", "value"),
        Input("edge_color_input", "value"),
        Input("label_size_input", "value"),
        Input("treat_name_input", "value"),
        Input("dd_nds", "children"),
        Input("dd_egs", "children"),
        Input("size_scale_input", "value"),
    ],
    prevent_initial_call=True,
    suppress_callback_exceptions=True,
)
def generate_stylesheet(
    node,
    slct_nodesdata,
    elements,
    slct_edgedata,
    dd_nclr,
    dd_eclr,
    custom_nd_clr,
    custom_edg_clr,
    label_size,
    treat_name,
    dd_nds,
    dd_egs,
    size_scale,
):
    stylesheet, stylesheet_modal, _ = __generate_stylesheet(
        node,
        slct_nodesdata,
        elements,
        slct_edgedata,
        dd_nclr,
        dd_eclr,
        custom_nd_clr,
        custom_edg_clr,
        label_size,
        treat_name,
        dd_nds,
        dd_egs,
        None,  # dwld_button - not used anymore
        None,  # dwld_button2 - not used anymore
        False,  # net_download_activation - not used anymore
        size_scale=size_scale,
    )
    return stylesheet, stylesheet_modal


### ----- save network plot (format: "Download as" > Figures) ------ ###
# with the legend of the class colours when the nodes are coloured by class (assets/graph_download.js);
# otherwise the plain download of dash-cytoscape (white background)
clientside_callback(
    """
    function(nMain, nModal, figureFormat) {
        var trig = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || '';
        var nu = window.dash_clientside.no_update;
        if (!trig || !(trig.indexOf('btn-get-png-modal') === 0 ? nModal : nMain)) { return [nu, nu]; }
        var modal = trig.indexOf('btn-get-png-modal') === 0;
        var graph = modal ? 'modal-cytoscape' : 'cytoscape';
        if (window.nmaDownloadNetworkWithLegend &&
            window.nmaDownloadNetworkWithLegend(graph, 'network-class-legend', figureFormat, 'network')) {
            return [nu, nu];
        }
        var fmt = {svg: 'svg', jpeg: 'jpg'}[figureFormat] || 'png';
        var image = {type: fmt, action: 'download', options: {scale: 3, bg: '#ffffff'}, filename: 'network'};
        // only the visible graph (main page or expanded window) downloads
        return modal ? [nu, image] : [image, nu];
    }
    """,
    [Output("cytoscape", "generateImage"), Output("modal-cytoscape", "generateImage")],
    [Input("btn-get-png", "n_clicks"), Input("btn-get-png-modal", "n_clicks")],
    State("download-figure-format", "value"),
    prevent_initial_call=True,
)


# ## ----- Update layout with slider ------ ###


@callback(
    [
        Output("cytoscape", "elements"),
        Output("modal-cytoscape", "elements"),
    ],
    [
        Input("net_data_STORAGE", "data"),
        Input("slider-year", "value"),
        Input("_outcome_select", "value"),
        # Reset button removed from results page
        #    Input('node_size_input', 'value'),
    ],
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=False,  # Must run on initial load to show network graph
)
def update_layout_year_slider(net_data, slider_year, out_fun, settings=None):
    # Guard: Don't execute if data is not ready
    if not net_data or slider_year is None:
        return no_update, no_update

    YEARS_DEFAULT = np.array(
        [
            1963,
            1990,
            1997,
            2001,
            2003,
            2004,
            2005,
            2006,
            2007,
            2008,
            2010,
            2011,
            2012,
            2013,
            2014,
            2015,
            2016,
            2017,
            2018,
            2019,
            2020,
            2021,
        ]
    )
    # Handle both dict format (from demo) and list format (from upload)
    from tools.utils import get_net_data_json

    net_data_json = get_net_data_json(net_data)

    try:
        net_datajs = pd.read_json(net_data_json, orient="split")
    except:
        net_datajs = pd.read_json(net_data_json, orient="split", encoding="utf-8")

    outcome = out_fun
    if outcome:
        try:
            outcome = int(outcome)
        except (ValueError, TypeError):
            outcome = 0
        # Clamp outcome to valid range based on available TE columns
        max_outcome = 0
        for col in net_datajs.columns:
            if col.startswith("TE") and col[2:].isdigit():
                max_outcome = max(max_outcome, int(col[2:]) - 1)
        outcome = min(outcome, max_outcome)

        net_data_df = pd.read_json(net_data_json, orient="split")
        # Only filter by year if year column exists and has valid (non-NaN) values
        if "year" in net_data_df.columns and not net_data_df.year.isna().all():
            net_datajs2 = net_data_df[
                (net_data_df.year.isna()) | (net_data_df.year <= slider_year)
            ]
        else:
            net_datajs2 = net_data_df
        elements = get_network_new(df=net_datajs2, i=outcome, opts=_graph_options(settings, net_data_df, outcome))
    else:
        # Only filter by year if year column exists and has valid (non-NaN) values
        if "year" in net_datajs.columns and not net_datajs.year.isna().all():
            net_datajs = net_datajs[
                (net_datajs.year.isna()) | (net_datajs.year <= slider_year)
            ]
        elements = get_network_new(df=net_datajs, i=0, opts=_graph_options(settings, net_datajs, 0))

    return elements, elements


def _graph_options(settings, net_df, k):
    from tools.utils import graph_options
    return graph_options(settings, net_df, k)


### ---------------------------------- FOREST PLOTS CALLBACKS ---------------------------------- ###


### ----- update node info on NMA forest plot  ------ ###
@callback(
    Output("tapNodeData-info", "children"), [Input("cytoscape", "selectedNodeData")]
)
def TapNodeData_info(data):
    if data:
        return "Reference treatment: ", data[0]["label"], (" (not analysed)" if data[0].get("not_analysed") else "")
    # nothing selected: the forest plot itself shows what to do
    return ""


### ----- update node info on bidim forest plot  ------ ###
@callback(
    Output("tapNodeData-info-bidim", "children"),
    [Input("cytoscape", "selectedNodeData")],
    # prevent_initial_call=True
)
def TapNodeData_info_bidim(data):
    if data:
        return "Reference treatment selected: ", data[0]["label"]
    # nothing selected: the forest plot itself shows what to do
    return ""


### ----- update edge information on pairwise plot ------ ###
# @callback(Output('tapEdgeData-info', 'children'),
# Input('cytoscape', 'selectedEdgeData'))
# def TapEdgeData_info(data):
# if data:
# return 'Selected comparison: ', f"{data[0]['source'].upper()} vs {data[0]['target'].upper()}"
# else:
# return 'Click on an edge to display the associated  plot'


### - display information box - ###
@callback(
    Output("cytoscape-mouseTapEdgeData-output", "children"),
    [Input("cytoscape", "selectedEdgeData")],
    prevent_initial_call=False,  # show the hint from the start
)
def TapEdgeData(edge):
    if edge:
        n_studies = edge[0]["weight_lab"]
        studies_str = f"{n_studies}" + (" studies" if n_studies > 1 else " study")
        return (
            f"{edge[0]['source'].upper()} vs {edge[0]['target'].upper()}: {studies_str}"
            + (" (not analysed)" if edge[0].get("not_analysed") else "")
        )
    else:
        return html.Span(
            "Click on an edge to see the number of studies in this comparison",
            className="results-network-selection-hint",
        )


# back to "Import existing results" to change what NMAstudio produces (pages/import_results.py, change card)
CHANGE_CHOICE_LINK = '<a href="/import-results?change=1">Change this choice</a>'


def _not_computed(source, what="pairwise"):
    """Uploaded results ("Import existing results", pages/import_results.py) without the pairwise meta-analyses
    forest plots (what="pairwise") or the funnel plots ("funnel") of NMAstudio (older projects: one choice)."""
    if not (isinstance(source, dict) and source.get("results") == "uploaded"):
        return False
    return not source.get(what, source.get("pairwise"))


def _not_analysed_figure(selected):
    """A treatment or comparison of the network graph that the analysis did not use, selected: the message (a figure),
    else None (tools/utils.not_analysed_message)."""
    from tools.utils import not_analysed_message
    msg = not_analysed_message(selected)
    if not msg:
        return None
    import textwrap
    from tools.plot_prompt import empty_prompt_figure
    return empty_prompt_figure("<br>".join(textwrap.wrap(msg, 80)))


def _not_computed_figure(what):
    from tools.plot_prompt import empty_prompt_figure
    return empty_prompt_figure(f"The {what} are not available: the results were uploaded<br>"
                               "and NMAstudio was not asked to produce them (Import existing results)<br>"
                               + CHANGE_CHOICE_LINK)


### ----- display forest plot on node click ------ ###
@callback(
    Output("tapNodeData-fig", "figure"),
    Output("tapNodeData-fig", "style"),
    [
        Input("cytoscape", "selectedNodeData"),
        Input("_outcome_select", "value"),
        Input("forest_data_STORAGE", "data"),
        Input("forest_data_prws_STORAGE", "data"),
        Input("tapNodeData-fig", "style"),
        Input("add_pi", "value"),
        Input("add_tau2", "value"),
    ],
    State("net_data_STORAGE", "data"),
)
def TapNodeData_fig(
    data, outcome_idx, forest_data, pw_forest_data, style, pi, add_tau, net_storage
):
    fig = _not_analysed_figure(data)
    if fig is not None:
        return fig, style
    return __TapNodeData_fig(
        data, outcome_idx, forest_data, pw_forest_data, style, pi, add_tau, net_storage
    )


### ----- display bidim forest plot on node click ------ ###
@callback(
    Output("tapNodeData-fig-bidim", "figure"),
    [
        Input("cytoscape", "selectedNodeData"),
        Input("forest_data_STORAGE", "data"),
        Input("_outcome_select", "value"),
        Input("biforest_outcome_select2", "value"),
        Input("_outcome_select", "options"),
        Input({"type": "directionselectors", "index": ALL}, "value"),
    ],
)
def TapNodeData_fig_bidim(
    data, forest_data_store, out_idx1, out_idx2, options, directions
):
    fig = _not_analysed_figure(data)
    if fig is not None:
        return fig
    return __TapNodeData_fig_bidim(
        data, forest_data_store, out_idx1, out_idx2, options, directions
    )


### - figures on edge click: pairwise forest plots  - ###
@callback(
    [
        Output("tapEdgeData-fig-pairwise", "figure"),
        Output("tapEdgeData-fig-pairwise", "style"),
    ],
    [
        Input("cytoscape", "selectedEdgeData"),
        Input("_outcome_select", "value"),
        Input("forest_data_prws_STORAGE", "data"),
        Input("tapEdgeData-fig-pairwise", "style"),
    ],
    State("net_data_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
)
def update_forest_pairwise(
    edge, outcome_idx, forest_data_prws, style_pair, net_storage, source=None
):
    if _not_computed(source):
        return _not_computed_figure("pairwise meta-analyses forest plots"), style_pair
    fig = _not_analysed_figure(edge)
    if fig is not None:
        return fig, style_pair
    return __update_forest_pairwise(
        edge, outcome_idx, forest_data_prws, style_pair, net_storage
    )


### ----------------------------------  TRANSITIVITY CALLBACK ---------------------------------- ###


@callback(
    Output("tapEdgeData-fig", "figure"),
    [
        Input("box_vs_scatter", "value"),
        Input("dropdown-effectmod", "value"),
        Input("cytoscape", "selectedEdgeData"),
        Input("net_data_STORAGE", "data"),
        Input("_outcome_select", "value"),   # (the scatter plot: point size by inverse variance for this outcome)
    ],
    prevent_initial_call=False,  # Run on page load to show instructions
)
def update_boxplot(scatter, value, edges, net_data, outcome_idx=0):
    print(
        f"[DEBUG update_boxplot] Called with scatter={scatter}, value={value}, edges={edges}, net_data type={type(net_data)}"
    )
    if scatter:
        return __update_scatter(value, edges, net_data, outcome=int(outcome_idx or 0))
    return __update_boxplot(value, edges, net_data)


### ----------------------------------  DATA TABLE, LEAGUE TABLE CALLBACKS ---------------------------------- ###


def _grid(rows, cols):
    """Records and DataTable columns ([{"name", "id"}]) as AG Grid rows and column definitions."""
    if not isinstance(cols, list) or not cols:
        return [], []
    ids = [c.get("id") for c in cols]
    defs = [{"field": f"c{i}", "headerName": str(c.get("name", c.get("id")))} for i, c in enumerate(cols)]
    return [{f"c{i}": r.get(k) for i, k in enumerate(ids)} for r in (rows or [])], defs



@callback(
    [
        Output("datatable-upload-container", "rowData"),
        Output("datatable-upload-container", "columnDefs"),
        Output("datatable-upload-container-expanded", "data"),
        Output("datatable-upload-container-expanded", "columns"),
        # Output('league_table', 'children'),
        # Output('modal_league_table_data', 'children'),
        # Output('league_table_legend', 'children'),
        # Output('modal_league_table_legend', 'children'),
        # Output('rob_vs_cinema', 'value'),
        # Output('rob_vs_cinema_modal', 'value'),
        Output("slider-year", "min"),
        Output("slider-year", "max"),
        Output("slider-year", "marks"),
        Output("slider-year", "value"),
        Output("slider-year", "disabled"),
        Output("slider-container", "style"),
        # Output('data_and_league_table_DATA', 'data'),
        Output("datatable-raw-container", "rowData"),
        Output("datatable-raw-container", "columnDefs"),
    ],
    [
        Input("slider-year", "value"),
        Input("cytoscape", "selectedNodeData"),
        Input("cytoscape", "selectedEdgeData"),
        Input("net_data_STORAGE", "data"),
        Input("raw_data_STORAGE", "data"),
        # Input('rob_vs_cinema', 'value'),
        # Input('rob_vs_cinema_modal', 'value'),
        # Input('league_table_data_STORAGE', 'data'),
        # Input('cinema_net_data_STORAGE', 'data'),
        # Input('data_and_league_table_DATA', 'data'),
        Input("forest_data_STORAGE", "data"),
        # Reset button removed from results page
        Input("ranking_data_STORAGE", "data"),
        Input("_outcome_select", "value"),
    ],
    State("net_data_STORAGE", "data"),
    State("raw_data_STORAGE", "data"),
    prevent_initial_call=False,  # Run on page load to populate tables with stored data
)
def updateput(*args):
    """The data tables (Converted Data, Imported Data: AG Grid) and the year slider."""
    out = list(_updateput(*args))
    out[0], out[1] = _grid(out[0], out[1])
    out[-2], out[-1] = _grid(out[-2], out[-1])
    return out


def _updateput(
    slider_value,
    store_node,
    store_edge,
    net_data,
    raw_data,
    forest_data,
    ranking_data,
    outcome_idx,
    net_storage,
    raw_storage,
):
    # Guard: If no data is loaded yet, return empty tables
    # Return includes: data, cols, data, cols, slider_min, slider_max, slider_marks, slider_value, slider_disabled, slider_style, raw_data, raw_cols
    if not net_data or not raw_data:
        return [
            [],
            [],
            [],
            [],
            None,
            None,
            None,
            None,
            True,
            {"display": "none"},
            [],
            [],
        ]
    return __update_output_new(
        slider_value,
        store_node,
        store_edge,
        net_data,
        raw_data,
        None,  # toggle_cinema - not used yet
        None,  # toggle_cinema_modal - not used yet
        None,  # league_table_data - not used for data tables
        None,  # cinema_net_data - not used yet
        None,  # data_and_league_table_DATA - not used yet
        forest_data,
        None,  # reset_btn removed, passing None for compatibility
        outcome_idx,
        net_storage,
        raw_storage,
    )


### ---------------------------------- LEAGUE TABLE CALLBACK ---------------------------------- ###


@callback(
    [
        Output("league_table", "children"),
        Output("modal_league_table_data", "children"),
        Output("league_table_legend", "children"),
        Output("modal_league_table_legend", "children"),
    ],
    [
        Input("league_table_data_STORAGE", "data"),
        Input("_outcome_select", "value"),
        Input("cytoscape", "selectedNodeData"),
        Input("net_data_STORAGE", "data"),
        Input("forest_data_STORAGE", "data"),
        Input("rob_vs_cinema", "value"),
        Input("cinema_net_data_STORAGE", "data"),
    ],
)
def update_league_table(
    league_table_data,
    outcome_idx,
    store_node,
    net_data,
    forest_data,
    toggle_cinema,
    cinema_net_data,
):
    """
    Dedicated callback for league table display.
    Reads from league_table_data_STORAGE and renders the league table.
    Supports CINeMA coloring when toggle_cinema is True and CINeMA data is available.
    """
    from tools.functions_build_league_data_table import (
        build_league_table, _lt_colors, _lt_legend_colour, _lt_legend, LT_CELL_BG, LT_INK, LT_HEAD_BG, LT_DIAG_BG, LT_DIAG_INK)
    from assets.COLORS import (
        CINEMA_g,
        CINEMA_y,
        CINEMA_r,
        CINEMA_lb,
        CX1,
        CLR_BCKGRND2,
        CX2,
    )

    # Guard: If no league table data, return empty
    if not league_table_data or not net_data:
        return [html.Div("No data available"), html.Div(), [], []]

    # Default outcome index
    if outcome_idx is None:
        outcome_idx = 0

    try:
        # Get net_data for treatments list
        net_data_json = get_net_data_json(net_data)
        net_data_df = pd.read_json(net_data_json, orient="split").round(3)

        # Get league table data for selected outcome
        # League table is stored with treatments as index, so we need to add Treatment column
        league_data_list = get_league_table_data_list(league_table_data)
        leaguetable = pd.read_json(league_data_list[outcome_idx], orient="split")
        treatments = np.unique(
            net_data_df[["treat1", "treat2"]].dropna().values.flatten()
        )

        # the order of the full table: the CINeMA ratings are placed in its lower triangle
        full_order = [str(t) for t in leaguetable.index]

        # Handle node selection filtering
        if store_node and any("id" in nd for nd in store_node):
            selected = {nd["id"] for nd in store_node if "id" in nd}
            if len(selected) > 0:
                # the selected interventions in the order of the full table (not of the clicks), so each
                # cell stays in its triangle and keeps its colour
                slctd_trmnts = [t for t in leaguetable.index if t in selected]
                if len(slctd_trmnts) >= 2:
                    # Enough treatments to show comparisons - apply filtering
                    # Filter to selected treatments (before adding Treatment column)
                    treatments = slctd_trmnts
                    # Filter leaguetable to selected treatments
                    leaguetable = leaguetable.loc[slctd_trmnts, slctd_trmnts]
                # else: Not enough selected treatments in league table - skip filtering, use default table

        # Add Treatment column by resetting index (matching main version behavior)
        leaguetable = leaguetable.reset_index().rename(columns={"index": "Treatment"})
        # no dots for missing values: empty cells
        leaguetable = leaguetable.replace(to_replace=r"^\s*\.\s*$", value="", regex=True)

        # the risk of bias of this outcome (its own column when given in Setup)
        from tools.utils import rob_column
        net_data_df["rob"] = net_data_df[rob_column(net_data_df, outcome_idx)]
        # Get ROB data from net_data (only if ROB column exists and has non-NaN values)
        if "rob" in net_data_df.columns and not net_data_df["rob"].isna().all():
            net_data_df["rob"] = net_data_df["rob"].replace("__none__", "")
            net_data_df["rob"] = net_data_df["rob"].replace(".", np.nan)
            net_data_df["rob"] = net_data_df["rob"].replace("", np.nan)

            robs = (
                net_data_df.groupby(["treat1", "treat2"])
                .rob.mean()
                .reset_index()
                .pivot_table(index="treat2", columns="treat1", values="rob")
                .reindex(index=treatments, columns=treatments, fill_value=np.nan)
            )
        else:
            # Create empty ROB DataFrame when no ROB data available
            robs = pd.DataFrame(np.nan, index=treatments, columns=treatments)

        # Initialize CINeMA confidence data
        comprs_conf_lt = None
        comprs_conf_ut = None
        comprs_downgrade = pd.DataFrame()

        # Process CINeMA data if toggle is on and data is available
        # cinema_net_data is a list with one entry per outcome
        if (
            toggle_cinema
            and cinema_net_data
            and isinstance(cinema_net_data, list)
            and len(cinema_net_data) > outcome_idx
            and cinema_net_data[outcome_idx]
        ):
            try:
                cinema_df = pd.read_json(cinema_net_data[outcome_idx], orient="split")
                confidence_map = {
                    k: n for n, k in enumerate(["very low", "low", "moderate", "high"])
                }

                # each rating in the lower triangle of the table (row after column in the table's order), by
                # the names of the two interventions ("A:B" or "B:A" in the CINeMA file): it used to be placed
                # by position, which assumed alphabetical order and lost the colours after filtering
                pos = {t: i for i, t in enumerate(full_order)}
                comprs_conf = pd.DataFrame(np.nan, index=full_order, columns=full_order)
                comprs_downgrade = pd.DataFrame(np.nan, index=full_order, columns=full_order, dtype=object)
                for _, r in cinema_df.iterrows():
                    parts = str(r.get("Comparison", "")).split(":")
                    if len(parts) != 2:
                        continue
                    a, b = parts[0].strip(), parts[1].strip()
                    if a not in pos or b not in pos or a == b:
                        continue
                    row, col = (a, b) if pos[a] > pos[b] else (b, a)
                    comprs_conf.loc[row, col] = confidence_map.get(
                        str(r.get("Confidence rating", "")).strip().lower(), np.nan)
                    if "Reason(s) for downgrading" in cinema_df.columns:
                        comprs_downgrade.loc[row, col] = r.get("Reason(s) for downgrading")
                # the (filtered) table's interventions
                robs = comprs_conf.reindex(index=list(treatments), columns=list(treatments))
            except Exception as e:
                print(f"Error processing CINeMA data: {e}")
                # Fall back to ROB if CINeMA processing fails
                toggle_cinema = False
        else:
            # Ensure toggle_cinema is False if no CINeMA data
            if toggle_cinema:
                toggle_cinema = False

        robs = robs.fillna(robs.T) if not toggle_cinema else robs
        robs = robs.apply(pd.to_numeric, errors="coerce")

        # Set up styling
        N_BINS = 3 if not toggle_cinema else 4
        cmap = (
            [CINEMA_g, CINEMA_y, CINEMA_r]
            if not toggle_cinema
            else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
        )

        # Define bounds for color mapping
        if toggle_cinema:
            confidence_map = {
                k: n for n, k in enumerate(["very low", "low", "moderate", "high"])
            }
        else:
            confidence_map = {k: n for n, k in enumerate(["low", "medium", "high"])}

        df_max, df_min = max(confidence_map.values()), min(confidence_map.values())
        bounds = np.arange(N_BINS + 1) / N_BINS
        ranges = (df_max - df_min) * bounds + df_min
        ranges[-1] *= 1.001
        ranges = ranges + 1 if not toggle_cinema else ranges

        # Create legend
        legend = _lt_legend(toggle_cinema)  # labelled colour chips, one per category

        # Build league table columns and styling
        leaguetable_cols = [{"name": c, "id": c} for c in leaguetable.columns]

        # Build conditional styling for ROB/CINeMA colors (matching main version format)
        league_table_styles = []
        for treat_c in treatments:
            for treat_r in treatments:
                if treat_r != treat_c:
                    try:
                        rob_val = (
                            robs.loc[treat_r, treat_c]
                            if treat_r in robs.index and treat_c in robs.columns
                            else np.nan
                        )
                        # Check for NaN using the same pattern as main version
                        empty = rob_val != rob_val
                        diag = treat_r == treat_c

                        # Map value to color bin
                        indxs = (
                            np.where(rob_val < ranges)[0] if rob_val == rob_val else [0]
                        )
                        clr_indx = indxs[0] - 1 if len(indxs) > 0 else 0

                        # Use same filter_query format as main version
                        league_table_styles.append(
                            {
                                "if": {
                                    "filter_query": f"{{Treatment}} = {{{treat_r}}}",
                                    "column_id": treat_c,
                                },
                                # same soft colours as the confidence ratings of NMA-KIT
                                "backgroundColor": _lt_colors(cmap[clr_indx], toggle_cinema)[0]
                                if not empty
                                else LT_CELL_BG,
                                "color": _lt_colors(cmap[clr_indx], toggle_cinema)[1]
                                if not empty
                                else LT_INK,
                                "fontWeight": 600 if not empty else 400,
                            }
                        )
                    except (KeyError, IndexError):
                        pass

        league_table_styles.append(
            {"if": {"column_id": "Treatment"}, "backgroundColor": LT_HEAD_BG, "color": LT_INK, "fontWeight": 700}
        )
        # the diagonal (intervention names): its own colour
        league_table_styles += [
            {"if": {"filter_query": f"{{Treatment}} = {{{t}}}", "column_id": t},
             "backgroundColor": LT_DIAG_BG, "color": LT_DIAG_INK, "fontWeight": 700}
            for t in treatments
        ]
        # cells without an estimate: no colour
        league_table_styles += [
            {"if": {"filter_query": f"{{{t}}} is blank", "column_id": t}, "backgroundColor": LT_CELL_BG}
            for t in treatments
        ]

        # pop-up of each cell, looked up by its own row and column intervention (the rows of robs / the CINeMA
        # tables are not in the order of the league table): CINeMA rating and reasons for downgrading, or
        # the average risk of bias
        from tools.functions_build_league_data_table import _downgrading_tooltips
        table_rows = leaguetable.to_dict("records")
        if toggle_cinema:
            tooltip_values = _downgrading_tooltips(table_rows, leaguetable_cols, comprs_downgrade, robs)
        else:
            tooltip_values = []
            for row in table_rows:
                r = row.get("Treatment")
                tips_row = {}
                for col in leaguetable_cols:
                    c = col["id"]
                    if c == "Treatment" or c == r:
                        tips_row[c] = None
                        continue
                    try:
                        v = robs.loc[r, c]
                    except KeyError:
                        v = None
                    tips_row[c] = {"value": f"**{r} vs {c}**\n\nAverage risk of bias: **{v:.1f}**"
                                   if v is not None and pd.notna(v) else f"**{r} vs {c}**\n\nAverage risk of bias: N/A",
                                   "type": "markdown"}
                tooltip_values.append(tips_row)

        # Build league table component
        league_table = build_league_table(
            leaguetable.to_dict("records"),
            leaguetable_cols,
            league_table_styles,
            tooltip_values,
        )
        league_table_modal = build_league_table(
            leaguetable.to_dict("records"),
            leaguetable_cols,
            league_table_styles,
            tooltip_values,
            modal=True,
        )

        return [league_table, league_table_modal, legend, legend]

    except Exception as e:
        import traceback

        error_msg = f"Error loading league table: {str(e)}"
        print(f"League table error: {traceback.format_exc()}")
        return [html.Div(error_msg), html.Div(), [], []]


### ---------------------------------- LEAGUE TABLE FOR BOTH OUTCOMES ---------------------------------- ###
@callback(
    [
        Output("league_table_both", "children"),
        Output("league_table_legend_both", "children"),
        Output("rob_vs_cinema-both", "value"),
    ],
    [
        Input("cytoscape", "selectedNodeData"),
        Input("cytoscape", "selectedEdgeData"),
        Input("rob_vs_cinema-both", "value"),
        Input("league_table_data_STORAGE", "data"),
        Input("cinema_net_data_STORAGE", "data"),
        Input("forest_data_STORAGE", "data"),
    ],
    [
        State("net_data_STORAGE", "data"),
    ],
    prevent_initial_call=False,
)
def update_league_table_both(
    store_node,
    store_edge,
    toggle_cinema,
    league_table_data,
    cinema_net_data,
    forest_data,
    net_storage,
):
    """Update the league table for both outcomes."""
    # one outcome only: there is no league table for two outcomes (it looked for a second outcome)
    if not isinstance(forest_data, list) or len(forest_data) < 2:
        raise exceptions.PreventUpdate
    return __update_output_bothout(
        store_node,
        store_edge,
        toggle_cinema,
        league_table_data,
        cinema_net_data,
        forest_data,
        None,  # reset_btn - not used
        net_storage,
    )


### ---------------------------------- CINEMA DISPLAY FOR BOTH OUTCOMES ---------------------------------- ###
@callback(
    [
        Output("cinema-link-both", "style"),
        Output("cinema-filename-display-both", "children"),
    ],
    [
        Input("league_table_data_STORAGE", "data"),
        Input("cinema_net_data_STORAGE", "data"),
    ],
    [
        State("cinema_filename_STORAGE", "data"),
    ],
    prevent_initial_call=False,
)
def update_cinema_display_both_outcomes(league_table_data, cinema_data, cinema_filenames):
    """
    Single CINeMA link for the two-outcome league table.
    Checks both compared outcome indices — if both have CINeMA data, hide the link and
    show a confirmation message; otherwise keep the link visible.
    """
    # (the link itself is now the "Upload CINeMA report" button next to Download: show_league_cinema_upload)
    link_visible_style = {"display": "none"}
    link_hidden_style = {"display": "none"}

    # Get compared outcome indices
    outcome1_idx = 0
    outcome2_idx = 1

    if league_table_data and isinstance(league_table_data, dict):
        compared = league_table_data.get("compared_outcomes", {})
        indices = compared.get("indices", [])
        if len(indices) >= 1:
            outcome1_idx = indices[0]
        if len(indices) >= 2:
            outcome2_idx = indices[1]

    # Check if CINeMA data exists for BOTH selected outcomes
    def has_cinema(idx):
        if cinema_data and isinstance(cinema_data, list) and len(cinema_data) > idx:
            return cinema_data[idx] is not None and cinema_data[idx] != ""
        return False

    both_loaded = has_cinema(outcome1_idx) and has_cinema(outcome2_idx)

    if both_loaded:
        # Build display text from filenames if available
        def get_fname(idx):
            if cinema_filenames and isinstance(cinema_filenames, list) and len(cinema_filenames) > idx:
                return cinema_filenames[idx] or ""
            return ""
        fname1 = get_fname(outcome1_idx)
        fname2 = get_fname(outcome2_idx)
        if fname1 and fname2:
            display_text = f"✓ Loaded: {fname1}, {fname2}"
        elif fname1:
            display_text = f"✓ Loaded: {fname1}"
        elif fname2:
            display_text = f"✓ Loaded: {fname2}"
        else:
            display_text = "✓ CINeMA files uploaded"
        return link_hidden_style, display_text

    return link_visible_style, ""


### ---------------------------------- FUNNEL, CONSISTENCY, RANKING  CALLBACKS ---------------------------------- ###


#### ----- consistency table and netsplit table ----- ####


@callback(
    [
        Output("netsplit_table-container", "data"),
        Output("netsplit_table-container", "columns"),
        Output("consistency-table", "data"),
        Output("consistency-table", "columns"),
    ],
    [
        Input("cytoscape", "selectedEdgeData"),
        Input("_outcome_select", "value"),
        Input("net_split_data_STORAGE", "data"),
        Input("consistency_data_STORAGE", "data"),
        # a selected intervention: its comparisons (as a selected comparison: that comparison)
        Input("cytoscape", "selectedNodeData"),
    ],
    State("outcome_names_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
)
def netsplit(edges, outcome_idx, net_split_data, consistency_data, nodes=None, outcome_names=None,
             net_split_all=None, source=None):
    return __netsplit(edges, outcome_idx, net_split_data, consistency_data, outcome_names, net_split_all, source,
                      nodes=nodes)


@callback(
    Output("consistency_upload_note", "children"),
    Input("_outcome_select", "value"),
    Input("results_source_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
)
def consistency_upload_note(outcome_idx, source, outcome_names):
    """Uploaded results without consistency p-values (and NMAstudio not asked to evaluate the consistency):
    a message, with a link to change this choice (Import existing results)."""
    if not (isinstance(source, dict) and source.get("results") == "uploaded"):
        return None
    k = int(outcome_idx or 0)
    names = outcome_names if isinstance(outcome_names, list) else []
    name = names[k] if k < len(names) else None
    if (source.get("consistency") or {}).get(str(k)) != "none" or name not in (source.get("missing_p") or []):
        return None
    return html.Div(
        [html.Span("i", className="ui-note-icon"),
         html.Span(["The consistency evaluation is not available: no consistency p-values were uploaded for "
                    f"{name} and NMAstudio was not asked to evaluate the consistency (Import existing results). ",
                    html.A("Change this choice", href="/import-results?change=1", className="results-change-link")])],
        className="ui-note results-not-available",
    )


### ----- upload CINeMA data file 1 ------ ###
# @callback([Output("cinema_net_data_STORAGE", "data"),
#                Output("file2-list", "children"),
#                ],
#               [Input('datatable-secondfile-upload', 'contents'),
#                Input('cinema_net_data_STORAGE', 'data')],
#               [State('datatable-secondfile-upload', 'filename')])
# def get_new_data_cinema1(contents, cinema_net_data, filename):
#     if contents is None:
#         # print(cinema_net_data[0])
#         cinema_net_data1 = pd.read_json(cinema_net_data[0], orient='split')
#         cinema_net_data2 = pd.read_json(cinema_net_data[1], orient='split')

#         # print(cinema_net_data)
#     else:
#         cinema_net_data = parse_contents(contents, filename)
#     if filename is not None:
#         return [cinema_net_data.to_json(orient='split')], 'loaded'
#     else:
#         return [cinema_net_data1.to_json(orient='split'),cinema_net_data2.to_json(orient='split')], ''


# TO UNCOMMENT
# @callback(
# [
# Output("cinema_net_data_STORAGE", "data"),
# Output("file2-list", "children"),
# ],
# [
# Input('datatable-secondfile-upload', 'contents'),
# Input('cinema_net_data_STORAGE', 'data')
# ],
# [State('datatable-secondfile-upload', 'filename')]
# )
# def get_new_data_cinema1(contents, cinema_net_data, filename):
# # Case 1: If no file is uploaded, use existing cinema_net_data
# if contents is None:
# try:
# # Ensure cinema_net_data exists and contains valid JSON
# if isinstance(cinema_net_data, list) and len(cinema_net_data) >= 2:
# cinema_net_data1 = pd.read_json(cinema_net_data[0], orient='split')
# cinema_net_data2 = pd.read_json(cinema_net_data[1], orient='split')
# return [cinema_net_data1.to_json(orient='split'), cinema_net_data2.to_json(orient='split')], ''
# else:
# return [], 'No valid data found in storage.'
# except Exception as e:
# return [], f"Error loading stored data: {str(e)}"

# # Case 2: If a file is uploaded, parse the contents
# else:
# try:
# cinema_net_data = parse_contents(contents, filename)
# return [cinema_net_data.to_json(orient='split')], 'File successfully loaded'
# except Exception as e:
# return [], f"Error processing uploaded file: {str(e)}"


# @callback(
# [
# Output("cinema_net_data_STORAGE2", "data"),
# Output("file-list-out2", "children"),
# ],
# [
# Input('datatable-secondfile-upload-1', 'contents'),
# Input('datatable-secondfile-upload-2', 'contents'),
# Input('cinema_net_data_STORAGE2', 'data')
# ],
# [
# State('datatable-secondfile-upload-1', 'filename'),
# State('datatable-secondfile-upload-2', 'filename')
# ]
# )
# def get_new_data_cinema1(contents1, contents2, cinema_net_data, filename1, filename2):
# # Case 1: If no file is uploaded, use existing cinema_net_data
# if contents1 is None and contents2 is None:
# try:
# # Ensure cinema_net_data exists and contains valid JSON
# if isinstance(cinema_net_data, list) and len(cinema_net_data) >= 2:
# cinema_net_data1 = pd.read_json(cinema_net_data[0], orient='split')
# cinema_net_data2 = pd.read_json(cinema_net_data[1], orient='split')
# return [cinema_net_data1.to_json(orient='split'), cinema_net_data2.to_json(orient='split')], ''
# else:
# return [], 'No valid data found in storage.'
# except Exception as e:
# return [], f"Error loading stored data: {str(e)}"

# # Case 2: If one file is uploaded and the other is not
# elif contents1 is not None and contents2 is None:
# try:
# cinema_net_data = parse_contents(contents1, filename1)
# return [cinema_net_data.to_json(orient='split')], 'File1 successfully loaded'
# except Exception as e:
# return [], f"Error processing uploaded file: {str(e)}"
# elif contents2 is not None and contents1 is None:
# try:
# cinema_net_data = parse_contents(contents2, filename2)
# return [cinema_net_data.to_json(orient='split')], 'File2 successfully loaded'
# except Exception as e:
# return [], f"Error processing uploaded file: {str(e)}"

# # Case 3: If both files are uploaded
# else:
# try:
# cinema_net_data1 = parse_contents(contents1, filename1)
# cinema_net_data2 = parse_contents(contents2, filename2)
# return [cinema_net_data1.to_json(orient='split'), cinema_net_data2.to_json(orient='split')], 'Files successfully loaded'
# except Exception as e:
# return [], f"Error processing uploaded files: {str(e)}"


# ### ----- update node info on funnel plot  ------ ###
# @callback(Output('tapNodeData-info-funnel', 'children'),
# [Input('cytoscape', 'tapNodeData')],
# # prevent_initial_call=True
# )
# def TapNodeData_info(data):
# if data: return 'Reference treatment selected: ', data['label']
# else:    return 'Click on a node to choose reference treatment'


# ############ - Funnel plot  - ###############


# Comparison-adjusted funnel plot: against the intervention clicked in the network graph, or with every comparison
# in a meaningful direction (newer vs older, or first vs second group) from the interventions clicked in order
@callback(
    Output("funnel-fig", "figure"),
    [
        Input("cytoscape", "selectedNodeData"),
        Input("_outcome_select", "value"),
        Input("funnel_data_STORAGE", "data"),
        Input("funnel-orient", "value"),
        Input("funnel_orient_seq", "data"),
        State("net_data_STORAGE", "data"),  # study names
        State("results_source_STORAGE", "data"),
    ],
)
def Tap_funnelplot(node, outcome_idx, funnel_data, orient, seq, net_data=None, source=None):
    if _not_computed(source, "funnel"):
        return _not_computed_figure("funnel plots")
    fig = _not_analysed_figure(node) if orient != "order" else None
    if fig is not None:
        return fig
    if orient == "order":
        from tools.functions_funnel_plot import funnel_oriented
        return funnel_oriented(funnel_data, outcome_idx, net_data, "order", seq)
    return __Tap_funnelplot(node, outcome_idx, funnel_data, net_data)


# the interventions clicked in the network graph for the direction of the comparisons, in the order of the clicks
# (e.g. from the oldest to the newest); a second click takes one out
@callback(
    Output("funnel_orient_seq", "data"),
    Input("cytoscape", "tapNodeData"),
    Input("funnel-orient", "value"),
    Input("funnel-orient-clear", "n_clicks"),
    State("funnel_orient_seq", "data"),
    prevent_initial_call=True,
)
def funnel_orient_seq(tap, orient, _clear, seq):
    trig = ctx.triggered_id
    if trig in ("funnel-orient", "funnel-orient-clear"):
        return []
    if orient != "order" or not tap:
        raise PreventUpdate
    name = str(tap.get("label") or tap.get("id"))
    seq = list(seq or [])
    if name in seq:
        seq.remove(name)
    else:
        seq.append(name)
    return seq


@callback(
    Output("funnel-orient-help", "children"),
    Output("funnel-orient-clear", "style"),
    Input("funnel-orient", "value"),
    Input("funnel_orient_seq", "data"),
)
def funnel_orient_help(orient, seq):
    seq = list(seq or [])
    if orient == "order":
        text = ("Click the interventions in the network graph in order, e.g. from the oldest to the newest, or so "
                "that in each comparison the sponsored one comes later: "
                + (" \u2192 ".join(seq) if seq else "none yet") + ". Every comparison is shown as later vs earlier "
                "in this order; click an intervention again to take it out.")
    else:
        return "Click an intervention in the network graph: its comparisons are shown against it.", {"display": "none"}
    return text, ({} if seq else {"display": "none"})


# Edge-based funnel plot (click an edge/connection between treatments)
@callback(
    Output("funnel-fig-normal", "figure"),
    [
        Input("cytoscape", "selectedEdgeData"),
        Input("_outcome_select", "value"),
        Input("net_data_STORAGE", "data"),
        Input("forest_data_prws_STORAGE", "data"),
    ],
    State("results_source_STORAGE", "data"),
    State("forest_data_STORAGE", "data"),
)
def Tap_funnelplot_normal(edge, outcome_idx, net_data, pw_data, source=None, forest_data=None):
    if _not_computed(source, "funnel"):
        return _not_computed_figure("funnel plots")
    if isinstance(source, dict) and source.get("results") == "uploaded" and not pw_data:
        # uploaded results without the pairwise meta-analyses: centred on the uploaded direct estimates
        from tools.upload_results import direct_as_pairwise
        pw_data = direct_as_pairwise(forest_data)
    fig = _not_analysed_figure(edge)
    if fig is not None:
        return fig
    return __Tap_funnelplot_normal(edge, outcome_idx, net_data, pw_data)


# ############ - Ranking plots  - ###############
@callback(
    [Output("graph-rank1", "figure"), Output("graph-rank2", "figure")],
    Input("ranking_data_STORAGE", "data"),
    Input("number_outcomes_STORAGE", "data"),
    Input("_outcome_select", "value"),
    Input("_outcome_select", "options"),
    Input("ranking_outcome_select2", "value"),
    State("net_data_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),   # P-score or SUCRA (the last analysis run)
    State("results_source_STORAGE", "data"),      # (uploaded results: the score type given for them)
)
def ranking_plot(ranking_data, out_number, out_idx1, options, out_idx2, net_data, analysis_settings=None,
                 source=None):
    """Generate ranking heatmap and scatter plots based on outcome selection."""
    print("[DEBUG ranking_plot] >>> CALLBACK ENTERED <<<")
    import plotly.express as px
    import traceback

    # Debug prints
    print(
        f"[DEBUG ranking_plot] ranking_data type: {type(ranking_data)}, len: {len(ranking_data) if ranking_data else 'None'}"
    )
    print(
        f"[DEBUG ranking_plot] out_number: {out_number}, out_idx1: {out_idx1}, out_idx2: {out_idx2}"
    )
    print(f"[DEBUG ranking_plot] options: {options}")
    print(f"[DEBUG ranking_plot] net_data type: {type(net_data)}")

    # Guard against missing data
    if not ranking_data or not net_data:
        print("[DEBUG ranking_plot] Missing data - returning empty figures")
        empty_fig = px.scatter()
        empty_fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return empty_fig, empty_fig

    # Default indices
    if out_idx1 is None:
        out_idx1 = 0
    if out_idx2 is None:
        out_idx2 = 1 if out_number and out_number >= 2 else 0

    # uploaded results without ranking ("Import existing results", pages/import_results.py): say so
    from tools.plot_prompt import empty_prompt_figure

    def _no_scores(k):
        import io
        try:
            sc = pd.read_json(io.StringIO(ranking_data[int(k)]), orient="split")["pscore"]
            return pd.to_numeric(sc, errors="coerce").isna().all()
        except (IndexError, KeyError, ValueError, TypeError):
            return False

    msg = "No ranking results for this outcome (not estimated, or not in the uploaded results)"
    if _no_scores(out_idx1):
        return empty_prompt_figure(msg), empty_prompt_figure(msg)
    if _no_scores(out_idx2):
        try:
            from tools.functions_ranking_plots import __ranking_plot
            heat = __ranking_plot(ranking_data, out_number, out_idx1, options, out_idx1, net_data)[0]
        except Exception:
            heat = empty_prompt_figure(msg)
        return heat, empty_prompt_figure("No ranking results for the second outcome")

    try:
        from tools.functions_ranking_plots import __ranking_plot

        result = __ranking_plot(
            ranking_data, out_number, out_idx1, options, out_idx2, net_data
        )
        # the figures are made with P-score labels: renamed when the scores are SUCRA (heatmap: all outcomes;
        # scatter plot: the two outcomes compared)
        from tools.analysis_options import score_label, relabel_scores
        n_out = int(out_number or len(ranking_data) or 1)
        return (relabel_scores(result[0], score_label(analysis_settings, source, range(n_out))),
                relabel_scores(result[1], score_label(analysis_settings, source, [out_idx1, out_idx2])))
    except Exception as e:
        print(f"[ERROR ranking_plot] Exception: {e}")
        traceback.print_exc()
        empty_fig = px.scatter()
        empty_fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return empty_fig, empty_fig


# ranking tabs: "P-scores" or "SUCRA" in their labels (the score of the last analysis run, or of the uploaded results)
@callback(
    Output("tab-rank1", "label"),
    Output("tab-rank2", "label"),
    Input("ranking_data_STORAGE", "data"),
    Input("analysis_settings_STORAGE", "data"),
    Input("results_source_STORAGE", "data"),
    Input("subtabs-rank1", "value"),   # (Results page only: NMA-KIT has a graph with the id "tab-rank1")
    State("number_outcomes_STORAGE", "data"),
)
def ranking_tab_labels(_ranking, analysis_settings, source, _tab, n_out):
    from tools.analysis_options import score_label
    label = score_label(analysis_settings, source, range(int(n_out or 1)))
    name = {"P-score": "P-scores", "SUCRA": "SUCRA"}.get(label, "Ranking scores")
    return f"{name} Heatmap", f"{name} Scatter plot"


# ############ - Ranking subtabs visibility  - ###############
@callback(
    [
        Output("ranking-heatmap-container", "style"),
        Output("ranking-scatter-container", "style"),
    ],
    Input("subtabs-rank1", "value"),
)
def toggle_ranking_subtabs(selected_tab):
    """Toggle visibility of ranking subtab content based on selected tab."""
    if selected_tab == "Tab-rank1":
        return {"display": "block"}, {"display": "none"}
    else:  # Tab-rank2
        return {"display": "none"}, {"display": "block"}


###############################################################################
################### Bootstrap Dropdowns callbacks #############################
###############################################################################


@callback(
    [Output("dd_nds", "children")],
    [
        Input("dd_nds_default", "n_clicks_timestamp"),
        Input("dd_nds_default", "children"),
        Input("dd_nds_tot_rnd", "n_clicks_timestamp"),
        Input("dd_nds_tot_rnd", "children"),
    ],
    prevent_initial_call=True,
)
def which_dd_nds_size(default_t, default_v, tot_rnd_t, tot_rnd_v):
    # only a click (or closing the custom colour window) changes the choice: the menu items' labels can change
    # on their own (e.g. "Grouping by class" when there are no classes), which used to reset it to "Default"
    if ctx.triggered_id and str(ctx.triggered[0]["prop_id"]).endswith(".children"):
        raise exceptions.PreventUpdate
    # fixed internal values (the menu labels can change freely)
    values = ["Default", "Tot randomized"]
    dd_nds = [default_t or 0, tot_rnd_t or 0]
    which = dd_nds.index(max(dd_nds))
    return [values[which]]


@callback(
    [Output("dd_egs", "children")],
    [
        Input("dd_egs_default", "n_clicks_timestamp"),
        Input("dd_egs_default", "children"),
        Input("dd_egs_tot_rnd", "n_clicks_timestamp"),
        Input("dd_egs_tot_rnd", "children"),
    ],
    prevent_initial_call=True,
)
def which_dd_egs(default_t, default_v, nstud_t, nstud_v):
    # only a click (or closing the custom colour window) changes the choice: the menu items' labels can change
    # on their own (e.g. "Grouping by class" when there are no classes), which used to reset it to "Default"
    if ctx.triggered_id and str(ctx.triggered[0]["prop_id"]).endswith(".children"):
        raise exceptions.PreventUpdate
    values = ["No size", "Number of studies"]
    dd_egs = [default_t or 0, nstud_t or 0]
    which = dd_egs.index(max(dd_egs))
    return [values[which]]


@callback(
    [
        Output("dd_nclr", "children"),
        Output("close_modal_dd_nclr_input", "n_clicks"),
        Output("open_modal_dd_nclr_input", "n_clicks"),
    ],
    [
        Input("dd_nclr_default", "n_clicks_timestamp"),
        Input("dd_nclr_default", "children"),
        Input("dd_nclr_rob", "n_clicks_timestamp"),
        Input("dd_nclr_rob", "children"),
        Input("dd_nclr_class", "n_clicks_timestamp"),
        Input("dd_nclr_class", "children"),
        Input("close_modal_dd_nclr_input", "n_clicks"),
    ],
    prevent_initial_call=True,
)
def which_dd_nds_color(
    default_t, default_v, rob_t, rob_v, class_t, class_v, closing_modal
):
    # only a click (or closing the custom colour window) changes the choice: the menu items' labels can change
    # on their own (e.g. "Grouping by class" when there are no classes), which used to reset it to "Default"
    if ctx.triggered_id and str(ctx.triggered[0]["prop_id"]).endswith(".children"):
        raise exceptions.PreventUpdate
    values = ["Default", "Risk of Bias", "By class"]
    dd_nclr = [default_t or 0, rob_t or 0, class_t or 0]
    which = dd_nclr.index(max(dd_nclr))
    return values[which] if not closing_modal else None, None, None


@callback(
    [
        Output("dd_eclr", "children"),
        Output("close_modal_dd_eclr_input", "n_clicks"),
        Output("open_modal_dd_eclr_input", "n_clicks"),
    ],
    [
        Input("dd_edge_default", "n_clicks_timestamp"),
        Input("dd_edge_default", "children"),
        Input("dd_edge_label", "n_clicks_timestamp"),
        Input("dd_edge_label", "children"),
        Input("close_modal_dd_eclr_input", "n_clicks"),
    ],
    prevent_initial_call=True,
)
def which_dd_edges(default_t, default_v, eclr_t, eclr_v, closing_modal):
    # only a click (or closing the custom colour window) changes the choice: the menu items' labels can change
    # on their own (e.g. "Grouping by class" when there are no classes), which used to reset it to "Default"
    if ctx.triggered_id and str(ctx.triggered[0]["prop_id"]).endswith(".children"):
        raise exceptions.PreventUpdate
    values = ["Default", "Add label"]
    dd_eclr = [default_t or 0, eclr_t or 0]
    which = dd_eclr.index(max(dd_eclr))
    return values[which] if not closing_modal else None, None, None


flatten = lambda t: [item for sublist in t for item in sublist]


# Custom colour windows: clicking a swatch fills in the colour field
@callback(
    Output("node_color_input", "value"),
    Input({"type": "color-swatch", "target": "node", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def pick_node_swatch(_clicks):
    if not ctx.triggered or not ctx.triggered[0]["value"]:
        raise exceptions.PreventUpdate
    return ctx.triggered_id["index"]


@callback(
    Output("edge_color_input", "value"),
    Input({"type": "color-swatch", "target": "edge", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def pick_edge_swatch(_clicks):
    if not ctx.triggered or not ctx.triggered[0]["value"]:
        raise exceptions.PreventUpdate
    return ctx.triggered_id["index"]


# "Reset graph": back to the default network graph
@callback(
    Output("graph-layout-dropdown", "children", allow_duplicate=True),
    Output("dd_nds", "children", allow_duplicate=True),
    Output("dd_nclr", "children", allow_duplicate=True),
    Output("dd_egs", "children", allow_duplicate=True),
    Output("dd_eclr", "children", allow_duplicate=True),
    Output("node_color_input", "value", allow_duplicate=True),
    Output("edge_color_input", "value", allow_duplicate=True),
    Output("label_size_input", "value"),
    Output("treat_name_input", "value"),
    Output("size_scale_input", "value"),
    Input("network-reset", "n_clicks"),
    prevent_initial_call=True,
)
def reset_network_graph(n_clicks):
    if not n_clicks:
        raise exceptions.PreventUpdate
    # layout, node size, node colour, edge size, edge colour, custom colours, font size, search
    return "Circle", "Tot randomized", "", "Number of studies", "", None, None, "", "", 1


# Deselect everything and re-fit the diagram after a reset
clientside_callback(
    """
    function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        var el = document.getElementById('cytoscape');
        var cy = el && el._cyreg && el._cyreg.cy;
        if (cy) {
            cy.elements().unselect();
            // Once the default styles (smaller nodes, no labels) are applied, lay the circle out again
            // so it is sized for them and fits the frame (cytoscape will not zoom out below minZoom).
            setTimeout(function() {
                cy.layout({name: 'circle', fit: true, padding: 30, animate: false}).run();
            }, 1500);
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("network-reset", "title"),
    Input("network-reset", "n_clicks"),
    prevent_initial_call=True,
)


# "Grouping by class" is only available when intervention classes were provided in setup
@callback(
    Output("dd_nclr_class", "disabled"),
    Output("dd_nclr_class", "children"),
    Input("net_data_STORAGE", "data"),
)
def toggle_group_by_class(data):
    from tools.utils import get_net_data_json

    has_classes = False
    if data:
        try:
            nd = pd.read_json(get_net_data_json(data), orient="split")
            has_classes = all(c in nd.columns and nd[c].notna().any() for c in ("treat_class1", "treat_class2"))
        except Exception:
            has_classes = False
    if has_classes:
        return False, "Grouping by class"
    return True, "Grouping by class (add intervention classes in Setup)"


# Legend: which class each node colour represents, shown while "Grouping by class" is selected
@callback(
    Output("network-class-legend", "children"),
    Output("network-class-legend", "style"),
    Input("cytoscape", "elements"),
    Input("dd_nclr", "children"),
)
def update_class_legend(elements, node_colour):
    hidden = {"display": "none"}
    if node_colour != "By class" or not elements:
        return None, hidden
    colour_by_class = {}
    for el in elements:
        data = el.get("data", {})
        if "source" in data or not el.get("classes") or data.get("class_name") is None:
            continue
        colour_by_class.setdefault(data["class_name"], el["classes"].replace(" ", ""))
    if not colour_by_class:
        return None, hidden
    items = [
        html.Span(
            [html.Span(className="results-class-dot", style={"background": colour}), name],
            className="results-class-item",
        )
        for name, colour in sorted(colour_by_class.items(), key=lambda kv: kv[0].lower())
    ]
    return [html.Span("Classes", className="results-class-title")] + items, {"display": "flex"}


# One "Download" button per results box: tables use the app's existing exports (their own
# buttons are hidden), otherwise the visible graphs are saved as PNG images.
clientside_callback(
    """
    function(nUpper, nLower, figureFormat, tableFormat) {
        var trig = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || '';
        var figFmt = figureFormat || 'png';
        var tabFmt = tableFormat || 'csv';
        var box = document.getElementById(trig.indexOf('lower-download') === 0 ? 'one-half-3' : 'one-half-2');
        if (!box) { return window.dash_clientside.no_update; }
        var visible = function(el) { return !!(el.offsetParent || (el.parentElement && el.parentElement.offsetParent)); };
        // tables: existing export buttons (hidden) - league tables, direct and indirect evidence (all), data tables
        var exports = Array.prototype.slice.call(box.querySelectorAll(
            '#league-export, #league-export-both, #btn-netsplit-all, .dash-spreadsheet-menu button.export, button.export'
        )).filter(function(b) { return b.parentElement && b.parentElement.offsetParent !== null; });
        var seen = [];
        exports = exports.filter(function(b) { if (seen.indexOf(b) >= 0) { return false; } seen.push(b); return true; });
        // consistency box: the direct and indirect evidence file already contains the design-by-treatment result
        if (exports.some(function(b) { return b.id === 'btn-netsplit-all'; })) {
            exports = exports.filter(function(b) { return !b.closest('#consistency-table'); });
        }
        // data grids (AG Grid, Converted / Imported Data): their CSV export
        var grids = ['datatable-upload-container', 'datatable-raw-container'].filter(function(id) {
            var g = document.getElementById(id); return g && box.contains(g) && g.offsetParent !== null;
        });
        if (grids.length) {
            grids.forEach(function(id) { window.dash_clientside.set_props(id, {exportDataAsCsv: true}); });
            return window.dash_clientside.no_update;
        }
        if (exports.length) {
            // data tables (dash_table): switch their built-in export to the chosen table format first
            // (only tables that already have a built-in export: data tables and the consistency table)
            box.querySelectorAll('.dash-table-container').forEach(function(t) {
                var holder = t.closest('[id]');
                if (holder && holder.id && t.querySelector('button.export')) {
                    window.dash_clientside.set_props(holder.id, {export_format: tabFmt});
                }
            });
            exports.forEach(function(b, i) { setTimeout(function() { b.click(); }, 300 + i * 400); });
            return window.dash_clientside.no_update;
        }
        // graphs: every visible plotly figure in the box
        var graphs = Array.prototype.slice.call(box.querySelectorAll('.js-plotly-plot'))
            .filter(function(g) { return g.offsetParent !== null; });
        graphs.forEach(function(g, i) {
            var name = (g.parentElement && g.parentElement.id) || g.id || ('nmastudio-graph-' + (i + 1));
            setTimeout(function() {
                // figures can ask for a title in the downloaded image only (e.g. the reference
                // treatment of the network forest plot, shown above the plot on the page)
                var extra = g.layout && g.layout.meta && g.layout.meta.nmaDownloadTitle;
                if (extra) {
                    var fl = g._fullLayout || {};
                    var layout = Object.assign({}, g.layout, {
                        paper_bgcolor: '#ffffff', plot_bgcolor: '#ffffff',  // white, never transparent
                        title: {text: '<b>' + extra + '</b>', x: 0.01, xref: 'container', xanchor: 'left',
                                y: 1, yref: 'container', yanchor: 'top', pad: {t: 8}, font: {size: 15}},
                        margin: Object.assign({}, g.layout.margin, {t: ((g.layout.margin || {}).t || 30) + 34}),
                        width: fl.width, height: (fl.height || 400) + 34,
                    });
                    window.Plotly.downloadImage({data: g.data, layout: layout},
                        {format: figFmt, scale: 3, filename: name, width: fl.width, height: (fl.height || 400) + 34});
                } else {
                    window.Plotly.downloadImage(g, {format: figFmt, scale: 3, filename: name});
                }
            }, i * 400);
        });
        return window.dash_clientside.no_update;
    }
    """,
    Output("upper-download", "title"),
    Input("upper-download", "n_clicks"),
    Input("lower-download", "n_clicks"),
    State("download-figure-format", "value"),
    State("download-table-format", "value"),
    prevent_initial_call=True,
)


# Graphs/tables that need two outcomes show an explanation instead when there is only one
@callback(
    Output("result_page", "className"),
    Input("number_outcomes_STORAGE", "data"),
)
def flag_single_outcome(number_outcomes):
    base = "app__container nma-modern nma-results"
    try:
        n = int(number_outcomes or 0)
    except (TypeError, ValueError):
        n = 0
    return base + (" single-outcome" if n == 1 else "")


LAYOUT_OPTIONS = ["Circle", "Cose", "Cola", "Spread"]  # cytoscape layout names (see Graph Options menu)


@callback(
    [Output("graph-layout-dropdown", "children")],
    [Input(f"dd_ngl_{name.lower()}", "n_clicks_timestamp") for name in LAYOUT_OPTIONS],
    prevent_initial_call=True,
)
def which_dd_nds_layout(*times):
    clicked = [t or 0 for t in times]
    return [LAYOUT_OPTIONS[clicked.index(max(clicked))]]


#################################################################
############### Bootstrap MODALS callbacks ######################
#################################################################


# ----- node color modal -----#
@callback(
    Output("modal", "is_open"),
    [
        Input("open_modal_dd_nclr_input", "n_clicks"),
        Input("close_modal_dd_nclr_input", "n_clicks"),
    ],
)
def toggle_modal_node_color(open_t, close):
    if open_t:
        return True
    if close:
        return False
    return False


# ----- edge color modal -----#
@callback(
    Output("modal_edge", "is_open"),
    [
        Input("open_modal_dd_eclr_input", "n_clicks"),
        Input("close_modal_dd_eclr_input", "n_clicks"),
    ],
)
def toggle_modal_edge(open_t, close):
    if open_t:
        return True
    if close:
        return False
    return False


# ---------------------------------- INITIAL DATA SELECTION and ALL NMA RUNS (in MODALS) ---------------------------------------#


# REMOVED: These setup-specific callbacks belong in setup.py only
# Results page should only read from STORAGE and display plots
# NOTE: Data upload callbacks are now in pages/setup.py

# @callback(
#     [
#         Output("select_effect_modifier", "style"),
#         Output("arrow_step3", "style"),
#         Output("effect_modifier_select", "style"),
#     ],
#     Input({"type": "variableselectors", "index": ALL}, "value"),
# )
# def modal_ENABLE_UPLOAD_button(variableselectors):
#     ...

# @callback(
#     [
#         Output("upload_modal_data2", "disabled"),
#         Output("run_button", "style"),
#         Output("arrow_step4", "style"),
#     ],
#     [Input("effect_modifier_checkbox", "value"), Input("no_effect_modifier", "value")],
# )
# def modal_ENABLE_UPLOAD_button(effect_mod, no_effect_mod):
#     ...


OUTPUTS_STORAGE_IDS = list(STORAGE_SCHEMA.keys())
# TO UNCOMMENT
# @callback([Output(id, 'data') for id in OUTPUTS_STORAGE_IDS] + [Output('token-not-found-alert','children'),
# Output("output_username", "children"),
# Output("output_token", "children"),
# Output('button-token','disabled')],
# [Input("submit_modal_data", "n_clicks"),
# Input('reset_project','n_clicks'),
# #    Input("username-token-upload", "data"),
# Input("button-token", "n_clicks"),
# Input("input-token-load", "value"),
# Input("load-project", "n_clicks"),
# Input("datatable-filename-upload", "data"),
# ],
# [ State("input-username", "value")]+[State('TEMP_'+id, 'data') for id in OUTPUTS_STORAGE_IDS]+[State('number-outcomes', 'value')],
# prevent_initial_call=True
# )
# def modal_SUBMIT_button(submit, reset_btn,
# # token_data,
# token_btn,
# token_data_load, token_load_btn,
# filename,
# input_token,
# TEMP_raw_data_STORAGE,
# TEMP_net_data_STORAGE,
# TEMP_consistency_data_STORAGE,
# # TEMP_user_elements_STORAGE,
# TEMP_forest_data_STORAGE,
# TEMP_forest_data_prws_STORAGE,
# TEMP_ranking_data_STORAGE,
# TEMP_funnel_data_STORAGE,
# TEMP_league_table_data_STORAGE,
# TEMP_net_split_data_STORAGE,
# TEMP_net_split_ALL_data_STORAGE,
# num_out
# ):
# return __modal_SUBMIT_button_new(submit, reset_btn,
# # token_data,
# token_btn,
# token_data_load, token_load_btn,
# filename,
# input_token,
# TEMP_raw_data_STORAGE,
# TEMP_net_data_STORAGE,
# TEMP_consistency_data_STORAGE,
# # TEMP_user_elements_STORAGE,
# TEMP_forest_data_STORAGE,
# TEMP_forest_data_prws_STORAGE,
# TEMP_ranking_data_STORAGE,
# TEMP_funnel_data_STORAGE,
# TEMP_league_table_data_STORAGE,
# TEMP_net_split_data_STORAGE,
# TEMP_net_split_ALL_data_STORAGE,
# num_out
# )


@callback(
    Output("dropdown-effectmod", "options"),
    [Input("effect_modifiers_STORAGE", "data"), Input("results_tabs", "value")],
)
def update_dropdown_effect_mod(stored_modifiers, tab_value):
    """Populate effect modifier dropdown from stored data"""
    print(
        f"[DEBUG] update_dropdown_effect_mod called with: {stored_modifiers}, tab: {tab_value}"
    )
    print(f"[DEBUG] Type: {type(stored_modifiers)}")

    # Use stored effect modifiers (list format is standard)
    if stored_modifiers:
        # Handle list structure (standard format)
        if isinstance(stored_modifiers, list):
            modifier_list = stored_modifiers
        # Handle dict structure for backward compatibility: {"modifiers": ["age", "bmi", ...]}
        elif isinstance(stored_modifiers, dict) and "modifiers" in stored_modifiers:
            modifier_list = stored_modifiers["modifiers"]
        else:
            modifier_list = []

        if modifier_list:
            result = [
                {"label": "{}".format(modifier), "value": modifier}
                for modifier in modifier_list
            ]
            print(f"[DEBUG] Returning options: {result}")
            return result

    # Default: return empty list
    print("[DEBUG] Returning empty list")
    return []


### -------------------------------------------- EXPAND CALLBACKS ----------------------------------------------- ###

# ----- data expand modal -----#


# After any expand / zoom-out click the network panel changes size (e.g. it grows down
# next to the zoomed-out lower panel). Cytoscape keeps the old node positions, so re-fit
# the network to the new panel size once the layout has settled.
clientside_callback(
    """
    function() {
        setTimeout(function() {
            var el = document.getElementById('cytoscape');
            var cy = el && el._cyreg && el._cyreg.cy;
            if (cy) { cy.resize(); cy.fit(undefined, 30); }
        }, 400);
        return window.dash_clientside.no_update;
    }
    """,
    Output("network_refit_RUN", "data"),
    Input("data-expand", "n_clicks"),
    Input("data-zoomout", "n_clicks"),
    Input("data-expand1", "n_clicks"),
    Input("data-zoomout1", "n_clicks"),
    Input("network-expand", "n_clicks"),
    Input("network-zoomout", "n_clicks"),
    prevent_initial_call=True,
)


@callback(
    Output("one-half-1", "style"),
    Output("one-half-2", "style"),
    Output("data-expand", "style"),
    Output("data-zoomout", "style"),
    Output("data-expand1", "style"),
    Output("data-zoomout1", "style"),
    Output("network-expand", "style"),
    Output("network-zoomout", "style"),
    Output("one-half-3", "style"),
    Output("cytoscape", "style"),
    Input("data-expand", "n_clicks_timestamp"),
    Input("data-zoomout", "n_clicks_timestamp"),
    Input("data-expand1", "n_clicks_timestamp"),
    Input("data-zoomout1", "n_clicks_timestamp"),
    Input("network-expand", "n_clicks_timestamp"),
    Input("network-zoomout", "n_clicks_timestamp"),
    State("one-half-2", "style"),
    State("one-half-3", "style"),
)
def toggle_expand_views(
    expand, zoomout, expand1, zoomout1, expand_plot, zoomout_plot, results_style, lower_style
):
    style_display = {"display": "block"}
    style_no_display = {"display": "none"}
    style_expand_width = {"width": "93.4%", "margin-left": "3.3%"}
    style_width = {"width": "50.6%"}
    style = {"display": "inline-block"}
    style_no = {"display": "none"}
    style_height = {"display": "block", "height": "100%"}
    style_neplot = {
        "height": "50vh",   # smaller by default; the handle at the bottom of the panel makes it taller
        "width": "100%",
        "margin-top": "10px",
        "z-index": "999",
    }
    style_neplot_expand = {
        "height": "75vh",
        "width": "100%",
        "margin-top": "10px",
        "z-index": "999",
    }
    style_neplot_down = {
        "height": "95%",
        "width": "100%",
        "margin-top": "10px",
        "z-index": "999",
    }

    # start: the network graph on the left, the two results boxes on the right (one under the other), each with its
    # own "Expand window" (as on the CINeMA evaluation page)
    if not ctx.triggered_id:
        return (
            style_display,
            style_width,
            style,
            style_no,
            style,
            style_no,
            style,
            style_no,
            style_width,
            style_neplot,
        )

    # Outputs: 0 one-half-1, 1 one-half-2, 2 data-expand, 3 data-zoomout,
    #          4 data-expand1, 5 data-zoomout1, 6 network-expand, 7 network-zoomout,
    #          8 one-half-3, 9 cytoscape.
    # The top panels (network / results) and the lower panel are expanded independently:
    # each button only changes its own panel, the other one keeps its current state.
    keep = no_update
    triggered_button_id = ctx.triggered_id.split(".")[0]
    # current state of the other panels
    lower_is_small = (lower_style or {}).get("width") == "50.6%"
    results_expanded = (results_style or {}).get("width") == "93.4%"

    # ---- top panels ----
    if triggered_button_id == "network-expand":
        return (
            style_expand_width,   # network panel full width
            style_no_display,     # results panel hidden
            style,
            style_no,
            keep,
            keep,
            style_no,
            style,
            keep,                 # lower panel unchanged
            style_neplot_expand,
        )

    if triggered_button_id == "network-zoomout":
        return (
            style_display,
            style_width,
            style,
            style_no,
            keep,
            keep,
            style,
            style_no,
            keep,
            style_neplot,
        )

    if triggered_button_id == "data-expand":
        return (
            # network panel: next to a zoomed-out lower panel, or below both boxes when both are expanded
            style_display,
            style_expand_width,   # results panel full width
            style_no,
            style,
            keep,
            keep,
            style,
            style_no,
            keep,
            style_neplot,
        )

    if triggered_button_id == "data-zoomout":
        return (
            style_display,
            style_width,
            style,
            style_no,
            keep,
            keep,
            style,
            style_no,
            keep,
            style_neplot,
        )

    # ---- lower panel ----
    if triggered_button_id == "data-zoomout1":
        return (
            # results panel expanded: show the network panel next to the smaller lower panel
            style_display if results_expanded else keep,
            keep, keep, keep,
            style,                # show "expand" icon
            style_no,             # hide "zoom out" icon
            keep, keep,
            style_width,          # lower panel half width (next to the network panel)
            keep,
        )

    if triggered_button_id == "data-expand1":
        return (
            # results panel expanded too: the network panel goes below both boxes
            style_display if results_expanded else keep,
            keep, keep, keep,
            style_no,
            style,
            keep, keep,
            style_expand_width,   # lower panel full width
            keep,
        )

    return tuple(keep for _ in range(10))


# Network summary popover: opens/closes on the button (its own click trigger); the "×" closes it
@callback(
    Output("modal_info", "is_open"),
    Input("close_modal_info", "n_clicks"),
    prevent_initial_call=True,
)
def close_network_summary(n_clicks):
    if not n_clicks:
        raise exceptions.PreventUpdate
    return False


###############################################################################
################### EXPORT TO CSV ON CLICK BUTTON ############################
###############################################################################


@callback(
    Output("download_datatable", "data"),
    [Input("data-export", "n_clicks"), State("datatable-upload-container", "rowData"),
     State("datatable-upload-container", "columnDefs")],
    prevent_initial_call=True,
)
def generate_csv(n_nlicks, data, coldefs=None):
    df = pd.DataFrame(data or []).rename(columns={c["field"]: c["headerName"] for c in (coldefs or [])})
    return dash.dcc.send_data_frame(df.to_csv, filename="data_wide.csv")


# Export all consistency/netsplit data
@callback(
    Output("download_consistency_all", "data"),
    [
        Input("btn-netsplit-all", "n_clicks"),
        State("net_split_ALL_data_STORAGE", "data"),
        State("download-table-format", "value"),
        State("_outcome_select", "value"),
        State("consistency_data_STORAGE", "data"),
        State("forest_data_STORAGE", "data"),
    ],
    prevent_initial_call=True,
)
def generate_csv_consistency(n_clicks, consistencydata_all, table_format, outcome_idx, global_data, forest_data):
    # the outcome selected on the page (it used to be always the first one); one file with the
    # design-by-treatment result and the side-splitting table
    return __generate_csv_consistency(n_clicks, int(outcome_idx or 0), consistencydata_all, table_format,
                                      global_data, forest_data)


# Export netsplit table (xlsx with colors)
@callback(
    Output("download_consistency", "data"),
    [
        Input("consistency-export", "n_clicks"),
        State("netsplit_table-container", "data"),
    ],
    prevent_initial_call=True,
)
def generate_xlsx_netsplit(n_clicks, consistencydata):
    return __generate_xlsx_netsplit(n_clicks, consistencydata)


#### xlsx colors league table
@callback(
    Output("download_leaguetable", "data"),
    [Input("league-export", "n_clicks"), State("league_table", "children"),
     State("download-table-format", "value")],
    prevent_initial_call=True,
)
def generate_xlsx_league(n_clicks, leaguedata, table_format):
    return __generate_xlsx_league(n_clicks, leaguedata, table_format)


@callback(
    Output("download_leaguetable_both", "data"),
    [Input("league-export-both", "n_clicks"), State("league_table_both", "children"),
     State("download-table-format", "value")],
    prevent_initial_call=True,
)
def generate_xlsx_league_both(n_clicks, leaguedata, table_format):
    return __generate_xlsx_league(n_clicks, leaguedata, table_format)


@callback(
    Output("download_leaguetable_modal", "data"),
    [
        Input("league-export-modal", "n_clicks"),
        State("modal_league_table_data", "children"),
    ],
    prevent_initial_call=True,
)
def generate_xlsx_league_modal(n_clicks, leaguedata):
    return __generate_xlsx_league(n_clicks, leaguedata)


#############################################################################
############################# TOGGLE SECTION ################################
#############################################################################


# UNCOMMENT
# ### -------------- toggle switch league table ---------------- ###
# @callback([Output("cinemaswitchlabel1", "style"),
# Output("cinemaswitchlabel2", "style")],
# [Input("rob_vs_cinema", "value")])
# def color_leaguetable_toggle(toggle_value):
# style1 = {'color': '#808484' if toggle_value else '#5a87c4', 'font-size': '12px',
# 'display': 'inline-block', 'margin': 'auto', 'padding-left': '10px'}
# style2 = {'color': '#5a87c4' if toggle_value else '#808484', 'font-size': '12px',
# 'display': 'inline-block', 'margin': 'auto', 'padding-right': '0px', }
# return style1, style2

# ### -------------- toggle switch funnel plot ---------------- ###
# @callback([Output("funnelswitchlabel1", "style"),
# Output("funnelswitchlabel2", "style")],
# [Input("toggle_funnel_direction", "value")])
# def color_funnel_toggle(toggle_value):
# style1 = {'color': 'gray' if toggle_value else '#5a87c4',
# 'display': 'inline-block', 'margin': 'auto', 'padding-left': '20px', 'font-size':'11px'}
# style2 = {'color': '#5a87c4' if toggle_value else 'gray',
# 'display': 'inline-block', 'margin': 'auto', 'padding-right': '20px', 'font-size':'11px'}
# return style1, style2

# ### -------------- toggle switch consistency ---------------- ###
# @callback([Output("consistencyswitchlabel1", "style"),
# Output("consistencyswitchlabel2", "style")],
# [Input("toggle_consistency_direction", "value")])
# def color_funnel_toggle(toggle_value):
# style1 = {'color': 'gray' if toggle_value else '#5a87c4',
# 'display': 'inline-block', 'margin': 'auto', 'padding-left': '20px', 'font-size':'11px'}
# style2 = {'color': '#5a87c4' if toggle_value else 'gray',
# 'display': 'inline-block', 'margin': 'auto', 'padding-right': '20px', 'font-size':'11px'}
# return style1, style2


#############################################################################
######################### DISABLE TOGGLE SWITCHES ###########################
#############################################################################
###############overall information##################


@callback(
    [
        Output("numstudies", "children"),
        Output("numtreat", "children"),
        Output("numcompar", "children"),
        Output("numcom_without", "children"),
        Output("numparticipants", "children"),
    ],
    Input("net_data_STORAGE", "data"),
    Input("_outcome_select", "value"),
    State("outcome_names_STORAGE", "data"),
)
def infor_overall(data, outcome_idx, outcome_names):
    from tools.utils import get_net_data_json

    if not data:
        raise exceptions.PreventUpdate

    def stat(value, label):
        return [html.Span(f"{value}", className="results-stat-value"), html.Span(label, className="results-stat-label")]

    net_data = pd.read_json(get_net_data_json(data), orient="split").round(3)
    n_studies = len(net_data.studlab.unique())
    num_study = f"Number of studies: {n_studies}"

    combined_treats = pd.concat([net_data["treat1"], net_data["treat2"]])
    n_treat = combined_treats.nunique()
    num_treat = f"Number of treatments: {n_treat}"

    unique_combinations = list(itertools.combinations(combined_treats.unique(), 2))
    num_unique_combinations = len(unique_combinations)

    net_data["treat_combine"] = list(zip(net_data["treat1"], net_data["treat2"]))
    unique_combinations = set(net_data["treat_combine"])
    n_com = len(unique_combinations)

    num_com = f"Number of comparisons with direct evidence: {n_com}"

    n_com_without = num_unique_combinations - n_com
    num_com_without = f"Number of comparisons without direct evidence: {n_com_without}"

    # participants for the selected outcome (same count as on the NMA-KIT page)
    from tools.utils import count_participants

    k = int(outcome_idx or 0) + 1
    names = outcome_names if isinstance(outcome_names, list) else []
    outcome_label = names[k - 1] if k - 1 < len(names) and names[k - 1] else f"outcome {k}"
    total = count_participants(net_data, outcome_idx)
    n_participants = f"{total:,}" if total is not None else "–"

    return (
        stat(n_studies, "studies"),
        stat(n_treat, "interventions"),
        stat(n_com, "comparisons with direct evidence"),
        stat(n_com_without, "comparisons without direct evidence"),
        stat(n_participants, f"participants ({outcome_label})"),
    )


###########################results selection###########################################
@callback(
    [
        Output("data_tab", "style"),
        Output("trans_tab", "style"),
        Output("forest_tab", "style"),
        Output("tab2", "style"),  # Pairwise tab in results_tabs2
        Output("league_tab", "style"),
        Output("league_tab_both", "style"),
        Output("consis_tab", "style"),
        Output("funnel_tab", "style"),
        Output("ranking_tab", "style"),
        Output("results_tabs", "value"),
        Output("results_tabs2", "value"),
    ],
    Input("result_selected", "value"),
)
def results_display(selected):
    """Display tabs based on result selection dropdown.

    Options:
        0 - Data & Transitivity: show data_tab and trans_tab
        1 - Forest plots: show forest_tab and tab2 (pairwise)
        2 - League tables: show league_tab and league_tab_both
        3 - Ranking: show ranking_tab only
        4 - Consistency & Reporting bias: show consis_tab and funnel_tab
    """
    style_display = {
        "color": "grey",
        "display": "flex",
        "justify-content": "center",
        "align-items": "center",
    }
    style_no_display = {
        "color": "grey",
        "display": "none",
        "justify-content": "center",
        "align-items": "center",
    }

    # Option 0: Data & Transitivity
    if selected == 0:
        return (
            style_display,  # data_tab
            style_display,  # trans_tab
            style_no_display,  # forest_tab
            style_no_display,  # tab2 (pairwise)
            style_no_display,  # league_tab
            style_no_display,  # league_tab_both
            style_no_display,  # consis_tab
            style_no_display,  # funnel_tab
            style_no_display,  # ranking_tab
            "data_tab",  # results_tabs value
            "trans_tab",  # results_tabs2 value
        )

    # Option 1: Forest plots
    elif selected == 1:
        return (
            style_no_display,  # data_tab
            style_no_display,  # trans_tab
            style_display,  # forest_tab
            style_display,  # tab2 (pairwise)
            style_no_display,  # league_tab
            style_no_display,  # league_tab_both
            style_no_display,  # consis_tab
            style_no_display,  # funnel_tab
            style_no_display,  # ranking_tab
            "forest_tab",  # results_tabs value
            "tab2",  # results_tabs2 value
        )

    # Option 2: League tables
    elif selected == 2:
        return (
            style_no_display,  # data_tab
            style_no_display,  # trans_tab
            style_no_display,  # forest_tab
            style_no_display,  # tab2 (pairwise)
            style_display,  # league_tab
            style_display,  # league_tab_both
            style_no_display,  # consis_tab
            style_no_display,  # funnel_tab
            style_no_display,  # ranking_tab
            "league_tab",  # results_tabs value
            "league_tab_both",  # results_tabs2 value
        )

    # Option 3: Ranking
    elif selected == 3:
        return (
            style_no_display,  # data_tab
            style_no_display,  # trans_tab
            style_no_display,  # forest_tab
            style_no_display,  # tab2 (pairwise)
            style_no_display,  # league_tab
            style_no_display,  # league_tab_both
            style_no_display,  # consis_tab
            style_no_display,  # funnel_tab
            style_display,  # ranking_tab
            "ranking_tab",  # results_tabs value
            "rankogram_tab",  # results_tabs2 value: the rankograms in the lower box
        )

    # Option 4: Consistency & Reporting bias
    elif selected == 4:
        return (
            style_no_display,  # data_tab
            style_no_display,  # trans_tab
            style_no_display,  # forest_tab
            style_no_display,  # tab2 (pairwise)
            style_no_display,  # league_tab
            style_no_display,  # league_tab_both
            style_display,  # consis_tab
            style_display,  # funnel_tab
            style_no_display,  # ranking_tab
            "consis_tab",  # results_tabs value
            "funnel_tab",  # results_tabs2 value
        )

    # Default: show Data & Transitivity
    return (
        style_display,
        style_display,
        style_no_display,
        style_no_display,
        style_no_display,
        style_no_display,
        style_no_display,
        style_no_display,
        style_no_display,
        "data_tab",
        "trans_tab",
    )


## -------------------------------------------- INFO WINDOW CALLBACK ----------------------------------------------- ##


# One "i" button per box (network / top results / bottom results). The window shows all the
# explanations for that box, for the section currently chosen in "Show".
@callback(
    Output("panel-info-modal", "is_open"),
    Output("panel-info-title", "children"),
    Output("panel-info-body", "children"),
    Input({"type": "panel-info-button", "index": ALL}, "n_clicks"),
    Input("panel-info-close", "n_clicks"),
    State("result_selected", "value"),
    prevent_initial_call=True,
)
def open_panel_info(_buttons, _close, selected):
    trig = ctx.triggered_id
    if trig == "panel-info-close":
        return False, no_update, no_update
    if not isinstance(trig, dict) or not ctx.triggered or not ctx.triggered[0]["value"]:
        raise exceptions.PreventUpdate
    title, body = panel_info_content(trig["index"], selected)
    return True, title, body


## -------------------------------------------- END INFOBOXES CALLBACKS ----------------------------------------------- ##


## -------------------------------------------- CINEMA UPLOAD CALLBACKS ----------------------------------------------- ##


### ----- CINeMA filename display for single outcome league table ------ ###
@callback(
    Output("cinema-filename-display", "children"),
    [
        Input("_outcome_select", "value"),
        Input("cinema_net_data_STORAGE", "data"),
    ],
    [
        State("cinema_filename_STORAGE", "data"),
    ],
)
def update_cinema_filename_display(outcome_idx, cinema_data, cinema_filenames):
    """
    Display CINeMA filename if data exists for the selected outcome.
    """
    if outcome_idx is None:
        outcome_idx = 0
    else:
        outcome_idx = int(outcome_idx)
    
    # Check if CINeMA data exists for this outcome
    if cinema_data and isinstance(cinema_data, list) and len(cinema_data) > outcome_idx:
        if cinema_data[outcome_idx] is not None and cinema_data[outcome_idx] != "":
            # Get filename if available
            if cinema_filenames and isinstance(cinema_filenames, list) and len(cinema_filenames) > outcome_idx:
                if cinema_filenames[outcome_idx]:
                    return f"✓ Loaded: {cinema_filenames[outcome_idx]}"
    
    return ""


### ----- upload CINeMA data file (single outcome league table) ------ ###
# @callback(
#     [
#         Output("cinema_net_data_STORAGE", "data"),
#         Output("file2-list", "children"),
#     ],
#     [
#         Input("datatable-secondfile-upload", "contents"),
#     ],
#     [
#         State("datatable-secondfile-upload", "filename"),
#         State("cinema_net_data_STORAGE", "data"),
#         State("_outcome_select", "value"),
#         State("number_outcomes_STORAGE", "data"),
#     ],
#     prevent_initial_call=True,
# )
# def upload_cinema_single_outcome(
#     contents, filename, cinema_net_data, outcome_idx, number_outcomes
# ):
#     """
#     Upload CINeMA report for single outcome league table.
#     Stores the CINeMA data in cinema_net_data_STORAGE as a list (one entry per outcome).
#     Only stores valid CINeMA files (with required columns).
#     Data is persisted to localStorage.
#     """
#     from tools.utils import parse_contents
#     from tools.functions_cinema import validate_cinema_csv

#     if contents is None:
#         raise PreventUpdate

#     # Default outcome index
#     if outcome_idx is None:
#         outcome_idx = 0

#     # Get number of outcomes
#     if number_outcomes is None or number_outcomes < 1:
#         number_outcomes = 1

#     try:
#         # Parse uploaded file
#         cinema_df = parse_contents(contents, filename)

#         # Validate CINeMA CSV format
#         is_valid, error_msg = validate_cinema_csv(cinema_df)
#         if not is_valid:
#             print(f"CINeMA validation failed for {filename}: {error_msg}")
#             # Return existing data unchanged, show error message
#             return cinema_net_data if cinema_net_data else [], html.Span(
#                 f"Invalid file: {error_msg}", style={"color": "red", "fontSize": "12px"}
#             )

#         # Initialize storage list if empty
#         if cinema_net_data is None or not isinstance(cinema_net_data, list):
#             cinema_net_data = [None] * number_outcomes
#         else:
#             # Make a copy to avoid mutating the original
#             cinema_net_data = list(cinema_net_data)

#         # Ensure list is long enough
#         while len(cinema_net_data) <= outcome_idx:
#             cinema_net_data.append(None)

#         # Store at correct outcome index
#         cinema_net_data[outcome_idx] = cinema_df.to_json(orient="split")

#         return cinema_net_data, html.Span(
#             f"Loaded: {filename}",
#             style={"color": "green", "fontSize": "12px"},
#         )

#     except Exception as e:
#         print(f"Error uploading CINeMA file: {e}")
#         return cinema_net_data if cinema_net_data else [], html.Span(
#             f"Error: {str(e)}", style={"color": "red", "fontSize": "12px"}
#         )

# @callback(
#     [
#         Output("cinema_net_data_STORAGE", "data"),
#         Output({"type": "uploaded_cinema", "index": ALL}, "children"),
#     ],
#     Input({"type": "cinemafile", "index": ALL}, "contents"),
#     State({"type": "cinemafile", "index": ALL}, "filename"),
#     State("number_outcomes_STORAGE", "data"),
#     prevent_initial_call=True,
# )
# def upload_cinema_files(
#     contents_list, filename_list, number_outcomes
# ):
#     from tools.utils import parse_contents
#     from tools.functions_cinema import validate_cinema_csv
#     number_outcomes = int(number_outcomes or 0)
#     if number_outcomes is None or number_outcomes < 1:
#         raise PreventUpdate
#     # Initialize storage
 
#     cinema_net_data = [None] * number_outcomes

#     # Initialize filename display
#     uploaded_labels = [""] * number_outcomes

#     for idx, contents in enumerate(contents_list):
#         if contents is None:
#             continue

#         try:
#             cinema_df = parse_contents(contents, filename_list[idx])

#             is_valid, error_msg = validate_cinema_csv(cinema_df)
#             if not is_valid:
#                 print(f"CINeMA validation failed for {filename_list[idx]}: {error_msg}")
#                 continue

#             cinema_net_data[idx] = cinema_df.to_json(orient="split")
#             uploaded_labels[idx] = f"Loaded: {filename_list[idx]}"

#         except Exception as e:
#             print(f"Error uploading CINeMA file for outcome {idx}: {e}")
    
#     return cinema_net_data, uploaded_labels



### ----- upload CINeMA data files (both outcomes league table) ------ ###
# @callback(
#     [
#         Output("cinema_net_data_STORAGE2", "data"),
#         Output("file-list-out1", "children"),
#         Output("file-list-out2", "children"),
#     ],
#     [
#         Input("datatable-secondfile-upload-1", "contents"),
#         Input("datatable-secondfile-upload-2", "contents"),
#     ],
#     [
#         State("datatable-secondfile-upload-1", "filename"),
#         State("datatable-secondfile-upload-2", "filename"),
#         State("cinema_net_data_STORAGE2", "data"),
#     ],
#     prevent_initial_call=True,
# )
# def upload_cinema_both_outcomes(
#     contents1, contents2, filename1, filename2, cinema_net_data2
# ):
#     """
#     Upload CINeMA reports for both outcomes league table.
#     Stores CINeMA data in cinema_net_data_STORAGE2 as a list [outcome1_json, outcome2_json].
#     Only stores valid CINeMA files (with required columns).
#     Data is persisted to localStorage.
#     """
#     from tools.utils import parse_contents
#     from tools.functions_cinema import validate_cinema_csv

#     # Determine which input triggered the callback
#     triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]

#     # Initialize storage list if empty [outcome1, outcome2]
#     if cinema_net_data2 is None or not isinstance(cinema_net_data2, list):
#         cinema_net_data2 = [None, None]
#     else:
#         # Make a copy to avoid mutating the original
#         cinema_net_data2 = list(cinema_net_data2)

#     # Ensure list has at least 2 elements
#     while len(cinema_net_data2) < 2:
#         cinema_net_data2.append(None)

#     file1_msg = ""
#     file2_msg = ""

#     try:
#         # Process file 1 if uploaded (for outcome 1)
#         if (
#             "datatable-secondfile-upload-1.contents" in triggered
#             and contents1 is not None
#         ):
#             cinema_df1 = parse_contents(contents1, filename1)
#             # Validate CINeMA CSV format
#             is_valid, error_msg = validate_cinema_csv(cinema_df1)
#             if is_valid:
#                 cinema_net_data2[0] = cinema_df1.to_json(orient="split")
#                 file1_msg = html.Span(
#                     f"Loaded: {filename1}",
#                     style={"color": "green", "fontSize": "12px"},
#                 )
#             else:
#                 file1_msg = html.Span(
#                     f"Invalid: {error_msg}", style={"color": "red", "fontSize": "12px"}
#                 )

#         # Process file 2 if uploaded (for outcome 2)
#         if (
#             "datatable-secondfile-upload-2.contents" in triggered
#             and contents2 is not None
#         ):
#             cinema_df2 = parse_contents(contents2, filename2)
#             # Validate CINeMA CSV format
#             is_valid, error_msg = validate_cinema_csv(cinema_df2)
#             if is_valid:
#                 cinema_net_data2[1] = cinema_df2.to_json(orient="split")
#                 file2_msg = html.Span(
#                     f"Loaded: {filename2}",
#                     style={"color": "green", "fontSize": "12px"},
#                 )
#             else:
#                 file2_msg = html.Span(
#                     f"Invalid: {error_msg}", style={"color": "red", "fontSize": "12px"}
#                 )

#         return cinema_net_data2, file1_msg, file2_msg

#     except Exception as e:
#         print(f"Error uploading CINeMA files: {e}")
#         return (
#             cinema_net_data2,
#             html.Span(f"Error: {str(e)}", style={"color": "red", "fontSize": "12px"}),
#             html.Span(f"Error: {str(e)}", style={"color": "red", "fontSize": "12px"}),
#         )


### ----- disable CINeMA toggle when no CINeMA file uploaded or invalid ------ ###
def _rob_cinema_options(cinema_unavailable):
    """Options of the Risk of Bias / CINeMA choice: CINeMA greyed out when no valid CINeMA report."""
    return [{"label": "Risk of Bias", "value": False},
            {"label": "CINeMA rating" + (" (run CINeMA evaluation first)" if cinema_unavailable else ""),
             "value": True, "disabled": bool(cinema_unavailable)}]


@callback(
    Output("rob_vs_cinema", "options"),  # "CINeMA rating" greyed out without a valid CINeMA report
    [
        Input("cinema_net_data_STORAGE", "data"),
        Input("_outcome_select", "value"),
    ],
)
def disable_cinema_toggle(cinema_net_data, outcome_idx):
    """
    Disable CINeMA toggle switch when no valid CINeMA data is available for current outcome.
    cinema_net_data is a list with one entry per outcome.
    """
    from tools.functions_cinema import validate_cinema_csv

    if outcome_idx is None:
        outcome_idx = 0

    # Check if cinema data exists for current outcome (list format)
    if cinema_net_data is None or not isinstance(cinema_net_data, list):
        print("CINeMA data is not a list or is None")
        return _rob_cinema_options(True)

    if len(cinema_net_data) <= outcome_idx or cinema_net_data[outcome_idx] is None:
        print(f"No CINeMA data for outcome index {outcome_idx}")
        return _rob_cinema_options(True)

    # Validate the stored CINeMA data has required columns
    try:
        cinema_df = pd.read_json(cinema_net_data[outcome_idx], orient="split")
        is_valid, _ = validate_cinema_csv(cinema_df)
        if not is_valid:
            print(f"CINeMA data for outcome index {outcome_idx} is invalid")
            return _rob_cinema_options(True)
    except Exception:
        print(f"Error occurred while validating CINeMA data for outcome index {outcome_idx}")
        return _rob_cinema_options(True)

    return _rob_cinema_options(False)


@callback(
    Output("rob_vs_cinema-both", "options"),  # "CINeMA rating" greyed out without a valid CINeMA report
    [
        Input("cinema_net_data_STORAGE", "data"),
        Input("league_table_data_STORAGE", "data"),
    ],
)
def disable_cinema_toggle_both(cinema_net_data, league_table_data):
    """
    Disable CINeMA toggle switch for the two-outcome table unless both selected
    outcomes have valid CINeMA data in the shared storage.
    """
    from tools.functions_cinema import validate_cinema_csv

    outcome1_idx = 0
    outcome2_idx = 1
    if isinstance(league_table_data, dict):
        compared = league_table_data.get("compared_outcomes", {})
        indices = compared.get("indices", []) if isinstance(compared, dict) else []
        if len(indices) >= 1:
            outcome1_idx = indices[0]
        if len(indices) >= 2:
            outcome2_idx = indices[1]

    if cinema_net_data is None or not isinstance(cinema_net_data, list):
        return _rob_cinema_options(True)

    if len(cinema_net_data) <= max(outcome1_idx, outcome2_idx):
        return _rob_cinema_options(True)

    if not cinema_net_data[outcome1_idx] or not cinema_net_data[outcome2_idx]:
        return _rob_cinema_options(True)

    try:
        cinema_df1 = pd.read_json(cinema_net_data[outcome1_idx], orient="split")
        cinema_df2 = pd.read_json(cinema_net_data[outcome2_idx], orient="split")
        is_valid1, _ = validate_cinema_csv(cinema_df1)
        is_valid2, _ = validate_cinema_csv(cinema_df2)
        if not is_valid1 or not is_valid2:
            return _rob_cinema_options(True)
    except Exception:
        return _rob_cinema_options(True)

    return _rob_cinema_options(False)


## -------------------------------------------- END CINEMA UPLOAD CALLBACKS ----------------------------------------------- ##


## -------------------------------------------- DOWNLOAD CALLBACKS ----------------------------------------------- ##


# "See R code": the window and its callbacks are in tools/r_code.py


## -------------------------------------------- WARNING MESSAGE CALLBACKS ----------------------------------------------- ##


@callback(
    Output("warning_message", "children"),
    [
        Input("results_ready_STORAGE", "data"),
    ],
    [
        State("R_errors_STORAGE", "data"),
        State("protocol_link_STORAGE", "data"),
        State("effect_modifiers_STORAGE", "data"),
    ],
    prevent_initial_call=True,
)
def display_warnings_on_results(
    results_ready,
    r_errors,
    protocol_value,
    effect_modifiers,
):
    """Display warnings on results page for missing data and R errors."""
    if not results_ready:
        return ""

    style = {
        "justify-self": "center",
        "align-self": "center",
        "white-space": "pre-wrap",
        "font-size": "medium",
        "color": "red",
        "padding": "10px",
        "background-color": "#fff3cd",
        "border": "1px solid #ffc107",
        "border-radius": "5px",
        "margin": "10px 0",
    }

    messages = []

    # Check for missing protocol link
    if not protocol_value:
        messages.append("⚠️ Protocol link is not provided.")

    # Check for missing effect modifiers
    if not effect_modifiers or len(effect_modifiers) == 0:
        messages.append(
            "⚠️ Effect modifiers are not provided. Boxplots cannot be generated for transitivity check."
        )

    # Check for R errors from analysis
    if r_errors:
        if r_errors.get("nma"):
            messages.append(f"❌ NMA Error: {r_errors['nma']}")
        if r_errors.get("pairwise"):
            messages.append(f"❌ Pairwise Error: {r_errors['pairwise']}")
        if r_errors.get("league"):
            messages.append(f"❌ League Table Error: {r_errors['league']}")
        if r_errors.get("funnel"):
            messages.append(f"❌ Funnel Plot Error: {r_errors['funnel']}")

    if messages:
        return html.Div(
            [html.Span("Warnings:\n" + "\n".join(messages), style=style)],
            style={"display": "flex", "justify-content": "center", "width": "100%"},
        )

    return ""



# "Upload CINeMA report" next to Download in the two league-table boxes (section "League tables")
@callback(
    Output("league-cinema-upload", "style"),
    Output("league-cinema-upload-both", "style"),
    Input("result_selected", "value"),
)
def show_league_cinema_upload(selected):
    style = {"display": "inline-block"} if selected == 2 else {"display": "none"}
    return style, style



# ---------- league table for two outcomes: any two outcomes ----------
_LEAGUE_BOTH_CACHE = {}  # (data, outcome 1, outcome 2) -> table made in R
@callback(
    Output("league_both_out1", "options"),
    Output("league_both_out2", "options"),
    Output("league_both_out1", "value"),
    Output("league_both_out2", "value"),
    Output("league_both_lower_name", "children"),
    Input("league_table_data_STORAGE", "data"),
    Input("outcome_names_STORAGE", "data"),
    Input("_outcome_select", "value"),
    State("number_outcomes_STORAGE", "data"),
)
def league_both_outcome_options(league_data, outcome_names, page_outcome, num_outcomes):
    """Lower triangle: the outcome of the whole page; upper triangle: chosen here (another outcome)."""
    n = int(num_outcomes or (len(outcome_names) if isinstance(outcome_names, list) else 0) or 0)
    names = outcome_names if isinstance(outcome_names, list) else []
    label = lambda k: names[k] if k < len(names) and names[k] else f"Outcome {k + 1}"
    a = int(page_outcome or 0)
    if n and a >= n:
        a = 0
    idx = []
    if isinstance(league_data, dict):
        idx = (league_data.get("compared_outcomes") or {}).get("indices") or []
    b = int(idx[1]) if len(idx) >= 2 else (1 if n > 1 else 0)
    if b == a or b >= n:  # the upper triangle needs another outcome
        b = next((k for k in range(n) if k != a), a)
    options = [{"label": label(k), "value": k} for k in range(n)]
    upper = [{"label": label(k), "value": k, "disabled": k == a} for k in range(n)]
    return options, upper, a, b, label(a)


@callback(
    Output("league_table_data_STORAGE", "data", allow_duplicate=True),
    Output("league_both_status", "children"),
    Input("league_both_out1", "value"),
    Input("league_both_out2", "value"),
    Input("result_selected", "value"),
    State("league_table_data_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
    State("forest_data_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),   # the options of the analysis (Set up analysis)
    prevent_initial_call=True,
    # the dropdowns are locked while R makes the table (a new choice cannot overtake it)
    running=[(Output("league_both_out1", "disabled"), True, False),
             (Output("league_both_out2", "disabled"), True, False)],
)
def choose_league_both_outcomes(a, b, section, league_data, net_data, outcome_names, source=None,
                                forest_data=None, analysis_settings=None):
    """Make the league table for two outcomes again (R, league_both) for the chosen pair: only when the league
    tables are shown (R takes a while; the pair changes with the page's outcome), and kept per pair."""
    if section != 2:
        raise PreventUpdate
    if a is None or b is None or not isinstance(league_data, dict) or not net_data:
        raise PreventUpdate
    a, b = int(a), int(b)
    current = (league_data.get("compared_outcomes") or {}).get("indices") or []
    if [a, b] == [int(x) for x in current]:
        return no_update, ""
    if a == b:
        return no_update, "Choose two different outcomes."
    from tools.utils import generate_league_table_both, get_net_data_json
    import hashlib
    names = outcome_names if isinstance(outcome_names, list) else []
    label = lambda k: names[k] if k < len(names) and names[k] else f"Outcome {k + 1}"
    if isinstance(source, dict) and source.get("results") == "uploaded":
        # uploaded results: the table is made from the uploaded network estimates (no R)
        from tools.upload_results import league_both_from_forest
        try:
            table = league_both_from_forest(forest_data, a, b)
        except Exception as e:
            return no_update, f"The table could not be made for these outcomes: {e}"
        new = dict(league_data)
        new["compared_outcomes"] = {"indices": [a, b], "names": [label(a), label(b)],
                                    "league_table": table.to_json(orient="split")}
        return new, ""
    try:
        from tools.analysis_options import options_for, options_key
        net_json = get_net_data_json(net_data)
        # (the options of the analysis are part of the key: the same data with other options give other tables)
        data_key = hashlib.md5((net_json + options_key(analysis_settings, -1)).encode("utf-8")).hexdigest()
        # the table shown now (e.g. made by the analysis) is kept too, so going back to it is immediate
        shown = (league_data.get("compared_outcomes") or {}).get("league_table")
        if shown and len(current) == 2 and (data_key, int(current[0]), int(current[1])) not in _LEAGUE_BOTH_CACHE:
            _LEAGUE_BOTH_CACHE[(data_key, int(current[0]), int(current[1]))] = pd.read_json(shown, orient="split")
        key = (data_key, a, b)
        table = _LEAGUE_BOTH_CACHE.get(key)
        if table is None:
            net_df = pd.read_json(net_json, orient="split")
            table = generate_league_table_both(net_df, a, b, options_for(analysis_settings, net_df, a),
                                               options_for(analysis_settings, net_df, b))
            _LEAGUE_BOTH_CACHE[key] = table
    except Exception as e:
        return no_update, f"The table could not be made for these outcomes: {e}"
    new = dict(league_data)
    new["compared_outcomes"] = {"indices": [a, b], "names": [label(a), label(b)],
                                "league_table": table.to_json(orient="split")}
    return new, ""



# ---------- no potential effect modifiers given in Setup: a highlighted warning ----------
def effect_modifier_warning(effect_modifiers, setup_link=True):
    """The warning shown on the Results page and in NMA-KIT when no potential effect modifiers were given."""
    if isinstance(effect_modifiers, list) and len(effect_modifiers) > 0:
        return None
    return html.Div(
        [
            html.Span("!", className="ui-note-icon nma-warning-icon"),
            html.Span([
                html.B("Potential effect modifiers have not been provided, so transitivity cannot be evaluated. "),
                "The plausibility of transitivity is an assumption of network meta-analysis: interpret the results "
                "with caution. To evaluate it, add the potential effect modifiers in the ",
                dcc.Link("Setup", href="/setup"),
                " page (step \u201cSelect potential effect modifiers\u201d) and run the analysis again.",
            ]),
        ],
        className="ui-note nma-warning-note",
    )


@callback(
    Output("results_em_warning", "children"),
    Input("results_ready_STORAGE", "data"),
    Input("effect_modifiers_STORAGE", "data"),
)
def results_effect_modifier_warning(results_ready, effect_modifiers):
    if not results_ready:
        return None
    return effect_modifier_warning(effect_modifiers)



# publication year slider: the chosen year in its label ("Studies published up to 2016")
clientside_callback(
    "function(v) { return (v === null || v === undefined) ? window.dash_clientside.no_update : String(v); }",
    Output("slider-year-value", "children"),
    Input("slider-year", "value"),
)



# Graph Options, font size and node & edge size: kept across pages and shared with the NMA-KIT graphs
from tools.graph_settings import register_graph_settings, results_holders
register_graph_settings("cytoscape", results_holders())



# Rankograms (Ranking section, lower box): shown with the Ranking section only
@callback(
    Output("rankogram_tab", "style"),
    Input("result_selected", "value"),
)
def show_rankogram_tab(selected):
    base = {"color": "grey", "width": "auto", "justify-content": "center", "align-items": "center"}
    return {**base, "display": "flex" if selected == 3 else "none"}


@callback(
    Output("rankogram-fig", "figure"),
    Input("result_selected", "value"),
    Input("_outcome_select", "value"),
    Input("cytoscape", "selectedNodeData"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),   # the options of the analysis (Set up analysis)
)
def update_rankograms(selected, outcome_idx, nodes, net_data, outcome_names, source=None, analysis_settings=None):
    """Probability of each rank (netmeta::rankogram) for the outcome chosen above; only the interventions
    selected in the network graph when some are."""
    if selected != 3:
        raise exceptions.PreventUpdate
    from tools.functions_rankogram import compute_rankogram, rankogram_figure, rankogram_prompt
    if not net_data:
        return rankogram_prompt("No analysis results yet")
    fig = _not_analysed_figure(nodes)
    if fig is not None:
        return fig
    k = int(outcome_idx or 0)
    net_json = get_net_data_json(net_data)
    names = outcome_names if isinstance(outcome_names, list) else []
    name = names[k] if k < len(names) and names[k] else f"outcome {k + 1}"
    selected_treats = {n.get("id") for n in (nodes or []) if isinstance(n, dict)}
    from tools.analysis_options import ranking_skipped
    if ranking_skipped(analysis_settings, source):
        return rankogram_prompt("No ranking was estimated: \u201cNo ranking results\u201d was chosen in Set up analysis")
    if isinstance(source, dict) and source.get("results") == "uploaded" and not source.get("rankograms"):
        # uploaded results: the rankograms only when NMAstudio was asked to compute them (from the study data)
        return rankogram_prompt("The rankograms are not available: the results were uploaded<br>"
                                "and NMAstudio was not asked to produce them (Import existing results)<br>"
                                + CHANGE_CHOICE_LINK)
    try:
        nd = pd.read_json(net_json, orient="split")
        dcol = f"outcome{k + 1}_direction"
        direction = str(nd[dcol].dropna().iloc[0]) if dcol in nd.columns and nd[dcol].notna().any() else "beneficial"
        res = compute_rankogram(net_json, k, direction, analysis_settings)
    except Exception as e:  # e.g. too few interventions or an R error
        print(f"[rankograms] {type(e).__name__}: {e}")
        return rankogram_prompt("The rankograms could not be computed for this outcome")
    return rankogram_figure(res, name, selected_treats)



@callback(
    Output("sidde_status_results", "children"),
    Input("sidde_jobs_STORAGE", "data"),
)
def sidde_status_results(store):
    """SIDDE running / waiting / the question after the time limit (tools/sidde_jobs.py)."""
    from tools.sidde_jobs import status_children
    return status_children(store)



@callback(
    Output("netsplit_sidde_note", "children"),
    Input("_outcome_select", "value"),
    Input("sidde_jobs_STORAGE", "data"),
)
def netsplit_sidde_note(outcome_idx, sidde_store):
    """The split of direct and indirect evidence by SIDDE still running for the outcome shown (tools/sidde_jobs.py): a message at the place of
    the table of direct and indirect evidence (empty until it has finished)."""
    job = ((sidde_store or {}).get("jobs") or {}).get(str(int(outcome_idx or 0))) or {}
    state = job.get("state")
    if state in ("queued", "running"):
        return html.Div([html.Span("i", className="ui-note-icon"),
                         html.Span("Waiting for the SIDDE method to finish: the split of direct and indirect evidence will be "
                                   "shown here when it has finished.")], className="ui-note results-not-available")
    if state == "backcalc":
        return html.Div([html.Span("i", className="ui-note-icon"),
                         html.Span("The split of direct and indirect evidence by back-calculation (SIDE) is being computed: the "
                                   "results will be shown "
                                   "here in a moment.")], className="ui-note results-not-available")
    if state in ("ask", "timeout", "error"):
        return html.Div([html.Span("!", className="ui-note-icon nma-warning-icon"),
                         html.Span("SIDDE has not finished: choose what to do in the message at the top of the "
                                   "page.")], className="ui-note nma-warning-note results-not-available")
    return None


register_tutorial("results", "results")   # the "Watch how" button of the header (tools/tutorial_videos.py)

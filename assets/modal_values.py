from tools.ui_components import two_way  # two-option choices
# import dash_core_components as dcc
from dash import html
from dash import dcc
import dash_bootstrap_components as dbc
from dash import dash_table
import dash_daq as daq
from assets.COLORS import *
import dash_cytoscape as cyto
from assets.cytoscape_styleesheeet import get_stylesheet
# from assets.Tabs.tabtransitivity import tab_trstvty

# from assets.storage import USER_ELEMENTS


options_format = [
    dict(label="long", value="long"),
    dict(label="wide", value="contrast"),
    dict(label="inverse-variance", value="iv"),
]
options_outcomes = [
    dict(label="continuous", value="continuous"),
    dict(label="binary", value="binary"),
]


# ---- custom colour windows (Graph Options > Node colour / Edge colour > Custom selection) ----
# Styles: .nma-color-* in assets/theme.css. Ids are used by callbacks in pages/results.py.
COLOR_SWATCHES = [
    ("#1f8a8a", "Teal"), ("#1d2b3a", "Navy"), ("#3a7bd5", "Blue"), ("#7b5ea7", "Purple"),
    ("#2e9d6a", "Green"), ("#e3a82b", "Amber"), ("#f2836b", "Coral"), ("#c94a3c", "Red"),
    ("#8a99a8", "Grey"),
]

Input_color = dcc.Input(
    id="node_color_input",
    type="text",
    className="ui-input nma-color-input",
    placeholder="Colour name or hex, e.g. teal or #1f8a8a",
    debounce=True,
)

Input_color_edge = dcc.Input(
    id="edge_color_input",
    type="text",
    className="ui-input nma-color-input",
    placeholder="Colour name or hex, e.g. grey or #8a99a8",
    debounce=True,
)


def __color_modal(target, title, what, color_input, close_id, modal_id):
    return dbc.Modal(
        [
            dbc.ModalHeader(
                html.Div(
                    [
                        html.Span("Colour", className="ui-eyebrow"),
                        html.H2(title, className="nma-modal-title"),
                    ]
                )
            ),
            dbc.ModalBody(
                [
                    html.P(f"Choose one colour for all {what}.", className="nma-color-intro"),
                    html.Div(
                        [
                            html.Button(
                                id={"type": "color-swatch", "target": target, "index": hex_code},
                                n_clicks=0,
                                className="nma-color-swatch",
                                title=name,
                                style={"background": hex_code},
                            )
                            for hex_code, name in COLOR_SWATCHES
                        ],
                        className="nma-color-swatches",
                    ),
                    html.Label(
                        [html.Span("Or type any colour", className="nma-color-label"), color_input],
                        className="nma-color-field",
                    ),
                ]
            ),
            dbc.ModalFooter(
                html.Button("Done", id=close_id, n_clicks=0, className="ui-button")
            ),
        ],
        id=modal_id,
        centered=True,
        modal_class_name="nma-modal nma-color-modal",
    )


modal = __color_modal(
    "node", "Custom node colour", "interventions (nodes)", Input_color, "close_modal_dd_nclr_input", "modal"
)

modal_edges = __color_modal(
    "edge", "Custom edge colour", "comparisons (edges)", Input_color_edge, "close_modal_dd_eclr_input", "modal_edge"
)

def __color_input(elem_id, example):
    return dcc.Input(
        id=elem_id,
        type="text",
        className="ui-input nma-color-input",
        placeholder=f"Colour name or hex, e.g. {example}",
        debounce=True,
    )


# NMA-KIT page: same colour windows as the Results page. "kt" = KIT summary graph,
# "kt2" = Detailed report graph; ids are used by callbacks in pages/knowledge_translation.py.
modal_kt = __color_modal(
    "node_kt", "Custom node colour", "interventions (nodes)",
    __color_input("node_color_input_kt", "teal or #1f8a8a"), "close_modal_kt_nclr_input", "modal_kt"
)

modal_edges_kt = __color_modal(
    "edge_kt", "Custom edge colour", "comparisons (edges)",
    __color_input("edge_color_input_kt", "grey or #8a99a8"), "close_modal_kt_eclr_input", "modal_edge_kt"
)

modal_kt2 = __color_modal(
    "node_kt2", "Custom node colour", "interventions (nodes)",
    __color_input("node_color_input_kt2", "teal or #1f8a8a"), "close_modal_kt2_nclr_input", "modal_kt2"
)

modal_edges_kt2 = __color_modal(
    "edge_kt2", "Custom edge colour", "comparisons (edges)",
    __color_input("edge_color_input_kt2", "grey or #8a99a8"), "close_modal_kt2_eclr_input", "modal_edge_kt2"
)


# CINeMA page (evaluation in NMAstudio): the same colour windows for its network graph ("cin")
modal_cin = __color_modal(
    "node_cin", "Custom node colour", "interventions (nodes)",
    __color_input("node_color_input_cin", "teal or #1f8a8a"), "close_modal_cin_nclr_input", "modal_cin"
)

modal_edges_cin = __color_modal(
    "edge_cin", "Custom edge colour", "comparisons (edges)",
    __color_input("edge_color_input_cin", "grey or #8a99a8"), "close_modal_cin_eclr_input", "modal_edge_cin"
)


file_upload_controls = [
    html.Br(),
    dbc.Col(
        [
            html.P(
                "Note: before uploading your data, read our tutorial for details on variable requirements",
                className="graph__title2",
                style={
                    "display": "inline-block",
                    "marginLeft": "5px",
                    "paddingLeft": "5px",
                    "fontSize": "11px",
                    "vertical-alignment": "middle",
                },
            )
        ]
    ),
    html.Br(),
    dbc.Col(
        [
            html.P(
                "Format*:",
                className="graph__title2",
                style={
                    "display": "inline-block",
                    "marginLeft": "5px",
                    "paddingLeft": "5px",
                    "fontSize": "11px",
                    "vertical-alignment": "middle",
                },
            ),
            html.Div(
                dcc.RadioItems(
                    id="dropdown-format",
                    options=options_format,
                    style={
                        "width": "80px",
                        "marginLeft": "-20px",
                        "color": "black",
                        "fontSize": "11px",
                    },
                    labelStyle={"marginRight": 10},
                ),
                style={"display": "inline-block", "marginBottom": "0px"},
            ),
        ],
        width="auto",
        style={"display": "inline-block"},
    ),
    dbc.Col(
        [
            html.P(
                ["1", html.Sup("st"), " outcome*:"],
                className="graph__title2",
                style={
                    "display": "inline-block",
                    "paddingLeft": "10px",
                    "fontSize": "11px",
                },
            ),
            html.Div(
                dcc.RadioItems(
                    id="dropdown-outcome1",
                    options=options_outcomes,
                    style={
                        "width": "80px",
                        "marginLeft": "-20px",
                        "color": "black",
                        "fontSize": "11px",
                    },
                ),
                style={"display": "inline-block", "marginBottom": "0px"},
            ),
        ],
        width="auto",
        style={"display": "inline-block"},
    ),
    dbc.Col(
        [
            html.P(
                ["2", html.Sup("nd"), " outcome:"],
                className="graph__title2",
                style={
                    "display": "inline-block",
                    "paddingLeft": "10px",
                    "fontSize": "11px",
                },
            ),
            html.Div(
                dcc.RadioItems(
                    id="dropdown-outcome2",
                    options=options_outcomes,
                    style={
                        "width": "80px",
                        "marginLeft": "-20px",
                        "color": "black",
                        "fontSize": "11px",
                    },
                ),
                style={"display": "inline-block", "marginBottom": "0px"},
            ),
        ],
        width="auto",
        style={"display": "inline-block"},
    ),
]


file_upload_controls2 = [
    dbc.Row(
        [
            html.P(
                "Select the format of your dataset:",
                className="selcect_title",
            ),
            html.Div(
                dcc.RadioItems(
                    id="radio-format", options=options_format, className="upload_radio"
                )
            ),
        ],
        style={
            "display": "grid",
            "backgroundColor": "beige",
            "width": "500px",
            "justifyContent": "center",
        },
    ),
    #   html.Br(),
    #   dbc.Row([html.P(["Select the type of the 1",html.Sup("st"), " outcome:"], className="selcect_title",),
    #       html.Div(dcc.RadioItems(id='radio-outcome1', options=options_outcomes,inline=True,className='upload_radio'))],
    #                   style={'display': 'grid',
    #                          'backgroundColor': 'antiquewhite',
    #                          'width': '500px',
    #                          'justifyContent': 'center'
    #                          }),
    #   html.Br(),
    #   dbc.Row([html.P(["Select the type of the2",html.Sup("nd"), " outcome (optional):"], className="selcect_optional",),
    #   html.Div(dcc.RadioItems(id='radio-outcome2', options=options_outcomes,inline=True, className='upload_radio'))],
    #             style={'display': 'grid',
    #                    'backgroundColor': 'khaki',
    #                    'width': '500px',
    #                    'justifyContent': 'center'
    #                    })
]


# model_transitivity = dbc.Modal([dbc.ModalHeader("Transitivity Check", style={'width':'1000px'}),
#                                 dbc.ModalBody(children=[tab_trstvty], style={'width':'1000px','display':'grid', 'justifyContent':'center'}),
#                                 dbc.ModalFooter([dbc.Button('Go to the results', id='trans_to_results')],style={'width':'1000px'})
#                                 ], is_open=False , id='modal_transitivity', contentClassName="transitivity_class")

# modal_data = dbc.Modal([dbc.ModalHeader("Data selection"),
#                         dbc.ModalBody([
#                             dbc.Row([dbc.Col([html.Br(),
#                                                          html.Div(dcc.Upload(['Drag and Drop or ', html.A('Select a File')],
#                                                                 id='datatable-upload', multiple=False,
#                                                                 className='control-upload',
#                                                                 style={'width': '100%','height': '60px',
#                                                                        'lineHeight': '60px','borderWidth': '1px',
#                                                                        'borderStyle': 'dashed','borderRadius': '5px',
#                                                                        'textAlign': 'center', 'margin': '10px',
#                                                                        'color':'black'},
#                                                                 ), style={'display': 'inline-block'}),
#                                                          html.Div([html.P('', style={'paddingLeft':'10px'}),
#                                                          html.P('',id='uploaded_datafile', style={'color':'violet', 'paddingLeft':"20px"})],
#                                                                     style={'fontFamily':'italic', 'display': 'inline-block'})
#                                                          ],style={'display': 'inline-block'}),
#                                            dbc.Col([html.Br(),html.Ul(id="file-list", style={'marginLeft': '15px', 'color':'white','opacity':'60%'})],
#                                                    style={'display': 'inline-block'})
#                                                  ]),
#                                   html.Div(dbc.Row(file_upload_controls),
#                                           style={'display': 'none'},
#                                           id="dropdowns-DIV",),
#                                    html.Div([html.P("outcome 2 is optional",
#                                               id='outcome2-instruction',),
#                                               html.A(
#                                                html.Img(
#                                                  src="/assets/icons/query.png",
#                                                  style={
#                                                   "width": "12px",
#                                                   "marginTop": "0px",
#                                                   "borderRadius": "0px",
#                                                   "float":"right",},)),
#                                                          ],
#                                                          style={'display': 'none'},
#                                                          id="queryicon-outcome2",),
#                                    html.Div([ html.P("Data should be uploaded as CSV",
#                                               id='dataformat-instruction',),
#                                               html.A(
#                                                html.Img(
#                                                  src="/assets/icons/query.png",
#                                                  style={
#                                                   "width": "16px",
#                                                   "marginTop": "0px",
#                                                   "borderRadius": "0px",
#                                                   "float":"right",
#                                                   'position':'relative'},)),
#                                                          ],id="queryicon-dataformat",),
#                                   html.Div(id='second-selection'),
#                                   html.Div([ html.P("study name or ID for each trial (numeric or string)",
#                                               id='studlb-instruction',),
#                                               html.A(
#                                                html.Img(
#                                                  src="/assets/icons/query.png",
#                                                  style={
#                                                   "width": "12px",
#                                                   "marginTop": "0px",
#                                                   "borderRadius": "0px",
#                                                   "float":"right",},)),
#                                                          ],style={'display': 'none'},id="queryicon-studlb",),
#                                    html.Div([ html.P("study-level year of publication (numeric)",
#                                               id='year-instruction',),
#                                               html.A(
#                                                html.Img(
#                                                  src="/assets/icons/query.png",
#                                                  style={
#                                                   "width": "12px",
#                                                   "marginTop": "0px",
#                                                   "borderRadius": "0px",
#                                                   "float":"right",},)),
#                                                          ],style={'display': 'none'},id="queryicon-year",),
#                                    html.Div([ html.P("should be encoded in your data file as either {1,2,3}, {l,m,h} or {L,M,H}",
#                                               id='rob-instruction',),
#                                               html.A(
#                                                html.Img(
#                                                  src="/assets/icons/query.png",
#                                                  style={
#                                                   "width": "12px",
#                                                   "marginTop": "0px",
#                                                   "borderRadius": "0px",
#                                                   "float":"right",},)),
#                                                          ],style={'display': 'none'},id="queryicon-rob",),
#                                   html.Div(id='third-selection'),
#                                   ]),


#     dbc.ModalFooter([dbc.Col("Note:   the “Upload” button is activated only once all data selection fields are filled ",
#                                style={'display': 'block',
#                                        'color':'white',
#                                        'left':'-60px'}),
#                      dbc.Button("Upload", id="upload_modal_data", className="ml-auto", disabled=True),
#                      ],)
#                   ],
#                   id="modal_data", centered=False, style={'backgroundColor':'#40515e',"max-width": "none", "width": "50%"})


# Note: para-check-data, para-anls-data, para-pairwise-data, para-LT-data, para-FA-data
# are defined globally in app.py to prevent callback errors during page transitions.
# The modal references these global components.
def __analysis_step(number, label, loading_id, status_id):
    """One row of the analysis progress window: number, step name, status (spinner while running)."""
    return html.Div(
        [
            html.Span(f"{number}", className="ui-badge"),
            html.Span(label, className="nma-analysis-step-label"),
            html.Div(
                dcc.Loading(
                    id=loading_id,
                    children=[html.Div(id=status_id)],
                    type="dot",
                    color="#1f8a8a",
                ),
                className="nma-analysis-step-status",
            ),
        ],
        className="nma-analysis-step",
    )


# Analysis progress window (opened by "Run analysis" on the setup page).
# Styles: .nma-modal in assets/theme.css. Component ids are used by the analysis callbacks
# in pages/setup.py and by the Playwright tests - keep them unchanged.
modal_checks = dbc.Modal(
    is_open=False,
    children=[
        dbc.ModalHeader(
            html.Div(
                [
                    html.Span("Analysis", className="ui-eyebrow"),
                    html.H2("Running main analysis", className="nma-modal-title"),
                ]
            ),
            close_button=True,
        ),
        dbc.ModalBody(
            [
                html.Div(
                    [
                        html.Span("i", className="ui-note-icon"),
                        html.Ul(
                            [
                                html.Li(
                                    "Network meta-analyses are conducted using the netmeta package with a "
                                    "random-effects model. Heterogeneity is estimated with restricted maximum "
                                    "likelihood (REML; method.tau = 'REML')."
                                ),
                                html.Li(
                                    "A continuity correction (0.5) was applied to studies with a single "
                                    "zero-event arm, while studies with zero events in both treatment arms "
                                    "were excluded."
                                ),
                            ],
                            className="ui-note-list",
                        ),
                    ],
                    className="ui-note nma-modal-methods",
                ),
                html.Div(id="data_checks_div"),
                html.Div(
                    [
                        __analysis_step(1, "Data check", "loading-data-checks", "para-check-data-modal"),
                        __analysis_step(2, "Network meta-analysis", "loading-data-analysis", "para-anls-data-modal"),
                        __analysis_step(3, "Pairwise meta-analysis", "loading-data-analysis2", "para-pairwise-data-modal"),
                        __analysis_step(
                            4, "League table, consistency and ranking", "loading-data-analysis3", "para-LT-data-modal"
                        ),
                        __analysis_step(5, "Funnel plot", "loading-data-analysis4", "para-FA-data-modal"),
                    ],
                    className="nma-analysis-steps",
                ),
                # (the treatment names are checked in Setup, before "Submit and setup analysis")
            ]
        ),
        dbc.ModalFooter(
            html.Button(
                "Go to the results", id="submit_modal_data", n_clicks=0, disabled=True, className="ui-button"
            )
        ),
    ],
    id="modal_data_checks",
    centered=True,
    size="lg",
    scrollable=True,
    modal_class_name="nma-modal",
)


modal_data_table = dbc.Modal(
    [
        dbc.ModalHeader("Data"),
        dbc.ModalBody(
            [
                html.Div(id="data-expand-body"),
                dash_table.DataTable(
                    id="datatable-upload-container-expanded",
                    editable=False,
                    # fixed_columns={'headers': True, 'data': 1},
                    fixed_rows={"headers": True, "data": 0},
                    style_cell={
                        "backgroundColor": "rgba(0,0,0,0.1)",
                        "color": "black",
                        "minWidth": "60px",
                        "textAlign": "center",
                        "border": "1px solid #5d6d95",
                        "overflow": "hidden",
                        "whiteSpace": "no-wrap",
                        "textOverflow": "ellipsis",
                        "fontFamily": "sans-serif",
                        "fontSize": 11,
                    },
                    style_data_conditional=[
                        {
                            "if": {"row_index": "odd"},
                            "backgroundColor": "rgba(0,0,0,0.2)",
                        },
                        {
                            "if": {"state": "active"},
                            "backgroundColor": "rgba(0, 116, 217, 0.3)",
                            "border": "1px solid rgb(0, 116, 217)",
                        },
                    ],
                    style_header={
                        #    'backgroundColor': '#738789',
                        "backgroundColor": "rgb(248, 161, 152)",
                        "fontWeight": "bold",
                        "border": "1px solid #5d6d95",
                    },
                    style_table={
                        "overflowX": "scroll",
                        "overflowY": "scroll",
                        "height": "99%",
                        "max-height": "calc(90vh)",
                        "width": "99%",
                        "minWidth": "100%",
                        "marginTop": "10px",
                        "padding": "5px 5px 5px 5px",
                    },
                    css=[
                        {
                            "selector": "tr:hover",
                            "rule": "background-color: rgba(0, 0, 0, 0);",
                        },
                        {
                            "selector": "td:hover",
                            "rule": "background-color: rgba(0, 116, 217, 0.3) !important;",
                        },
                    ],
                ),
            ]
        ),
        dbc.ModalFooter(
            [
                html.Div(
                    [
                        html.Button(
                            "Export",
                            id="data-export",
                            n_clicks=0,
                            className="btn-export",
                            style={
                                "marginLeft": "5px",
                                "padding": "4px 4px 4px 4px",
                                "color": "black",
                                "fontSize": 11,
                                "textAlign": "left",
                                "fontWeight": "900",
                                "fontFamily": "sans-serif",
                                "display": "inline-block",
                                "verticalAlign": "top",
                            },
                        ),
                        dcc.Download(id="download_datatable"),
                    ]
                ),
                dbc.Button("Close", id="close-data-expanded", className="ml-auto"),
            ]
        ),
    ],
    id="modal_data_table",
    centered=False,
    style={
        #      'backgroundColor':'#40515e',
        "max-width": "none",
        "width": "90%",
    },
)


modal_league_table = dbc.Modal(
    [
        dbc.ModalHeader(
            [
                html.Div("League Table", style={"display": "inline-block"}),
                html.Div(
                    [
                        two_way("rob_vs_cinema_modal", "Risk of Bias", "CINeMA rating", value=False, persistence=False),  # choice between two options
                    ],
                    style={
                        "float": "right",
                        "padding": "5px 5px 5px 5px",
                        "display": "inline-block",
                        "marginTop": "0px",
                    },
                ),
                html.Br(),
            ],
            style={"width": "100%", "max-width": "none"},
        ),  # Closes Header
        dbc.ModalBody(
            [
                html.Div(id="league-expand-body"),
                html.Div(
                    id="modal_league_table_legend",
                    style={
                        "display": "flex",
                        "width": "100%",
                        "justifyContent": "end",
                        "padding": "5px 5px 5px 5px",
                    },
                ),
                html.Br(),
                html.Div(id="modal_league_table_data"),
            ]
        ),
        dbc.ModalFooter(
            [
                html.Div(
                    [
                        html.Button(
                            "Export",
                            id="league-export-modal",
                            n_clicks=0,
                            className="btn-export",
                            style={
                                "marginLeft": "5px",
                                "padding": "4px 4px 4px 4px",
                                "fontSize": 11,
                                "textAlign": "left",
                                "fontWeight": "900",
                                "fontFamily": "sans-serif",
                                "display": "inline-block",
                                "verticalAlign": "top",
                            },
                        ),
                        dcc.Download(id="download_leaguetable_modal"),
                    ]
                ),
                dbc.Button("Close", id="close-league-expanded", className="ml-auto"),
            ]
        ),
    ],
    id="modal_league_table",
    centered=False,
    style={
        #     'backgroundColor': '#40515e',
        "max-width": "none",
        "width": "90%",
    },
)

cytoscape_main = cyto.Cytoscape(
    id="cytoscape",
    responsive=True,
    autoRefreshLayout=False,
    elements=[],
    style={
        "height": "95%",
        "width": "100%",
        "marginTop": "10px",
        "marginLeft": "-10px",
        "marginRight": "-10px",
        "z-index": "999",
        "paddingLeft": "-10px",
        "max-width": "calc(52vw)",
    },
    layout={"animate": False},
    stylesheet=get_stylesheet(),
)

modal_network = dbc.Modal(
    [
        dbc.ModalBody(
            [
                html.Div(id="network-expand-body"),
                html.Br(),
                html.Div(
                    cyto.Cytoscape(
                        id="modal-cytoscape",
                        responsive=True,
                        autoRefreshLayout=False,
                        elements=[],
                        style={
                            "height": "93vh",
                            "width": "100%",
                            "marginTop": "-30px",
                            "marginBottom": "-30px",
                            "paddingLeft": "-30px",
                            "marginLeft": "-30px",
                            "marginRight": "-30px",
                            "z-index": "999",
                            "z-compound-depth": "orphan",
                        },
                        layout={"animate": False},
                        stylesheet=get_stylesheet(),
                    ),
                ),
            ]
        ),
        dbc.ModalFooter(
            [
                html.A(
                    html.Img(src="/assets/icons/NETD.png", style={"width": "50px"}),
                    id="btn-get-png-modal",
                    style={"display": "inline-block"},
                ),
                dbc.Button("Close", id="close-network-expanded", className="ml-auto"),
            ]
        ),
    ],
    id="modal_network",
    centered=False,
    style={
        # 'backgroundColor': '#40515e',
        "max-width": "none",
        "width": "70%",
        "max-height": "100%",
        "height": "99%",
    },
)


modal_info = dbc.Popover(
    # Network summary, anchored to the "Network summary" button (id info_icon) on the results page.
    # trigger="legacy": opens on click, closes on the next click anywhere.
    # Styles: .results-summary-* in assets/results.css; counts filled by infor_overall().
    [
        html.Div(
            [
                html.Span("Network summary", className="results-summary-title"),
                html.Button("×", id="close_modal_info", n_clicks=0, className="results-summary-close",
                            title="Close"),
            ],
            className="results-summary-header",
        ),
        html.Div(
            [
                html.Div(id="numparticipants", className="results-stat results-stat-wide"),
                html.Div(id="numstudies", className="results-stat"),
                html.Div(id="numtreat", className="results-stat"),
                html.Div(id="numcompar", className="results-stat"),
                html.Div(id="numcom_without", className="results-stat"),
            ],
            className="results-summary-body",
        ),
    ],
    id="modal_info",
    target="info_icon",
    trigger="legacy",
    placement="bottom-start",
    flip=False,  # always open below the button, over the network graph
    class_name="nma-modal results-summary-card",
)

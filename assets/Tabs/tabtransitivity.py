from tools.ui_components import two_way  # two-option choices
from tools.ui_components import graph_config  # one toolbar for every figure
from dash import dcc
from dash import html
import dash_bootstrap_components as dbc
import dash_daq as daq

# OPTIONS will be populated dynamically from effect_modifiers_STORAGE via callback

tab_trstvty = html.Div(
    [
        html.Div(
            [
                dbc.Row(
                    [
                        html.P(
                            "Choose effect modifier:",
                            className="graph__title2",
                            style={
                                "display": "inline-block",
                                "verticalAlign": "top",
                            },
                        ),
                        dcc.Dropdown(
                            id="dropdown-effectmod",
                            options=[],
                            clearable=True,
                            placeholder="",
                            className="tapEdgeData-fig-class",
                            style={
                                "width": "150px",
                                "height": "30px",
                                "font-size": "large",
                                "display": "inline-block",  # 'background-color': '#40515e'
                            },
                        ),
                        html.Div(
                            [
                                two_way("box_vs_scatter", "Box plot", "Scatter plot", value=False, persistence=False),  # choice between two options
                            ],
                            style={
                                "float": "right",
                                "margin-left": "20px",
                                "display": "inline-block",
                            },
                        ),
                    ]
                )
            ],
            style={"margin-top": "4px", "display": "flex", "justify-content": "center"},
        ),
        html.Div(
            [
                dcc.Graph(
                    id="tapEdgeData-fig",
                    style={
                        "height": "98%",
                        #  'max-height': 'calc(51vw)',
                        "width": "-webkit-fill-available",
                        #   'max-width': 'calc(52vw)'
                    },
                    config=graph_config("transitivity", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': True, 'colorbarPosition': True, 'colorbarTitleText': True, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True}),
                )
            ],
            style={
                "margin-top": "8px",
                # 'width':'1000px',
                #   'display':'grid',
                #   'justify-content':'center',
                "height": "500px",
            },
        ),
    ]
)

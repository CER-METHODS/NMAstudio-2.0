from dash import html
from dash import dcc
import dash_bootstrap_components as dbc
import dash_daq as daq
from assets.COLORS import *

# Graph configurations shared between both graphs
from tools.ui_components import graph_config as _graph_config  # one toolbar for every figure
graph_config = _graph_config("ranking", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': True, 'colorbarPosition': True, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True})

graph_style = {
    "height": "99%",
    "max-height": "calc(51vh)",
    "width": "100%",
    "margin-top": "5%",
}

# Tab styles
tab_style = {
    "height": "40%",
    "display": "flex",
    "justify-content": "center",
    "align-items": "center",
    "font-size": "medium",
    "color": "grey",
    "padding": "0",
}

tab_selected_style = {
    "height": "40%",
    "display": "flex",
    "justify-content": "center",
    "align-items": "center",
    "background-color": "#f5c198",
    "font-size": "medium",
    "padding": "0",
}

# Heatmap content (Tab 1)
heatmap_content = html.Div(
    id="ranking-heatmap-container",
    children=[
        dcc.Loading(
            dcc.Graph(
                id="graph-rank1",
                style=graph_style,
                config=graph_config,
            ),
            style={"display": "grid", "justify-content": "center"},
        )
    ],
    style={"display": "block"},  # Visible by default
)

# the scatter plot: a fixed height (it used to follow the window height and was cut at the bottom of the
# box on short screens), in a container that scrolls like the other graphs (.ranking-scatter-scroll)
scatter_graph_style = {"height": "560px", "width": "100%"}

# Scatter plot content (Tab 2)
scatter_content = html.Div(
    id="ranking-scatter-container",
    className="needs-two-outcomes ranking-scatter-scroll",
    children=[
        html.Div(
            [html.Span("i", className="ui-note-icon"),
             html.Span("The scatter plot compares the rankings of two outcomes. Your analysis has only one outcome.")],
            className="two-outcome-note",
        ),
        dbc.Col(
            dbc.Row(
                [
                    html.Span("Second outcome", className="league-both-label second-outcome-label"),
                    dcc.Dropdown(
                        id="ranking_outcome_select2",
                        searchable=True,
                        placeholder="...",
                        className="ui-dropdown league-both-dd second-outcome-dd",
                        value=1,
                        clearable=False,
                        
                    ),
                ]
            ),
            style={
                "margin-bottom": "0px",
                "justify-content": "end",
                "display": "flex",
            },
        ),
        dcc.Loading(
            dcc.Graph(
                id="graph-rank2",
                style=scatter_graph_style,
                config=graph_config,
            ),
            style={"display": "grid", "justify-content": "center"},
        ),
    ],
    style={"display": "none"},  # Hidden by default
)

# Tabs for navigation only (content is outside)
tab_ranking = html.Div(
    [
        dcc.Tabs(
            id="subtabs-rank1",
            value="Tab-rank1",
            vertical=False,
            persistence=True,
            children=[
                dcc.Tab(
                    label="P-scores Heatmap",
                    id="tab-rank1",
                    value="Tab-rank1",
                    className="control-tab",
                    style=tab_style,
                    selected_style=tab_selected_style,
                ),
                dcc.Tab(
                    label="P-scores Scatter plot",
                    id="tab-rank2",
                    value="Tab-rank2",
                    className="control-tab",
                    style=tab_style,
                    selected_style=tab_selected_style,
                ),
            ],
            colors={"border": "grey", "primary": "grey", "background": "white"},
        ),
        # Content containers outside tabs - both always exist in DOM
        heatmap_content,
        scatter_content,
    ]
)

from dash import html
from dash import dcc
import dash_bootstrap_components as dbc
import dash_daq as daq
from assets.Tabs.saveload_modal_button import saveload_modal


# Graph configuration shared between both funnel plots
from tools.ui_components import graph_config as _graph_config  # one toolbar for every figure
funnel_graph_config = _graph_config("funnel_plot", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'colorbarPosition': True, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': False})

funnel_graph_style = {
    "height": "540px",   # the whole width of the box (the drag handle at the bottom changes the height)
    "width": "100%",
    "margin-top": "0.5em",
}

# Comparison-adjusted funnel plot: the comparisons oriented against one intervention (click it) or by an order of the
# interventions (click them in order, e.g. from the oldest to the newest, or so that the sponsored one comes later in
# each comparison): pages/results.py, tools/functions_funnel_plot.py
tab_funnel1 = html.Div(
    [
        html.Div([
            html.Span("Direction of the comparisons", className="funnel-orient-label"),
            dcc.RadioItems(
                id="funnel-orient",
                options=[{"label": "Against one intervention", "value": "ref"},
                         {"label": "By an order (e.g. older \u2192 newer, non-sponsored \u2192 sponsored)",
                          "value": "order"}],
                value="ref", inline=True, persistence=True, persistence_type="local",
                className="nma-seg funnel-orient-choice"),
        ], className="funnel-orient-row"),
        html.Div([
            html.Span(id="funnel-orient-help", className="funnel-orient-help"),
            html.Button("Clear", id="funnel-orient-clear", n_clicks=0, className="ui-button-secondary funnel-orient-clear",
                        style={"display": "none"}),
        ], className="funnel-orient-row funnel-orient-seq"),
        dcc.Store(id="funnel_orient_seq", data=[]),
        # (the prompt is shown inside the plot when nothing is selected: tools/functions_funnel_plot.py)
        dcc.Loading(
            dcc.Graph(
                id="funnel-fig",
                style=funnel_graph_style,
                config=funnel_graph_config,
            )
        ),
    ]
)

# Standard funnel plot (click an edge)
tab_funnel2 = html.Div(
    [
        # (the prompt is shown inside the plot when nothing is selected: tools/functions_funnel_plot.py)
        dcc.Loading(
            dcc.Graph(
                id="funnel-fig-normal",
                style=funnel_graph_style,
                config=funnel_graph_config,
            )
        ),
    ]
)

# Tab-based funnel view - shows one funnel at a time
tab_funnel = dcc.Tabs(
    id="funnel-subtabs",
    value="tab_funnel",
    vertical=False,
    persistence=True,
    children=[
        dcc.Tab(
            label="Comparison-adjusted plot",
            id="tab_funnel",
            value="tab_funnel",
            className="control-tab",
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
            children=[tab_funnel1],
        ),
        dcc.Tab(
            label="Standard plot",
            id="tab_funnel_2",
            value="funnel_2",
            className="control-tab",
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
            children=[tab_funnel2],
        ),
    ],
)

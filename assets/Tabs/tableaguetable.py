from tools.ui_components import two_way  # two-option choices
from assets.dropdowns_values import *
from dash import dcc, html
import dash_bootstrap_components as dbc


tab_league = html.Div(
    [
        dbc.Row(
            [
                html.Div(
                    [
                        html.Button(
                            "Export table",
                            id="league-export",
                            n_clicks=0,
                            className="btn-export",
                            style={
                                "margin-left": "5px",
                                "padding": "4px 4px 4px 4px",
                                "fontSize": "medium",
                                "text-align": "left",
                                "font-weight": "900",
                                "font-family": "sans-serif",
                                "display": "inline-block",
                                "vertical-align": "top",
                            },
                        ),
                        dcc.Download(id="download_leaguetable"),
                    ]
                ),
                dbc.Col(
                    [
                        # Link to CINeMA page - always a link, not an upload
                        # (hidden: the "Provide CINeMA ratings" button is next to Download, pages/results.py)
                        dcc.Link(
                            "Provide CINeMA ratings",
                            id="cinema-link-to-page",
                            href="/cinema",
                            style={
                                "display": "none",
                                "margin-left": "5px",
                                "font-size": "15px",
                                "font-weight": "bold",
                                "color": "rgb(90, 135, 196)",
                                "textDecoration": "underline",
                                "paddingTop": "12px",
                            },
                        ),
                        # Display loaded filename when CINeMA data exists
                        html.Span(
                            id="cinema-filename-display",
                            style={
                                "marginLeft": "10px",
                                "fontSize": "13px",
                                "color": "green",
                                "fontWeight": "bold",
                            }
                        ),
                    ],
                    style={"display": "inline-block", "paddingTop": "12px"},
                ),
                dbc.Col(
                    [
                        html.Ul(
                            id="file2-list",
                            style={
                                "margin-left": "15px",
                                "color": "#dae8e8",
                                "font-size": "11px",
                            },
                        )
                    ],
                    style={"display": "inline-block"},
                ),
            ]
        ),
        html.Div(
            [
                two_way("rob_vs_cinema", "Risk of Bias", "CINeMA rating", value=False, persistence=False),  # choice between two options
            ],
            style={
                "float": "right",
                "padding": "5px 5px 5px 5px",
                "display": "inline-block",
                "margin-top": "-2px",
            },
        ),
        html.Div(
            id="league_table_legend",
            style={
                "display": "flex",
                "width": "100%",
                "justify-content": "end",
                "padding": "5px 5px 5px 5px",
            },
        ),
        # how to read the cells (checked against the network estimates: lower = column vs row)
        html.P(["Lower triangle: ", html.B("column vs row"), " (network estimates) \u00b7 Upper triangle: ",
                html.B("row vs column"), " (direct estimates)"], className="league-direction"),
        html.Div(id="league_table"),
        html.Div(id="img_div"),
    ]
)


tab_league_both = html.Div(
    className="needs-two-outcomes",
    children=[
        html.Div(
            [html.Span("i", className="ui-note-icon"),
             html.Span("The league table for two outcomes needs at least two outcomes. Your analysis has only one outcome.")],
            className="two-outcome-note",
        ),
        dbc.Row(
            [
                html.Div(
                    [
                        html.Button(
                            "Export table",
                            id="league-export-both",
                            n_clicks=0,
                            className="btn-export",
                            style={
                                "margin-left": "5px",
                                "padding": "4px 4px 4px 4px",
                                "fontSize": "medium",
                                "text-align": "left",
                                "font-weight": "900",
                                "font-family": "sans-serif",
                                "display": "inline-block",
                                "vertical-align": "top",
                            },
                        ),
                        dcc.Download(id="download_leaguetable_both"),
                    ]
                ),
                dbc.Col(
                    [
                        # Single link to CINeMA page for both outcomes
                        dcc.Link(
                            id="cinema-link-both",
                            children="Upload CINeMA report for both outcomes",
                            href="/cinema",
                            style={
                                "margin-left": "5px",
                                "font-size": "15px",
                                "font-weight": "bold",
                                "color": "rgb(90, 135, 196)",
                                "textDecoration": "underline",
                            },
                        ),
                        # Display status when CINeMA data exists for both selected outcomes
                        html.Span(
                            id="cinema-filename-display-both",
                            style={
                                "marginLeft": "10px",
                                "fontSize": "13px",
                                "color": "green",
                                "fontWeight": "bold",
                            }
                        ),
                    ],
                    style={"display": "inline-block", "paddingTop": "12px"},
                ),
            ]
        ),
        html.Div(
            [
                two_way("rob_vs_cinema-both", "Risk of Bias", "CINeMA rating", value=False, persistence=False),  # choice between two options
            ],
            style={
                "float": "right",
                "padding": "5px 5px 5px 5px",
                "display": "inline-block",
                "margin-top": "-2px",
            },
        ),
        # the two outcomes of this table: the ones chosen in Setup at first; any other pair can be chosen
        # (the table is then made again in R: choose_league_both_outcomes in pages/results.py)
        html.Div(
            [
                # which outcome is shown in which triangle of the table
                # lower triangle: the outcome chosen for the whole page ("Outcome", next to "Choose which
                # results to see"); its value is kept in the hidden dropdown below
                html.Div([
                    html.Span("Lower triangle", className="league-both-label"),
                    html.Span(id="league_both_lower_name", className="league-both-fixed",
                              title="The outcome chosen for the whole page (\u201cOutcome\u201d at the top)"),
                    dcc.Dropdown(id="league_both_out1", options=[], clearable=False, searchable=False,
                                 className="ui-dropdown league-both-dd", style={"display": "none"}),
                ], className="league-both-field"),
                html.Div([
                    html.Span("Upper triangle", className="league-both-label"),
                    dcc.Dropdown(id="league_both_out2", options=[], clearable=False, searchable=False,
                                 className="ui-dropdown league-both-dd"),
                ], className="league-both-field"),
                dcc.Loading(html.Span(id="league_both_status", className="league-both-status"),
                            type="dot", color="#1f8a8a"),
            ],
            className="league-both-select",
        ),
        html.Div(
            id="league_table_legend_both",
            style={
                "display": "flex",
                "width": "100%",
                "justify-content": "end",
                "padding": "5px 5px 5px 5px",
            },
        ),
        html.P(["Lower triangle (first outcome): ", html.B("column vs row"),
                " \u00b7 Upper triangle (second outcome): ", html.B("row vs column")], className="league-direction"),
        html.Div(id="league_table_both"),
        html.Div(id="img_div_both"),
    ]
)

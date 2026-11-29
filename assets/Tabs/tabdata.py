import numpy as np
import pandas as pd
import datetime
from assets.dropdowns_values import *
from tools.utils import set_slider_marks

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


def tab_data(years=YEARS_DEFAULT):
    y_max, y_min = years.max(), years.min()
    # Use max year from data as initial value (not current year which may be out of range)
    initial_value = int(y_max)
    return html.Div(
        [
            html.Div(
                [
                    # Publication year slider with its info button on the same line
                    html.Div(
                        [
                            html.Span(["Studies published up to ",
                                       html.B(str(initial_value), id="slider-year-value")],
                                      className="results-slider-label"),
                            html.Div(
                                [
                                    # studies published up to the chosen year; the handle snaps to the years
                                    # with studies (dots); the chosen year is shown in the label (an always
                                    # visible tooltip was re-positioned at every layout change: slow page)
                                    dcc.Slider(
                                        min=y_min,
                                        max=y_max,
                                        step=None,
                                        marks=set_slider_marks(y_min, y_max, years),
                                        value=initial_value,
                                        updatemode="drag",
                                        id="slider-year",
                                    ),
                                ],
                                className="results-slider",
                            ),
                        ],
                        className="results-slider-row",
                    ),
                ],
                # Initially hidden - callback will show it if year data exists
                style={"display": "none"},
                id="slider-container",
            ),
            dash_table.DataTable(
                id="datatable-upload-container",
                editable=False,
                export_format="csv",  # used by the box "Download" button (its own button is hidden)
                fixed_rows={"headers": True, "data": 0},
                # only the rows in view are drawn (all of them made the Results page slow: every layout
                # change went through ~10,000 cells); the CSV download still has every row
                virtualization=True,
                page_action="none",
                style_cell={
                    "backgroundColor": "white",
                    "color": "black",
                    "minWidth": "45px",
                    "maxWidth": "60px",
                    "textAlign": "center",
                    "border": "1px solid #5d6d95",
                    "overflow": "hidden",
                    "whiteSpace": "no-wrap",
                    "textOverflow": "ellipsis",
                    "font-family": "sans-serif",
                    "fontSize": "small",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "rgba(0,0,0,0.1)"},
                    {
                        "if": {"state": "active"},
                        "backgroundColor": "rgba(0, 116, 217, 0.3)",
                        "border": "1px solid rgb(0, 116, 217)",
                    },
                ],
                style_header={
                    # "backgroundColor": "#738789",
                    "backgroundColor": "#f5c198",
                    "fontWeight": "bold",
                    "border": "1px solid #5d6d95",
                },
                style_table={
                    "overflowX": "auto",
                    "overflowY": "auto",
                    "height": "99%",
                    "max-height": "420px",
                    "minWidth": "100%",
                    "width": "99%",
                    "max-width": "calc(52vw)",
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
        ],
        style={"overflowX": "scroll", "overflowY": "scroll"},
    )


def raw_data():
    return html.Div(
        [
            html.Br(),
            html.Br(),
            html.Br(),
            dash_table.DataTable(
                id="datatable-raw-container",
                export_format="csv",  # used by the box "Download" button (its own button is hidden)
                editable=False,
                fixed_rows={"headers": True, "data": 0},
                style_cell={
                    "backgroundColor": "white",
                    "color": "black",
                    "minWidth": "45px",
                    "maxWidth": "60px",
                    "textAlign": "center",
                    "border": "1px solid #5d6d95",
                    "overflow": "hidden",
                    "whiteSpace": "no-wrap",
                    "textOverflow": "ellipsis",
                    "font-family": "sans-serif",
                    "fontSize": "small",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "rgba(0,0,0,0.1)"},
                    {
                        "if": {"state": "active"},
                        "backgroundColor": "rgba(0, 116, 217, 0.3)",
                        "border": "1px solid rgb(0, 116, 217)",
                    },
                ],
                style_header={
                    # "backgroundColor": "#738789",
                    "backgroundColor": "#f5c198",
                    "fontWeight": "bold",
                    "border": "1px solid #5d6d95",
                },
                style_table={
                    "overflowX": "auto",
                    "overflowY": "auto",
                    "height": "99%",
                    "max-height": "420px",
                    "minWidth": "100%",
                    "width": "99%",
                    "max-width": "calc(52vw)",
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
        ],
        style={"overflowX": "scroll", "overflowY": "scroll"},
    )

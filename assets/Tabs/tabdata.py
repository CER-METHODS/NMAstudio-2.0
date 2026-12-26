import numpy as np
import pandas as pd
import datetime
import dash_ag_grid as dag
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
            # the data of the analysis (converted): AG Grid (columns resized by dragging the edge of their header, sorted and filtered; only the
            # rows in view are drawn, as before)
            dag.AgGrid(
                id="datatable-upload-container",
                rowData=[],
                columnDefs=[],
                defaultColDef={"resizable": True, "sortable": True, "filter": True, "width": 100, "minWidth": 55,
                               "tooltipValueGetter": {"function": "params.value"}},
                dashGridOptions={"tooltipShowDelay": 400, "animateRows": False, "enableCellTextSelection": True,
                                 "ensureDomOrder": True, "suppressColumnVirtualisation": False,
                                 "rowHeight": 28, "headerHeight": 32},
                csvExportParams={"fileName": "data_converted.csv"},
                style={"height": "420px", "width": "100%"},
                className="ag-theme-alpine results-data-grid",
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
            # the data imported: AG Grid (columns resized by dragging the edge of their header, sorted and filtered; only the
            # rows in view are drawn, as before)
            dag.AgGrid(
                id="datatable-raw-container",
                rowData=[],
                columnDefs=[],
                defaultColDef={"resizable": True, "sortable": True, "filter": True, "width": 100, "minWidth": 55,
                               "tooltipValueGetter": {"function": "params.value"}},
                dashGridOptions={"tooltipShowDelay": 400, "animateRows": False, "enableCellTextSelection": True,
                                 "ensureDomOrder": True, "suppressColumnVirtualisation": False,
                                 "rowHeight": 28, "headerHeight": 32},
                csvExportParams={"fileName": "data_imported.csv"},
                style={"height": "420px", "width": "100%"},
                className="ag-theme-alpine results-data-grid",
            ),
        ],
        style={"overflowX": "scroll", "overflowY": "scroll"},
    )

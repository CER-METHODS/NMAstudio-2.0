from dash import html
from dash import dcc
import dash_bootstrap_components as dbc
from assets.COLORS import *
from tools.utils import parse_contents

options_outcomes = [
    dict(label="continuous", value="continuous"),
    dict(label="binary", value="binary"),
]

options_effect_size_cont = [
    {"label": "MD", "value": "MD"},
    {"label": "SMD", "value": "SMD"},
]
# time-to-event outcomes (inverse variance data only): hazard ratio
options_effect_size_tte = [
    {"label": "HR", "value": "HR"},
]
options_effect_size_bin = [
    {"label": "OR", "value": "OR"},
    {"label": "RR", "value": "RR"},
]
options_outcome_direction = [
    {"label": "beneficial", "value": "beneficial"},
    {"label": "harmful", "value": "harmful"},
]


def __update_options(
    search_value_format,
    search_value_outcome1,
    search_value_outcome2,
    contents,
    filename,
):
    if search_value_format is None:
        return None
    if search_value_outcome1 is None:
        return None

    data_user = parse_contents(contents, filename)

    name_outcomes = (
        ["1st outcome*", "2nd outcome"]
        if search_value_outcome2 is not None
        else ["1st outcome*"]
    )
    search_values = (
        [search_value_outcome1, search_value_outcome2]
        if search_value_outcome2 is not None
        else [search_value_outcome1]
    )
    options_var = [
        {"label": "{}".format(col, col), "value": col} for col in data_user.columns
    ]

    if search_value_format is None:
        return None
    col_vars = [[]] * 3
    if search_value_format == "long":
        col_vars[0] = ["study ID", "treat", "rob", "year"]
        if search_value_outcome1 == "continuous":
            col_vars[1] = ["y", "sd", "n"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2", "sd2", "n2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n.z"]
        elif search_value_outcome1 == "binary":
            col_vars[1] = ["No. of events", "No. participants"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2", "sd2", "n2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n.z"]

        else:
            return None
    elif search_value_format == "contrast":
        col_vars[0] = ["studlab", "treat 1", "treat 2", "rob", "year"]
        if search_value_outcome1 == "continuous":
            col_vars[1] = ["y1", "sd1", "y2", "sd2"]
            col_vars[1] += ["n1", "n2"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2.1", "sd1.2", "y2.2", "sd2.2", "n2.1", "n2.2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n2.1", "z2", "n2.2"]
        elif search_value_outcome1 == "binary":
            col_vars[1] = ["r1", "n1", "r2", "n2"]
            if search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n2.1", "z2", "n2.2"]
            elif search_value_outcome2 == "continuous":
                col_vars[2] = ["y2.1", "sd1.2", "y2.2", "sd2.2", "n2.1", "n2.2"]

        else:
            return None
    elif search_value_format == "iv":
        col_vars[0] = ["studlab", "treat 1", "treat 2", "rob", "year"]
        col_vars[1] = ["TE", "seTE", "n1", "n2"]
        if search_value_outcome2 is not None:
            col_vars[2] = ["TE2", "seTE2", "n2.1", "n2.2"]

    vars_names = [
        [f"{search_value_format}.{c}" for c in col_vars[0]],
        [f"{search_value_outcome1}.{c}" for c in col_vars[1]],
        [f"{search_value_outcome2}.{c}" for c in col_vars[2]],
    ]

    selectors_ef = html.Div(
        [
            html.Div(
                [
                    dbc.Row(
                        [html.P("Select effect size", className="selcect_title")],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
                + [
                    html.Div(
                        [
                            html.P(
                                f"{name}:",
                                className="selectbox",
                                style={
                                    "margin": "0",
                                    "textAlign": "right",
                                    "fontSize": "x-large",
                                    "fontWeight": "600",
                                    "color": "black",
                                },
                            ),
                            dcc.Dropdown(
                                id={
                                    "type": "dataselectors",
                                    "index": f"dropdown-{name_outcomes}",
                                },
                                options=options_effect_size_cont
                                if val == "continuous"
                                else options_effect_size_bin,
                                searchable=True,
                                placeholder="Select effect size...",
                                clearable=False,
                                style={
                                    "width": "100%",
                                    "minWidth": "260px",
                                    "height": "42px",
                                    "fontFamily": "sans-serif",
                                    "color": "black",
                                    "fontSize": "x-large",
                                },
                            ),
                        ],
                        style={
                            "display": "grid",
                            "gridTemplateColumns": "220px minmax(260px, 1fr)",
                            "columnGap": "12px",
                            "alignItems": "center",
                            "marginBottom": "10px",
                            "width": "100%",
                            "maxWidth": "700px",
                        },
                    )
                    for name, val in zip(name_outcomes, search_values)
                ],
                style={"justifyContent": "center", "display": "grid"},
            ),
            html.Br(),
            html.Div(
                [
                    dbc.Row(
                        [html.P("Outcome direction", className="selcect_title")],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
                + [
                    html.Div(
                        [
                            html.P(
                                f"{name}:",
                                className="selectbox",
                                style={
                                    "margin": "0",
                                    "textAlign": "right",
                                    "fontSize": "x-large",
                                    "fontWeight": "600",
                                    "color": "black",
                                },
                            ),
                            dcc.Dropdown(
                                id={
                                    "type": "dataselectors",
                                    "index": f"dropdown-outcome-{name_outcomes}",
                                },
                                options=options_outcome_direction,
                                searchable=True,
                                placeholder="Select direction...",
                                clearable=False,
                                style={
                                    "width": "100%",
                                    "minWidth": "260px",
                                    "height": "42px",
                                    "fontFamily": "sans-serif",
                                    "color": "black",
                                    "fontSize": "x-large",
                                },
                            ),
                        ],
                        style={
                            "display": "grid",
                            "gridTemplateColumns": "220px minmax(260px, 1fr)",
                            "columnGap": "12px",
                            "alignItems": "center",
                            "marginBottom": "10px",
                            "width": "100%",
                            "maxWidth": "700px",
                        },
                    )
                    for name, val in zip(name_outcomes, search_values)
                ],
                style={"justifyContent": "center", "display": "grid"},
            ),
            html.Br(),
            html.Div(
                [
                    dbc.Row(
                        [html.P("Select variables", className="selcect_title")],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
                + [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.P(
                                        f"{name}:",
                                        className="selectbox",
                                        style={
                                            "margin": "0",
                                            "textAlign": "right",
                                            "fontSize": "x-large",
                                            "fontWeight": "600",
                                            "color": "black",
                                        },
                                    ),
                                    dcc.Dropdown(
                                        id={
                                            "type": "dataselectors",
                                            "index": f"dropdown-{var_name}",
                                        },
                                        options=options_var,
                                        searchable=True,
                                        placeholder="Select column...",
                                        className="box",
                                        clearable=False,
                                        style={
                                            "width": "100%",
                                            "minWidth": "260px",
                                            "height": "42px",
                                            "fontFamily": "sans-serif",
                                            "color": "black",
                                            "fontSize": "x-large",
                                        },
                                    ),
                                ],
                                style={
                                    "display": "grid",
                                    "gridTemplateColumns": "220px minmax(260px, 1fr)",
                                    "columnGap": "12px",
                                    "alignItems": "center",
                                    "marginBottom": "10px",
                                },
                            )
                            for var_name, name in zip(var_names, col_var)
                        ],
                        style={"width": "100%", "maxWidth": "700px"},
                    )
                    for var_names, col_var in zip(vars_names, col_vars)
                ],
                style={"justifyContent": "center", "display": "grid"},
            ),
        ],
        className="upload_second_select",
    )

    return selectors_ef


def __second_options(
    search_value_format,
    search_value_outcome1,
    search_value_outcome2,
    contents,
    filename,
):
    if search_value_format is None:
        return None, {"display": "none", "justifyContent": "center"}
    if search_value_outcome1 is None:
        return None, {"display": "none", "justifyContent": "center"}

    data_user = parse_contents(contents, filename)

    name_outcomes = (
        ["1st outcome*", "2nd outcome"]
        if search_value_outcome2 is not None
        else ["1st outcome*"]
    )
    search_values = (
        [search_value_outcome1, search_value_outcome2]
        if search_value_outcome2 is not None
        else [search_value_outcome1]
    )
    options_var = [
        {"label": "{}".format(col, col), "value": col} for col in data_user.columns
    ]

    if search_value_format is None:
        return None, {"display": "none", "justifyContent": "center"}
    col_vars = [[]] * 3
    if search_value_format == "long":
        col_vars[0] = ["study ID", "treat", "rob", "year"]
        if search_value_outcome1 == "continuous":
            col_vars[1] = ["y", "sd", "n"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2", "sd2", "n2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n.z"]
        elif search_value_outcome1 == "binary":
            col_vars[1] = ["No. of events", "No. participants"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2", "sd2", "n2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n.z"]

        else:
            return None, {"display": "none", "justifyContent": "center"}
    elif search_value_format == "contrast":
        col_vars[0] = ["studlab", "treat 1", "treat 2", "rob", "year"]
        if search_value_outcome1 == "continuous":
            col_vars[1] = ["y1", "sd1", "y2", "sd2"]
            col_vars[1] += ["n1", "n2"]
            if search_value_outcome2 == "continuous":
                col_vars[2] = ["y2.1", "sd1.2", "y2.2", "sd2.2", "n2.1", "n2.2"]
            elif search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n2.1", "z2", "n2.2"]
        elif search_value_outcome1 == "binary":
            col_vars[1] = ["r1", "n1", "r2", "n2"]
            if search_value_outcome2 == "binary":
                col_vars[2] = ["z1", "n2.1", "z2", "n2.2"]
            elif search_value_outcome2 == "continuous":
                col_vars[2] = ["y2.1", "sd1.2", "y2.2", "sd2.2", "n2.1", "n2.2"]

        else:
            return None, {"display": "none", "justifyContent": "center"}
    elif search_value_format == "iv":
        col_vars[0] = ["studlab", "treat 1", "treat 2", "rob", "year"]
        col_vars[1] = ["TE", "seTE", "n1", "n2"]
        if search_value_outcome2 is not None:
            col_vars[2] = ["TE2", "seTE2", "n2.1", "n2.2"]

    vars_names = [
        [f"{search_value_format}.{c}" for c in col_vars[0]],
        [f"{search_value_outcome1}.{c}" for c in col_vars[1]],
        [f"{search_value_outcome2}.{c}" for c in col_vars[2]],
    ]

    selectors_ef = html.Div(
        [
            html.Div(
                [
                    dbc.Row(
                        [
                            html.P(
                                "Select effect size",
                                className="selcect_title",
                            )
                        ],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
                + [
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Row(
                                    [
                                        html.P(
                                            f"{name}",
                                            className="selectbox",
                                            style={
                                                "display": "inline-block",
                                                "text-align": "right",
                                                "margin-left": "5px",
                                                "font-size": "12px",
                                                "color": "black",
                                            },
                                        ),
                                        dcc.Dropdown(
                                            id={
                                                "type": "dataselectors",
                                                "index": f"dropdown-{name_outcomes}",
                                            },
                                            options=options_effect_size_cont
                                            if val == "continuous"
                                            else options_effect_size_bin,
                                            searchable=True,
                                            placeholder="...",
                                            clearable=False,
                                            style={
                                                "width": "60px",
                                                "height": "30px",
                                                "vertical-align": "middle",
                                                "font-family": "sans-serif",
                                                "margin-bottom": "2px",
                                                "display": "inline-block",
                                                "color": "black",
                                                "font-size": "10px",
                                            },
                                        ),
                                    ]
                                ),
                                style={"margin-left": "55px", "margin-right": "5px"},
                            )
                            for name, val in zip(name_outcomes, search_values)
                        ]
                    )
                ],
                style={"justifyContent": "center", "display": "grid"},
            ),
            html.Div(
                [
                    dbc.Row(
                        [html.P("Outcome direction", className="selcect_title")],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
                + [
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Row(
                                    [
                                        html.P(
                                            f"{name}",
                                            className="selectbox",
                                            style={
                                                "display": "inline-block",
                                                "text-align": "right",
                                                "margin-left": "-1.5px",
                                                "font-size": "12px",
                                                "color": "black",
                                            },
                                        ),
                                        dcc.Dropdown(
                                            id={
                                                "type": "dataselectors",
                                                "index": f"dropdown-outcome-{name_outcomes}",
                                            },
                                            options=options_outcome_direction,
                                            searchable=True,
                                            placeholder="...",
                                            clearable=False,
                                            style={
                                                "width": "60px",
                                                "height": "30px",
                                                "vertical-align": "middle",
                                                "font-family": "sans-serif",
                                                "margin-bottom": "2px",
                                                "display": "inline-block",
                                                "color": "black",
                                                "font-size": "10px",
                                            },
                                        ),
                                    ]
                                ),
                                style={"margin-left": "55px", "margin-right": "5px"},
                            )
                            for name, val in zip(name_outcomes, search_values)
                        ]
                    )
                ],
                style={"justifyContent": "center", "display": "grid"},
            ),
            html.Br(),
            html.Div(
                [
                    html.Div(
                        [
                            dbc.Row(
                                [html.P("Select variables", className="selcect_title")],
                                style={"justifyContent": "center", "display": "grid"},
                            )
                        ]
                        + [
                            dbc.Row(
                                [
                                    dbc.Col(
                                        dbc.Row(
                                            [
                                                html.P(
                                                    f"{name}:",
                                                    className="selectbox",
                                                    style={
                                                        "display": "inline-block",
                                                        "text-align": "right",
                                                        "margin-left": "0px",
                                                        "font-size": "12px",
                                                    },
                                                ),
                                                dcc.Dropdown(
                                                    id={
                                                        "type": "dataselectors",
                                                        "index": f"dropdown-{var_name}",
                                                    },
                                                    options=options_var,
                                                    searchable=True,
                                                    placeholder="...",
                                                    className="box",
                                                    clearable=False,
                                                    style={
                                                        "width": "80px",  # 'height': '30px',
                                                        "height": "30px",
                                                        "vertical-align": "middle",
                                                        "font-family": "sans-serif",
                                                        "margin-bottom": "2px",
                                                        "display": "inline-block",
                                                        "color": "black",
                                                        "font-size": "10px",
                                                        "margin-left": "-7px",
                                                    },
                                                ),
                                            ]
                                        ),
                                        style={"margin-bottom": "0px"},
                                    )
                                    for var_name, name in zip(var_names, col_var)
                                ],
                                style={
                                    "display": "grid",
                                    "gridTemplateColumns": "1fr 1fr",
                                    "width": "400px",
                                    "justifyContent": "center",
                                },
                            )
                            for var_names, col_var in zip(vars_names, col_vars)
                        ],
                        style={"justifyContent": "center", "display": "grid"},
                    )
                ]
            ),
        ],
        className="upload_second_select",
    )

    return selectors_ef, {"display": "grid", "justifyContent": "center"}


def _preset_value(preset, key, i, allowed=None):
    """A choice saved by the last import ("Import new data", pages/setup.py), or None: preset[key][i], kept
    only if it is still possible (allowed: the columns or options it must be one of)."""
    try:
        v = (preset or {}).get(key, [])[i]
    except (IndexError, TypeError, AttributeError):
        return None
    if v in (None, ""):
        return None
    return v if allowed is None or v in allowed else None


def __selectbox1_options(search_value_format, contents, filename, preset=None):
    if search_value_format is None:
        return (
            None,
            {"display": "none", "justifyContent": "center"},
            {"display": "none", "justifyContent": "center"},
        )

    data_user = parse_contents(contents, filename)

    options_var = [
        {"label": "{}".format(col, col), "value": col} for col in data_user.columns
    ]

    col_vars = [[]]
    if search_value_format == "long":
        col_vars[0] = ["study ID", "study name (optional)", "treat", "class (optional)", "year (optional)"]
    elif search_value_format in ("contrast", "iv"):
        col_vars[0] = [
            "studlab",
            "study name (optional)",
            "treat 1",
            "treat 2",
            "class 1 (optional)",
            "class 2 (optional)",
            "year (optional)",
        ]

    vars_names = [[f"{search_value_format}.{c}" for c in col_vars[0]]]
    # "Import new data": the columns chosen in the last import (same format, still in the dataset)
    if not (preset and preset.get("format") == search_value_format):
        preset = None
    columns = list(data_user.columns)

    # Display labels only; the dropdown ids above keep the original short names.
    display_labels = {
        "study ID": "Study ID",
        "studlab": "Study ID",
        "treat": "Intervention",
        "treat 1": "Intervention 1",
        "treat 2": "Intervention 2",
        "study name (optional)": "Study name (optional)",
        "year (optional)": "Publication year (optional)",
        "class (optional)": "Intervention class (optional)",
        "class 1 (optional)": "Intervention 1 class (optional)",
        "class 2 (optional)": "Intervention 2 class (optional)",
    }
    col_vars = [[display_labels.get(c, c) for c in col_vars[0]]]

    # step title lives in pages/setup.py
    selectors_ef = html.Div(
        [
            html.Div(
                [
                    html.P([f"{name}"] + ([] if "(optional)" in name else [html.Span(" *", className="ui-required", title="Required")]),
                           className="ui-field-label"),
                    dcc.Dropdown(
                        id={
                            "type": "dataselectors_1",
                            "index": f"dropdown-{var_name}",
                        },
                        value=_preset_value(preset, "overall", j, columns),
                        options=options_var,
                        searchable=True,
                        placeholder="Select column...",
                        className="ui-dropdown",
                        clearable=True,
                    ),
                ],
                className="ui-field",
            )
            for var_names, col_var in zip(vars_names, col_vars)
            for j, (var_name, name) in enumerate(zip(var_names, col_var))
        ],
        className="ui-field-grid",
    )

    return (
        selectors_ef,
        {"display": "grid", "justifyContent": "center"},
        {"display": "grid", "justifyContent": "center"},
    )


def outcome_display_names(names, number_outcomes):
    """Outcome names as typed by the user, falling back to 'outcome N'."""
    names = names or []
    return [
        names[i].strip()
        if i < len(names) and isinstance(names[i], str) and names[i].strip()
        else f"outcome {i + 1}"
        for i in range(number_outcomes)
    ]


def __outcomes_type(number_outcomes, click, preset=None, data_format=None):
    if click and number_outcomes:
        number_outcomes = int(number_outcomes)
        outcomes_type_selection = [
            html.Div(
                [
                    html.P(f"Outcome {i + 1}", className="ui-subtitle"),
                    html.Div(
                        [
                            dcc.RadioItems(
                                id={"type": "outcometype", "index": f"{i}"},
                                # time-to-event: with inverse variance data (log hazard ratios and their SE)
                                options=options_outcomes + ([dict(label="time-to-event", value="time-to-event")]
                                                            if data_format == "iv" else []),
                                value=_preset_value(preset, "types", i),  # "Import new data": as before
                                className="ui-choices",
                            ),
                            dcc.Input(
                                id={"type": "nameoutcomes", "index": f"{i}"},
                                value=_preset_value(preset, "names", i),
                                placeholder="Outcome name",
                                className="ui-input setup-outcome-name",
                            ),
                        ],
                        className="setup-outcome-row",
                    ),
                ],
                className="setup-outcome",
                id={"type": "outcometype_display", "index": f"{i}"},
            )
            for i in range(number_outcomes)
        ]

        return (
            outcomes_type_selection,
            {"display": "grid", "justifyContent": "center"},
            {"display": "grid", "justifyContent": "center"},
        )

    # [] and not None (see __variable_selection)
    return (
        [],
        {"display": "none", "justifyContent": "center"},
        {"display": "none", "justifyContent": "center"},
    )


def __upload_cinema(number_outcomes, outcome_names=None):
    # print(primary_out)
    # print(outcometype)
    if not number_outcomes or number_outcomes == 0:
        return (
            None,
            # {"display": "none", "justifyContent": "center"},
            {"display": "none", "justifyContent": "center"},
        )

    if isinstance(outcome_names, list):
        resolved_outcome_names = []
        for i in range(number_outcomes):
            name = outcome_names[i] if i < len(outcome_names) else None
            if isinstance(name, str) and name.strip():
                resolved_outcome_names.append(name.strip())
            else:
                resolved_outcome_names.append(f"outcome {i + 1}")
    else:
        resolved_outcome_names = [f"outcome {i + 1}" for i in range(number_outcomes)]

    cinema_file_upload = [
        html.Div(
            [
                html.Div(
                    [
                        html.Span(f"{i + 1}", className="cinema-card-badge"),
                        html.Div(
                            [
                                html.Span("CINeMA report for", className="cinema-card-label"),
                                html.Span(resolved_outcome_names[i], className="cinema-card-title"),
                            ],
                            className="cinema-card-heading",
                        ),
                    ],
                    className="cinema-card-header",
                ),
                dcc.Upload(
                    html.Div(
                        [
                            html.Span("⇪", className="cinema-dropzone-icon"),
                            html.Span(
                                [
                                    "Drag and drop or ",
                                    html.Span("select a file", className="cinema-dropzone-link"),
                                ]
                            ),
                            html.Span("Report file exported from CINeMA", className="cinema-dropzone-hint"),
                        ],
                        className="cinema-dropzone-inner",
                    ),
                    id={"type": "cinemafile", "index": f"{i}"},
                    multiple=False,
                    className="cinema-dropzone",
                ),
                html.P(
                    "",
                    id={"type": "uploaded_cinema", "index": f"{i}"},
                    className="cinema-filename",
                ),
            ],
            className="cinema-card",
            id={"type": "cinema_display", "index": f"{i}"},
        )
        for i in range(number_outcomes)
    ]

    return (
        cinema_file_upload,
        {"display": "grid"},
    )



def __primaryout_selection(
    number_outcomes, outcometype, outcome_names, current_primary=None, current_skip=None
):
    """Shown once every outcome has a type. Option values stay the outcome index."""
    if number_outcomes and outcometype and len(outcometype) != int(number_outcomes):
        outcometype = None   # the types on the page belong to another number of outcomes (just changed)
    if number_outcomes and outcometype and all(outcometype):
        number_outcomes = int(number_outcomes)
        names = outcome_display_names(outcome_names, number_outcomes)
        options_outcomes = [
            {"label": names[i], "value": i} for i in range(number_outcomes)
        ]
        # keep what the user already ticked if this step is rebuilt
        primary_value = [
            v for v in ((current_primary or [None])[0] or []) if v < number_outcomes
        ]
        skip_value = (current_skip or [None])[0] or []
        # step title lives in pages/setup.py
        outcomes_primary_selection = html.Div(
            [
                dcc.Checklist(
                    id={"type": "outcomeprimary", "index": "0"},
                    options=options_outcomes,
                    value=primary_value,
                    className="ui-choices",
                ),
                dcc.Checklist(
                    id={"type": "noprimary", "index": "0"},
                    options=[{"label": "Skip (use the first two outcomes)", "value": "no"}],
                    value=skip_value,
                    className="ui-choices ui-choices-skip setup-skip",
                ),
            ]
        )

        return (
            outcomes_primary_selection,
            {"display": "grid", "justifyContent": "center"},
            {"display": "grid", "justifyContent": "center"},
        )

    # [] and not None (see __variable_selection)
    return (
        [],
        {"display": "none", "justifyContent": "center"},
        {"display": "none", "justifyContent": "center"},
    )


def __variable_selection(
    number_outcomes, outcometype, data_format, contents, filename, outcome_names=None, preset=None
):
    """Returns the per-outcome panels only; pages/setup.py decides when the step is shown."""
    # [] and not None: with None, Dash 2.18 keeps the paths of the removed components and the page breaks
    # when a callback later writes to one of them (it stops applying updates)
    if not outcometype or not all(outcometype) or not number_outcomes:
        return []
    number_outcomes = int(number_outcomes)
    # the outcome types on the page belong to another number of outcomes (just changed): wait for them
    if len(outcometype) != number_outcomes:
        return []

    data_user = parse_contents(contents, filename)
    options_var = [
        {"label": "{}".format(col, col), "value": col} for col in data_user.columns
    ]

    col_vars = [[]] * number_outcomes

    for i in range(number_outcomes):
        # display names only (the order is what the analysis uses): the same wording in every format;
        # "(intervention 1)" / "(intervention 2)" where a row holds two arms
        a1, a2 = " (intervention 1)", " (intervention 2)"
        if data_format == "long":
            if outcometype[i] == "continuous":
                col_vars[i] = ["Mean", "Standard deviation", "No. of participants"]
            else:
                col_vars[i] = ["No. of events", "No. of participants"]

        elif data_format == "contrast":
            if outcometype[i] == "continuous":
                col_vars[i] = ["Mean" + a1, "Standard deviation" + a1, "Mean" + a2, "Standard deviation" + a2,
                               "No. of participants" + a1, "No. of participants" + a2]
            else:
                col_vars[i] = ["No. of events" + a1, "No. of participants" + a1,
                               "No. of events" + a2, "No. of participants" + a2]

        elif data_format == "iv":
            # (the numbers of participants are optional; time-to-event: log hazard ratio and its SE)
            effect_name = "Log hazard ratio (intervention 1 vs 2)" if outcometype[i] == "time-to-event" \
                else "Treatment effect (intervention 1 vs 2)"
            col_vars[i] = [effect_name, "Standard error of the treatment effect",
                           "No. of participants" + a1 + " (optional)", "No. of participants" + a2 + " (optional)"]

    # "Import new data": the choices of the last import for each outcome of the same type (same format)
    if not (preset and preset.get("format") == data_format):
        preset = None
    columns = list(data_user.columns)

    def same(i):
        return preset is not None and _preset_value(preset, "types", i) == outcometype[i]

    def var_value(i, k):
        if not same(i):
            return None
        try:
            v = preset.get("variables", [])[i][k]
        except (IndexError, TypeError):
            return None
        return v if v in columns else None

    # One panel per outcome; only one is visible at a time (Previous / Next).
    # The `style` of each panel is toggled by next_outcome_display in pages/setup.py.
    names = outcome_display_names(outcome_names, number_outcomes)

    selectors_ef = [
        html.Div(
            [
                html.Div(
                    [
                        html.Span(
                            outcome_panel_label(names[i], i, number_outcomes),
                            id={"type": "outcomepanel_label", "index": f"{i}"},
                            className="setup-pager-label",
                        ),
                    ],
                    className="setup-pager-header",
                ),
                html.P(["Effect size", html.Span(" *", className="ui-required", title="Required")], className="ui-subtitle"),
                dcc.RadioItems(
                    id={"type": "effectselectors", "index": f"{i}"},
                    options=options_effect_size_cont
                    if outcometype[i] == "continuous"
                    else options_effect_size_tte if outcometype[i] == "time-to-event"
                    else options_effect_size_bin,
                    value=_preset_value(preset, "effect", i) if same(i) else None,
                    className="ui-choices",
                ),
                html.P(["Outcome direction", html.Span(" *", className="ui-required", title="Required")], className="ui-subtitle"),
                dcc.RadioItems(
                    id={"type": "directionselectors", "index": f"{i}"},
                    options=options_outcome_direction,
                    value=_preset_value(preset, "direction", i) if same(i) else None,
                    className="ui-choices",
                ),
                html.P("Variables", className="ui-subtitle"),
                html.Div(
                    [
                        html.Div(
                            [
                                html.P([f"{name}"] + ([] if "(optional)" in name else
                                                      [html.Span(" *", className="ui-required", title="Required")]),
                                       className="ui-field-label"),
                                dcc.Dropdown(
                                    id={"type": "variableselectors", "index": f"{i}"},
                                    value=var_value(i, k),
                                    options=options_var,
                                    searchable=True,
                                    placeholder="Select column...",
                                    className="ui-dropdown",
                                    clearable="(optional)" in name,
                                ),
                            ],
                            className="ui-field",
                        )
                        for k, name in enumerate(col_vars[i])
                    ]
                    # risk of bias of this outcome (optional; the same column may be used for several outcomes)
                    + [
                        html.Div(
                            [
                                html.P("Risk of bias (optional)", className="ui-field-label"),
                                dcc.Dropdown(
                                    id={"type": "robselectors", "index": f"{i}"},
                                    value=_preset_value(preset, "rob", i, columns) if same(i) else None,
                                    options=options_var,
                                    searchable=True,
                                    placeholder="Select column...",
                                    className="ui-dropdown",
                                    clearable=True,
                                ),
                            ],
                            className="ui-field",
                        )
                    ],
                    className="ui-field-grid",
                ),
                # the same column chosen for two variables of this outcome (next_outcome in pages/setup.py)
                html.Div(id={"type": "outcomedup", "index": f"{i}"}, className="setup-dup-message"),
                html.Div(
                    [
                        html.Button(
                            "← Previous",
                            n_clicks=0,
                            id={"type": "outcomeprevious", "index": f"{i}"},
                            disabled=True if i == 0 else False,
                            className="ui-button-secondary",
                        ),
                        html.Button(
                            "Next →",
                            n_clicks=0,
                            id={"type": "outcomebutton", "index": f"{i}"},
                            disabled=True,
                            className="ui-button",
                        ),
                    ],
                    className="setup-pager-buttons",
                ),
            ],
            className="setup-outcome-panel",
            style={"display": "grid" if i == 0 else "none"},
            id={"type": "displayvariable", "index": f"{i}"},
        )
        for i in range(number_outcomes)
    ]

    return selectors_ef


def outcome_panel_label(name, i, number_outcomes):
    if name == f"outcome {i + 1}":  # no name typed yet
        return f"Outcome {i + 1} of {number_outcomes}"
    return f"{name} · outcome {i + 1} of {number_outcomes}"


def __effect_modifier_options(
    search_value_format, contents, filename, used_columns=None, current=None, current_skip=None
):
    """Effect modifier choices: every dataset column not already assigned in earlier steps
    (study ID, interventions, risk of bias, year, outcome columns)."""
    if search_value_format is None:
        return None
    else:
        data_user = parse_contents(contents, filename)
        used = {c for c in (used_columns or []) if c}
        available = [col for col in data_user.columns if col not in used]
        options_var = [{"label": f"{col}", "value": col} for col in available]
        # keep modifiers the user already ticked, if they are still available
        current_value = [v for v in (current or []) if v in available]

        # step title lives in pages/setup.py
        selectors_ef = html.Div(
            [
                dcc.Checklist(
                    id="effect_modifier_checkbox",
                    options=options_var,
                    value=current_value,
                    className="ui-choices",
                ),
                dcc.Checklist(
                    id="no_effect_modifier",
                    options=[{"label": "Skip", "value": "no"}],
                    value=list(current_skip or []),
                    className="ui-choices ui-choices-skip setup-skip",
                ),
            ]
        )

        return selectors_ef


# ---------- "Import new data" for projects without saved import choices ----------
def infer_import_settings(raw_df, net_df, number_outcomes, outcome_names, effect_modifiers):
    """The import choices of a project that has none saved (the demo, or a project imported or saved before
    they were kept): reconstructed from the analysed data. Format and overall columns from the values they
    share with the analysis (study IDs, interventions, classes, years); outcome types, effect sizes and
    directions from the analysis; for long-format data the outcome columns are the ones that reproduce the
    analysed effects (e.g. log odds ratios) and standard errors. Anything not found is left empty."""
    import numpy as np
    import pandas as pd

    raw = raw_df.copy()
    n = int(number_outcomes or 0)
    cols = list(raw.columns)
    as_set = lambda s: {str(v).strip() for v in s.dropna()}
    treats = as_set(pd.concat([net_df.get("treat1", pd.Series(dtype=str)), net_df.get("treat2", pd.Series(dtype=str))]))

    def best(values, exclude=(), min_share=0.8):
        """The raw column whose values are (almost all) among the given values."""
        found, score = None, 0.0
        for c in cols:
            if c in exclude:
                continue
            vals = raw[c].dropna().astype(str).str.strip()
            if vals.empty:
                continue
            share = vals.isin(values).mean()
            if share >= min_share and share > score:
                found, score = c, share
        return found

    treat_cols = [c for c in cols if not raw[c].dropna().empty
                  and raw[c].dropna().astype(str).str.strip().isin(treats).mean() >= 0.95]
    settings = {"n": n, "names": list(outcome_names or [])[:n], "inferred": True}
    studies = as_set(net_df["studlab"]) | (as_set(net_df["studlab.orig"]) if "studlab.orig" in net_df else set())
    # (some studies of the dataset may not be in the analysis, e.g. without usable data)
    study_col = best(studies, exclude=treat_cols, min_share=0.5)
    classes = set()
    for c in ("treat_class1", "treat_class2"):
        if c in net_df:
            classes |= as_set(net_df[c])
    year_col = next((c for c in cols if str(c).lower() == "year"), None)
    if year_col is None and "year" in net_df:
        year_col = best(as_set(net_df["year"]), exclude=treat_cols + [study_col])

    if len(treat_cols) == 1:
        fmt = "long"
        class_col = best(classes, exclude=treat_cols + [study_col]) if classes else None
        settings["overall"] = [study_col, None, treat_cols[0], class_col, year_col]
    else:
        fmt = "contrast"
        t1, t2 = (treat_cols + [None, None])[:2]
        settings["overall"] = [study_col, None, t1, t2, None, None, year_col]
    settings["format"] = fmt

    # outcomes: from the analysis
    types, effect, direction = [], [], []
    for k in range(1, n + 1):
        es = str(net_df[f"effect_size{k}"].dropna().iloc[0]) if f"effect_size{k}" in net_df and net_df[f"effect_size{k}"].notna().any() else None
        types.append("continuous" if es in ("MD", "SMD") else "binary" if es else None)
        effect.append(es)
        d = net_df[f"outcome{k}_direction"].dropna() if f"outcome{k}_direction" in net_df else pd.Series(dtype=str)
        direction.append(str(d.iloc[0]) if not d.empty else None)
    settings.update(types=types, effect=effect, direction=direction)

    # long format: the outcome columns that reproduce the analysed effects
    variables = [[] for _ in range(n)]
    if fmt == "long" and study_col and treat_cols:
        num = [c for c in cols if c not in (study_col, treat_cols[0]) and pd.api.types.is_numeric_dtype(raw[c])]
        arms = raw[[study_col, treat_cols[0]] + num].copy()
        arms[study_col] = arms[study_col].astype(str).str.strip()
        arms[treat_cols[0]] = arms[treat_cols[0]].astype(str).str.strip()
        arms = arms.drop_duplicates([study_col, treat_cols[0]])
        sid = "studlab.orig" if "studlab.orig" in net_df and as_set(net_df["studlab.orig"]) & as_set(arms[study_col]) else "studlab"
        rows = net_df[[sid, "treat1", "treat2"] + [c for c in net_df.columns if c.startswith(("TE", "seTE"))]].copy()
        for c in (sid, "treat1", "treat2"):
            rows[c] = rows[c].astype(str).str.strip()
        a1 = rows.merge(arms, left_on=[sid, "treat1"], right_on=[study_col, treat_cols[0]], how="left")
        a2 = rows.merge(arms, left_on=[sid, "treat2"], right_on=[study_col, treat_cols[0]], how="left")
        for k in range(1, n + 1):
            te, se = f"TE{k}", f"seTE{k}"
            if te not in rows or types[k - 1] != "binary":
                continue
            ok = rows[te].notna().values
            best_pair, best_hits, best_bonus = None, 0, -1
            for r in num:
                for nn in num:
                    if r == nn:
                        continue
                    e1, n1, e2, n2 = (a1[r].values, a1[nn].values, a2[r].values, a2[nn].values)
                    with np.errstate(all="ignore"):
                        valid = ok & (e1 > 0) & (e2 > 0) & (n1 > e1) & (n2 > e2)
                        if effect[k - 1] == "RR":
                            est = np.log(e1 / n1) - np.log(e2 / n2)
                            sev = np.sqrt(1 / e1 - 1 / n1 + 1 / e2 - 1 / n2)
                        else:
                            est = np.log(e1 / (n1 - e1)) - np.log(e2 / (n2 - e2))
                            sev = np.sqrt(1 / e1 + 1 / (n1 - e1) + 1 / e2 + 1 / (n2 - e2))
                        hits = int(np.sum(valid & (np.abs(est - rows[te].values) < 1e-3)
                                          & (np.abs(sev - rows[se].values) < 1e-3)))
                    # equal fits (e.g. two outcomes with the same participants): the columns named after
                    # the outcome win
                    name = str((settings["names"] + [""] * n)[k - 1]).lower()
                    bonus = sum(1 for c in (r, nn) if name and name in str(c).lower())
                    if hits > best_hits or (hits == best_hits and hits > 0 and bonus > best_bonus):
                        best_pair, best_hits, best_bonus = [r, nn], hits, bonus
            if best_pair and best_hits >= max(1, int(0.5 * ok.sum())):
                variables[k - 1] = best_pair
    settings["variables"] = variables

    # risk of bias: the column with the same ratings per study (1/2/3 or L/M/H)
    rob = [None] * n
    if study_col:
        lmh = {"l": 1, "low": 1, "m": 2, "moderate": 2, "some concerns": 2, "h": 3, "high": 3}
        per_study = raw.drop_duplicates(study_col).set_index(raw.drop_duplicates(study_col)[study_col].astype(str).str.strip())
        sid = "studlab.orig" if "studlab.orig" in net_df and as_set(net_df["studlab.orig"]) & set(per_study.index) else "studlab"
        for k in range(1, n + 1):
            target = f"rob_o{k}" if f"rob_o{k}" in net_df else "rob" if "rob" in net_df else None
            if target is None:
                continue
            ref = net_df[[sid, target]].dropna().drop_duplicates(sid)
            ref = dict(zip(ref[sid].astype(str).str.strip(), pd.to_numeric(ref[target], errors="coerce")))
            for c in cols:
                vals = per_study[c].map(lambda v: lmh.get(str(v).strip().lower(), pd.to_numeric(v, errors="coerce")))
                common = [s for s in ref if s in vals.index and pd.notna(ref[s]) and pd.notna(vals[s])]
                if len(common) >= 3 and all(float(vals[s]) == float(ref[s]) for s in common):
                    rob[k - 1] = c
                    break
    settings["rob"] = rob
    settings["league"] = [[0, 1]] if n >= 2 else []
    mods = [m for m in (effect_modifiers or []) if m in cols]
    settings["modifiers"] = mods
    settings["skip"] = not mods
    return settings

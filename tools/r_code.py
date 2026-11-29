""""See R code" (Results page and NMA-KIT): the exact R code that NMAstudio ran for the project.

The window shows an R script made of
- the packages loaded by R_Codes/all_R_functions.R,
- the NMAstudio R functions that ran (copied from R_Codes/all_R_functions.R, so they are always the
  current code),
- the calls made for this project (one set per outcome, plus the league table of two outcomes),
and offers it as a file, together with the analysis data (the data frame passed to R), so the results
can be reproduced in R.

The button has the id "statsettings" on both pages; the window (r_code_modal) is part of both layouts
(only one page is shown at a time) and the callbacks below are registered once.
Styles: .nma-rcode-* in assets/theme.css.
"""

import datetime
import functools
import io
import re

import dash_bootstrap_components as dbc
import pandas as pd
from dash import Input, Output, State, callback, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

R_FILE = "R_Codes/all_R_functions.R"
DATA_FILE = "nmastudio_analysis_data.csv"
SCRIPT_FILE = "nmastudio_analysis.R"

# the R functions NMAstudio runs after the data are prepared (tools/functions_NMA_runs.py), and what they give
STEPS = [
    ("run_NetMeta_new", "nma", "network meta-analysis (forest plots, NMA-KIT)"),
    ("pairwise_forest_new", "pairwise", "pairwise meta-analyses (forest plots of direct estimates)"),
    ("league_rank_new", "league", "league table, P-scores, global and local (node-splitting) inconsistency"),
    ("funnel_funct_new", "funnel", "comparison-adjusted funnel plot"),
]


# ---------- the window ----------
def r_code_modal():
    return dbc.Modal(
        [
            dbc.ModalHeader(
                html.Div([
                    html.Span("Analysis", className="ui-eyebrow"),
                    html.H2("R code of the analysis", className="nma-modal-title"),
                ])
            ),
            dbc.ModalBody([
                html.P(id="r-code-intro", className="nma-rcode-intro"),
                html.Div([
                    html.Button("Download the R script", id="r-code-download-script", n_clicks=0,
                                className="ui-button"),
                    html.Button("Download the analysis data", id="r-code-download-data", n_clicks=0,
                                className="ui-button ui-button-secondary"),
                    html.Span([dcc.Clipboard(target_id="r-code-text", className="nma-rcode-copy-icon"),
                               "Copy"], className="ui-button ui-button-secondary nma-rcode-copy",
                              title="Copy the R code"),
                    dcc.Download(id="r-code-script-file"),
                    dcc.Download(id="r-code-data-file"),
                ], className="nma-rcode-actions"),
                html.Pre(html.Code(id="r-code-text"), className="nma-rcode-pre"),
            ]),
            dbc.ModalFooter(html.Button("Close", id="r-code-close", n_clicks=0, className="ui-button")),
        ],
        id="r-code-modal",
        is_open=False,
        size="xl",
        scrollable=True,
        centered=True,
        modal_class_name="nma-modal nma-rcode-modal",
    )


# ---------- reading the R file ----------
def _r_source():
    with open(R_FILE, encoding="utf-8") as f:
        return f.read()


def _function_source(src, name):
    """The full definition "name <- function(...) { ... }" from the R file (braces matched, skipping
    strings and comments), or None."""
    m = re.search(rf"^{re.escape(name)}\s*<-\s*function\s*\(", src, flags=re.M)
    if not m:
        return None
    i = src.index("{", m.end())
    depth, quote, k = 0, None, i
    while k < len(src):
        c = src[k]
        if quote:
            if c == "\\":
                k += 2
                continue
            if c == quote:
                quote = None
        elif c in ("'", '"', "`"):
            quote = c
        elif c == "#":
            nl = src.find("\n", k)
            k = len(src) if nl < 0 else nl
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():k + 1]
        k += 1
    return None


def _setup_lines(src):
    """The options() and library() lines at the top of the R file (before the first function)."""
    head = src.split("<- function", 1)[0]
    return [ln.strip() for ln in head.splitlines()
            if ln.strip().startswith(("options(", "suppressMessages(library(", "library("))]


@functools.lru_cache(maxsize=1)
def _versions():
    """R, netmeta and meta versions used by the app (asked from R once)."""
    try:
        import rpy2.robjects as ro
        r_version = str(ro.r("R.version.string")[0])
        netmeta_v = str(ro.r('as.character(utils::packageVersion("netmeta"))')[0])
        meta_v = str(ro.r('as.character(utils::packageVersion("meta"))')[0])
        return r_version, netmeta_v, meta_v
    except Exception:
        return None, None, None


# ---------- the project ----------
def _analysis_data(net_data_storage):
    """The data frame passed to the R functions (as in tools/utils.py apply_r_func_new)."""
    from tools.utils import get_net_data_json, _process_rob_column
    df = pd.read_json(get_net_data_json(net_data_storage), orient="split")
    return _process_rob_column(df).reset_index(drop=True)


def _outcome_label(i, outcome_names, df):
    name = None
    if isinstance(outcome_names, list) and len(outcome_names) > i and outcome_names[i]:
        name = str(outcome_names[i])
    sm = None
    col = f"effect_size{i + 1}"
    if col in df.columns and df[col].notna().any():
        sm = str(df[col].dropna().iloc[0])
    return name or f"Outcome {i + 1}", sm


def _two_outcomes(league_storage, n):
    """Indices of the two outcomes of the combined league table, if it was made."""
    try:
        idx = league_storage["compared_outcomes"]["indices"]
        if len(idx) == 2 and idx[0] != idx[1] and max(idx) < n:
            return int(idx[0]), int(idx[1])
    except Exception:
        pass
    return None


def build_r_script(df, num_outcomes, outcome_names, league_storage, title):
    src = _r_source()
    r_version, netmeta_v, meta_v = _versions()
    n = max(1, int(num_outcomes or 1))
    both = _two_outcomes(league_storage, n)
    today = datetime.date.today().isoformat()

    lines = [
        "# ==========================================================================================",
        "# R code of the analysis run by NMAstudio 2.1",
    ]
    if title:
        lines.append(f"# Project: {title}")
    lines.append(f"# Created: {today}")
    if r_version:
        lines.append(f"# {r_version}; netmeta {netmeta_v}; meta {meta_v}")
    lines += [
        "#",
        "# To reproduce the results:",
        f"#   1. Download the analysis data and save it as \"{DATA_FILE}\" in your R working directory.",
        "#   2. Run this script. The functions are the ones NMAstudio runs (R_Codes/all_R_functions.R);",
        "#      the calls at the end are the analyses that were run for this project.",
        "#",
        "# The analysis data are your uploaded dataset with one row per comparison of each study:",
        "# for outcome k, TEk and seTEk are the treatment effect and its standard error, and",
        "# effect_sizek is the effect measure (prepared by NMAstudio from your file).",
        "# Note: i = 0 is the first outcome, i = 1 the second, and so on.",
        "# ==========================================================================================",
        "",
        "# ---------- packages ----------",
        *_setup_lines(src),
        "",
        "# ---------- data ----------",
        f'dat <- read.csv("{DATA_FILE}", check.names = FALSE, stringsAsFactors = FALSE)',
        "",
        "# ---------- NMAstudio functions (R_Codes/all_R_functions.R) ----------",
    ]
    names = ["iswhole"] + [s[0] for s in STEPS] + (["league_both"] if both else [])
    for name in names:
        code = _function_source(src, name) if name != "iswhole" else next(
            (ln for ln in src.splitlines() if ln.startswith("iswhole <- function")), None)
        if code:
            lines += [code, ""]

    lines += ["# ---------- analyses run for this project ----------"]
    for i in range(n):
        label, sm = _outcome_label(i, outcome_names, df)
        lines += ["", f"# Outcome {i + 1}: {label}" + (f" ({sm}, random-effects model)" if sm else "")]
        width = max(len(f"{short}_{i + 1}") for _, short, _ in STEPS)
        for func, short, what in STEPS:
            var = f"{short}_{i + 1}".ljust(width)
            lines.append(f"{var} <- {func}(dat, i = {i})  # {what}")
    if both:
        a, b = both
        la, _ = _outcome_label(a, outcome_names, df)
        lb, _ = _outcome_label(b, outcome_names, df)
        lines += ["", f"# League table of two outcomes: {la} and {lb}",
                  f"league_both_{a + 1}_{b + 1} <- league_both(dat, i = {a}, j = {b})"]
    lines.append("")
    return "\n".join(lines)


# ---------- callbacks ----------
@callback(
    Output("r-code-modal", "is_open"),
    Output("r-code-text", "children"),
    Output("r-code-intro", "children"),
    Input("statsettings", "n_clicks"),
    Input("r-code-close", "n_clicks"),
    State("results_ready_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("league_table_data_STORAGE", "data"),
    State("project_title_STORAGE", "data"),
    prevent_initial_call=True,
)
def open_r_code(n_open, _close, results_ready, net_data, num_outcomes, outcome_names, league, title):
    if ctx.triggered_id == "r-code-close":
        return False, no_update, no_update
    if not n_open:
        raise PreventUpdate
    if not results_ready or not net_data:
        return True, "", "Run the analysis first (Setup page): the R code of your analysis appears here."
    try:
        df = _analysis_data(net_data)
        code = build_r_script(df, num_outcomes, outcome_names, league, title)
    except Exception as e:  # never leave the window empty
        return True, "", f"The R code could not be put together: {e}"
    intro = ("This is the exact R code that NMAstudio ran for your project: the NMAstudio functions, "
             "which call the R packages netmeta and meta, and the calls made for each outcome. "
             "To rerun it in R, download the R script and the analysis data and keep them in the same folder.")
    return True, code, intro


@callback(
    Output("r-code-script-file", "data"),
    Input("r-code-download-script", "n_clicks"),
    State("r-code-text", "children"),
    prevent_initial_call=True,
)
def download_r_script(n_clicks, code):
    if not n_clicks or not code:
        raise PreventUpdate
    return dict(content=code, filename=SCRIPT_FILE)


@callback(
    Output("r-code-data-file", "data"),
    Input("r-code-download-data", "n_clicks"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def download_r_data(n_clicks, net_data):
    if not n_clicks or not net_data:
        raise PreventUpdate
    buf = io.StringIO()
    _analysis_data(net_data).to_csv(buf, index=False)
    return dict(content=buf.getvalue(), filename=DATA_FILE)

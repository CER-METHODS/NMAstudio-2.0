""""See R code" (Results page and NMA-KIT): the exact R code that NMAstudio ran for the project (and for its
CINeMA evaluation, when there is one).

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
    ("league_rank_new", "league", "league table, ranking, global inconsistency and split of direct and indirect evidence"),
    ("funnel_funct_new", "funnel", "comparison-adjusted funnel plot"),
    ("run_rankogram", "rankogram", "rankogram: probability of each rank"),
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


@functools.lru_cache(maxsize=2)
def _r_definitions(mtime):
    """The top-level definitions of the R file, in file order: [(name, code with the comment lines just above)]
    (parsed by R: one-line functions, constants and environments too). mtime: the cache key."""
    import rpy2.robjects as ro
    from tools.utils import R_LOCK
    code = r"""
    function(f) {
      ex <- parse(file = f, keep.source = TRUE)
      sr <- attr(ex, "srcref")
      lines <- readLines(f, warn = FALSE)
      prev <- 0
      nm <- character(0); txt <- character(0)
      for (k in seq_along(ex)) {
        e <- ex[[k]]; s <- sr[[k]]
        first <- s[1]; last <- s[3]
        start <- first
        while (start - 1 > prev && grepl("^\\s*#", lines[start - 1])) start <- start - 1
        name <- if (is.call(e) && as.character(e[[1]])[1] %in% c("<-", "=") && is.name(e[[2]]))
          as.character(e[[2]]) else ""
        nm <- c(nm, name); txt <- c(txt, paste(lines[start:last], collapse = "\n"))
        prev <- last
      }
      list(nm, txt)
    }"""
    with R_LOCK:
        res = ro.r(code)(R_FILE)
        names, texts = list(res[0]), list(res[1])
    return [(n, t) for n, t in zip(names, texts) if n]


def _needed_definitions(start):
    """The definitions of the R file that the functions in start need (themselves, and recursively every function
    or value of the file they refer to), in file order."""
    import os
    defs = _r_definitions(os.path.getmtime(R_FILE))
    by = dict(defs)
    need, todo = set(), [n for n in start if n in by]
    ident = re.compile(r"[A-Za-z.][A-Za-z0-9._]*")
    while todo:
        n = todo.pop()
        if n in need:
            continue
        need.add(n)
        body = "\n".join(ln.split("#", 1)[0] for ln in by[n].splitlines())   # (not the names in comments)
        todo += [m for m in set(ident.findall(body)) if m in by and m not in need]
    return [(n, t) for n, t in defs if n in need]


def _describe(opts, sm):
    """The options of an outcome in words (the comment above its calls)."""
    from tools.analysis_options import MODELS, TAU_METHODS, RANDOM_CI
    o = opts or {}
    parts = [sm] if sm else []
    m = o.get("model", "Inverse")
    parts.append(MODELS.get(m, m))
    parts.append("random effects" if o.get("effects", "random") == "random" else "common effect")
    if o.get("method_tau"):
        parts.append(f"τ² {TAU_METHODS.get(o['method_tau'], o['method_tau'])}")
    if o.get("random_ci"):
        parts.append(f"intervals {RANDOM_CI.get(o['random_ci'], o['random_ci'])}")
    if o.get("zero_studies"):
        parts.append(f"studies without events {'included' if o['zero_studies'] == 'include' else 'excluded'}")
    if o.get("zero_incr") not in (None, ""):
        parts.append("no continuity correction" if str(o["zero_incr"]) in ("0", "0.0")
                     else f"continuity correction {o['zero_incr']}")
    if o.get("split"):
        parts.append(f"split of direct and indirect evidence: {o['split']}")
    if o.get("subnet"):
        parts.append("only the network of " + ", ".join(str(o["subnet"]).split("|")))
    return "; ".join(str(x) for x in parts)


def _r_list(opts):
    """The options as the R list NMAstudio passes (every value as text, as tools/utils.r_options)."""
    items = [f'{k} = "{str(v)}"' for k, v in (opts or {}).items() if v not in (None, "")]
    return "list(" + ", ".join(items) + ")" if items else "NULL"


def _setup_lines(src):
    """The options() and library() lines at the top of the R file (before the first function)."""
    head = src.split("<- function", 1)[0]
    return [ln.strip() for ln in head.splitlines()
            if ln.strip().startswith(("options(", "suppressMessages(library(", "library(",
                                      "invisible(settings.meta(", "settings.meta("))]


@functools.lru_cache(maxsize=1)
def _versions():
    """R, netmeta and meta versions used by the app (asked from R once)."""
    try:
        import rpy2.robjects as ro
        from tools.utils import R_LOCK
        with R_LOCK:  # one R call at a time
            r_version = str(ro.r("R.version.string")[0])
            # (the versions loaded in this R session, which are the ones used: packageVersion() would give the
            # installed ones, newer after an update until the app is restarted)
            netmeta_v = str(ro.r('as.character(getNamespaceVersion("netmeta"))')[0])
            meta_v = str(ro.r('as.character(getNamespaceVersion("meta"))')[0])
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


def _uploaded_steps(source, n):
    """Uploaded results ("Import existing results", pages/import_results.py): the steps NMAstudio ran itself, per
    outcome: pairwise meta-analyses and funnel plots when asked for, and the consistency evaluation
    (league_rank_new) for the outcomes whose p-values it computed."""
    cons = source.get("consistency") or {}
    out = {}
    for i in range(n):
        steps = [s for s in STEPS if (s[1] == "pairwise" and source.get("pairwise"))
                 or (s[1] == "funnel" and source.get("funnel", source.get("pairwise")))]
        if cons.get(str(i)) == "nmastudio":
            steps.append(("league_rank_new", "consistency", "consistency evaluation: global test and split of direct and indirect evidence"))
        if source.get("rankograms"):
            steps.append(("run_rankogram", "rankogram", "rankogram: probability of each rank"))
        out[i] = steps
    return out


def build_r_script(df, num_outcomes, outcome_names, league_storage, title, source=None, cinema=None,
                   analysis_opts=None, split_methods=None, versions=None, import_settings=None):
    """The R script. analysis_opts: {outcome index: the options of the analysis run for it} (Set up analysis);
    split_methods: {outcome index: the method of the split of direct and indirect evidence used in the end, e.g.
    back-calculation when SIDDE took too long}; versions: the R and package versions and the date of "Run analysis"
    (net_data["analysis_versions"], pages/setup_analysis.py; absent for projects run before they were kept)."""
    src = _r_source()
    r_version, netmeta_v, meta_v = _versions()
    n = max(1, int(num_outcomes or 1))
    uploaded = isinstance(source, dict) and source.get("results") == "uploaded"
    both = None if uploaded else _two_outcomes(league_storage, n)
    steps_by_outcome = _uploaded_steps(source, n) if uploaded else {i: STEPS for i in range(n)}
    today = datetime.date.today().isoformat()

    lines = [
        "# ==========================================================================================",
        "# R code of the analysis run by NMAstudio 2.1",
    ]
    if title:
        lines.append(f"# Project: {title}")
    lines.append(f"# Code created: {today}")
    now = f"{r_version}; netmeta {netmeta_v}; meta {meta_v}" if r_version else None
    if uploaded:
        if now:
            lines.append(f"# {now}")
    elif isinstance(versions, dict) and versions.get("r"):
        run = f"{versions['r']}; netmeta {versions.get('netmeta')}; meta {versions.get('meta')}"
        lines.append(f"# Analysis run: {versions.get('date') or 'date not recorded'}, with {run}")
        if now and now != run:
            lines += [f"# R and packages now: {now}",
                      "# (running this code with these versions may give slightly different results)"]
    else:
        lines.append("# R and package versions of the analysis: not recorded (analysis run before NMAstudio kept them;")
        lines.append("# run the analysis again to record them)")
        if now:
            lines.append(f"# R and packages now: {now}")
    if uploaded:
        lines += [
            "#",
            "# NOTE: the results of this project were obtained OUTSIDE NMAstudio and uploaded",
            "# (Setup, \"Import existing results\"): the network meta-analysis, league tables"
            + (" and ranking" if source.get("ranking") else "") + " come from the uploaded files,",
            "# not from this code.",
        ]
        if not any(steps_by_outcome.values()):
            lines += ["# NMAstudio did not run any analysis in R for this project.",
                      "# =========================================================================================="]
            return "\n".join(lines) + "\n"
        lines += ["# The code below is what NMAstudio ran itself from your study data."]
    # the changes of the data made in NMAstudio before the analysis (data editor, one-click corrections): comments
    # only, as they are already in the analysis data (and are written for the uploaded files)
    imp = import_settings if isinstance(import_settings, dict) else {}
    edits = [str(x) for x in imp.get("edits") or [] if str(x).strip()]
    if edits:
        extra = [e for e in imp.get("extra") or [] if isinstance(e, dict)]
        files = ([f"dat = {imp.get('filename')}"] if not extra else
                 [f"dat1 = {imp.get('filename')}"] + [f"dat{e.get('id')} = {e.get('filename')}" for e in extra])
        lines += [
            "#",
            "# ---------- the data were changed in NMAstudio before the analysis ----------",
            f"# (already applied in {DATA_FILE}; written for the uploaded file{'s' if extra else ''}:",
            f"#  {'; '.join(files)})",
            *[f"# {x}" for x in edits],
        ]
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
    used = list(dict.fromkeys(x[0] for st in steps_by_outcome.values() for x in st))
    names = used + (["league_both"] if both else [])
    cinema_ks = _cinema_outcomes(cinema)
    if cinema_ks:
        names += CINEMA_FUNCTIONS + ["cinema_te"]
    # (the functions called, and every function or value of the R file they use)
    for _, code in _needed_definitions(names):
        lines += [code, ""]

    # the options of the analysis of each outcome (Set up analysis), as NMAstudio passes them to the functions
    opts_of = {}
    for i in range(n):
        o = dict((analysis_opts or {}).get(i) or (analysis_opts or {}).get(str(i)) or {})
        o.pop("split_defer", None)
        how = str((split_methods or {}).get(i) or "")
        if o.get("split") == "SIDDE" and how.startswith("Back-calculation"):
            o["split"] = "Back-calculation"   # (SIDDE took too long: back-calculation was chosen)
        opts_of[i] = o
    sidde = any(o.get("split") == "SIDDE" or o.get("model") in ("MH", "NCH") for o in opts_of.values())
    lines += ["# ---------- options of the analysis (Set up analysis) ----------"]
    if sidde:
        lines += ["# NMAstudio runs SIDDE in the background, with the time limit chosen on Set up analysis;",
                  "# here it runs without a time limit (it can take long for networks with many designs)",
                  "SIDDE_LIMIT <- Inf"]
    for i in range(n):
        label, sm = _outcome_label(i, outcome_names, df)
        lines.append(f"opts_{i + 1} <- {_r_list(opts_of[i])}  # {label}")

    lines += ["# ---------- analyses run for this project ----------"]
    for i in range(n):
        label, sm = _outcome_label(i, outcome_names, df)
        lines += ["", f"# Outcome {i + 1}: {label} ({_describe(opts_of[i], sm)})"]
        how = str((split_methods or {}).get(i) or "")
        if how.startswith("none"):
            lines.append("# (SIDDE was stopped in NMAstudio: no split of direct and indirect evidence was shown)")
        elif how.startswith("Back-calculation") and "SIDDE" in how:
            lines.append("# (SIDDE took too long in NMAstudio: back-calculation was used instead)")
        steps = steps_by_outcome.get(i) or []
        if not steps:
            lines.append("# (results uploaded; nothing run by NMAstudio)")
            continue
        width = max(len(f"{short}_{i + 1}") for _, short, _ in steps)
        for func, short, what in steps:
            var = f"{short}_{i + 1}".ljust(width)
            extra = ""
            if func == "run_rankogram":  # larger effects are better unless the outcome is harmful
                col = f"outcome{i + 1}_direction"
                harmful = col in df.columns and df[col].notna().any() and str(df[col].dropna().iloc[0]) == "harmful"
                extra = f', small_values = "{"desirable" if harmful else "undesirable"}"'
            lines.append(f"{var} <- {func}(dat, i = {i}{extra}, opts = opts_{i + 1})  # {what}")
    if both:
        a, b = both
        la, _ = _outcome_label(a, outcome_names, df)
        lb, _ = _outcome_label(b, outcome_names, df)
        lines += ["", f"# League table of two outcomes: {la} and {lb}",
                  f"league_both_{a + 1}_{b + 1} <- league_both(dat, i = {a}, j = {b}, opts = opts_{a + 1}, "
                  f"opts2 = opts_{b + 1})"]
    lines += cinema_script_lines(src, df, cinema, outcome_names, opts_of, uploaded)
    lines.append("")
    return "\n".join(lines)


# ---------- CINeMA evaluation in NMAstudio (pages/cinema_evaluation.py) ----------
CINEMA_FUNCTIONS = ["cinema_contributions", "cinema_estimates", "cinema_smallstudy", "cinema_funnel_tests"]


def _cinema_outcomes(cinema):
    """Outcomes (0, 1, ...) with a CINeMA evaluation in NMAstudio (contributions, estimates or reporting bias)."""
    if not isinstance(cinema, dict):
        return []
    ks = set()
    for key in (cinema.get("split") or {}):
        try:
            ks.add(int(str(key).split("|")[1]))
        except (IndexError, ValueError):
            pass
    for part in ("est", "rb", "report", "swd"):
        for key in (cinema.get(part) or {}):
            try:
                ks.add(int(key))
            except (TypeError, ValueError):
                pass
    return sorted(ks)


def cinema_script_lines(src, df, cinema, outcome_names, opts_of=None, uploaded=False):
    """The CINeMA part of the R script: the R functions and their calls for each evaluated outcome, with the settings
    of the judgements (made in Python by NMAstudio from these results) as comments. [] without an evaluation."""
    ks = _cinema_outcomes(cinema)
    if not ks:
        return []
    method = (cinema or {}).get("method") or "shortestpath"
    lines = ["", "# ==========================================================================================",
             "# CINeMA evaluation in NMAstudio",
             "# The R functions below give the results the evaluation uses; NMAstudio then makes the",
             "# judgements from them with CINeMA's (and ROB-MEN's) rules, listed for each outcome.",
             "# metafor is needed for cinema_smallstudy: install.packages(\"metafor\") if missing.",
             "# ==========================================================================================", ""]
    # (the functions: with the others above)
    from tools.functions_cinema_rb import common_reference
    trts = sorted(set(df["treat1"].astype(str)) | set(df["treat2"].astype(str))) if "treat1" in df else []
    for k in ks:
        label, sm = _outcome_label(k, outcome_names, df)
        ksr = str(k)
        sl = ((cinema.get("sl") or {}).get(ksr) or {})
        ind = ((cinema.get("ind") or {}).get(ksr) or {})
        swd = (cinema.get("swd") or {}).get(ksr)
        rb = ((cinema.get("rb") or {}).get(ksr) or {})
        rep = ((cinema.get("report") or {}).get(ksr) or {})
        ref = common_reference(rb.get("setup") or {}, trts, rb.get("model_ref"))
        model = "common" if ref and rb.get("model") == "common" else "unrelated"
        n = k + 1
        o = (opts_of or {}).get(k) or {}
        d = "dat"
        lines += [f"# Outcome {n}: {label}" + (f" ({sm})" if sm else "")]
        if o.get("subnet") or o.get("zero_studies") or o.get("zero_incr"):
            # (as tools/utils.analysed_data: the random-effects inverse variance model of CINeMA uses the network
            # analysed: the network chosen, the studies without events included or not)
            d = f"dat_cinema_{n}"
            lines += [f"{d} <- dat",
                      f"te <- cinema_te(dat, i = {k}, opts = opts_{n})  # the network analysed",
                      f"{d}$TE{n} <- te$TE; {d}$seTE{n} <- te$seTE"]
        lines += [f"contrib_{n} <- cinema_contributions({d}, i = {k}, method = \"{method}\")"
                  "  # contribution of each study: within-study bias, indirectness, reporting bias",
                  f"est_{n}     <- cinema_estimates({d}, i = {k})"
                  + ("  # estimates: imprecision, heterogeneity, incoherence" if uploaded else
                     f"  # inverse variance estimates, used only where the analysis above (nma_{n}, league_{n}) has "
                     "none: the imprecision, heterogeneity and incoherence use the estimates of the analysis"),
                  (f"nmr_{n}     <- cinema_smallstudy({d}, i = {k}, model = \"common\", ref = \"{ref}\")"
                   if model == "common" else f"nmr_{n}     <- cinema_smallstudy({d}, i = {k})")
                  + "  # small-study effects (ROB-MEN)",
                  f"egger_{n}   <- cinema_funnel_tests({d}, i = {k})"
                  "  # Egger's test, comparisons with >= 10 studies"]
        notes = [f"#   within-study bias: rule {sl.get('rule') or 'not chosen'}"
                 + (f", thresholds {sl.get('thresholds')}" if sl.get("rule") == "threshold" and sl.get("thresholds")
                    else "")
                 + (f", {len(sl.get('overrides') or {})} judgement(s) changed by hand" if sl.get("overrides") else ""),
                 f"#   indirectness: rule {ind.get('rule') or 'not chosen'}",
                 f"#   smallest worthwhile difference: {swd if swd not in (None, '') else 'not set'}"
                 " (imprecision, heterogeneity, incoherence: CINeMA's rules)",
                 f"#   reporting bias: ROB-MEN, meta-regression {'with one common slope vs ' + ref if model == 'common' else 'with a slope for each intervention'}"
                 f", substantial contribution >= {rb.get('thr', 15)} percentage points",
                 f"#   confidence rating: rule {rep.get('rule') or 'joint'}"
                 + (f", {len(rep.get('overrides') or {})} rating(s) set by hand" if rep.get("overrides") else "")]
        lines += ["# Judgements made by NMAstudio for this outcome:", *notes, ""]
    return lines


def _run_options(net_data, df, num_outcomes, settings, netsplit_all):
    """The options of the analysis run for each outcome (kept with the data by "Run analysis"; for older projects,
    those of the settings of the last run) and the split method used in the end (the split table)."""
    from tools.analysis_options import options_for
    n = max(1, int(num_outcomes or 1))
    kept = (net_data or {}).get("analysis_opts") if isinstance(net_data, dict) else None
    opts = {}
    for i in range(n):
        o = (kept or {}).get(str(i))
        if o is None:
            try:
                o = options_for(settings, df, i)
            except Exception:
                o = {}
        opts[i] = o
    how = {}
    for i, js in enumerate(netsplit_all or []):
        try:
            t = pd.read_json(io.StringIO(js), orient="split") if js else None
            if t is not None and "split_method" in t.columns and t["split_method"].notna().any():
                how[i] = str(t["split_method"].dropna().iloc[0])
        except (ValueError, TypeError):
            pass
    return opts, how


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
    State("results_source_STORAGE", "data"),
    State("cinema_eval_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("import_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def open_r_code(n_open, _close, results_ready, net_data, num_outcomes, outcome_names, league, title, source=None,
                cinema=None, settings=None, netsplit_all=None, import_settings=None):
    if ctx.triggered_id == "r-code-close":
        return False, no_update, no_update
    if not n_open:
        raise PreventUpdate
    if not results_ready or not net_data:
        return True, "", "Run the analysis first (Setup page): the R code of your analysis appears here."
    try:
        df = _analysis_data(net_data)
        opts, how = _run_options(net_data, df, num_outcomes, settings, netsplit_all)
        code = build_r_script(df, num_outcomes, outcome_names, league, title, source, cinema, opts, how,
                              net_data.get("analysis_versions") if isinstance(net_data, dict) else None,
                              import_settings)
    except Exception as e:  # never leave the window empty
        return True, "", f"The R code could not be put together: {e}"
    if isinstance(source, dict) and source.get("results") == "uploaded":
        intro = ("The results of this project were obtained outside NMAstudio and uploaded, so there is no R "
                 "code of NMAstudio for them. "
                 + ("Below is the R code of the parts NMAstudio computed from your study data."
                    if "<- " in code.split("analyses run for this project")[-1] else ""))
        return True, code, intro
    intro = ("This is the exact R code that NMAstudio ran for your project: the NMAstudio functions, "
             "which call the R packages netmeta and meta, and the calls made for each outcome"
             + (", and the R code of the CINeMA evaluation (with the settings of its judgements)"
                if _cinema_outcomes(cinema) else "") + ". "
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

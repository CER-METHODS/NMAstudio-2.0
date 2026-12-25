"""Import existing results (/import-results): opened by "Import existing results" at the end of the import (Setup,
pages/setup.py), instead of "Submit and setup analysis". For the results of an analysis run outside NMAstudio
(tools/upload_results.py): for each outcome, the relative effects (required), the ranking and the heterogeneity /
global inconsistency (optional); the columns of each file are matched to the variables as in the data import.
The files are checked against the imported study data, NMAstudio computes the parts the user asks for (pairwise
meta-analyses and funnel plots, rankograms; the consistency evaluation when no p-values were uploaded) and the
results open on the Results page. results_source_STORAGE records what was uploaded."""

import io

import dash
import dash_bootstrap_components as dbc
import pandas as pd
from dash import ALL, html, dcc, Input, Output, State, callback, ctx, no_update
from dash.exceptions import PreventUpdate

from tools import upload_results as UR

dash.register_page(__name__, path="/import-results", name="Import existing results")


# example results of the demonstration dataset (home page, "Download a demonstration dataset":
# db/psoriasis_long_complete.csv), made with netmeta outside NMAstudio (assets/templates/make_examples.R)
EXAMPLE_OUTCOMES = ["PASI90", "SAE"]
EXAMPLE_HET = "example_heterogeneity_inconsistency.csv"
NET_FIELDS = [("tau2", "\u03c4\u00b2"), ("q", "Q"), ("df", "df"), ("p", "p-value")]


def _yes_no(id_, value="yes"):
    return dbc.RadioItems(id=id_, value=value, inline=True, className="upload-question-options",
                          options=[{"label": "Yes", "value": "yes"}, {"label": "No", "value": "no"}])


def _slot(kind, k, label, required):
    """One file of one outcome: a small upload button and the name of the file uploaded."""
    return html.Div(
        [
            html.Span([label] + ([html.Span(" *", className="ui-required", title="Required")] if required
                                 else [html.Span(" (optional)", className="upload-slot-req")]),
                      className="upload-slot-label"),
            dcc.Upload(id={"type": f"upres_{kind}", "index": k},
                       children=html.Span("Choose file", className="upload-slot-button"),
                       multiple=False, className="upload-slot-drop"),
            html.Span(id={"type": f"upres_{kind}_name", "index": k}, className="upload-slot-name"),
        ],
        className="upload-slot",
    )


def mapping_panel(k, kind, filename, columns):
    """Which column of the file is each variable (as in the data import): pre-filled from the column names."""
    guess = UR.guess_mapping(columns, kind)
    title = "Relative effects" if kind == "effects" else "Ranking"
    fields = []
    for var, label, required, _ in UR.VARS[kind]:
        fields.append(html.Label(
            [html.Span([label] + ([html.Span(" *", className="ui-required", title="Required")] if required else []),
                       className="upload-map-label"),
             dcc.Dropdown(id={"type": "upres_map", "index": k, "kind": kind, "var": var},
                          options=[{"label": str(c), "value": str(c)} for c in columns], value=guess[var],
                          clearable=not required, placeholder="(not given)" if not required else "choose",
                          className="upload-map-dropdown")],
            className="upload-map-field"))
    return html.Div([html.Div(f"{title}: which column of {filename} is each variable?", className="upload-map-title"),
                     html.Div(fields, className="upload-map-grid"),
                     html.P([html.Span("*", className="ui-required"), " required"],
                            className="setup-required-legend")], className="upload-map")


def _net_field(k, field, label):
    return html.Label([label, dcc.Input(id={"type": "upres_net", "index": k, "field": field}, type="number",
                                        debounce=True, className="upload-net-input")], className="upload-net-field")


def outcome_upload_rows(outcome_names, measures=None):
    """One box per outcome: the effect measure of the results, its relative effects (required), ranking and
    heterogeneity / global inconsistency (optional). measures: per outcome (choices, chosen) of the effect measure
    (tools/analysis_data.py; one choice when fixed by the data)."""
    from tools.analysis_data import MEASURE_NAMES
    rows = []
    for k, name in enumerate(outcome_names or []):
        choices, chosen = (measures or [])[k] if k < len(measures or []) else ([], None)
        rows.append(html.Div(
            [
                html.Div(name or f"Outcome {k + 1}", className="upload-outcome-name"),
                # the effect measure of the uploaded results: the study data (per arm) are converted to it
                html.Div([html.Span(["Effect measure of your results", html.Span(" *", className="ui-required",
                                                                                  title="Required")],
                                    className="upload-slot-label"),
                          dbc.RadioItems(id={"type": "upres_measure", "index": k}, value=chosen, inline=True,
                                         className="upload-question-options",
                                         options=[{"label": MEASURE_NAMES.get(m, m), "value": m,
                                                   "disabled": len(choices) < 2} for m in choices])],
                         className="upload-measure"),
                html.Div([_slot("eff", k, "Relative effects and consistency", True),
                          html.Div([_slot("rank", k, "Ranking", False),
                                    dbc.RadioItems(id={"type": "upres_stype", "index": k}, value="P-score",
                                                   inline=True, className="upload-question-options upload-stype",
                                                   options=[{"label": "P-score", "value": "P-score"},
                                                            {"label": "SUCRA", "value": "SUCRA"}])],
                                   className="upload-slot")], className="upload-slots"),
                html.Div(
                    [
                        # heterogeneity (required) and the global inconsistency test (optional)
                        html.Div([html.Span(["Heterogeneity", html.Span(" *", className="ui-required",
                                                                        title="Required")],
                                            className="upload-slot-label"), _net_field(k, "tau2", "\u03c4\u00b2")],
                                 className="upload-net-group"),
                        html.Div([html.Span(["Global inconsistency", html.Span(" (optional)",
                                                                                className="upload-slot-req")],
                                            className="upload-slot-label")]
                                 + [_net_field(k, f, lab) for f, lab in NET_FIELDS if f != "tau2"],
                                 className="upload-net-group"),
                    ],
                    className="upload-net",
                ),
                html.Div(id={"type": "upres_mapbox", "index": k, "kind": "effects"}),
                html.Div(id={"type": "upres_mapbox", "index": k, "kind": "ranking"}),
                html.Div(id={"type": "upres_msgs", "index": k}, className="upload-results-status"),
            ],
            className="upload-outcome",
        ))
    return rows


def _change_card():
    """Shown from the Results page (/import-results?change=1): change what NMAstudio produces for the results
    already imported, without uploading them again (show_change_card)."""
    return html.Div(
        [
            html.H3("Change what NMAstudio produces", className="analysis-soon-title"),
            html.P("Your imported results are kept: change these choices and update the results, or upload new "
                   "files below.", className="analysis-soon-text"),
            html.Div([
                html.Div([html.Span("Produce the pairwise meta-analyses forest plots (direct evidence) from your "
                                    "study data?", className="upload-question-text"),
                          _yes_no("change_compute_pairwise")], className="upload-question"),
                html.Div([html.Span(["Produce the funnel plots from your study data?", html.Br(),
                                     html.Span("The standard funnel plots are centred on your uploaded direct estimates when given; "
                                               "otherwise NMAstudio runs the pairwise meta-analyses for them.",
                                               className="upload-question-note")],
                                    className="upload-question-text"),
                          _yes_no("change_compute_funnel")], className="upload-question"),
                html.Div([html.Span("Produce the rankograms from your study data?", className="upload-question-text"),
                          _yes_no("change_compute_rankograms")], className="upload-question"),
                html.Div([html.Span("Evaluate the consistency (split of direct and indirect evidence and global test) from "
                                          "your study data, "
                                    "for the outcomes without consistency p-values?",
                                    className="upload-question-text"),
                          _yes_no("change_compute_consistency")], id="change_consistency_row",
                         className="upload-question"),
            ], className="upload-change-questions"),
            html.Div(html.Button("Update the results", id="change_apply", n_clicks=0,
                                 className="ui-button ui-button-accent setup-run-button"), className="upload-actions"),
            dcc.Loading(html.Div(id="upload_change_msg", className="analysis-soon-text"), type="dot", color="#1f8a8a"),
        ],
        id="upload_change_card",
        className="ui-card analysis-soon analysis-upload import-change-card",
        style={"display": "none"},
    )


def _explanation():
    """What to upload (above the upload box, in the style of the notes of the Setup steps)."""
    var = lambda name, text: html.Li([html.B(name), f" {text}"])
    section = lambda title, *body: html.Div([html.P(html.B(title), className="import-note-title"), *body],
                                            className="import-note-section")
    return html.Div(
        [
            html.Span("i", className="ui-note-icon"),
            html.Div(
                [
                    html.Div(
                        [
                            section(
                                "Relative effects and consistency (required)",
                                html.P("One CSV per outcome, a row for every pair of interventions: intervention 1 "
                                       "vs 2, natural scale (e.g. RR, not log RR), 95% CIs."),
                                html.Ul([
                                    var("Interventions 1 and 2", ""),
                                    var("NMA estimate", "with lower and upper CI"),
                                    var("Direct, indirect estimates", "with CIs (optional)"),
                                    var("Direct vs indirect p-value", "(optional: else NMAstudio can evaluate it)"),
                                    var("Prediction interval", "lower and upper (optional)"),
                                ]),
                            ),
                            section(
                                "Ranking (optional)",
                                html.P("One CSV per outcome: intervention and score from 0 to 1 (higher = better), "
                                       "P-score or SUCRA. NMAstudio can compute the rankograms."),
                            ),
                            section(
                                "Heterogeneity (required) and global inconsistency (optional)",
                                html.P("Type \u03c4\u00b2 (heterogeneity of the network) of each outcome and, if "
                                       "available, the global inconsistency test (Q, df, p-value)."),
                            ),
                        ],
                        className="import-note-grid",
                    ),
                    html.P("Any column names: after uploading a file, choose which column is each variable. The "
                           "intervention names must be those of your dataset.", className="import-note-foot"),
                ],
                className="import-note-text",
            ),
        ],
        className="ui-note import-note",
    )


def _upload_card():
    return html.Div(
        [
            html.P("The results are shown in the Results page and NMA-KIT. They are checked against the dataset "
                   "you imported.", className="analysis-soon-text"),
            html.Div(
                [html.Span("Example results of the demonstration dataset (risk ratios, random effects):",
                           className="upload-templates-label")]
                + [html.Div([html.Span([html.B(o), " ",
                                        html.A("effects", href=f"/assets/templates/example_{o}_effects.csv",
                                               download=f"example_{o}_effects.csv", className="upload-template-link"),
                                        html.A("ranking", href=f"/assets/templates/example_{o}_ranking.csv",
                                               download=f"example_{o}_ranking.csv", className="upload-template-link")],
                                       className="upload-template-group") for o in EXAMPLE_OUTCOMES],
                            className="upload-templates-row"),
                   html.Div(html.A("\u03c4\u00b2 and global inconsistency", href=f"/assets/templates/{EXAMPLE_HET}",
                                   download=EXAMPLE_HET, className="upload-template-link"),
                            className="upload-templates-row")],
                className="upload-templates upload-templates-rows",
            ),
            html.P(["The demonstration dataset can be downloaded on the ", html.A("home page", href="/"),
                    " (\u201cDownload a demonstration dataset\u201d): import it in Setup with the outcomes PASI90 "
                    "and SAE, then upload these files."], className="upload-templates-note"),
            html.Div(id="upload_outcome_rows", className="upload-outcomes"),
            html.P([html.Span("*", className="ui-required"), " required"],
                   className="setup-required-legend upload-required-legend"),
            html.Div(id="upload_results_status", className="upload-results-status"),
            html.Div(
                [
                    html.Div([
                        html.Span("Produce the pairwise meta-analyses forest plots (direct evidence) with NMAstudio "
                                  "from your study data?", className="upload-question-text"),
                        _yes_no("upload_compute_pairwise"),
                    ], className="upload-question"),
                    html.Div([
                        html.Span(["Produce the funnel plots with NMAstudio from your study data?", html.Br(),
                                   html.Span("The standard funnel plots are centred on your uploaded direct estimates when given; "
                                             "otherwise NMAstudio runs the pairwise meta-analyses for them.",
                                             className="upload-question-note")],
                                  className="upload-question-text"),
                        _yes_no("upload_compute_funnel"),
                    ], className="upload-question"),
                    html.Div([
                        html.Span("Compute the rankograms (probability of each rank) with NMAstudio from your "
                                  "study data?", className="upload-question-text"),
                        _yes_no("upload_compute_rankograms"),
                    ], id="upload_rankogram_row", className="upload-question", style={"display": "none"}),
                    html.Div([
                        html.Span(id="upload_consistency_question", className="upload-question-text"),
                        _yes_no("upload_compute_consistency"),
                    ], id="upload_consistency_row", className="upload-question", style={"display": "none"}),
                ],
                id="upload_questions",
                style={"display": "none"},
            ),
            html.Div(
                [
                    html.Button("Clear files", id="upload_results_clear", n_clicks=0,
                                className="ui-button ui-button-secondary"),
                    html.Button("Use these results", id="upload_results_use", n_clicks=0, disabled=True,
                                className="ui-button ui-button-accent setup-run-button"),
                ],
                className="upload-actions",
            ),
            dcc.Loading(html.Div(id="upload_results_run_msg", className="analysis-soon-text"), type="dot",
                        color="#1f8a8a"),
            dcc.Store(id="upload_results_tables", storage_type="memory"),
        ],
        className="ui-card analysis-soon analysis-upload",
    )


layout = html.Div(
    [
        dcc.Location(id="import_page_location", refresh=True),
        html.Div(
            html.Div(
                [
                    html.Span("Results", className="ui-eyebrow"),
                    html.H2("Import your results", className="ui-heading"),
                    html.P("Upload the results of the network meta-analysis you ran outside NMAstudio, for each "
                           "outcome of the dataset you imported.", className="ui-intro"),
                ],
                className="ui-hero-text",
            ),
            className="ui-hero ui-hero-compact",
        ),
        _change_card(),
        html.Div([_explanation(), _upload_card()], className="import-results-step"),
    ],
    className="nma-modern setup-page analysis-page",
)


# ---------------------------------------------------------------- Upload your results ----
def _project_outcomes(outcome_names, n_outcomes):
    """The outcomes of the imported dataset (names beyond the number of outcomes are leftovers)."""
    names = [str(x) for x in outcome_names] if isinstance(outcome_names, list) else []
    try:
        n = int(n_outcomes or 0)
    except (TypeError, ValueError):
        n = 0
    return names[:n] if n > 0 else names


_CONVERTED = {}   # (prepared data, measures) -> converted study data (the files are checked again at each change)


def _with_measures(net_data, measures):
    """The study data converted to the effect measures of the uploaded results (data per arm; tools/analysis_data.py);
    other data as they are."""
    from tools.analysis_data import reconvert, convertible
    if not convertible(net_data) or not measures or not all(measures):
        return net_data
    import hashlib
    key = (hashlib.md5(net_data["prepared"].encode("utf-8")).hexdigest(), tuple(measures))
    if key not in _CONVERTED:
        if len(_CONVERTED) > 8:
            _CONVERTED.clear()
        _CONVERTED[key] = reconvert(net_data, list(measures))
    return _CONVERTED[key]


def _net_df(net_data):
    from tools.utils import get_net_data_json
    return pd.read_json(io.StringIO(get_net_data_json(net_data)), orient="split")


def _outcome_settings(net_df, n):
    """Effect size and direction of each outcome (columns set at import)."""
    def first(col, default):
        return str(net_df[col].dropna().iloc[0]) if col in net_df.columns and net_df[col].notna().any() else default
    return ([first(f"effect_size{k + 1}", "MD") for k in range(n)],
            [first(f"outcome{k + 1}_direction", "beneficial") for k in range(n)])


@callback(
    Output("upload_outcome_rows", "children"),
    Input("import_page_location", "pathname"),
    State("outcome_names_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
)
def show_outcome_rows(_path, outcome_names, n_outcomes, net_data):
    from tools.analysis_data import info_df, measure_choices, stored_measure
    names = _project_outcomes(outcome_names, n_outcomes)
    if not names:
        return None
    df = info_df(net_data)
    from tools.analysis_data import convertible
    # data per arm: no default (the measure must be the one of the uploaded results); else the one of the data
    measures = [] if df is None else [(measure_choices(net_data, df, k),
                                       None if convertible(net_data) else stored_measure(df, k))
                                      for k in range(len(names))]
    return outcome_upload_rows(names, measures)


@callback(
    Output("upload_results_tables", "data"),
    Output({"type": "upres_eff_name", "index": ALL}, "children"),
    Output({"type": "upres_rank_name", "index": ALL}, "children"),
    Output({"type": "upres_eff", "index": ALL}, "contents"),
    Output({"type": "upres_rank", "index": ALL}, "contents"),
    Output({"type": "upres_net", "index": ALL, "field": ALL}, "value"),
    Output({"type": "upres_mapbox", "index": ALL, "kind": ALL}, "children"),
    Input({"type": "upres_eff", "index": ALL}, "contents"),
    Input({"type": "upres_rank", "index": ALL}, "contents"),
    Input({"type": "upres_net", "index": ALL, "field": ALL}, "value"),
    Input("upload_results_clear", "n_clicks"),
    State({"type": "upres_eff", "index": ALL}, "filename"),
    State({"type": "upres_rank", "index": ALL}, "filename"),
    State("upload_results_tables", "data"),
    prevent_initial_call=True,
)
def receive_result_files(eff_c, rank_c, net_vals, _clear, eff_f, rank_f, stored):
    """Keeps, per outcome, the uploaded files (read as tables) and the typed heterogeneity / global test:
    {k: {"effects": [file, json] or [file, None, problem], "ranking": [...], "network": {field: value}}}."""
    n_eff, n_rank, n_net = len(eff_c), len(rank_c), len(net_vals)
    box_ids = [o["id"] for o in ctx.outputs_list[6]]
    if ctx.triggered_id == "upload_results_clear":
        return ({}, [None] * n_eff, [None] * n_rank, [None] * n_eff, [None] * n_rank, [None] * n_net,
                [None] * len(box_ids))
    new_panels = {}
    stored = {str(k): v for k, v in (stored or {}).items()}
    for kind, contents, files in (("effects", eff_c, eff_f), ("ranking", rank_c, rank_f)):
        for k, (c, f) in enumerate(zip(contents, files)):
            if not c:
                continue
            df, problem = UR.read_table(c, f)
            stored.setdefault(str(k), {})[kind] = [f, df.to_json(orient="split") if df is not None else None, problem]
            new_panels[(k, kind)] = mapping_panel(k, kind, f, list(df.columns)) if df is not None else None
    fields = [x["id"] for x in ctx.inputs_list[2]]
    for fid, v in zip(fields, net_vals):
        stored.setdefault(str(fid["index"]), {}).setdefault("network", {})[fid["field"]] = v
    names = lambda kind, n: [((stored.get(str(k)) or {}).get(kind) or [None])[0] for k in range(n)]
    panels = [new_panels.get((b["index"], b["kind"]), no_update) for b in box_ids]
    return (stored, names("effects", n_eff), names("ranking", n_rank), [None] * n_eff, [None] * n_rank,
            [no_update] * n_net, panels)


def _mapping(values, ids):
    """{(outcome index, kind): {variable: column}} from the column dropdowns."""
    out = {}
    for v, i in zip(values or [], ids or []):
        out.setdefault((int(i["index"]), i["kind"]), {})[i["var"]] = v
    return out


def _tables_from_store(stored, outcome_names, mapping=None):
    """The per-outcome uploads as the tables of tools/upload_results.py: the columns chosen for each variable,
    and the outcome added."""
    mapping = mapping or {}
    tables, problems = {}, []
    frames = {"effects": [], "ranking": []}
    net_rows = []
    for k, name in enumerate(outcome_names or []):
        entry = (stored or {}).get(str(k)) or {}
        for kind in ("effects", "ranking"):
            item = entry.get(kind)
            if not item:
                continue
            fname, js, problem = (list(item) + [None, None])[:3]
            if problem or not js:
                problems.append(f"{name}: {fname}: {problem or 'could not be read'}")
                continue
            df = pd.read_json(io.StringIO(js), orient="split")
            df.columns = [str(c) for c in df.columns]
            chosen = mapping.get((k, kind)) or UR.guess_mapping(list(df.columns), kind)
            df, missing = UR.apply_mapping(df, kind, chosen)
            if missing:
                problems.append(f"{name}: {'Ranking' if kind == 'ranking' else 'Relative effects'}: choose the "
                                f"column of {', '.join(missing)}.")
                continue
            # the same file uploaded for two outcomes (same values, whatever the file name)
            label = "Ranking" if kind == "ranking" else "Relative effects"
            same = next((prev_name for prev_name, prev in frames[kind]
                         if prev.drop(columns="outcome").reset_index(drop=True).equals(df.reset_index(drop=True))), None)
            if same is not None:
                problems.append(f"{name}: {label}: the same values as for {same}. Upload the file of {name}.")
                continue
            df["outcome"] = name
            frames[kind].append((name, df))
        net = entry.get("network") or {}
        if entry.get("effects"):  # heterogeneity is required
            tau2 = net.get("tau2")
            if tau2 is None:
                problems.append(f"{name}: type the heterogeneity (\u03c4\u00b2).")
            elif float(tau2) < 0:
                problems.append(f"{name}: the heterogeneity (\u03c4\u00b2) cannot be negative.")
        if any(v is not None for v in net.values()):
            net_rows.append({"outcome": name, **{f: net.get(f) for f, _ in NET_FIELDS}})
    for kind, pairs in frames.items():
        if pairs:
            tables[kind] = pd.concat([df for _, df in pairs], ignore_index=True)
    if net_rows:
        tables["network"] = pd.DataFrame(net_rows)
    return tables, problems


def _check(stored, net_data, outcome_names, mapping=None):
    tables, problems = _tables_from_store(stored, outcome_names, mapping)
    errors, warnings, missing_p = UR.validate(tables, _net_df(net_data), outcome_names or [])
    return tables, problems, errors, warnings, missing_p


def _for_outcome(msgs, name):
    """The messages of one outcome (they start with its name), without the name."""
    out = []
    for m in msgs:
        for prefix in (f"{name}: ", f"Ranking, {name}: "):
            if m.startswith(prefix):
                out.append(("Ranking: " if prefix.startswith("Ranking") else "") + m[len(prefix):])
    return out


@callback(
    Output({"type": "upres_msgs", "index": ALL}, "children"),
    Output("upload_results_status", "children"),
    Output("upload_questions", "style"),
    Output("upload_consistency_row", "style"),
    Output("upload_consistency_question", "children"),
    Output("upload_results_use", "disabled"),
    Output("upload_rankogram_row", "style"),
    Input("upload_results_tables", "data"),
    Input({"type": "upres_map", "index": ALL, "kind": ALL, "var": ALL}, "value"),
    Input({"type": "upres_measure", "index": ALL}, "value"),   # the effect measure of the results
    State({"type": "upres_map", "index": ALL, "kind": ALL, "var": ALL}, "id"),
    State({"type": "upres_msgs", "index": ALL}, "id"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
)
def check_result_files(stored, map_values, measures, map_ids, msg_ids, net_data, outcome_names, n_outcomes):
    hidden = {"display": "none"}
    empty = [None] * len(msg_ids)
    names = _project_outcomes(outcome_names, n_outcomes)
    if not net_data or not names:
        note = html.P("Import your dataset first (Setup).", className="analysis-missing") if not net_data else None
        return empty, note, hidden, hidden, None, True, hidden
    if not any((stored or {}).get(str(k), {}).get("effects") for k in range(len(names))):
        return empty, None, hidden, hidden, None, True, hidden
    from tools.analysis_data import convertible
    if convertible(net_data) and not all(measures or [None]):
        missing = [n for n, m in zip(names, list(measures or []) + [None] * len(names)) if not m]
        return empty, html.P(f"Choose the effect measure of your results ({', '.join(missing)}).",
                             className="analysis-missing"), hidden, hidden, None, True, hidden
    try:
        net_data = _with_measures(net_data, measures)
    except Exception as e:   # (R: the study data could not be converted)
        return empty, html.P(f"The study data could not be converted: {e}", className="analysis-missing"), \
            hidden, hidden, None, True, hidden
    tables, problems, errors, warnings, missing_p = _check(stored, net_data, names, _mapping(map_values, map_ids))
    per_outcome = []
    for k, name in enumerate(names):
        entry = (stored or {}).get(str(k)) or {}
        items = []
        if not entry.get("effects"):
            items.append(html.Li([html.Span("\u2715 ", className="upload-error"),
                                  "Relative effects missing (required)."]))
        items += [html.Li([html.Span("\u2715 ", className="upload-error"), m])
                  for m in _for_outcome(problems + errors, name) if m != "no relative effects uploaded."]
        items += [html.Li([html.Span("! ", className="upload-warning"), m]) for m in _for_outcome(warnings, name)]
        if entry.get("effects") and not any(i for i in items if "upload-error" in str(i)):
            items.insert(0, html.Li([html.Span("\u2713 ", className="upload-ok"), "Checked"]))
        per_outcome.append(html.Ul(items, className="upload-checklist") if items else None)
    # messages that belong to no outcome
    general = [m for m in problems + errors
               if not any(m.startswith(p) for n in names for p in (f"{n}: ", f"Ranking, {n}: "))]
    status = html.Ul([html.Li([html.Span("\u2715 ", className="upload-error"), m]) for m in general],
                     className="upload-checklist") if general else None
    if errors or problems:
        return per_outcome, status, hidden, hidden, None, True, hidden
    if missing_p:
        q = (f"No consistency p-values for {', '.join(missing_p)}. Evaluate the consistency (split of direct and indirect evidence and "
             "global test) with NMAstudio from your study data?")
        return per_outcome, status, {}, {}, q, False, {}
    return per_outcome, status, {}, hidden, None, False, {}


@callback(
    Output("forest_data_STORAGE", "data", allow_duplicate=True),
    Output("league_table_data_STORAGE", "data", allow_duplicate=True),
    Output("ranking_data_STORAGE", "data", allow_duplicate=True),
    Output("consistency_data_STORAGE", "data", allow_duplicate=True),
    Output("net_split_data_STORAGE", "data", allow_duplicate=True),
    Output("net_split_ALL_data_STORAGE", "data", allow_duplicate=True),
    Output("forest_data_prws_STORAGE", "data", allow_duplicate=True),
    Output("funnel_data_STORAGE", "data", allow_duplicate=True),
    Output("results_source_STORAGE", "data", allow_duplicate=True),
    Output("results_ready_STORAGE", "data", allow_duplicate=True),
    Output("upload_results_run_msg", "children"),
    Output("import_page_location", "pathname", allow_duplicate=True),
    Output("net_data_STORAGE", "data", allow_duplicate=True),   # the study data converted to the measures
    Input("upload_results_use", "n_clicks"),
    State("upload_results_tables", "data"),
    State("upload_compute_pairwise", "value"),
    State("upload_compute_funnel", "value"),
    State("upload_compute_consistency", "value"),
    State("upload_compute_rankograms", "value"),
    State({"type": "upres_stype", "index": ALL}, "value"),
    State({"type": "upres_map", "index": ALL, "kind": ALL, "var": ALL}, "value"),
    State({"type": "upres_map", "index": ALL, "kind": ALL, "var": ALL}, "id"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("league_outcomes_RUN", "data"),
    State({"type": "upres_measure", "index": ALL}, "value"),
    running=[(Output("upload_results_use", "disabled"), True, False)],
    prevent_initial_call=True,
)
def use_uploaded_results(n, stored, do_pairwise, do_funnel, do_consistency, do_rankograms, score_types, map_values, map_ids,
                         net_data, outcome_names, n_out, league_choice, measures=None):
    if not n or not stored or not net_data:
        raise PreventUpdate
    from tools.utils import generate_league_table, run_pairwise_MA, generate_funnel_data
    keep = [no_update] * 10
    try:
        original = net_data
        net_data = _with_measures(net_data, measures)
    except Exception as e:
        return keep + [html.Span(f"The study data could not be converted: {e}", className="analysis-missing"),
                       no_update, no_update]
    new_net = net_data if net_data is not original else no_update
    if isinstance(net_data, dict) and ("analysis_opts" in net_data or "analysis_versions" in net_data):
        # (imported results: not those of an analysis run by NMAstudio, whose options and versions were kept with the data)
        new_net = {kk: v for kk, v in net_data.items() if kk not in ("analysis_opts", "analysis_versions")}
    tables, problems, errors, _, missing_p = _check(stored, net_data, _project_outcomes(outcome_names, n_out),
                                                    _mapping(map_values, map_ids))
    if errors or problems:
        return keep + [html.Span("Fix the problems listed above first.", className="analysis-missing"), no_update,
                       no_update]
    names = _project_outcomes(outcome_names, n_out)
    try:
        produced = _produce(tables, missing_p, net_data, names, n_out, do_pairwise, do_funnel, do_consistency,
                            do_rankograms,
                            score_types, league_choice)
    except Exception as e:
        print(f"[upload results] {type(e).__name__}: {e}")
        return keep + [html.Span(f"The results could not be used: {e}", className="analysis-missing"), no_update,
                       no_update]
    return produced + (html.Span("Results ready.", className="upload-ok"), "/results", new_net)


def _produce(tables, missing_p, net_data, names, n_out, do_pairwise, do_funnel, do_consistency, do_rankograms,
             score_types,
             league_choice):
    """The stored results from the uploaded tables and the parts NMAstudio is asked to produce: the values of
    forest, league table, ranking, consistency, direct and indirect evidence (2), pairwise, funnel, results_source and
    results_ready stores. The uploaded tables are kept in results_source ("upload"), so the choices can be
    changed later without uploading again (/import-results?change=1)."""
    from tools.utils import generate_league_table, run_pairwise_MA, generate_funnel_data
    net_df = _net_df(net_data)
    n = len(names) or int(n_out or 1)
    effect_sizes, directions = _outcome_settings(net_df, n)
    failed = []

    computed = {"consistency": {}}
    if missing_p and do_consistency == "yes":
        for k, name in enumerate(names):
            if name not in missing_p:
                continue
            try:
                _, _, consist, _, ns_all = generate_league_table(net_df, k)
                computed["consistency"][k] = (consist, ns_all)
            except Exception as e:  # R error: the consistency stays "not provided"
                print(f"[upload results] consistency {name}: {type(e).__name__}: {e}")
                failed.append(f"consistency ({name})")

    pair = league_choice[0] if isinstance(league_choice, list) and league_choice and isinstance(
        league_choice[0], list) and len(league_choice[0]) == 2 else None
    stores, source = UR.build_results(tables, net_df, names, effect_sizes, directions, computed, pair,
                                      score_types=score_types)

    # pairwise meta-analyses: their forest plots, and the centre of the standard funnel plots
    pairwise, funnel = [], []
    source["pairwise"] = do_pairwise == "yes"
    source["funnel"] = do_funnel == "yes"
    # (the standard funnel plots are centred on the direct estimates: the uploaded ones, so the pairwise
    # meta-analyses are only needed for funnel plots when an outcome has no direct estimates uploaded)
    eff = tables.get("effects")
    no_direct = eff is None or "direct" not in eff.columns or any(
        pd.to_numeric(eff.loc[eff["outcome"] == nm, "direct"], errors="coerce").isna().all() for nm in names)
    if source["pairwise"] or (source["funnel"] and no_direct):
        try:
            pairwise = [run_pairwise_MA(net_df, k).to_json(orient="split") for k in range(n)]
        except Exception as e:
            print(f"[upload results] pairwise: {type(e).__name__}: {e}")
            pairwise, source["pairwise"] = [], False
            failed.append("pairwise meta-analyses")
    if source["funnel"]:
        try:
            funnel = [generate_funnel_data(net_df, k).to_json(orient="split") for k in range(n)]
        except Exception as e:
            print(f"[upload results] funnel: {type(e).__name__}: {e}")
            funnel, source["funnel"] = [], False
            failed.append("funnel plots")
    source["failed"] = failed
    source["rankograms"] = do_rankograms == "yes"
    source["missing_p"] = list(missing_p or [])
    source["asked_consistency"] = do_consistency == "yes"
    source["upload"] = {"tables": {kind: df.to_json(orient="split") for kind, df in tables.items()},
                        "score_types": list(score_types or []), "names": list(names)}

    return (stores["forest_data_STORAGE"], stores["league_table_data_STORAGE"], stores["ranking_data_STORAGE"],
            stores["consistency_data_STORAGE"], stores["net_split_data_STORAGE"],
            stores["net_split_ALL_data_STORAGE"], pairwise, funnel, source, True)


# ---------------------------------------------------------------- change the choices later ----
_STORE_OUTPUTS = ["forest_data_STORAGE", "league_table_data_STORAGE", "ranking_data_STORAGE",
                  "consistency_data_STORAGE", "net_split_data_STORAGE", "net_split_ALL_data_STORAGE",
                  "forest_data_prws_STORAGE", "funnel_data_STORAGE", "results_source_STORAGE",
                  "results_ready_STORAGE"]


@callback(
    Output("upload_change_card", "style"),
    Output("change_compute_pairwise", "value"),
    Output("change_compute_funnel", "value"),
    Output("change_compute_rankograms", "value"),
    Output("change_compute_consistency", "value"),
    Output("change_consistency_row", "style"),
    Input("import_page_location", "search"),
    State("results_source_STORAGE", "data"),
)
def show_change_card(search, source):
    """/import-results?change=1 (from the messages of the Results page): the choices of the imported results,
    to change them without uploading the files again."""
    hidden = {"display": "none"}
    if "change=1" not in str(search or "") or not isinstance(source, dict) or not (source.get("upload") or {}).get(
            "tables"):
        return hidden, no_update, no_update, no_update, no_update, hidden
    yn = lambda b: "yes" if b else "no"
    return ({}, yn(source.get("pairwise")), yn(source.get("funnel", source.get("pairwise"))),
            yn(source.get("rankograms")), yn(source.get("asked_consistency")),
            {} if source.get("missing_p") else hidden)


@callback(
    *[Output(sid, "data", allow_duplicate=True) for sid in _STORE_OUTPUTS],
    Output("upload_change_msg", "children"),
    Output("import_page_location", "pathname", allow_duplicate=True),
    Input("change_apply", "n_clicks"),
    State("change_compute_pairwise", "value"),
    State("change_compute_funnel", "value"),
    State("change_compute_rankograms", "value"),
    State("change_compute_consistency", "value"),
    State("results_source_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("league_outcomes_RUN", "data"),
    running=[(Output("change_apply", "disabled"), True, False)],
    prevent_initial_call=True,
)
def apply_changed_choices(n, do_pairwise, do_funnel, do_rankograms, do_consistency, source, net_data, outcome_names, n_out,
                          league_choice):
    if not n or not isinstance(source, dict) or not net_data:
        raise PreventUpdate
    upload = source.get("upload") or {}
    keep = [no_update] * len(_STORE_OUTPUTS)
    try:
        tables = {kind: pd.read_json(io.StringIO(js), orient="split") for kind, js in (upload.get("tables") or {}).items()}
        names = upload.get("names") or _project_outcomes(outcome_names, n_out)
        produced = _produce(tables, source.get("missing_p"), net_data, names, n_out, do_pairwise, do_funnel,
                            do_consistency,
                            do_rankograms, upload.get("score_types"), league_choice)
    except Exception as e:
        print(f"[upload results] change: {type(e).__name__}: {e}")
        return keep + [html.Span(f"The results could not be updated: {e}", className="analysis-missing"), no_update]
    return list(produced) + [html.Span("Results updated.", className="upload-ok"), "/results"]


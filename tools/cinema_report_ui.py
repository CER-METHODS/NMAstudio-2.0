"""CINeMA evaluation in NMAstudio (pages/cinema_evaluation.py): the report of all domains.

Two boxes (domain menu "Report: all domains"): the report table (top: the six domains, the confidence rating by the
rule chosen, changed by hand where wanted, the reasons for downgrading) and a summary chart (bottom).
Kept in cinema_eval_STORAGE["report"][outcome] = {"rule": key of RATING_RULES, "overrides": {"A:B": rating}}.
Calculations: tools/functions_cinema_report.py.
"""

import dash_ag_grid as dag
import pandas as pd
from dash import html, dcc, callback, clientside_callback, Input, Output, State, ctx, no_update
from dash.exceptions import PreventUpdate

from tools.functions_cinema_report import (DOMAIN_NAMES, RATINGS, RATING_RULES, DEFAULT_RATING_RULE, build_report,
                                           report_table)

REP_BOXES = ("rep", "repsum")
RATING_COLOURS = {"High": "#3f8a4f", "Moderate": "#5a9bd5", "Low": "#b7791f", "Very low": "#B85042",
                  "Not rated": "#9aa5b1"}
LEVEL_FILL = {"No concerns": "#5aa469", "Low risk": "#5aa469", "Some concerns": "#f2c879",
              "Major concerns": "#c0584a", "High risk": "#c0584a", "Not judged": "#d5dbe1"}


def _columns():
    cell_rules = {"rep-no": "['No concerns', 'Low risk'].includes(params.value)",
                  "rep-some": "params.value === 'Some concerns'",
                  "rep-major": "['Major concerns', 'High risk'].includes(params.value)",
                  "rep-none": "params.value === 'Not judged'"}
    # a class per rating ("Low" is not the start of "Very low")
    rating_rules = {"rep-rating-3": "params.value && params.value.indexOf('Very low') === 0",
                    "rep-rating-2": "params.value && params.value.indexOf('Low') === 0",
                    "rep-rating-1": "params.value && params.value.indexOf('Moderate') === 0",
                    "rep-rating-0": "params.value && params.value.indexOf('High') === 0"}
    cols = [{"field": "comparison", "headerName": "Comparison", "width": 150, "pinned": "left"},
            {"field": "Number of studies", "headerName": "Number of studies", "width": 90}]
    cols += [{"field": d, "headerName": d, "width": 120, "cellClassRules": cell_rules} for d in DOMAIN_NAMES]
    cols += [{"field": "rating", "headerName": "Confidence rating", "width": 150, "editable": True,
              "cellEditor": "agSelectCellEditor", "cellEditorParams": {"values": ["By the rule"] + RATINGS},
              "cellClass": "rb-editable", "cellClassRules": rating_rules, "tooltipField": "rating_tip"},
             {"field": "reasons", "headerName": "Reason(s) for downgrading", "width": 230}]
    return cols


def rep_box(box, info_button, expand_buttons):
    if box == "rep":
        body = [
            html.Div([html.Span("CINeMA report", className="cinema-box-title"),
                      html.Span("the six domains and the confidence rating of every comparison",
                                className="cinema-box-sub")], className="cinema-box-head"),
            html.P("The judgements come from the boxes of each domain (change them there). The confidence rating "
                   "follows the rule you choose; change it in the table for any comparison (marked ✎).",
                   className="cinema-box-text"),
            html.Div([html.Span("Confidence rating by", className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rep_rule",
                                     options=[{"label": v, "value": k} for k, v in RATING_RULES.items()],
                                     value=DEFAULT_RATING_RULE, className="cinema-rb-radio cinema-rep-rules")],
                     className="cinema-rep-rule-row"),
            html.Div([
                html.Button("Use the rule for all", id="cinema_rep_reset", n_clicks=0,
                            className="ui-button-secondary cinema-rb-setall",
                            title="Forget the ratings set by hand"),
                html.Button("Use this report in NMAstudio and NMA-KIT", id="cinema_rep_use", n_clicks=0,
                            className="ui-button cinema-rep-use",
                            title="The league tables and NMA-KIT show these confidence ratings for this outcome "
                                  "(instead of an uploaded CINeMA report)"),
            ], className="cinema-rb-options"),
            # whether the league tables and NMA-KIT use this report (rep_report)
            html.Div(id="cinema_rep_used"),
            dcc.Store(id="cinema_rep_shown"),   # the outcome of the report on screen (what the button uses)
            html.Div(id="cinema_rep_missing", className="cinema-missing", style={"display": "none"}),
            html.Div(id="cinema_rep_summary", className="cinema-summary"),
            html.Div([html.Span(className="cinema-spinner"),
                      html.Span([html.B("Preparing the report…"), html.Br(),
                                 "Every domain for every comparison: the first time for an outcome this can take up "
                                 "to a minute (then it is kept)."])],
                     id="cinema_rep_loading", className="cinema-loading", style={"display": "none"}),
            html.Div(dag.AgGrid(id="cinema-rep-grid", columnDefs=_columns(), rowData=[],
                                defaultColDef={"resizable": True, "sortable": True, "wrapHeaderText": True,
                                               "autoHeaderHeight": True, "suppressMovable": True},
                                getRowId="params.data.key", className="ag-theme-alpine cinema-rb-grid",
                                style={"height": "62vh", "width": "100%"},
                                dashGridOptions={"singleClickEdit": True, "stopEditingWhenCellsLoseFocus": True,
                                                 "tooltipShowDelay": 300,
                                                 "overlayNoRowsTemplate": "No comparison to show"}),
                     className="cinema-rb-grid-wrap"),
        ]
        actions = [*expand_buttons("domain", box),
                   html.Button(html.Span([html.Img(src="/assets/icons/download.png", alt=""), html.Span("Download")],
                                         className="panel-action-inner"),
                               id="cinema_rep_download", n_clicks=0, className="panel-action",
                               title="Download the report (file type of the Results page: CSV or Excel), in the "
                                     "format of the CINeMA software"),
                   dcc.Download(id="cinema_rep_file"), dcc.Store(id="cinema_rep_req")]
    else:
        from tools.ui_components import graph_download_button, graph_config
        body = [
            html.Div([html.Span("Summary", className="cinema-box-title"),
                      html.Span("judgements of the comparisons in each domain, and their confidence",
                                className="cinema-box-sub")], className="cinema-box-head"),
            dcc.Graph(id="cinema-repsum-fig", figure={}, config=graph_config("cinema_summary"),
                      style={"height": "460px"}),
        ]
        actions = [*expand_buttons("domain", box), graph_download_button("#cinema-repsum-fig", "cinema_summary")]
    return html.Div([info_button(box), html.Div(actions, className="cinema-box-actions"), *body],
                    id=f"cinema-box-{box}", className="cinema-box cinema-domain-box", style={"display": "none"})


def rep_info(box):
    from pages.cinema_evaluation import _section, _ref
    if box == "rep":
        return "CINeMA report", [
            _section("The report", html.P(
                "One row per comparison of the outcome's network, with the judgement of each of the six domains as "
                "set in their boxes (within-study bias and indirectness: the rule chosen and your changes; "
                "imprecision, heterogeneity and incoherence: CINeMA's rules with the smallest worthwhile "
                "difference; reporting bias: the ROB-MEN table), the number of studies of the direct comparison, the "
                "confidence rating and the reasons for downgrading. “Not judged”: the domain has no "
                "judgement yet (see the note above the table); the comparison then has no confidence rating "
                "(“Not rated”) until every domain is judged, unless you set its rating by hand.")),
            _section("Confidence rating", html.P(
                "The CINeMA software proposes no rating: every comparison starts at High and is set by hand. The "
                "CINeMA paper suggests starting at high and dropping 1 level for each domain with some concerns and 2 "
                "for each domain with major concerns, considering the domains jointly so that related concerns do "
                "not lower the confidence more than once (e.g. imprecision, heterogeneity and incoherence). The "
                "rules:"), html.Ul([html.Li(v) for v in RATING_RULES.values()]),
                html.P("Never below Very low. Any rating can be changed in the table (✎); “By the rule” "
                       "brings it back. The reasons for downgrading are the domains with some or major concerns. The "
                       "paper warns not to rely on programmed rules naively: please check the ratings.")),
            _section("Use in NMAstudio and NMA-KIT", html.P(
                "“Use this report in NMAstudio and NMA-KIT” gives these ratings to the league tables (CINeMA rating "
                "colouring) and NMA-KIT for this outcome, in place of a CINeMA report uploaded on the CINeMA page. "
                "The download has the columns of the CINeMA software's report.")),
            _ref("Nikolakopoulou A, Higgins JPT, Papakonstantinou T, et al. CINeMA: An approach for assessing "
                 "confidence in the results of a network meta-analysis. PLoS Med 2020;17(4):e1003082.",
                 "10.1371/journal.pmed.1003082"),
        ]
    return "Summary", [_section("Summary", html.P(
        "For each domain, how many comparisons have no concerns (low risk), some concerns, major concerns (high "
        "risk) or are not judged yet; last bar: the confidence ratings. The comparisons shown follow the selection "
        "in the network graph."))]


def _state(store, k):
    st = ((store or {}).get("report") or {}).get(str(k)) or {}
    rule = st.get("rule") if st.get("rule") in RATING_RULES else DEFAULT_RATING_RULE
    return {"rule": rule, "overrides": dict(st.get("overrides") or {})}


def _patch(store, k, key, value):
    from dash import Patch
    k = str(k)
    if not isinstance(store, dict):
        return {"report": {k: {key: value}}}
    p = Patch()
    rep = store.get("report")
    if not isinstance(rep, dict):
        p["report"] = {k: {key: value}}
    elif not isinstance(rep.get(k), dict):
        p["report"][k] = {key: value}
    else:
        p["report"][k][key] = value
    return p


def _summary_figure(table):
    import plotly.graph_objects as go
    from tools.forest_plot_builder import INK, MUTED
    cats = DOMAIN_NAMES + ["Confidence rating"]
    fig = go.Figure()
    n = max(len(table), 1)
    groups = [("No concerns / low risk", ("No concerns", "Low risk"), "#5aa469"),
              ("Some concerns", ("Some concerns",), "#f2c879"),
              ("Major concerns / high risk", ("Major concerns", "High risk"), "#c0584a"),
              ("Not judged", ("Not judged",), "#d5dbe1")]
    for name, vals, colour in groups:
        counts = [sum(1 for r in table if r[d] in vals) for d in DOMAIN_NAMES] + [None]
        fig.add_trace(go.Bar(y=cats, x=[100 * c / n if c is not None else None for c in counts], orientation="h",
                             name=name, marker_color=colour, customdata=counts,
                             hovertemplate="%{y}: %{customdata} comparisons (%{x:.0f}%)<extra>" + name + "</extra>"))
    for r_name in RATING_COLOURS:
        c = sum(1 for r in table if r["Confidence rating"] == r_name)
        fig.add_trace(go.Bar(y=cats, x=[None] * len(DOMAIN_NAMES) + [100 * c / n], orientation="h", name=r_name,
                             marker_color=RATING_COLOURS[r_name], customdata=[None] * len(DOMAIN_NAMES) + [c],
                             hovertemplate="Confidence " + r_name + ": %{customdata} comparisons (%{x:.0f}%)"
                                           "<extra></extra>"))
    fig.update_layout(barmode="stack", paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", height=460,
                      margin=dict(l=150, r=20, t=60, b=50), font=dict(color=INK, size=13),
                      meta={"nmaPolished": True, "nmaFontSize": 13, "nmaFixedFont": 13},
                      legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=11),
                                  traceorder="normal"),
                      xaxis=dict(range=[0, 100], ticksuffix="%", gridcolor="#e8edf2", fixedrange=True,
                                 title=dict(text=f"Comparisons ({len(table)})", font=dict(size=12, color=MUTED))),
                      yaxis=dict(autorange="reversed", fixedrange=True))
    return fig


_COMPARE = ["Comparison", "Confidence rating"] + DOMAIN_NAMES


def _use_status(table, k, used_data, used_names):
    """Whether the league tables and NMA-KIT use this report for the outcome: up to date (tick), an earlier version or
    another report or none (warning, red-orange note)."""
    used = used_data[k] if isinstance(used_data, list) and k < len(used_data) else None
    name = used_names[k] if isinstance(used_names, list) and k < len(used_names) else None
    same = False
    if used:
        try:
            import io
            u = pd.read_json(io.StringIO(used), orient="split")
            cur = pd.DataFrame([{c: r[c] for c in _COMPARE} for r in table])
            if all(c in u.columns for c in _COMPARE) and len(u) == len(cur):
                u = u[_COMPARE].astype(str).sort_values("Comparison").reset_index(drop=True)
                cur = cur.astype(str).sort_values("Comparison").reset_index(drop=True)
                same = u.equals(cur)
        except (ValueError, TypeError, KeyError):
            same = False
    if same:
        return html.Span("\u2713 The league tables and NMA-KIT use this report for this outcome.",
                         className="cinema-rb-done")
    ours = name == "CINeMA evaluation in NMAstudio"
    if used and ours:
        text = ("The league tables and NMA-KIT use an earlier version of this report: the judgements or ratings have "
                "changed since. Click \u201cUse this report in NMAstudio and NMA-KIT\u201d to update them.")
    elif used:
        text = (f"The league tables and NMA-KIT use the uploaded CINeMA report ({name or 'uploaded file'}) for this "
                "outcome, not this one. Click \u201cUse this report in NMAstudio and NMA-KIT\u201d to use this "
                "report instead.")
    else:
        text = ("This report is not used yet: the league tables and NMA-KIT show no CINeMA ratings for this outcome. "
                "Click \u201cUse this report in NMAstudio and NMA-KIT\u201d when the judgements are ready.")
    return html.Div([html.Span("!", className="cinema-missing-icon"), html.Span(text)],
                    className="cinema-missing cinema-rep-warning")


def _upload_states():
    from tools.functions_cinema_eval import upload_states
    return upload_states()


def register(net_df_of, selected_comparisons):

    def _table(store, k, net_data, raw_data, settings, up=None):
        from tools.functions_cinema_eval import uploaded_results
        # (up: the four tables, then the SIDDE jobs; functions_cinema_eval.upload_states)
        uploaded = uploaded_results(*up[:4], k, *up[4:5]) if up else None
        rows, notes = build_report(net_df_of(net_data), k, store, raw_data, settings, uploaded)
        st = _state(store, k)
        return report_table(rows, st["rule"], st["overrides"]), notes, st

    @callback(
        Output("cinema-rep-grid", "rowData"),
        Output("cinema_rep_summary", "children"),
        Output("cinema_rep_missing", "children"),
        Output("cinema_rep_missing", "style"),
        Output("cinema-repsum-fig", "figure"),
        Output("cinema_rep_used", "children"),
        Output("cinema_rep_shown", "data"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        Input("cytoscape_cinema", "selectedNodeData"),
        Input("cytoscape_cinema", "selectedEdgeData"),
        Input("cinema_net_data_STORAGE", "data"),
        Input("cinema_filename_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        *_upload_states(),
        running=[(Output("cinema_rep_loading", "style"), {}, {"display": "none"})],
    )
    def rep_report(store, out_idx, group, nodes, edges, used_data, used_names, net_data, raw_data, settings, *up):
        if group != "rep" or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        try:
            table, notes, st = _table(store, k, net_data, raw_data, settings, up)
        except Exception as e:
            print(f"[CINeMA] report: {e}")
            raise PreventUpdate
        show = set(selected_comparisons([{"comparison": r["Comparison"]} for r in table], nodes, edges))
        shown = [r for r in table if r["Comparison"] in show]
        rows = []
        for r in shown:
            a, b = r["Comparison"].split(":", 1)
            import json as _json
            reasons = _json.loads(r["Reason(s) for downgrading"] or "[]")
            rows.append(dict({kk: v for kk, v in r.items() if not kk.startswith("_")},
                             comparison=r["Comparison"], label=f"{a} vs {b}",
                             rating=r["Confidence rating"] + (" ✎" if r["_edited"] else ""),
                             rating_tip=(f"Set by hand (the rule gives {r['_by_rule']})" if r["_edited"] else
                                         "By the rule"), reasons=", ".join(reasons)))
        for row in rows:
            row["comparison"] = row.pop("label")
            row["key"] = row["Comparison"]
        chips = [html.Span([html.B(sum(1 for r in table if r["Confidence rating"] == name)), f" {name.lower()}"],
                           className="cinema-chip", style={"color": col, "borderColor": col})
                 for name, col in RATING_COLOURS.items()]
        imported = [n for n in notes if n.startswith(("From the imported results", "From the analysis"))]
        missing = [n for n in notes if n not in imported]
        parts = []
        if missing:
            parts.append(html.Div([html.Div("Some domains are not complete (comparisons with a domain “Not judged” have "
                                            "no confidence rating yet, unless set by hand):"),
                                   html.Ul([html.Li(n) for n in missing])]))
        if imported:
            parts.append(html.Div(imported[0], className="cinema-rb-note-secondary"))
        note = ([html.Span("i", className="cinema-missing-icon"), html.Div(parts, className="cinema-rb-note-lines")]
                if parts else [])
        return (rows, chips, note, ({} if note else {"display": "none"}), _summary_figure(shown),
                _use_status(table, k, used_data, used_names), k)

    @callback(
        Output("cinema_rep_rule", "value"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
    )
    def rep_rule_load(out_idx, group, store):
        if group != "rep":
            raise PreventUpdate
        return _state(store, int(out_idx or 0))["rule"]

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rep_rule", "value"),
        Input("cinema-rep-grid", "cellValueChanged"),
        Input("cinema_rep_reset", "n_clicks"),
        State("cinema_outcome", "value"),
        State("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rep_edit(rule, changes, _reset, out_idx, group, store):
        if group != "rep":
            raise PreventUpdate
        k = int(out_idx or 0)
        st = _state(store, k)
        trig = ctx.triggered_id
        if trig == "cinema_rep_rule":
            if rule not in RATING_RULES or rule == st["rule"]:
                raise PreventUpdate
            return _patch(store, k, "rule", rule)
        if trig == "cinema_rep_reset":
            if not ctx.triggered[0]["value"] or not st["overrides"]:
                raise PreventUpdate
            return _patch(store, k, "overrides", {})
        if not changes:
            raise PreventUpdate
        own = dict(st["overrides"])
        for ch in (changes if isinstance(changes, list) else [changes]):
            data = ch.get("data") or {}
            key = data.get("key")
            val = str(ch.get("value") or "").replace(" ✎", "")
            if not key or ch.get("colId") != "rating":
                continue
            if val in RATINGS:
                own[key] = val
            else:
                own.pop(key, None)   # "By the rule"
        return _patch(store, k, "overrides", own)

    # "Use this report in NMAstudio and NMA-KIT": the ratings for the league tables and NMA-KIT (as an uploaded CINeMA report)
    @callback(
        Output("cinema_net_data_STORAGE", "data", allow_duplicate=True),
        Output("cinema_filename_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rep_use", "n_clicks"),
        State("cinema_rep_shown", "data"),
        State("cinema_eval_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        State("cinema_net_data_STORAGE", "data"),
        State("cinema_filename_STORAGE", "data"),
        State("number_outcomes_STORAGE", "data"),
        *_upload_states(),
        prevent_initial_call=True,
    )
    def rep_use(n, out_idx, store, net_data, raw_data, settings, current, names, n_out, *up):
        # out_idx: the outcome of the report on screen (not the outcome menu, which may already show another one
        # while its report is being prepared)
        if not n or not net_data or out_idx is None:
            raise PreventUpdate
        k = int(out_idx or 0)
        table, _, _ = _table(store, k, net_data, raw_data, settings, up)
        # (comparisons without a confidence rating, a domain not judged yet: no rating in the league tables and
        # NMA-KIT)
        df = pd.DataFrame([{kk: v for kk, v in r.items() if not kk.startswith("_")} for r in table
                           if r["Confidence rating"] in RATINGS])
        size = max(int(n_out or 0), k + 1)
        data = list(current) if isinstance(current, list) else []
        data += [None] * (size - len(data))
        files = list(names) if isinstance(names, list) else []
        files += [None] * (size - len(files))
        data[k] = df.to_json(orient="split")
        files[k] = "CINeMA evaluation in NMAstudio"
        return data, files

    clientside_callback(
        """
        function(n) {
            if (!n) { return window.dash_clientside.no_update; }
            return {fmt: window.nmaTableFormat ? window.nmaTableFormat() : 'csv', ts: Date.now()};
        }
        """,
        Output("cinema_rep_req", "data"),
        Input("cinema_rep_download", "n_clicks"),
        prevent_initial_call=True,
    )

    @callback(
        Output("cinema_rep_file", "data"),
        Input("cinema_rep_req", "data"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        State("outcome_names_STORAGE", "data"),
        *_upload_states(),
        prevent_initial_call=True,
    )
    def rep_download(req, out_idx, store, net_data, raw_data, settings, names, *up):
        if not isinstance(req, dict) or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        table, _, _ = _table(store, k, net_data, raw_data, settings, up)
        df = pd.DataFrame([{kk: v for kk, v in r.items() if not kk.startswith("_")} for r in table])
        names = names if isinstance(names, list) else []
        name = names[k] if k < len(names) and names[k] else f"outcome{k + 1}"
        base = "cinema_report_" + "".join(ch if ch.isalnum() else "_" for ch in str(name))
        if req.get("fmt") == "xlsx":
            def to_xlsx(buf):
                with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
                    df.to_excel(w, index=False, sheet_name="CINeMA report")
            return dcc.send_bytes(to_xlsx, f"{base}.xlsx")
        return dcc.send_data_frame(df.to_csv, f"{base}.csv", index=False)

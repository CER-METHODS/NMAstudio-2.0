import plotly.express as px, plotly.graph_objects as go
import pandas as pd
import dash_bootstrap_components as dbc
from dash import html
import numpy as np
import re
from tools.utils import modifier_name


def _parse_first_numeric(val):
    """
    Extract the first numeric token from `val` and return as float, or None.
    Accepts formats like "1.23 (0.45, 2.34)", "1.23", "-0.5e-1".
    """
    if val is None:
        return None
    s = str(val)
    m = re.search(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None



_DOT_COLS, _DOT_ROWS = 50, 20            # 1000 dots per intervention
_TEAL, _EMPTY, _DIFF = "#1f8a8a", "#dfe6ec", "#d9643a"


def _dots_figure(treatment, compare, risk_treat, risk_comp):
    """Risks per 1000 as dots: one grid of 1000 dots per intervention (one dot = one person).
    Comparator: its risk in teal. Intervention: the risk both share in teal, the difference in orange,
    filled when there are more events, empty rings when there are fewer."""
    rt = int(max(0, min(1000, round(risk_treat))))
    rc = int(max(0, min(1000, round(risk_comp))))
    gap = 4  # empty rows between the two grids

    def grid(top):
        xs = [i % _DOT_COLS for i in range(1000)]
        ys = [-(top + i // _DOT_COLS) for i in range(1000)]
        return xs, ys

    fig = go.Figure()

    def add(xs, ys, idx, colour, name, hollow=False, size=5.2):
        if not idx:
            return
        fig.add_trace(go.Scatter(
            x=[xs[i] for i in idx], y=[ys[i] for i in idx], mode="markers", name=name, hoverinfo="skip",
            marker=dict(size=size, color="rgba(0,0,0,0)" if hollow else colour,
                        line=dict(color=colour, width=1.2 if hollow else 0), symbol="circle"),
        ))

    # comparator (top)
    xs, ys = grid(0)
    add(xs, ys, list(range(rc, 1000)), _EMPTY, "no event")
    add(xs, ys, list(range(rc)), _TEAL, "event")
    # intervention (below)
    xs, ys = grid(_DOT_ROWS + gap)
    shared = min(rt, rc)
    add(xs, ys, list(range(max(rt, rc), 1000)), _EMPTY, "no event")
    add(xs, ys, list(range(shared)), _TEAL, "event")
    if rt > rc:
        add(xs, ys, list(range(rc, rt)), _DIFF, "more")
    elif rc > rt:
        add(xs, ys, list(range(rt, rc)), _DIFF, "fewer", hollow=True)

    diff = rt - rc
    diff_text = (f"{diff} more per 1000" if diff > 0 else f"{-diff} fewer per 1000" if diff < 0 else "no difference")
    label = dict(xref="x", yref="y", xanchor="left", yanchor="bottom", showarrow=False, x=-0.5,
                 font=dict(size=12, color="#1d2b3a"))
    fig.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=24, b=34), width=420, height=300, autosize=True,
        xaxis=dict(visible=False, range=[-1, _DOT_COLS], fixedrange=True),
        yaxis=dict(visible=False, range=[-(2 * _DOT_ROWS + gap), 2], fixedrange=True),
        annotations=[
            dict(text=f"<b>{compare}</b>: {rc} per 1000", y=0.4, **label),
            dict(text=f"<b>{treatment}</b>: {rt} per 1000 "
                      f"(<span style='color:{_DIFF}'><b>{diff_text}</b></span>)",
                 y=-(_DOT_ROWS + gap) + 0.4, **label),
            dict(text=f"Each dot: one person in 1000 · <span style='color:{_TEAL}'>●</span> with the outcome"
                      + (f" · <span style='color:{_DIFF}'>{'●' if diff > 0 else '○'}</span> difference" if diff else ""),
                 xref="paper", yref="paper", x=0, y=-0.02, xanchor="left", yanchor="top", showarrow=False,
                 font=dict(size=11, color="#5b6b7b")),
        ],
    )
    return fig


def display_modal_barplot(cell, value, rowdata, dots=False):
    if cell is None or len(cell) == 0:
        return go.Figure(data=[], layout={}), html.P(""), {"display": "none"}, {"display": "none"}

    rowdata = pd.DataFrame(rowdata)

    if not (
        "colId" in cell
        and re.fullmatch(r"(RR|OR|HR|MD|SMD)_out\d+(?:_label)?", str(cell["colId"]))
        and cell.get("value") is not None
    ):
        return go.Figure(data=[], layout={}), html.P(""), {"display": "none"}, {"display": "none"}

    colid = str(cell["colId"])
    m = re.search(r"(RR|OR|HR|MD|SMD)_out\d+", colid)
    metric = m.group(1)

    row_idx = cell["rowIndex"]
    treatment = rowdata.loc[row_idx, "Treatment"]
    compare = rowdata.loc[row_idx, "Reference"]
    header = html.P(f"{treatment} VS {compare}")

    # Only display barplot for RR/OR metrics
    if metric not in ["RR", "OR", "HR"]:
        empty_fig = go.Figure()
        empty_fig.update_layout(
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return empty_fig, header, {"display": "none"}, {"display": "none"}

    first_part = cell["value"].split("\n")[0]
    effect = _parse_first_numeric(first_part)

    if value is None:
        value = 20
    value = float(value)

    # ---------- RR / OR / HR ----------
    # risk with the intervention from the comparator's risk: OR on the odds, HR on survival (it used to be
    # risk x effect for all, which is only right for RR)
    from tools.skt_data_helpers import risk_per_1000
    if metric in ["RR", "OR", "HR"] and dots:
        return (_dots_figure(treatment, compare, risk_per_1000(value, effect, metric), value), header,
                {"display": "block"}, {"display": "block"})
    if metric in ["RR", "OR", "HR"]:
        ab_treat = risk_per_1000(value, effect, metric)

        x_data = [ab_treat, int(value)]
        y_data = [treatment, compare]

        annotations = []
        for y, x in zip(y_data, x_data):
            annotations.append(
                dict(
                    x=500,
                    y=y,
                    xref="x",
                    yref="y",
                    text=f"{x} per 1000",
                    showarrow=False,
                    font=dict(size=14),
                )
            )

    # ---------- MD / SMD ----------
    else:
        comp_val = value
        treat_val = value + effect

        x_data = [treat_val, comp_val]
        y_data = [treatment, compare]

        annotations = []
        for y, x in zip(y_data, x_data):
            annotations.append(
                dict(
                    x=x,
                    y=y,
                    xref="x",
                    yref="y",
                    text=f"{x:.2f}",
                    showarrow=False,
                    font=dict(size=14),
                )
            )

    fig = go.Figure()

    # --- gray background bar (1000) ---
    if metric in ["RR", "OR", "HR"]:
        fig.add_bar(
            x=[1000, 1000],
            y=y_data,
            orientation="h",
            marker_color="#eef2f6",  # track (app colours)
            opacity=1,
            hoverinfo="skip",
        )

    # --- actual values bar ---
    fig.add_bar(
        x=x_data,
        y=y_data,
        orientation="h",
        marker_color="#1f8a8a",  # the same colour for both interventions (app colour)
    )


    fig.update_layout(
        showlegend=False,
        barmode="overlay",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=20, b=20),
        width=350,
        height=150,
        autosize=True,
        bargap=0.3,
        annotations=annotations,
        xaxis=dict(
            showgrid=False,
            showline=False,
            showticklabels=False,
            zeroline=False,
            range=[0, 1000] if metric in ["RR", "OR", "HR"] else None,
        ),
        yaxis=dict(showgrid=False, showline=False),
    )


    return fig, header, {"display": "block"}, {"display": "block"}



# def display_modal_text(cell, value, rowdata, outcome_names):
#     if cell is None or len(cell) == 0:
#         # risk_range = html.P("")
#         info_col = html.Span("")
#         return info_col

#     rowdata = pd.DataFrame(rowdata)
#     if (
#         'colId' in cell
#         and re.fullmatch(r"(RR|OR|HR|MD|SMD)_out\d+(?:_label)?", str(cell['colId']))
#         and cell.get('value') is not None
#     ):
#         row_idx = cell["rowIndex"]

#         if value:
#             value = int(value)
#         else:
#             value = 20

#         colid = str(cell.get("colId"))
#         # Determine outcome index from column id (expects RR_outN_label)
#         m = re.search(r"(RR|OR|HR|MD|SMD)_out(\d+)(?:_label)?", colid)
#         idx = int(m.group(2)) if m else 1

#         # Resolve outcome display name from outcome_names if provided
#         try:
#             if outcome_names and len(outcome_names) >= idx and outcome_names[idx - 1]:
#                 out = outcome_names[idx - 1]
#             else:
#                 out = f"Outcome {idx}"
#         except Exception:
#             out = f"Outcome {idx}"

#         # Outcome-specific CI columns
#         rr_low_col = f"CI_lower_out{idx}"
#         rr_up_col = f"CI_upper_out{idx}"

#         rr_low = rowdata.loc[row_idx, rr_low_col] if rr_low_col in rowdata.columns else None
#         rr_up = rowdata.loc[row_idx, rr_up_col] if rr_up_col in rowdata.columns else None

#         first_part = cell["value"].split("\n")[0]
#         rr = _parse_first_numeric(first_part)

#         treatment = rowdata.loc[row_idx, "Treatment"]
#         compare = rowdata.loc[row_idx, "Reference"]

#         ab_treat = int(rr * value) if rr is not None else 0
#         ab_diff = ab_treat - value
#         span_diff = (
#             f"{ab_diff} more per 1000"
#             if ab_diff > 0
#             else f"{abs(ab_diff)} less per 1000"
#         )

#         ab_diff_low = int(rr_low * value) - value if rr_low is not None else 0
#         span_diff_low = (
#             f"{ab_diff_low} more per 1000"
#             if ab_diff_low > 0
#             else f"{abs(ab_diff_low)} less per 1000"
#         )

#         ab_diff_up = int(rr_up * value) - value if rr_up is not None else 0
#         span_diff_up = (
#             f"{ab_diff_up} more per 1000"
#             if ab_diff_up > 0
#             else f"{abs(ab_diff_up)} less per 1000"
#         )

#     else:
#         return ""

#     span1 = html.Span(f"Outcome: {out}", className="skt_span_info2", id="modal_out_name")
#     span2 = html.Span(
#         f"Intervention: {treatment}", className="skt_span_info2", id="standard_treat"
#     )
#     span3 = html.Span(
#         f"Comparator: {compare}", className="skt_span_info2", id="standard_com"
#     )
#     span4 = html.Span(
#         f"Absolute difference: {span_diff}", className="skt_span_info2", id="standard_abs"
#     )
#     span5 = html.Span(
#         f"CI: {span_diff_low} to {span_diff_up}",
#         className="skt_span_info2",
#         id="standard_ci",
#     )
#     children = [span1, span2, span3, span4, span5]

#     return children


def display_modal_text(cell, value, rowdata, outcome_names, net_data):
    if cell is None or len(cell) == 0:
        return html.P(""), html.Span(""), ""  # three outputs: text, label, risk range

    rowdata = pd.DataFrame(rowdata)

    if not (
        "colId" in cell
        and re.fullmatch(r"(RR|OR|HR|MD|SMD)_out\d+(?:_label)?", str(cell["colId"]))
        and cell.get("value") is not None
    ):
        return "","",""

    row_idx = cell["rowIndex"]

    if value:
        value = float(value)
    else:
        value = 20

    colid = str(cell.get("colId"))
    m = re.search(r"(RR|OR|HR|MD|SMD)_out(\d+)(?:_label)?", colid)
    metric = m.group(1)
    idx = int(m.group(2)) if m else 1

    # outcome name
    try:
        if outcome_names and len(outcome_names) >= idx and outcome_names[idx - 1]:
            out = outcome_names[idx - 1]
        else:
            out = f"Outcome {idx}"
    except Exception:
        out = f"Outcome {idx}"

    # CI columns
    low_col = f"CI_lower_out{idx}"
    up_col = f"CI_upper_out{idx}"

    rr_low = rowdata.loc[row_idx, low_col] if low_col in rowdata.columns else None
    rr_up = rowdata.loc[row_idx, up_col] if up_col in rowdata.columns else None

    first_part = cell["value"].split("\n")[0]
    rr = _parse_first_numeric(first_part)

    treatment = rowdata.loc[row_idx, "Treatment"]
    compare = rowdata.loc[row_idx, "Reference"]

    children = [
        html.Span(f"Outcome: {out}", className="skt_span_info2", id="modal_out_name"),
        html.Span(
            f"Intervention: {treatment}", className="skt_span_info2", id="standard_treat"
        ),
        html.Span(
            f"Comparator: {compare}", className="skt_span_info2", id="standard_com"
        ),
    ]

    # -------- RR / OR --------
    if metric in ["RR", "OR", "HR"]:
        from tools.skt_data_helpers import compute_reference_ranges
        from tools.utils import get_net_data_json
        # Load modal data
        net_dat = pd.read_json(get_net_data_json(net_data), orient="split").round(3)
        # the comparator's risk in the data: needs events (not in inverse variance data, e.g. hazard ratios)
        try:
            range_ref_ab = compute_reference_ranges(net_dat, idx-1)
            row = range_ref_ab[range_ref_ab['treat'] == compare]
            min_val = int(row['min_value'].values[0])
            max_val = int(row['max_value'].values[0])
            mean_val = int(round(row['mean_value'].values[0]))
            range_text = html.P(f"The risk of {compare} ranges from {min_val} to {max_val} per 1000 in the dataset "
                                f"(mean {mean_val} per 1000, used to start).")
        except (KeyError, IndexError, ValueError, TypeError):
            range_text = html.P(f"The dataset has no event counts, so enter the risk of {compare} you want to use.")

        enter_label = html.P(f"Enter the risk for {compare} (per 1000):")
        from tools.skt_data_helpers import risk_per_1000
        ab_treat = risk_per_1000(value, rr, metric) if rr is not None else int(value)
        ab_diff = ab_treat - value

        span_diff = (
            f"{ab_diff} more per 1000"
            if ab_diff > 0
            else f"{abs(ab_diff)} less per 1000"
        )

        ab_diff_low = risk_per_1000(value, rr_low, metric) - value if rr_low is not None else 0
        ab_diff_up = risk_per_1000(value, rr_up, metric) - value if rr_up is not None else 0

        span_diff_low = (
            f"{ab_diff_low} more per 1000"
            if ab_diff_low > 0
            else f"{abs(ab_diff_low)} less per 1000"
        )
        span_diff_up = (
            f"{ab_diff_up} more per 1000"
            if ab_diff_up > 0
            else f"{abs(ab_diff_up)} less per 1000"
        )

        children.extend(
            [
                html.Span(
                    f"Absolute difference: {span_diff}",
                    className="skt_span_info2",
                    id="standard_abs",
                ),
                html.Span(
                    f"CI: {span_diff_low} to {span_diff_up}",
                    className="skt_span_info2",
                    id="standard_ci",
                ),
            ]
        )

    # -------- MD / SMD --------
    else:
        range_text = html.P("")
        enter_label = html.P(f"Enter a value for {compare}:")
        children.extend(
            [
                html.Span(
                    f"{metric}: {rr}",
                    className="skt_span_info2",
                    id="standard_effect",
                ),
                html.Span(
                    f"CI: {rr_low.round(2)} to {rr_up.round(2)}",
                    className="skt_span_info2",
                    id="standard_ci",
                ),
            ]
        )

    return  children, enter_label, range_text



def _study_sizes(df, idx):
    """Participants of each study for outcome idx (1, 2, ...): its arms' participants (n1<idx>, n2<idx>),
    each arm once (a study with more than two arms has one row per comparison). {studlab: size}."""
    n1, n2 = f"n1{idx}", f"n2{idx}"
    if n1 not in df.columns or n2 not in df.columns or "studlab" not in df.columns:
        return {}
    arms = pd.concat([
        df[["studlab", "treat1", n1]].set_axis(["studlab", "treat", "n"], axis=1),
        df[["studlab", "treat2", n2]].set_axis(["studlab", "treat", "n"], axis=1),
    ])
    arms["n"] = pd.to_numeric(arms["n"], errors="coerce")
    arms = arms.dropna(subset=["n"]).drop_duplicates(["studlab", "treat"])
    return {str(k): int(v) for k, v in arms.groupby("studlab")["n"].sum().items()}


def _study_effects(df, idx, metric, sizes=None):
    """Effect of each study (rows of df, as in the data: treat1 vs treat2) with its 95% CI, the display text
    in the column "<metric>_ci", the outcome's own risk of bias ("rob") and the study names."""
    te_col, se_col = f"TE{idx}", f"seTE{idx}"
    if te_col not in df.columns or se_col not in df.columns:
        return df.iloc[0:0].copy()
    df = df[df[te_col].notna()].copy()
    # study size for this outcome (participants of all its arms), before the study IDs become names
    # (sizes: from the whole dataset, when df holds only some comparisons of a study)
    sizes = sizes if sizes is not None else _study_sizes(df, idx)
    df["study_size"] = df["studlab"].astype(str).map(sizes) if "studlab" in df.columns else None
    te, se = df[te_col], df[se_col]
    if metric in ("RR", "OR", "HR"):  # analysed on the log scale
        est, lo, hi = np.exp(te), np.exp(te - 1.96 * se), np.exp(te + 1.96 * se)
    else:
        est, lo, hi = te, te - 1.96 * se, te + 1.96 * se
    df[metric], df[f"{metric}_low"], df[f"{metric}_up"] = est, lo, hi

    def fmt(v, a, b):
        try:
            return f"{round(v, 2)}\n({round(a, 2)} to {round(b, 2)})"
        except (TypeError, ValueError):
            return ""

    df[f"{metric}_ci"] = [fmt(v, a, b) for v, a, b in zip(est, lo, hi)] if len(df) else pd.Series(dtype="str")
    df["comparison"] = df["treat1"].astype(str) + " vs " + df["treat2"].astype(str)

    # this outcome's own risk of bias (given in Setup), and the study names instead of the study IDs
    from tools.utils import rob_column, study_names
    df["rob"] = df[rob_column(df, idx - 1)].replace({1: "Low", 2: "Moderate", 3: "High"})
    names = study_names(df)
    if names and "studlab" in df.columns:
        df["studlab"] = df["studlab"].astype(str).map(lambda v: names.get(v, v))
    return df


def display_modal_data(cell, rowdata, df_modal, m, all_studies=False):
    """Studies for the "Study information" table of the window of a KIT summary effect:
    the studies comparing the two interventions (in the direction of the clicked row), or all studies."""
    rowdata = pd.DataFrame(rowdata)
    metric, idx = m.group(1), int(m.group(2))

    if all_studies:
        df = _study_effects(df_modal, idx, metric)
        return df.sort_values(["comparison", "studlab"]).to_dict("records") if len(df) else []

    row_idx = cell["rowIndex"]
    treatment = rowdata.loc[row_idx, "Treatment"]
    compare = rowdata.loc[row_idx, "Reference"]
    df = df_modal[
        ((df_modal["treat1"] == treatment) & (df_modal["treat2"] == compare))
        | ((df_modal["treat1"] == compare) & (df_modal["treat2"] == treatment))
    ].copy()
    # every study in the direction of the clicked row (treatment vs reference)
    te_col = f"TE{idx}"
    swap = (df["treat1"] == compare) & (df["treat2"] == treatment)
    if swap.any():
        df.loc[swap, ["treat1", "treat2"]] = df.loc[swap, ["treat2", "treat1"]].values
        if te_col in df.columns:
            df.loc[swap, te_col] = -df.loc[swap, te_col]
    te_all = df_modal[df_modal[te_col].notna()] if te_col in df_modal.columns else df_modal
    df = _study_effects(df, idx, metric, sizes=_study_sizes(te_all, idx))
    return df.to_dict("records") if len(df) else []


def display_modal_column(m, effect_modifiers, df_modal, all_studies=False, names=None):
    """Columns of the "Study information" table (white cells; the risk of bias coloured)."""
    metric = m.group(1)
    style_certainty = {
        "white-space": "pre",
        "display": "grid",
        "text-align": "center",
        "alignItems": "center",
        "border-left": "solid 0.8px",
    }

    def col(header, field, width=None):
        c = {"headerName": header, "field": field, "suppressHeaderMenuButton": True,
             "editable": False, "resizable": False}
        if width:
            c["width"] = width  # starting width that fits the contents (fit_header_widths keeps it)
        return c

    columns = [col("Study", "studlab", 200)]
    if all_studies:
        columns.append(col("Comparison", "comparison", 170))
    columns += [col(metric, f"{metric}_ci", 150), col("Sample size", "study_size")]  # for this outcome

    df_modal = pd.DataFrame(df_modal)
    for eff_mod in effect_modifiers or []:
        if eff_mod in df_modal.columns:
            field = eff_mod
        elif f"{eff_mod}1" in df_modal.columns:
            field = f"{eff_mod}1"
        else:
            continue
        columns.append(col(modifier_name(eff_mod, names), field))

    rob = col("Risk of bias", "rob")
    rob["cellStyle"] = {"styleConditions": [
        {"condition": "params.value == 'High'", "style": {"backgroundColor": "#B85042", **style_certainty}},
        {"condition": "params.value == 'Low'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},
        {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},
    ]}
    columns.append(rob)
    return columns



def all_studies_table(df, outcome_names, effect_modifiers, mod_names=None):
    """"See all studies" window: one row per study and comparison (as in the data: first intervention vs
    second), for each outcome its effect with the 95% CI and its risk of bias (column groups), then the
    study size and the effect modifiers. Returns (rows, columnDefs)."""
    from tools.utils import study_names
    df = df.copy()
    df["_key"] = df["studlab"].astype(str) + "|" + df["treat1"].astype(str) + "|" + df["treat2"].astype(str)
    names = study_names(df)
    base = df.drop_duplicates("_key").copy()
    base["comparison"] = base["treat1"].astype(str) + " vs " + base["treat2"].astype(str)
    base["study"] = base["studlab"].astype(str).map(lambda v: names.get(v, v) if names else v)

    outcome_names = outcome_names if isinstance(outcome_names, list) else []
    n_out = 0
    while f"TE{n_out + 1}" in df.columns:
        n_out += 1

    def col(header, field, width=None, **extra):
        c = {"headerName": header, "field": field, "suppressHeaderMenuButton": True,
             "editable": False, "resizable": False, **extra}
        if width:
            c["width"] = width
        return c

    rob_style = {"white-space": "pre", "display": "grid", "text-align": "center", "alignItems": "center"}
    rob_colours = {"styleConditions": [
        {"condition": "params.value == 'High'", "style": {"backgroundColor": "#B85042", **rob_style}},
        {"condition": "params.value == 'Low'", "style": {"backgroundColor": "rgb(90, 164, 105)", **rob_style}},
        {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **rob_style}},
    ]}

    columns = [col("Study", "study", 200, pinned="left"), col("Comparison", "comparison", 170, pinned="left")]
    for k in range(1, n_out + 1):
        metric = "RR"
        es = f"effect_size{k}"
        if es in df.columns and df[es].notna().any():
            metric = str(df[es].dropna().iloc[0])
        eff = _study_effects(df, k, metric)
        if len(eff):
            eff["_key"] = df.loc[eff.index, "_key"]
            eff = eff.drop_duplicates("_key").set_index("_key")
            base[f"eff_{k}"] = base["_key"].map(eff[f"{metric}_ci"])
            base[f"rob_{k}"] = base["_key"].map(eff["rob"])
        else:
            base[f"eff_{k}"], base[f"rob_{k}"] = None, None
        # study size for this outcome (participants of all the study's arms); empty without the outcome
        sizes = _study_sizes(df.dropna(subset=[f"TE{k}"]) if f"TE{k}" in df.columns else df, k)
        base[f"size_{k}"] = base["studlab"].astype(str).map(sizes)
        name = outcome_names[k - 1] if k - 1 < len(outcome_names) and outcome_names[k - 1] else f"Outcome {k}"
        columns.append({"headerName": name, "marryChildren": True, "children": [
            col(f"{metric} (95% CI)", f"eff_{k}", 150),
            col("Sample size", f"size_{k}"),
            col("Risk of bias", f"rob_{k}", cellStyle=rob_colours),
        ]})

    for eff_mod in effect_modifiers or []:
        field = eff_mod if eff_mod in base.columns else f"{eff_mod}1" if f"{eff_mod}1" in base.columns else None
        if field:
            columns.append(col(modifier_name(eff_mod, mod_names), field))

    base = base.sort_values(["comparison", "study"])
    keep = ["studlab", "treat1", "treat2", "study", "comparison"] + \
           [c for c in base.columns if c.startswith(("eff_", "rob_", "size_"))] + \
           [c["field"] for c in columns if "field" in c and c["field"] in base.columns]
    base = base[list(dict.fromkeys(c for c in keep if c in base.columns))]
    return base.to_dict("records"), columns

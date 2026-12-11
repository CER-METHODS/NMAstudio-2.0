"""Funnel plots of the Results page ("Consistency & Reporting bias", lower box).

- comparison-adjusted funnel plot (click an intervention in the network graph): every study of the
  comparisons with that intervention, centred at the comparison-specific pooled effect;
- standard funnel plot (click a comparison): the studies of that comparison, centred at its pooled effect.

One look for both (_funnel_figure): studies as dots coloured by comparison, the 95% region shaded, the 99%
limits dotted, the centre line, standard error growing downwards, and a clear pop-up for each study.
"""

from tools.effect_measures import is_ratio
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from tools.utils import get_net_data_json
from tools.plot_prompt import empty_prompt_figure

_COLOURS = px.colors.qualitative.Dark24 + px.colors.qualitative.Light24
_INK, _MUTED, _LINE = "#1d2b3a", "#5b6b7b", "#c9d3dc"
_REGION = "rgba(31, 138, 138, 0.10)"


def _funnel_figure(df, x_col, se_col, center, x_title, note):
    """df: one row per study with studlab, Comparison, x_col (effect), se_col (standard error)."""
    se_max = float(df[se_col].max()) * 1.08 or 1.0
    half = max(float((df[x_col] - center).abs().max()), 2.58 * se_max) * 1.08
    xr = [center - half, center + half]

    fig = go.Figure()
    # 95% region (shaded) and 99% limits (dotted)
    fig.add_trace(go.Scatter(
        x=[center - 1.96 * se_max, center, center + 1.96 * se_max, center - 1.96 * se_max],
        y=[se_max, 0, se_max, se_max], mode="lines", fill="toself", fillcolor=_REGION,
        line=dict(color="rgba(31, 138, 138, 0.45)", width=1, dash="dash"),
        hoverinfo="skip", showlegend=False, name="95% region",
    ))
    for sign in (-1, 1):
        fig.add_trace(go.Scatter(
            x=[center + sign * 2.58 * se_max, center], y=[se_max, 0], mode="lines",
            line=dict(color=_MUTED, width=1, dash="dot"), hoverinfo="skip", showlegend=False, name="99% limits",
        ))
    fig.add_vline(x=center, line=dict(color=_INK, width=1.2), layer="below")

    for i, (comp, g) in enumerate(df.groupby("Comparison", sort=True)):
        colour = _COLOURS[i % len(_COLOURS)]
        fig.add_trace(go.Scatter(
            x=g[x_col], y=g[se_col], mode="markers", name=str(comp),
            marker=dict(size=10, color=colour, opacity=0.9, line=dict(color="#ffffff", width=1.2)),
            customdata=np.stack([g["studlab"].astype(str), g[x_col] - center], axis=-1),
            hovertemplate=(f"<b>%{{customdata[0]}}</b><br>{comp}<br>"
                           "Effect: %{x:.3f} (difference from the centre: %{customdata[1]:.3f})<br>"
                           "Standard error: %{y:.3f}<extra></extra>"),
        ))

    fig.update_layout(
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", font=dict(color=_INK),
        hovermode="closest", clickmode="event+select", autosize=True,
        margin=dict(l=70, r=20, t=54 if "<br>" in note else 34, b=40),  # (room for a two-line note)
        xaxis=dict(title=dict(text=x_title, standoff=8), range=xr, autorange=False, showgrid=True,
                   gridcolor="#eef2f6", zeroline=False, showline=True, linecolor=_LINE, ticks="outside",
                   tickcolor=_LINE, tickfont=dict(color=_MUTED)),
        yaxis=dict(title=dict(text="Standard error", standoff=8), range=[se_max, 0], autorange=False,
                   showgrid=True, gridcolor="#eef2f6", zeroline=False, showline=True, linecolor=_LINE,
                   ticks="outside", tickcolor=_LINE, tickfont=dict(color=_MUTED)),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.16, yanchor="top", font=dict(size=10),
                    itemclick="toggle", itemdoubleclick="toggleothers"),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=_LINE, font=dict(color=_INK), align="left"),
        showlegend=df["Comparison"].nunique() > 1,   # one comparison: its name is in the axis title
        annotations=[dict(text=note, x=0, y=1.02, xref="paper", yref="paper", xanchor="left", yanchor="bottom",
                          showarrow=False, font=dict(size=11.5, color=_MUTED))],
    )
    return fig


def _named(studlabs, net_data):
    """Study names (chosen in Setup) instead of the study IDs, when available."""
    from tools.utils import study_names
    try:
        nd = net_data if isinstance(net_data, pd.DataFrame) else (
            pd.read_json(get_net_data_json(net_data), orient="split") if net_data else None)
    except (ValueError, TypeError):
        nd = None
    names = study_names(nd) if nd is not None else {}
    return studlabs.astype(str).map(lambda v: names.get(v, v)) if names else studlabs


def _log_name(effect_size):
    return f"log {effect_size}" if is_ratio(effect_size) else str(effect_size)


def __Tap_funnelplot(node, outcome_idx, funnel_data, net_data=None):
    """Comparison-adjusted funnel plot of the comparisons with the intervention clicked in the network graph."""
    prompt = ("Click an intervention (node) in the network graph<br>to see the comparison-adjusted funnel plot "
              "of its comparisons")
    if not node or not funnel_data:
        return empty_prompt_figure(prompt)
    try:
        treatment = node[0]["label"]
        data = pd.read_json(funnel_data[int(outcome_idx or 0)], orient="split")
    except (KeyError, IndexError, ValueError, TypeError):
        return empty_prompt_figure(prompt)
    df = data[data.treat2 == treatment].copy()
    df["Comparison"] = (df["treat1"].astype(str) + " vs " + df["treat2"].astype(str))
    df = df.dropna(subset=["TE_adj", "seTE"])
    # only comparisons with at least two studies: a comparison with one study always lies on the centre line
    counts = df["Comparison"].map(df["Comparison"].value_counts())
    single = df[counts < 2]
    df = df[counts >= 2]
    if df.empty:
        return empty_prompt_figure(f"No comparison with {treatment} has two or more studies<br>"
                                   "Click another intervention (node) in the network graph")
    effect_size = data.columns[3] if len(data.columns) > 3 else ""
    df["studlab"] = _named(df["studlab"], net_data)
    note = ("Each dot: a study, centred at the pooled effect of its comparison · shaded: 95% region · "
            "dotted: 99% limits")
    if len(single):
        k = single["Comparison"].nunique()
        note += (f"<br><b>Not shown:</b> {len(single)} {'study' if len(single) == 1 else 'studies'} of {k} "
                 f"comparison{'' if k == 1 else 's'} with a single study "
                 f"({', '.join(sorted(single['Comparison'].unique())[:4])}{', …' if k > 4 else ''})")
    return _funnel_figure(df, "TE_adj", "seTE", 0.0,
                          f"{_log_name(effect_size)}, centred at the comparison-specific pooled effect", note)


def __Tap_funnelplot_normal(edge, outcome_idx, net_data, pw_data):
    """Standard funnel plot of the comparison (edge) clicked in the network graph, centred at its pooled effect."""
    k = int(outcome_idx) + 1 if outcome_idx else 1
    prompt = ("Click a comparison (edge) with at least five studies<br>in the network graph to see its "
              "funnel plot")
    if not edge or len(edge) != 1 or not net_data:
        return empty_prompt_figure(prompt)
    try:
        nd = pd.read_json(get_net_data_json(net_data), orient="split")
    except (ValueError, TypeError):
        return empty_prompt_figure(prompt)
    src, trg = edge[0]["source"], edge[0]["target"]
    df = nd[((nd.treat1 == src) & (nd.treat2 == trg)) | ((nd.treat1 == trg) & (nd.treat2 == src))].copy()
    te, se = f"TE{k}", f"seTE{k}"
    if te not in df.columns or se not in df.columns:
        return empty_prompt_figure(prompt)
    df = df.dropna(subset=[te, se])
    if len(df) < 5:  # too few studies for a funnel plot to be meaningful
        return empty_prompt_figure(f"{src} vs {trg} has fewer than five studies for this outcome<br>"
                                   "Click another comparison (edge) in the network graph")
    # every study in the same direction (treat1 vs treat2 of the first study)
    t1, t2 = df.iloc[0]["treat1"], df.iloc[0]["treat2"]
    flip = df["treat1"] != t1
    df.loc[flip, te] = -df.loc[flip, te]
    df["Comparison"] = f"{t1} vs {t2}"
    df["studlab"] = _named(df["studlab"], nd)
    effect_size = str(df.iloc[0].get(f"effect_size{k}", ""))
    # centre: the pooled effect of the pairwise meta-analysis (on the analysis scale)
    center = float(df[te].mean())
    try:
        pw = pd.read_json(pw_data[k - 1], orient="split")
        row = pw[((pw["treat1"] == t1) & (pw["treat2"] == t2))]
        sign = 1
        if row.empty:
            row, sign = pw[((pw["treat1"] == t2) & (pw["treat2"] == t1))], -1
        if not row.empty:
            d = float(row["TE_diamond"].iloc[0])
            center = sign * (np.log(d) if is_ratio(effect_size) else d)
    except Exception:
        pass
    n = len(df)
    note = (f"Each dot: a study of {t1} vs {t2} ({n} studies) · shaded: 95% region · dotted: 99% limits"
            + (" · at least 10 studies are needed to judge asymmetry" if n < 10 else ""))
    return _funnel_figure(df, te, se, center, f"{_log_name(effect_size)} ({t1} vs {t2})", note)


def funnel_oriented(funnel_data, outcome_idx, net_data, mode, chosen):
    """Comparison-adjusted funnel plot of the comparisons oriented in a meaningful direction (Chaimani & Salanti):
    mode "order": chosen = the interventions from the oldest to the newest; every comparison is newer vs older.
    mode "groups": chosen = the interventions of the second group (e.g. non-sponsored, inactive); every comparison
    between the two groups is first group vs second group (e.g. sponsored vs non-sponsored).
    Comparisons without a direction (an intervention not placed, or two of the same group) are left out. The data
    (R funnel_funct_new) has every study comparison in both orientations: the one of the chosen direction is kept."""
    chosen = [str(c) for c in (chosen or [])]
    if mode == "order":
        prompt = ("Click the interventions in the network graph in order (at least two), e.g. from the oldest to the "
                  "newest<br>or so that the sponsored one comes later: every comparison is then shown as later vs "
                  "earlier")
    else:
        prompt = ("Click the interventions of the second group in the network graph (e.g. the non-sponsored or "
                  "inactive ones):<br>every comparison between the two groups is then shown as first vs second group")
    if not funnel_data or len(chosen) < (2 if mode == "order" else 1):
        return empty_prompt_figure(prompt)
    try:
        data = pd.read_json(funnel_data[int(outcome_idx or 0)], orient="split")
    except (KeyError, IndexError, ValueError, TypeError):
        return empty_prompt_figure(prompt)
    data["treat1"] = data["treat1"].astype(str)
    data["treat2"] = data["treat2"].astype(str)
    trts = set(data["treat1"]) | set(data["treat2"])
    if mode == "order":
        pos = {t: i for i, t in enumerate(chosen)}
        keep = data["treat1"].map(pos).notna() & data["treat2"].map(pos).notna()
        df = data[keep & (data["treat1"].map(pos) > data["treat2"].map(pos))].copy()
        direction = "later vs earlier in the order"
        unplaced = sorted(trts - set(chosen))
    else:
        second = set(chosen)
        df = data[~data["treat1"].isin(second) & data["treat2"].isin(second)].copy()
        direction = "first vs second group"
        unplaced = []
    df["Comparison"] = df["treat1"] + " vs " + df["treat2"]
    df = df.dropna(subset=["TE_adj", "seTE"]).drop_duplicates(subset=["studlab", "treat1", "treat2"])
    counts = df["Comparison"].map(df["Comparison"].value_counts())
    single = df[counts < 2]
    df = df[counts >= 2]
    if df.empty:
        return empty_prompt_figure("No comparison in this direction has two or more studies<br>" + prompt)
    effect_size = data.columns[3] if len(data.columns) > 3 else ""
    df["studlab"] = _named(df["studlab"], net_data)
    note = (f"Each dot: a study, centred at the pooled effect of its comparison ({direction}) · shaded: 95% region "
            "· dotted: 99% limits")
    if mode == "order" and unplaced:
        note += f"<br><b>Not placed in the order</b> (their comparisons are left out): {', '.join(unplaced[:8])}" + \
                (", …" if len(unplaced) > 8 else "")
    if len(single):
        k = single["Comparison"].nunique()
        note += (f"<br><b>Not shown:</b> {k} comparison{'' if k == 1 else 's'} with a single study")
    return _funnel_figure(df, "TE_adj", "seTE", 0.0,
                          f"{_log_name(effect_size)}, centred at the comparison-specific pooled effect ({direction})",
                          note)

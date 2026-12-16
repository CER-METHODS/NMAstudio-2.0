"""Transitivity plots (Results page and NMA-KIT transitivity window): the distribution of a potential
effect modifier across the comparisons of the network, as box plots or as a scatter plot.

- one box (or column of points) per comparison, with every study shown as a point;
- comparisons selected in the network graph are highlighted;
- a dashed line marks the mean of all studies;
- the app's colours and font (finished in the browser by assets/results_figures.js).
"""

import pandas as pd
import plotly.graph_objects as go

from tools.utils import get_net_data_json
from tools.plot_prompt import PROMPT_STYLE, prompt_text

INK = "#1d2b3a"
MUTED = "#5b6b7b"
GRID = "#eef2f6"
LINE = "#c9d3dc"
TEAL = "#1f8a8a"
TEAL_DARK = "#156b6c"
TEAL_FILL = "rgba(31, 138, 138, 0.16)"
HIGHLIGHT = "#e8684a"
HIGHLIGHT_FILL = "rgba(232, 104, 74, 0.18)"
FONT = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'


def _modifier_data(value, net_data, outcome=None):
    """Rows (study x comparison) with the numeric value of the effect modifier, or None; with `outcome` (its index),
    also the standard error of each comparison for that outcome (column "se")."""
    nd = pd.read_json(get_net_data_json(net_data), orient="split")
    col = value if value in nd.columns else (value + "1" if value + "1" in nd.columns else None)
    if col is None:
        return None, value
    se_col = f"seTE{int(outcome) + 1}" if outcome is not None else None
    cols = ["treat1", "treat2", col] + [c for c in ("studlab", se_col) if c and c in nd.columns]
    df = nd[cols].copy()
    if se_col and se_col in df.columns:
        df = df.rename(columns={se_col: "se"})
    df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=[col])
    if df.empty:
        return None, value
    df["Comparison"] = df["treat1"].astype(str) + " vs " + df["treat2"].astype(str)
    df = df.rename(columns={col: "value"})
    if "studlab" not in df.columns:
        df["studlab"] = ""
    df["studlab"] = df["studlab"].astype(str)
    # study names (chosen in Setup) instead of the study IDs
    from tools.utils import study_names
    names = study_names(nd)
    if names:
        df["studlab"] = df["studlab"].map(lambda v: names.get(v, v))
    return df.sort_values("Comparison").reset_index(drop=True), value


def _selected(edges):
    out = set()
    for edge in edges or []:
        out.add(f"{edge['source']} vs {edge['target']}")
        out.add(f"{edge['target']} vs {edge['source']}")
    return out


def _label(value):
    name = str(value)
    return name[:-1] if name.endswith("1") and len(name) > 1 else name


def _finish(fig, df, name, any_selected, kind):
    """Common layout: axes, mean line, note (name: the effect modifier as shown)."""
    mean = float(df["value"].mean())
    lo, hi = float(df["value"].min()), float(df["value"].max())
    pad = (hi - lo) * 0.12 or (abs(hi) * 0.1 or 1)
    n_comp = df["Comparison"].nunique()
    fig.add_hline(y=mean, line=dict(color=MUTED, width=1.2, dash="dash"), layer="below")
    note = (f"Each {'box' if kind == 'box' else 'column'}: the studies of one comparison · "
            f"dashed line: mean of all studies ({mean:.2f})")
    if any_selected:
        note += " · <span style='color:%s'><b>highlighted</b></span>: selected in the network graph" % HIGHLIGHT
    # bottom margin from the longest comparison name (Plotly measuring every rotated label to fit the
    # margin itself made drawing slow)
    longest = max((len(c) for c in df["Comparison"].unique()), default=10)
    rotate = n_comp > 6
    bottom = (60 + int(longest * 5.2)) if rotate else 60
    fig.update_layout(
        # styled here as assets/results_figures.js would, and marked as done, so it is drawn once only
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family=FONT, color=INK, size=12),
        meta={"nmaPolished": True, "nmaFontSize": 12, "nmaFixedFont": 12},
        showlegend=False,
        autosize=True,
        clickmode="event+select",
        hovermode="closest",
        margin=dict(l=70, r=24, t=44, b=min(bottom, 240)),
        modebar=dict(orientation="h", bgcolor="rgba(255,255,255,0.7)", color=MUTED),
        hoverlabel=dict(bgcolor="#fff", bordercolor=LINE, font=dict(family=FONT, color=INK)),
        annotations=[dict(text=note, x=0, y=1.02, xref="paper", yref="paper", xanchor="left", yanchor="bottom",
                          showarrow=False, font=dict(size=11.5, color=MUTED))],
    )
    fig.update_xaxes(
        type="category", categoryorder="array", categoryarray=sorted(df["Comparison"].unique()),
        title=dict(text="Comparison", standoff=8), tickangle=-45 if rotate else 0,
        showgrid=False, showline=True, linecolor=LINE, ticks="outside", tickcolor=LINE, ticklen=4,
        tickfont=dict(size=11, color=MUTED), automargin=False, ticklabeloverflow="allow",
    )
    fig.update_yaxes(
        title=dict(text=name, standoff=8), range=[lo - pad, hi + pad], autorange=False,
        showgrid=True, gridcolor=GRID, zeroline=False, showline=True, linecolor=LINE,
        ticks="outside", tickcolor=LINE, ticklen=4, tickfont=dict(color=MUTED),
    )
    return fig


def _empty(kind):
    plot = "box plots" if kind == "box" else "scatter plot"
    fig = go.Figure()
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=100, r=100, t=12, b=80),
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        annotations=[{
            "text": prompt_text(f"Choose an effect modifier above to see its {plot}<br><br>"
                                "Transitivity is plausible when effect modifiers are<br>"
                                "similarly distributed across comparisons"),
            **PROMPT_STYLE, "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5,
            "xanchor": "center", "showarrow": False,
        }],
    )
    return fig


def __update_boxplot(value, edges, net_data, label=None):
    """label: the user's own name of the effect modifier (NMA-KIT), else the variable name."""
    if not value or not net_data:
        return _empty("box")
    df, value = _modifier_data(value, net_data)
    if df is None:
        return _empty("box")
    name = label or _label(value)
    sel = _selected(edges)
    # three traces in all (it used to be two per comparison, slow to draw): the boxes, the boxes of the
    # comparisons selected in the network graph, and one invisible point per comparison for its pop-up
    traces = []
    on = df["Comparison"].isin(sel)
    for part, colour, dark, fill in ((df[~on], TEAL, TEAL_DARK, TEAL_FILL),
                                     (df[on], HIGHLIGHT, HIGHLIGHT, HIGHLIGHT_FILL)):
        if part.empty:
            continue
        traces.append(go.Box(
            y=part["value"], x=part["Comparison"],
            boxpoints="all", jitter=0.35, pointpos=0, quartilemethod="inclusive",
            fillcolor=fill, line=dict(color=colour, width=1.6),
            marker=dict(color=dark, size=6, opacity=0.8, line=dict(color="#fff", width=0.8)),
            hoverinfo="skip",  # one summary pop-up per comparison instead (below)
        ))
    # one pop-up per comparison: hovering anywhere over its box shows the comparison, the statistics and the
    # studies (an invisible point at the median; hovermode "x" picks it for the whole column)
    groups = list(df.groupby("Comparison", sort=True))
    traces.append(go.Scatter(
        x=[c for c, _ in groups], y=[float(g["value"].median()) for _, g in groups], mode="markers",
        marker=dict(size=1, opacity=0), showlegend=False,
        customdata=[_box_summary(c, g, name) for c, g in groups],
        hovertemplate="%{customdata}<extra></extra>",
        hoverlabel=dict(bgcolor="#fff", bordercolor=[HIGHLIGHT if c in sel else TEAL for c, _ in groups],
                        align="left"),
    ))
    fig = go.Figure(data=traces)
    fig.update_layout(boxmode="overlay")  # the two box traces share the comparison positions
    fig = _finish(fig, df, name, bool(sel & set(df["Comparison"])), "box")
    fig.update_layout(hovermode="x", hoverdistance=25)  # only the comparison under the mouse
    return fig


def _box_summary(comp, group, name, max_studies=12):
    """Text of the pop-up of one box: comparison, statistics, studies (long lists shortened)."""
    v = group["value"].astype(float)
    n = int(v.size)
    fmt = lambda x: f"{x:.2f}"
    lines = [f"<b>{comp}</b>", f"<span style='color:{MUTED}'>{name}</span>",
             f"Studies: <b>{n}</b>"]
    if n:
        sd = f" (SD {fmt(v.std())})" if n > 1 else ""
        lines += [f"Mean: <b>{fmt(v.mean())}</b>{sd}",
                  f"Median: <b>{fmt(v.median())}</b> (IQR {fmt(v.quantile(0.25))} to {fmt(v.quantile(0.75))})",
                  f"Range: {fmt(v.min())} to {fmt(v.max())}"]
    studies = [f"{str(s)}: {fmt(x)}" for s, x in sorted(zip(group["studlab"], v), key=lambda t: t[1])]
    if studies:
        shown = studies[:max_studies]
        lines.append("<br><b>Studies</b>")
        lines += shown
        if len(studies) > max_studies:
            lines.append(f"<i>… and {len(studies) - max_studies} more</i>")
    return "<br>".join(lines)


def __update_scatter(value, edges, net_data, label=None, outcome=0):
    """Scatter plot of the effect modifier across the comparisons. Point size: the inverse variance (1/seTE^2) of each
    study comparison for the outcome shown (equal sizes when the outcome has no standard errors)."""
    if not value or not net_data:
        return _empty("scatter")
    df, value = _modifier_data(value, net_data, outcome)
    if df is None:
        return _empty("scatter")
    name = label or _label(value)
    sel = _selected(edges)
    has_size = False
    if "se" in df.columns:   # (the inverse variance of each study comparison, for the outcome shown)
        se = pd.to_numeric(df["se"], errors="coerce")
        w = 1.0 / se.where(se > 0) ** 2
        if w.notna().any():
            df["weight"] = w.fillna(0)
            has_size = True
            sizeref = 2.0 * max(float(df["weight"].max()), 1e-9) / (26.0 ** 2)
    fig = go.Figure()
    for comp, group in df.groupby("Comparison", sort=True):
        on = comp in sel
        marker = dict(color=HIGHLIGHT if on else TEAL, opacity=0.75, line=dict(color="#fff", width=1))
        if has_size:
            marker.update(size=group["weight"], sizemode="area", sizeref=sizeref, sizemin=4)
        else:
            marker.update(size=9)
        custom = group[["studlab"] + (["weight"] if has_size else [])].values
        fig.add_trace(go.Scatter(
            x=[comp] * len(group), y=group["value"], mode="markers", name=comp, marker=marker,
            customdata=custom,
            hovertemplate="<b>%{x}</b><br>%{customdata[0]}<br>" + name + ": %{y:.2f}"
                          + ("<br>Weight (1/SE\u00b2): %{customdata[1]:,.2f}" if has_size else "")
                          + "<extra></extra>",
        ))
    fig = _finish(fig, df, name, bool(sel & set(df["Comparison"])), "scatter")
    if has_size:
        fig.layout.annotations[0].text += " \u00b7 size: inverse variance"
    return fig

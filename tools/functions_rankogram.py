"""Rankograms (Results, Ranking, lower box): the probability of each rank for every intervention, from
netmeta::rankogram (resampling; R_Codes/all_R_functions.R run_rankogram). Computed when the tab is shown,
for the outcome chosen in the upper box, and kept in memory (the same data and outcome are not computed
again)."""

import hashlib
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from tools.plot_prompt import empty_prompt_figure

_CACHE = {}
_INK, _MUTED, _LINE = "#1d2b3a", "#5b6b7b", "#c9d3dc"
_BAR, _TOP = "#9fcfcf", "#1f8a8a"


def compute_rankogram(net_json, outcome_idx, direction, analysis_settings=None):
    """Long table (treatment, rank, probability, sucra) for one outcome; direction: "beneficial" (larger effects
    are better) or "harmful"."""
    from tools.analysis_options import options_for, options_key
    key = (hashlib.md5(net_json.encode("utf-8")).hexdigest(), int(outcome_idx), str(direction),
           options_key(analysis_settings, int(outcome_idx)))
    if key in _CACHE:
        return _CACHE[key]
    import rpy2.robjects as ro
    from rpy2.robjects import pandas2ri
    from rpy2.robjects.conversion import localconverter
    import tools.utils  # noqa: F401  (loads the R functions)

    df = pd.read_json(net_json, orient="split")
    small = "desirable" if str(direction) == "harmful" else "undesirable"
    from tools.utils import R_LOCK
    with R_LOCK, localconverter(ro.default_converter + pandas2ri.converter):  # one R call at a time
        from tools.utils import r_options
        res = ro.conversion.rpy2py(ro.globalenv["run_rankogram"](
            dat=ro.conversion.py2rpy(df.reset_index(drop=True)), i=int(outcome_idx), small_values=small,
            opts=r_options(options_for(analysis_settings, df, int(outcome_idx)))))
        res = pd.DataFrame(res)
    _CACHE[key] = res
    return res


def rankogram_figure(res, outcome_name="", selected=None, score_label="SUCRA"):
    """One small bar chart per intervention (probability of each rank), ordered by SUCRA; the most likely rank
    is darker. selected: interventions chosen in the network graph (only these are shown)."""
    sucra = res.groupby("treatment")["sucra"].first().sort_values(ascending=False)
    treats = [t for t in sucra.index if not selected or t in selected] or list(sucra.index)
    n_ranks = int(res["rank"].max())
    cols = min(5, len(treats))
    rows = math.ceil(len(treats) / cols)
    fig = make_subplots(rows=rows, cols=cols, shared_yaxes=True,
                        subplot_titles=[f"<b>{t}</b>  {score_label} {sucra[t]:.2f}" for t in treats],
                        horizontal_spacing=0.03, vertical_spacing=min(0.12, 0.5 / max(rows, 1)))
    for k, t in enumerate(treats):
        d = res[res["treatment"] == t].sort_values("rank")
        top = int(d["probability"].values.argmax())
        colours = [_TOP if i == top else _BAR for i in range(len(d))]
        fig.add_trace(go.Bar(
            x=d["rank"], y=d["probability"], marker=dict(color=colours, line=dict(width=0)),
            name=str(t), showlegend=False,
            hovertemplate=f"<b>{t}</b><br>rank %{{x}}: probability %{{y:.1%}}<extra></extra>",
        ), row=k // cols + 1, col=k % cols + 1)
    ticks = [1] + [r for r in range(5, n_ranks + 1, 5) if r < n_ranks] + ([n_ranks] if n_ranks > 1 else [])
    fig.update_xaxes(range=[0.4, n_ranks + 0.6], tickvals=ticks, showgrid=False, linecolor=_LINE,
                     tickfont=dict(size=10, color=_MUTED))
    fig.update_yaxes(range=[0, 1], tickformat=".0%", tickvals=[0, 0.5, 1], gridcolor="#eef2f6",
                     tickfont=dict(size=10, color=_MUTED))
    for ann in fig.layout.annotations:
        ann.font = dict(size=11.5, color=_INK)
    fig.update_layout(
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", bargap=0.15,
        height=max(260, 175 * rows + 70), margin=dict(l=50, r=15, t=60, b=40),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=_LINE, font=dict(color=_INK)),
    )
    note = (f"Probability of each rank (1 = best) for {outcome_name}" if outcome_name else
            "Probability of each rank (1 = best)") + f" · darker bar: the most likely rank · ordered by {score_label}"
    fig.add_annotation(text=note, x=0, y=1, xref="paper", yref="paper", xanchor="left", yanchor="bottom",
                       yshift=32, showarrow=False, font=dict(size=11.5, color=_MUTED))
    return fig


def rankogram_prompt(text):
    return empty_prompt_figure(text)

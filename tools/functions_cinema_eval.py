"""CINeMA evaluation in NMAstudio (pages/CINeMA.py): the first domain, within-study bias (study limitations).

As in CINeMA (Nikolakopoulou et al. 2020, PLoS Med; webapp code scripts/rob/netrob/update.js):
- each network estimate gets the contribution of every study (contribution matrix: netcontrib, study level;
  R function cinema_contributions in R_Codes/all_R_functions.R);
- the contributions of the studies at low, moderate and high risk of bias of the outcome are added up: the bar
  of the estimate;
- a rule turns the bar into a level, 1 = No concerns, 2 = Some concerns, 3 = Major concerns:
    majority: the level with the largest contribution (ties: the lower level, as CINeMA);
    average:  the mean of the levels 1/2/3 weighted by their contributions, rounded (.5 up, as JavaScript's
              Math.round in CINeMA);
    highest:  the highest level with any contribution;
    thresholds (set by the user): Major concerns when the studies at high risk of bias contribute at least
              thr_high %, else Some concerns when those at moderate or high risk contribute at least thr_mod %,
              else No concerns.
  No rule is applied until the user chooses one (as CINeMA); each judgement can be changed by hand.
Studies without a risk of bias for the outcome are shown in grey and left out of the rules (their contribution
is shared out among the others).
"""
import hashlib
import json
import io
import math
import os

import numpy as np
import pandas as pd

LEVELS = {1: "No concerns", 2: "Some concerns", 3: "Major concerns"}
LEVEL_COLOURS = {1: "#3f8a4f", 2: "#b7791f", 3: "#B85042"}
ROB_COLUMNS = [("low", "Low", "#5aa469"), ("moderate", "Moderate", "#f2c879"), ("high", "High", "#c0584a"),
               ("nr", "Not reported", "#c9d3dd")]
RULES = {"majority": "Majority RoB", "average": "Average RoB", "highest": "Highest RoB", "threshold": "Thresholds"}
DEFAULT_THRESHOLDS = {"high": 50, "moderate": 50}  # % (rule "threshold")
METHODS = {"shortestpath": "Shortest path", "randomwalk": "Random walk"}

_ROB_WORDS = {"1": 1, "l": 1, "low": 1,
              "2": 2, "m": 2, "u": 2, "medium": 2, "moderate": 2, "unclear": 2, "some concerns": 2,
              "3": 3, "h": 3, "high": 3}


def rob_level(v):
    """1 / 2 / 3 from the risk-of-bias values of the data (1/2/3, l/m/h, low/moderate/high...), else None."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    t = str(v).strip().lower()
    t = t[:-2] if t.endswith(".0") else t
    return _ROB_WORDS.get(t)


# the domains that split the contributions by a study-level judgement (low / moderate / high)
DOMAINS = {
    "sl": {"title": "Within-study bias", "what": "risk of bias", "short": "RoB"},
    "ind": {"title": "Indirectness", "what": "indirectness", "short": "indirectness"},
}


def domain_column(net_df, out_idx, domain="sl"):
    """The column of the study-level judgements of a domain for the outcome (0-based), or None: risk of bias
    (rob_o<k>, else the general rob), indirectness (indir_o<k>, chosen in Setup)."""
    if domain == "ind":
        col = f"indir_o{int(out_idx) + 1}"
        return col if col in net_df.columns and net_df[col].notna().any() else None
    from tools.utils import rob_column
    col = rob_column(net_df, out_idx)
    return col if col in net_df.columns else None


def study_levels(net_df, out_idx, domain="sl"):
    """Study -> level (1/2/3) of the domain for the outcome."""
    col = domain_column(net_df, out_idx, domain)
    if col is None:
        return {}
    out = {}
    for s, v in zip(net_df["studlab"].astype(str), net_df[col]):
        lvl = rob_level(v)
        if lvl and s not in out:
            out[s] = lvl
    return out


def study_robs(net_df, out_idx):
    """Study -> risk of bias level (1/2/3) of the outcome (its own column rob_o<k>, else the general one)."""
    return study_levels(net_df, out_idx, "sl")


_NETMETA_VERSION = []


def netmeta_version():
    """The version of netmeta loaded in R (part of the cache keys: results of another version are computed again,
    e.g. after an update of netmeta, or by a test server using another version)."""
    if not _NETMETA_VERSION:
        try:
            from tools.utils import R_LOCK
            import rpy2.robjects as ro
            with R_LOCK:
                _NETMETA_VERSION.append(str(ro.r('as.character(packageVersion("netmeta"))')[0]))
        except Exception:
            return "?"
    return _NETMETA_VERSION[0]


def contrib_fingerprint(net_df, out_idx, method):
    """Changes only when the data used by the contribution matrix change (studies, comparisons, effects and
    standard errors of the outcome) or the method: not with the order of the rows, tiny rounding differences, the
    risk of bias or the indirectness (the contributions are shared by the domains)."""
    k = int(out_idx) + 1
    cols = [c for c in ("studlab", "treat1", "treat2", f"TE{k}", f"seTE{k}") if c in net_df.columns]
    d = net_df[cols].copy()
    for c in ("studlab", "treat1", "treat2"):
        if c in d:
            d[c] = d[c].astype(str)
    for c in (f"TE{k}", f"seTE{k}"):
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce").round(8)
    d = d.sort_values([c for c in ("studlab", "treat1", "treat2") if c in d]).reset_index(drop=True)
    h = hashlib.md5(d.to_csv(index=False).encode())
    h.update(f"|{method}|cinema-v5|netmeta-{netmeta_version()}".encode())   # v5: REML heterogeneity
    return h.hexdigest()


def fingerprint(net_df, out_idx, method, domain="sl"):
    """Changes when the contributions or the study-level judgements of the domain change."""
    col = domain_column(net_df, out_idx, domain)
    h = hashlib.md5(contrib_fingerprint(net_df, out_idx, method).encode())
    h.update(f"|{domain}|".encode())
    if col is not None:
        h.update(net_df[["studlab", col]].astype(str).to_json(orient="split").encode())
    return h.hexdigest()


def study_contributions(net_df, out_idx, method="shortestpath"):
    """Contribution of each study to each network estimate (R, netcontrib): comparison, study, contribution."""
    import rpy2.robjects as ro
    from rpy2.robjects import pandas2ri
    from rpy2.robjects.conversion import localconverter
    from tools.utils import _process_rob_column
    from tools.utils import R_LOCK
    fp = contrib_fingerprint(net_df, out_idx, method)
    # one R call at a time (R is not thread-safe); the same request made meanwhile reuses the result
    with R_LOCK:
        if fp in _MEMO:
            return _MEMO[fp].copy()
        cached = _disk_read(fp, ("comparison", "study", "direct"))   # direct: the key of the direct comparison
        if cached is not None:
            _MEMO[fp] = cached
            return cached.copy()
        func = ro.globalenv["cinema_contributions"]
        df = _process_rob_column(net_df.copy())
        with localconverter(ro.default_converter + pandas2ri.converter):
            df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
        res = func(dat=df_r, i=int(out_idx), method=method)
        with localconverter(ro.default_converter + pandas2ri.converter):
            out = pd.DataFrame(ro.conversion.rpy2py(res)).reset_index(drop=True)
        if len(_MEMO) > 20:
            _MEMO.clear()
        _MEMO[fp] = out
        _disk_write(fp, out)
    return out.copy()


_MEMO = {}  # data fingerprint -> contributions (this server process)

# the contributions are also kept on disk, by data fingerprint: they survive a restart of the app or another browser;
# only other data or the other method are computed again. "Reset data" (Setup) forgets those of the project
# (forget_project). (cache/ is not part of the project: .gitignore)
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "cinema")
CACHE_MAX_FILES = 200


def _disk_read(fp, text_cols=("comparison",)):
    """A saved table; text_cols: the columns read as text (the others as read by pandas, e.g. numbers)."""
    path = os.path.join(CACHE_DIR, f"{fp}.csv.gz")
    try:
        if os.path.exists(path):
            os.utime(path, None)  # recently used: kept when old files are removed
            return pd.read_csv(path, dtype={c: str for c in text_cols})
    except Exception as e:
        print(f"[CINeMA] contribution cache (read): {e}")
    return None


def _disk_write(fp, df):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        df.to_csv(os.path.join(CACHE_DIR, f"{fp}.csv.gz"), index=False, compression="gzip")
        files = sorted((os.path.join(CACHE_DIR, f) for f in os.listdir(CACHE_DIR) if f.endswith(".csv.gz")),
                       key=os.path.getmtime)
        for old in files[:-CACHE_MAX_FILES]:
            os.remove(old)
    except Exception as e:
        print(f"[CINeMA] contribution cache (write): {e}")


def forget_project(net_df):
    """"Reset data": the contributions and estimates of this project are no longer kept (memory and disk), so the
    same data loaded again are computed afresh."""
    n = sum(1 for c in net_df.columns if str(c).startswith("TE") and str(c)[2:].isdigit())
    fps = []
    for k in range(n):
        fps += [contrib_fingerprint(net_df, k, m) for m in ("shortestpath", "randomwalk")]
        fps.append("est-" + contrib_fingerprint(net_df, k, "estimates-v3"))
        from tools.functions_cinema_rb import cache_keys as _rb_keys, forget as _rb_forget
        rb = _rb_keys(net_df, k)
        _rb_forget(rb)
        fps += rb
    for fp in fps:
        _MEMO.pop(fp, None)
        _EST_MEMO.pop(fp, None)
        try:
            os.remove(os.path.join(CACHE_DIR, f"{fp}.csv.gz"))
        except FileNotFoundError:
            pass
        except OSError as e:
            print(f"[CINeMA] contribution cache (reset): {e}")


def contribution_matrix(contrib):
    """The contribution matrix to download: one row per network estimate ("A vs B"), one column per study, the
    percentage contribution of the study to the estimate (each row sums to 100)."""
    m = contrib.pivot_table(index="comparison", columns="study", values="contribution", aggfunc="sum", fill_value=0)
    m = (100 * m).round(4)
    m.index = [comparison_label(c) for c in m.index]
    m.index.name = "Network estimate"
    return m.reset_index()


def contribution_matrix_direct(contrib):
    """The contribution matrix by direct comparison: one row per network estimate, one column per direct comparison
    ("A vs B"), the percentage contribution of the direct comparison to the estimate (each row sums to 100). None
    when the contributions do not say which direct comparison they come from."""
    if "direct" not in contrib.columns:
        return None
    m = contrib.pivot_table(index="comparison", columns="direct", values="contribution", aggfunc="sum", fill_value=0)
    m = (100 * m).round(4)
    m.index = [comparison_label(c) for c in m.index]
    m.columns = [comparison_label(c) for c in m.columns]
    m.index.name = "Network estimate"
    return m.reset_index()


def rob_split(contrib, robs):
    """Per comparison: % contribution of the studies at low, moderate, high risk of bias and not reported."""
    df = contrib.copy()
    df["level"] = df["study"].astype(str).map(robs)
    rows = []
    for comp, g in df.groupby("comparison", sort=True):
        total = float(g["contribution"].sum()) or 1.0
        row = {"comparison": str(comp)}
        for key, lvl in (("low", 1), ("moderate", 2), ("high", 3)):
            row[key] = round(100 * float(g.loc[g["level"] == lvl, "contribution"].sum()) / total, 2)
        row["nr"] = round(100 * float(g.loc[g["level"].isna(), "contribution"].sum()) / total, 2)
        rows.append(row)
    return rows


def judge(row, rule, thresholds=None):
    """Level 1/2/3 of a comparison by the rule (None: no rule, or no study with a risk of bias).
    thresholds: {"high": %, "moderate": %} of the rule "threshold"."""
    pct = {1: row.get("low", 0) or 0, 2: row.get("moderate", 0) or 0, 3: row.get("high", 0) or 0}
    known = sum(pct.values())
    if not rule or known <= 0:
        return None
    if rule == "majority":
        best, level = 0, None
        for lvl in (1, 2, 3):  # strict ">": a tie goes to the lower level, as in CINeMA
            if pct[lvl] > best:
                best, level = pct[lvl], lvl
        return level
    if rule == "average":
        mean = sum(lvl * pct[lvl] for lvl in pct) / known
        return int(math.floor(mean + 0.5))  # .5 up (JavaScript Math.round, as in CINeMA)
    if rule == "highest":
        return max(lvl for lvl in pct if pct[lvl] > 1e-9)
    if rule == "threshold":
        thr = dict(DEFAULT_THRESHOLDS, **{k: v for k, v in (thresholds or {}).items() if v is not None})
        share = {lvl: 100 * pct[lvl] / known for lvl in pct}  # among the studies with a risk of bias
        if share[3] >= float(thr["high"]):
            return 3
        if share[2] + share[3] >= float(thr["moderate"]):
            return 2
        return 1
    return None


def comparison_label(comp):
    a, _, b = str(comp).partition(":")
    return f"{a} vs {b}" if b else str(comp)


def selected_comparisons(rows, nodes, edges):
    """Comparisons to show: those of the selected comparisons (edges), else those containing a selected
    intervention (node), else all."""
    comps = [r["comparison"] for r in rows]
    if edges:
        want = {frozenset((str(e.get("source")), str(e.get("target")))) for e in edges}
        return [c for c in comps if frozenset(c.split(":", 1)) in want]
    if nodes:
        ids = {str(n.get("id")) for n in nodes}
        return [c for c in comps if set(c.split(":", 1)) & ids]
    return comps


def _row_labels_trace(go, x, y, labels, xaxis, colour, size):
    """The comparison names left of the plot area as one text trace: Plotly's own tick labels are measured one by
    one (about 5 s for 190 rows, the page cannot scroll meanwhile); a text trace takes a fraction of that."""
    return go.Scatter(x=[x] * len(y), y=y, text=[f"{l}\u00a0\u00a0" for l in labels], mode="text",
                      textposition="middle left", xaxis=xaxis, textfont=dict(size=size, color=colour),
                      showlegend=False, hoverinfo="skip", cliponaxis=False)


def study_limitations_figure(rows, rule, overrides, show, thresholds=None, what="risk of bias"):
    """Stacked bars (low / moderate / high / not reported) of the comparisons in show, with the judgement."""
    import plotly.graph_objects as go
    from tools.forest_plot_builder import INK, MUTED, FONT_PX, CHAR_PX
    by = {r["comparison"]: r for r in rows}
    comps = [c for c in show if c in by]
    labels = [comparison_label(c) for c in comps]
    fig = go.Figure()
    for key, name, colour in ROB_COLUMNS:
        vals = [by[c].get(key, 0) or 0 for c in comps]
        if key == "nr" and not any(vals):
            continue
        fig.add_trace(go.Bar(
            y=labels, x=vals, name=name, orientation="h", marker=dict(color=colour, line=dict(color="#fff", width=0.6)),
            customdata=comps,
            hovertemplate="<b>%{y}</b><br>" + name + f" {what}: " + "%{x:.1f}%<extra></extra>",
        ))
    # judgement column on the right
    ann = []
    if rule or overrides:
        ann.append(dict(x=1, y=1, xref="paper", yref="paper", xanchor="left", yanchor="bottom", xshift=14, yshift=4,
                        text="<b>Judgement</b>", showarrow=False))
    # the judgements as one text trace just right of the plot area (hundreds of annotations block the browser)
    jy, jt, jc, jd = [], [], [], []
    for c, lab in zip(comps, labels):
        own = (overrides or {}).get(c)
        lvl = int(own) if own else judge(by[c], rule, thresholds)
        if not lvl:
            continue
        jy.append(lab); jd.append(c); jc.append(LEVEL_COLOURS[lvl])
        # set by hand: a pencil and "edited" (grey)
        jt.append("\u00a0\u00a0\u00a0" + f"<b>{LEVELS[lvl]}</b>"
                  + (f" <span style='color:{MUTED}'>\u270e edited</span>" if own else ""))
    if jy:
        fig.add_trace(go.Scatter(x=[1] * len(jy), y=jy, text=jt, mode="text", textposition="middle right", xaxis="x2",
                                 textfont=dict(size=FONT_PX, color=jc), customdata=jd, hoverinfo="none",
                                 showlegend=False, cliponaxis=False))
    if comps:
        fig.add_trace(_row_labels_trace(go, 0, labels, labels, "x2", MUTED, FONT_PX))
    # the rule "Thresholds": a light line for each threshold. The bars run low | moderate | high from left to right,
    # so the studies at high level contribute at least X % when the red part starts left of 100 - X, and those at
    # moderate or high level at least Y % when the yellow part starts left of 100 - Y.
    shapes = []
    if rule == "threshold" and comps:
        thr = dict(DEFAULT_THRESHOLDS, **{k: v for k, v in (thresholds or {}).items() if v is not None})
        for key, colour, text in (("high", "#9b2f22", "high"), ("moderate", "#8a5a00", "moderate/high")):
            x = 100 - float(thr[key])
            if not 0 <= x <= 100:
                continue
            shapes.append(dict(type="line", xref="x", yref="paper", x0=x, x1=x, y0=0, y1=1, layer="above",
                               line=dict(color=colour, width=2, dash="dash")))
            # explained in the legend, on the same line as Low / Moderate / High (a dashed line, no data)
            fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name=f"{text} \u2265 {float(thr[key]):g}%",
                                     line=dict(color=colour, width=2, dash="dash"), hoverinfo="skip",
                                     legend="legend2"))
    left = int(max((len(l) for l in labels), default=10) * CHAR_PX + 24)
    right = (205 if overrides else 150) if (rule or overrides) else 24
    height = max(260, 26 * len(comps) + 150)
    fig.update_layout(
        barmode="stack", bargap=0.28,
        height=height, autosize=True,
        # styled here as assets/results_figures.js would and marked as done (its restyle redraws the figure)
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(color=INK, size=FONT_PX, family=PLOT_FONT),
        meta={"nmaFixedFont": FONT_PX, "nmaPolished": True, "nmaFontSize": FONT_PX},
        margin=dict(l=left, r=right, t=92 if shapes else 70, b=50),
        # Low / Moderate / High on one line; the threshold lines (rule "Thresholds") on the line below, side by side
        # (xref paper: the width of the plot area; with xref container Plotly limits a horizontal legend to the left
        # margin and wraps it)
        legend=dict(orientation="h", x=0, y=1, xanchor="left", yanchor="top", yref="container", xref="paper",
                    traceorder="normal", font=dict(size=12)),
        legend2=dict(orientation="h", x=0, y=1, xanchor="left", yanchor="bottom", yref="paper", xref="paper",
                     traceorder="normal", font=dict(size=12), itemwidth=40),
        xaxis=dict(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor="#eef2f5", zeroline=False,
                   title=dict(text="Contribution to the network estimate", font=dict(size=12, color=MUTED)),
                   fixedrange=False),
        # the judgements: an axis over the plot area that does not zoom (the "+"/"−" buttons zoom the bars)
        xaxis2=dict(overlaying="x", range=[0, 1], visible=False, fixedrange=True),
        dragmode="pan",
        # fixed range (reversed: first comparison on top); autorange would pad for the judgement text
        yaxis=dict(type="category", range=[len(comps) - 0.5, -0.5], automargin=False, fixedrange=True,
                   showticklabels=False, ticks=""),
        annotations=ann,
        shapes=shapes,
        clickmode="event",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c9d3dc", font=dict(family=PLOT_FONT, color=INK)),
    )
    fig.update_xaxes(gridcolor="#e8edf2", zerolinecolor="#c9d3dc", linecolor="#c9d3dc", tickfont_color=MUTED)
    fig.update_yaxes(zerolinecolor="#c9d3dc", linecolor="#c9d3dc", tickfont_color=MUTED)
    fig.update_layout(legend_font_family=PLOT_FONT, legend2_font_family=PLOT_FONT)
    return fig


def summary_counts(rows, rule, overrides, show, thresholds=None):
    """Number of comparisons (of those shown) with no / some / major concerns, and without a judgement."""
    by = {r["comparison"]: r for r in rows}
    counts = {1: 0, 2: 0, 3: 0, None: 0}
    for c in show:
        if c not in by:
            continue
        own = (overrides or {}).get(c)
        counts[int(own) if own else judge(by[c], rule, thresholds)] += 1
    return counts


# =====================================================================================================================
# Imprecision, heterogeneity, incoherence: the estimates of every comparison and CINeMA's rules (webapp source:
# purescripts/src/Imprecision/Rules.purs, Inconsistency/Heterogeneity/Nodes.purs, inconsistency/incoherence/update.js;
# Nikolakopoulou et al. 2020)
# =====================================================================================================================
from tools.effect_measures import RATIO_MEASURES   # (OR, RR, HR, ROM)
_EST_MEMO = {}


def comparison_estimates(net_df, out_idx):
    """Network estimate (95% CI, 95% PI), direct and indirect estimates (95% CI), SIDE p-value, number of direct
    studies and global inconsistency p-value (Q between designs) of every comparison "A:B" (R cinema_estimates; a few seconds,
    then kept in memory and on disk like the contributions)."""
    import rpy2.robjects as ro
    from rpy2.robjects import pandas2ri
    from rpy2.robjects.conversion import localconverter
    from tools.utils import _process_rob_column, R_LOCK
    fp = "est-" + contrib_fingerprint(net_df, out_idx, "estimates-v3")
    with R_LOCK:
        if fp in _EST_MEMO:
            return _EST_MEMO[fp].copy()
        cached = _disk_read(fp)
        if cached is not None:
            _EST_MEMO[fp] = cached
            return cached.copy()
        df = _process_rob_column(net_df.copy())
        with localconverter(ro.default_converter + pandas2ri.converter):
            df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
        res = ro.globalenv["cinema_estimates"](dat=df_r, i=int(out_idx))
        with localconverter(ro.default_converter + pandas2ri.converter):
            out = pd.DataFrame(ro.conversion.rpy2py(res)).reset_index(drop=True)
        _EST_MEMO[fp] = out
        _disk_write(fp, out)
    return out.copy()


def range_of_equivalence(value, sm):
    """Range of equivalence from the smallest worthwhile difference, as in NMA-KIT: ratio measures take a relative
    change x between 0 and 1 (0.2 = 20%) and give 1 - x to 1 / (1 - x) (0.2: 0.80 to 1.25); differences give -x to x.
    None if not usable."""
    try:
        x = float(str(value).strip().replace(",", "."))   # a decimal comma is accepted too
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x) or x <= 0:
        return None
    if sm in RATIO_MEASURES:
        if x >= 1:
            return None
        return (1 - x, 1 / (1 - x))
    return (-x, x)


def _crosses(il, ih, zl, zh):
    """CINeMA numberOfCrosses: 0, 1 or 2 boundaries of [zl, zh] crossed by the interval [il, ih]."""
    t1, t2, d1, d2 = zl - ih, zh - il, zl - il, zh - ih
    if t1 * t2 > 0:
        return 0
    if d1 * d2 > 0:
        return 1
    if d2 > 0:
        return 0
    return 2


def _finite(*v):
    try:
        return all(v_ is not None and math.isfinite(float(v_)) for v_ in v)
    except (TypeError, ValueError):
        return False


def _zone(effect, nul, roe):
    """The part of the range of equivalence on the other side of the no-effect line (as CINeMA)."""
    zl0, zh0 = roe
    zl = zl0 if effect > nul else nul
    zh = zh0 if effect < nul else nul
    return zl, zh


def judge_imprecision(r, roe, nul):
    """1 / 2 / 3: crossings of the 95% CI + 1 (CI entirely inside the range of equivalence: no concerns)."""
    if roe is None or not _finite(r.get("te"), r.get("lo"), r.get("hi")):
        return None
    il, ih = float(r["lo"]), float(r["hi"])
    if il > roe[0] and ih < roe[1]:
        return 1
    zl, zh = _zone(float(r["te"]), nul, roe)
    return _crosses(il, ih, zl, zh) + 1


_HET_TABLE = [[1, 2, 3], [0, 1, 2], [0, 0, 1]]


def judge_heterogeneity(r, roe, nul):
    """1 / 2 / 3 from the crossings of the 95% CI and of the 95% prediction interval (CINeMA's 3 x 3 table)."""
    if roe is None or not _finite(r.get("te"), r.get("lo"), r.get("hi"), r.get("pi_lo"), r.get("pi_hi")):
        return None
    il, ih, pl, ph = float(r["lo"]), float(r["hi"]), float(r["pi_lo"]), float(r["pi_hi"])
    in_zone = il > roe[0] and ih < roe[1]
    zl, zh = _zone(float(r["te"]), nul, roe)
    ci = 0 if in_zone else _crosses(il, ih, zl, zh)
    pi = _crosses(pl, ph, roe[0], roe[1]) if in_zone else _crosses(pl, ph, zl, zh)
    lvl = _HET_TABLE[ci][pi]
    return lvl or None


def _areas(lo, hi, roe):
    """Below / within / above the range of equivalence: the areas the interval reaches (CINeMA makeVector)."""
    return (lo < roe[0], lo < roe[1] and hi > roe[0], hi > roe[1])


def is_mixed(r):
    return _finite(r.get("direct"), r.get("d_lo"), r.get("d_hi"), r.get("indirect"), r.get("i_lo"),
                   r.get("i_hi"), r.get("p_side"))


def has_direct(r):
    """The comparison has direct evidence (studies, or a direct estimate)."""
    k = r.get("k")
    return (_finite(k) and float(k) > 0) or _finite(r.get("direct"))


def only_direct(r):
    return has_direct(r) and not _finite(r.get("indirect"))


def no_global_test(r):
    """Only indirect evidence and no global inconsistency test (e.g. a network without a closed loop): the choice of
    the incoherence box (noloop)."""
    return not has_direct(r) and not _finite(r.get("global_p"))


def judge_incoherence(r, roe, nul):
    """Comparisons with direct and indirect evidence: SIDE (or SIDDE, or the imported) p >= 0.10 no concerns, else by
    the areas (below / within / above the range of equivalence) on which the direct and indirect 95% CIs agree (both
    reach it, or both do not; CINeMA incoherence/update.js: f === s): 3 no, 2 some, 0-1 major concerns.
    Only direct evidence: no concerns (the network estimate is the direct estimate; the CINeMA documentation).
    Only indirect evidence: the global inconsistency test, p > 0.10 no, 0.05-0.10 some, <= 0.05 major concerns (the
    CINeMA software); without a global test (e.g. a network without a closed loop), the choice of the incoherence box
    (noloop): major concerns (the CINeMA software) or no concerns. SIDDE still running (split_wait): not judged yet."""
    if r.get("split_wait") is True:
        return None
    if _finite(r.get("direct"), r.get("d_lo"), r.get("d_hi"), r.get("indirect"), r.get("i_lo"), r.get("i_hi")):
        # (direct and indirect evidence; without a p-value, by the areas only, as the CINeMA software)
        if _finite(r.get("p_side")) and float(r["p_side"]) >= 0.1:
            return 1
        if roe is None:
            return None
        a = _areas(float(r["d_lo"]), float(r["d_hi"]), roe)
        b = _areas(float(r["i_lo"]), float(r["i_hi"]), roe)
        agree = sum(1 for x, y in zip(a, b) if x == y)
        return {0: 3, 1: 3, 2: 2, 3: 1}[agree]
    if has_direct(r):
        return 1   # (only direct evidence)
    p = r.get("global_p")
    if not _finite(p):
        return 1 if r.get("noloop") == "none" else 3
    p = float(p)
    return 1 if p > 0.1 else 2 if p > 0.05 else 3


def no_loops(r):
    """The network has no closed loop (degrees of freedom of the global inconsistency test 0, e.g. two
    interventions): incoherence is not applicable."""
    d = r.get("df_inc")
    if _finite(d):
        return float(d) == 0
    # netmeta gives no degrees of freedom (and no p-value) when there is no loop
    return "df_inc" in r and not _finite(r.get("global_p"))


JUDGES = {"imp": judge_imprecision, "het": judge_heterogeneity, "inc": judge_incoherence}

# incoherence of the comparisons with only indirect evidence when there is no global inconsistency test (e.g. a
# network without a closed loop)
NOLOOP_CHOICES = {"major": "Major concerns (incoherence cannot be judged; as the CINeMA software)",
                  "none": "No concerns (incoherence cannot occur without a closed loop)"}
NOLOOP_DEFAULT = "major"


def with_noloop(rows, choice):
    """The rows with the choice for a network without a closed loop (judge_incoherence)."""
    choice = choice if choice in NOLOOP_CHOICES else NOLOOP_DEFAULT
    return [dict(r, noloop=choice) for r in rows]


def _fmt(v):
    return "–" if not _finite(v) else f"{float(v):.2f}"


PLOT_FONT = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
COL_SPLIT = 0.6    # the forest plot takes the left part of the width, the values and judgements the rest
VAL_W = 0.54       # on the second axis (0..1): the values end just before it, the judgements start at it
VAL_END = 0.50


def pairwise_tau2(pw_json):
    """Comparison "A:B" (sorted) -> tau2 of its pairwise meta-analysis (forest_data_prws_STORAGE of one outcome)."""
    try:
        pw = pd.read_json(io.StringIO(pw_json), orient="split")
    except (ValueError, TypeError):
        return {}
    if pw.empty or not {"treat1", "treat2", "tau2"} <= set(pw.columns):
        return {}
    out = {}
    for t1, t2, t in zip(pw["treat1"].astype(str), pw["treat2"].astype(str), pw["tau2"]):
        # both orders: the comparisons of the estimates are sorted by R
        for key in (f"{t1}:{t2}", f"{t2}:{t1}"):
            if out.get(key) is None:
                out[key] = float(t) if pd.notna(t) else None
    return out


def estimates_figure(rows, mode, roe, sm, show, overrides=None, flipped=None, tau2=None):
    """Forest plot of the comparisons in show: mode "imp" (network estimate, 95% CI), "het" (with the 95% prediction
    interval), "inc" (direct and indirect estimates); the range of equivalence as a blue band; the values and the
    judgement in columns on the right."""
    import plotly.graph_objects as go
    from tools.forest_plot_builder import INK, MUTED, FONT_PX, CHAR_PX
    by = {r["comparison"]: r for r in rows}
    comps = [c for c in show if c in by]
    log = sm in RATIO_MEASURES
    nul = 1.0 if log else 0.0
    judge = JUDGES[mode]
    step = 1.0
    ys = {c: -i * step for i, c in enumerate(comps)}
    fig = go.Figure()
    xs = [nul] + (list(roe) if roe else [])

    # one trace per series (lines joined with gaps, markers in one trace): hundreds of separate traces make
    # Plotly block the browser for many seconds
    series = {}

    def _series(name, kind, colour, width):
        return series.setdefault((name, kind), {"colour": colour, "width": width, "x": [], "y": [], "c": [], "t": []})

    def seg(c, lo, hi, y, colour, width, name, legend, cdata, text):
        if not _finite(lo, hi):
            return
        xs.extend([float(lo), float(hi)])
        sr = _series(name, "line", colour, width)
        sr["x"] += [lo, hi, None]
        sr["y"] += [y, y, None]

    def dot(c, x, y, colour, size, name, text):
        if not _finite(x):
            return
        sr = _series(name or "estimate", "dot", colour, size)
        sr["x"].append(x)
        sr["y"].append(y)
        sr["c"].append(c)
        sr["t"].append(text)

    for c in comps:
        r, y = by[c], ys[c]
        lab = comparison_label(c)
        if mode in ("imp", "het"):
            if mode == "het":
                seg(c, r.get("pi_lo"), r.get("pi_hi"), y, "#f4b9a6", 9, "95% prediction interval", True, c, "")
            seg(c, r.get("lo"), r.get("hi"), y, INK, 2, "95% confidence interval", True, c, "")
            txt = (f"<b>{lab}</b><br>{sm} {_fmt(r.get('te'))} (95% CI {_fmt(r.get('lo'))} to {_fmt(r.get('hi'))})"
                   + (f"<br>95% PI {_fmt(r.get('pi_lo'))} to {_fmt(r.get('pi_hi'))}" if mode == "het" else ""))
            dot(c, r.get("te"), y, "#1f8a8a", 9, "", txt)
        else:
            for key, lo, hi, dy, colour, name in (("direct", "d_lo", "d_hi", -0.17, "#5b6b7b", "Direct"),
                                                   ("indirect", "i_lo", "i_hi", 0.17, "#a7b3bf", "Indirect")):
                if _finite(r.get(key)):
                    seg(c, r.get(lo), r.get(hi), y + dy, colour, 2, f"{name} estimate (95% CI)", True, c, "")
                    dot(c, r.get(key), y + dy, colour, 8, name,
                        f"<b>{lab}</b><br>{name} {sm} {_fmt(r.get(key))} (95% CI {_fmt(r.get(lo))} to "
                        f"{_fmt(r.get(hi))})")
    order = ["95% prediction interval", "95% confidence interval", "Direct estimate (95% CI)",
             "Indirect estimate (95% CI)"]
    for (name, kind), sr in sorted(series.items(), key=lambda kv: order.index(kv[0][0]) if kv[0][0] in order else 9):
        if kind == "line":
            fig.add_trace(go.Scatter(x=sr["x"], y=sr["y"], mode="lines", line=dict(color=sr["colour"], width=sr["width"]),
                                     name=name, legendgroup=name, showlegend=True, hoverinfo="skip",
                                     connectgaps=False))
    for (name, kind), sr in series.items():
        if kind == "dot":
            fig.add_trace(go.Scatter(x=sr["x"], y=sr["y"], mode="markers", showlegend=False,
                                     marker=dict(color=sr["colour"], size=sr["width"], symbol="square"),
                                     customdata=sr["c"], text=sr["t"], hovertemplate="%{text}<extra></extra>"))
    # range of equivalence, line of no effect
    if roe:
        fig.add_vrect(x0=roe[0], x1=roe[1], fillcolor="#6fa8dc", opacity=0.22, line_width=0, layer="below")
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(symbol="square", size=12,
                                 color="rgba(111,168,220,0.45)"), name="Range of equivalence"))
    fig.add_vline(x=nul, line=dict(color="#8a99a8", width=1.2))
    # columns on the right: the values, (heterogeneity: the comparison-specific tau2), the judgement
    show_tau = mode == "het" and tau2 is not None
    col_split, val_end, val_w = (0.53, 0.40, 0.66) if show_tau else (COL_SPLIT, VAL_END, VAL_W)
    tau_end = 0.62
    ann = []
    vals_title = {"imp": f"{sm} (95% CI)", "het": "95% PI", "inc": "SIDE p / global p"}[mode]
    ann.append(dict(x=val_end, y=1, xref="x2", yref="paper", xanchor="right", yanchor="bottom", yshift=4,
                    text=f"<b>{vals_title}</b>", showarrow=False))
    if show_tau:
        ann.append(dict(x=tau_end, y=1, xref="x2", yref="paper", xanchor="right", yanchor="bottom", yshift=4,
                        text="<b>τ²</b>", showarrow=False))
    ann.append(dict(x=val_w, y=1, xref="x2", yref="paper", xanchor="left", yanchor="bottom", yshift=4,
                    text="<b>Judgement</b>", showarrow=False))
    # the right columns as text points on a second x axis (hundreds of annotations block the browser)
    vx, vy, vt, jx, jy, jt, jc, jd = [], [], [], [], [], [], [], []
    for c in comps:
        r, y = by[c], ys[c]
        if mode == "imp":
            v = f"{_fmt(r.get('te'))} ({_fmt(r.get('lo'))}, {_fmt(r.get('hi'))})"
        elif mode == "het":
            v = f"({_fmt(r.get('pi_lo'))}, {_fmt(r.get('pi_hi'))})"
        else:
            v = (f"SIDE p = {float(r['p_side']):.2f}" if is_mixed(r)
                 else f"global p = {float(r['global_p']):.2f}" if _finite(r.get("global_p")) else "global p: –")
        vx.append(val_end); vy.append(y); vt.append(v)
        own = (overrides or {}).get(c)
        lvl = int(own) if own else judge(r, roe, nul)
        if lvl:
            jx.append(val_w); jy.append(y); jc.append(LEVEL_COLOURS[lvl]); jd.append(c)
            jt.append(f"<b>{LEVELS[lvl]}</b>" + (f" <span style='color:{MUTED}'>✎ edited</span>" if own else ""))
    fig.add_trace(go.Scatter(x=vx, y=vy, text=vt, mode="text", textposition="middle left", xaxis="x2",
                             textfont=dict(size=11, color=MUTED), showlegend=False, hoverinfo="skip",
                             cliponaxis=False))
    if show_tau and comps:
        # pairwise tau2 of the direct comparison (two studies or more), "–" otherwise
        tt = [(lambda t: "–" if t is None or not _finite(t) else ("< 0.001" if 0 < float(t) < 0.001
                                                                   else f"{float(t):.3f}"))(tau2.get(c))
              for c in comps]
        fig.add_trace(go.Scatter(x=[tau_end] * len(comps), y=[ys[c] for c in comps], text=tt, mode="text",
                                 textposition="middle left", xaxis="x2", textfont=dict(size=11, color=MUTED),
                                 showlegend=False, hoverinfo="skip", cliponaxis=False))
    if comps:
        fig.add_trace(_row_labels_trace(go, 0, [ys[c] for c in comps], [comparison_label(c) for c in comps], "x3",
                                        MUTED, FONT_PX))
    if jx:
        fig.add_trace(go.Scatter(x=jx, y=jy, text=jt, mode="text", textposition="middle right", xaxis="x2",
                                 textfont=dict(size=FONT_PX, color=jc), showlegend=False, hoverinfo="none",
                                 customdata=jd, cliponaxis=False))
    # x range: every interval, the range of equivalence and the no-effect line
    xs = [float(v) for v in xs if _finite(v) and (not log or float(v) > 0)]
    if log:
        a, b = math.log10(min(xs)), math.log10(max(xs))
        pad = max(0.06 * (b - a), 0.03)
        x_range = [a - pad, b + pad]
    else:
        a, b = min(xs), max(xs)
        pad = max(0.06 * (b - a), 1e-6)
        x_range = [a - pad, b + pad]
    left = int(max((len(comparison_label(c)) for c in comps), default=10) * CHAR_PX + 24)
    height = max(260, 26 * len(comps) + 150)
    fig.update_layout(
        # styled here as assets/results_figures.js would (white background, Inter, colours) and marked as done:
        # its restyle would make Plotly draw this large figure a second time
        height=height, autosize=True, paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(color=INK, size=FONT_PX, family=PLOT_FONT),
        meta={"nmaFixedFont": FONT_PX, "nmaPolished": True, "nmaFontSize": FONT_PX},
        margin=dict(l=left, r=20, t=70, b=50), annotations=ann, clickmode="event", hovermode="closest",
        legend=dict(orientation="h", x=0, y=1, xanchor="left", yanchor="top", yref="container", xref="paper",
                    traceorder="normal", font=dict(size=12)),
        xaxis=dict(type="log" if log else "linear", range=x_range, showgrid=True, gridcolor="#eef2f5",
                   zeroline=False, title=dict(text=sm, font=dict(size=12, color=MUTED)), fixedrange=False,
                   domain=[0, col_split]),
        dragmode="pan",
        xaxis2=dict(domain=[col_split, 1], range=[0, 1], visible=False, fixedrange=True),
        # the comparison names (text trace at its 0: the left edge of the forest plot)
        xaxis3=dict(overlaying="x", range=[0, 1], visible=False, fixedrange=True),
        yaxis=dict(showticklabels=False, ticks="",
                   range=[-(len(comps) - 1) * step - 0.7, 0.7], showgrid=False, zeroline=False, fixedrange=True),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c9d3dc", font=dict(family=PLOT_FONT, color=INK)),
    )
    fig.update_xaxes(gridcolor="#e8edf2", zerolinecolor="#c9d3dc", linecolor="#c9d3dc", tickfont_color=MUTED)
    fig.update_yaxes(zerolinecolor="#c9d3dc", linecolor="#c9d3dc", tickfont_color=MUTED)
    fig.update_layout(legend_font_family=PLOT_FONT)
    return fig


def estimate_counts(rows, mode, roe, show, overrides=None, sm="RR"):
    by = {r["comparison"]: r for r in rows}
    nul = 1.0 if sm in RATIO_MEASURES else 0.0
    counts = {1: 0, 2: 0, 3: 0, None: 0}
    for c in show:
        if c in by:
            own = (overrides or {}).get(c)
            counts[int(own) if own else JUDGES[mode](by[c], roe, nul)] += 1
    return counts


# ---------------------------------------------------------------------------------------------------------------
# Results imported in Setup ("Import existing results", tools/upload_results.py): the CINeMA evaluation uses them
# whenever they have the value (network estimate and 95% CI, 95% prediction interval, direct and indirect estimates,
# node-splitting p-value, global inconsistency test); NMAstudio's own estimates (cinema_estimates) fill the rest.
# The contributions and the meta-regression need the study data and are computed by NMAstudio as before.
# ---------------------------------------------------------------------------------------------------------------
def upload_states():
    """The dcc.Store States a callback needs for uploaded_results (to splice into its decorator)."""
    from dash import State
    return [State("results_source_STORAGE", "data"), State("forest_data_STORAGE", "data"),
            State("net_split_ALL_data_STORAGE", "data"), State("consistency_data_STORAGE", "data"),
            State("sidde_jobs_STORAGE", "data")]


def split_waiting(sidde_jobs, k):
    """SIDDE (tools/sidde_jobs.py) has not finished for outcome k: its direct and indirect estimates are not known
    yet."""
    from tools.sidde_jobs import pending
    job = ((sidde_jobs or {}).get("jobs") or {}).get(str(int(k)))
    return bool(job) and pending({"jobs": {"x": job}})


def uploaded_results(source, forest, netsplit_all, consistency, k, sidde_jobs=None):
    """The results of outcome k shown on the Results page ({"forest", "split", "cons"}: JSON tables): imported
    ("Import existing results"), or those of the analysis run by NMAstudio ("own": True), so that the evaluation uses
    the estimates of the model analysed (its network estimates and intervals, direct / indirect estimates and
    node-splitting p-values, global inconsistency test); None without results. SIDDE still running for the outcome
    ("split_wait"): no direct and indirect estimates (incoherence waits for them)."""
    part = lambda lst: lst[k] if isinstance(lst, list) and k < len(lst) else None
    up = {"forest": part(forest), "split": part(netsplit_all), "cons": part(consistency)}
    if not any(up.values()):
        return None
    if not (isinstance(source, dict) and source.get("results") == "uploaded"):
        up["own"] = True
        if split_waiting(sidde_jobs, k):
            up["split_wait"] = True
    return up


def uploaded_fingerprint(uploaded):
    if not uploaded:
        return ""
    return "-up" + hashlib.md5(json.dumps(uploaded, sort_keys=True, default=str).encode()).hexdigest()[:12]


def _read(js):
    import io
    try:
        return pd.read_json(io.StringIO(js), orient="split") if js else None
    except (ValueError, TypeError):
        return None


def effective_estimates(net_df, k, uploaded=None):
    """(estimates, fields taken from the imported results): NMAstudio's estimates of every comparison, with the
    imported values where they exist."""
    est = comparison_estimates(net_df, k).copy()
    for c in est.columns:
        if c not in ("comparison", "sm"):
            est[c] = pd.to_numeric(est[c], errors="coerce")
    if not uploaded:
        return est, []
    sm = str(est["sm"].dropna().iloc[0]) if "sm" in est.columns and est["sm"].notna().any() else ""
    ratio = sm in RATIO_MEASURES
    inv = (lambda v: 1.0 / v if _finite(v) and float(v) != 0 else np.nan) if ratio else (
        lambda v: -float(v) if _finite(v) else np.nan)
    used = set()
    forest = _read(uploaded.get("forest"))
    fidx = {}
    if forest is not None and {"Treatment", "Reference"} <= set(forest.columns):
        es = next((c for c in forest.columns if c == sm), None) or next(
            (c for c in forest.columns if c not in ("Treatment", "Reference", "CI_lower", "CI_upper", "pre_lower",
                                                    "pre_upper", "WEIGHT", "tau2") and not str(c).startswith(
                ("direct", "indirect"))), None)
        for r in forest.to_dict("records"):
            fidx[(str(r["Treatment"]), str(r["Reference"]))] = (r.get(es), r.get("CI_lower"), r.get("CI_upper"),
                                                              r.get("pre_lower"), r.get("pre_upper"))
    split = _read(uploaded.get("split"))
    sidx = {}
    if split is not None and "comparison" in split.columns:
        for r in split.to_dict("records"):
            a, b = str(r["comparison"]).split(":", 1)
            sidx[(a, b)] = r
    for i, r in est.iterrows():
        a, b = str(r["comparison"]).split(":", 1)
        f = fidx.get((a, b))
        if f is not None:
            te, lo, hi, plo, phi = f
            if _finite(te, lo, hi):
                est.loc[i, ["te", "lo", "hi"]] = [float(te), float(lo), float(hi)]
                used.add("network estimates")
            if _finite(plo, phi):
                est.loc[i, ["pi_lo", "pi_hi"]] = [float(plo), float(phi)]
                used.add("prediction intervals")
        s, flip = sidx.get((a, b)), False
        if s is None and (b, a) in sidx:
            s, flip = sidx[(b, a)], True
        if s is not None:
            # (the split of direct and indirect evidence provided: used as it is for this comparison, its empty values
            # too (e.g. no indirect evidence), not completed with NMAstudio's)
            d = (s.get("direct"), s.get("direct_low"), s.get("direct_up"))
            ind = (s.get("indirect"), s.get("indirect_low"), s.get("indirect_up"))
            if flip:
                d = (inv(d[0]), inv(d[2]), inv(d[1]))
                ind = (inv(ind[0]), inv(ind[2]), inv(ind[1]))
            num = lambda v: float(v) if _finite(v) else np.nan
            est.loc[i, ["direct", "d_lo", "d_hi"]] = [num(v) for v in d]
            est.loc[i, ["indirect", "i_lo", "i_hi"]] = [num(v) for v in ind]
            est.loc[i, "p_side"] = num(s.get("p-value"))
            if _finite(s.get("k")):
                est.loc[i, "k"] = float(s["k"])
            used.add("direct and indirect estimates and their p-values")
    cons = _read(uploaded.get("cons"))
    if cons is not None and len(cons):
        # (the global test provided: used as it is, also when it has no p-value, e.g. no closed loop)
        p, d = cons.iloc[0].get("p-value"), cons.iloc[0].get("df(Q)")
        est["global_p"] = float(p) if _finite(p) else np.nan
        est["df_inc"] = float(d) if _finite(d) else np.nan
        used.add("global inconsistency test")
    if uploaded.get("split_wait"):
        # SIDDE still running: the direct and indirect estimates of the analysis are not known yet, and those of
        # another model are not used (incoherence is judged when SIDDE has finished)
        est[["direct", "d_lo", "d_hi", "indirect", "i_lo", "i_hi", "p_side"]] = np.nan
        est["split_wait"] = True
        used -= {"direct and indirect estimates and their p-values"}
    order = ["network estimates", "prediction intervals", "direct and indirect estimates and their p-values",
             "global inconsistency test"]
    return est, [u for u in order if u in used]


def uploaded_note(used, own=False):
    """The sentence saying what the evaluation takes from the imported results (own: from the analysis run by
    NMAstudio, as on the Results page)."""
    if not used:
        return ""
    if own:
        return ("From the analysis (as on the Results page): " + ", ".join(used) + ". The rest, and the "
                "contributions of the studies and the meta-regression, are computed with a random-effects inverse "
                "variance model of the network analysed.")
    return ("From the imported results: " + ", ".join(used) + ". The rest (and the contributions and the "
            "meta-regression, which need the study data) is computed by NMAstudio.")


# ---------------------------------------------------------------------------------------------------------------
# The demo project: its results were computed earlier (heterogeneity DerSimonian-Laird) and its CINeMA reports come
# from the CINeMA software, while the evaluation in NMAstudio runs the analysis again with the current options (REML)
# ---------------------------------------------------------------------------------------------------------------
DEMO_NOTE = ("This is the demo project: its results were computed earlier with other default options "
             "(heterogeneity estimated with DerSimonian–Laird) and its CINeMA reports come from the CINeMA "
             "software. The evaluation in NMAstudio uses these results, but computes the contributions of the "
             "studies with the current default options (restricted maximum likelihood, REML), so small differences "
             "from the uploaded CINeMA reports can occur.")


def is_demo_results(forest_data):
    """True for the demo project with its original results (rerunning the analysis changes them: then False)."""
    try:
        from assets.psoriasisDemo import PSORIASIS_DATA
        demo = PSORIASIS_DATA.get("forest_data_STORAGE") or []
        return bool(forest_data) and bool(demo) and forest_data[0] == demo[0]
    except Exception:
        return False

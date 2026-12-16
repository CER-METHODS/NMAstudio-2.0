"""One look for the forest plots of the Results page (network forest plot and pairwise forest plot).

forest_figure() draws:
- one row per treatment / study: a square (sized by weight) with its 95% CI as a line,
  optionally the 95% prediction interval as a wider light band behind it;
- optionally a summary row (diamond) under a thin separator line;
- the row names on the left and value columns (estimate, 95% CI, ...) on the right, in the page font;
- the line of no effect, an axis range that fits every interval, and "Favours ..." labels on both
  sides of the line of no effect.
Fonts and axis colours are finished in the browser by assets/results_figures.js.
"""

import math

import plotly.graph_objects as go

INK = "#1d2b3a"
MUTED = "#5b6b7b"
LINE = "#c9d3dc"
TEAL = "#1f8a8a"
TEAL_DARK = "#156b6c"
PI_BAND = "#f6c4b7"  # light red-orange (prediction intervals)

ROW_PX = 24          # height of one row
FONT_PX = 13         # fixed font size (assets/results_figures.js keeps it: meta.nmaFixedFont)
CHAR_PX = 7.9        # approximate width of one character at FONT_PX (for margins and column widths)
MIN_PLOT_PX = 300    # the plot area is at least this wide: a wider figure (the box scrolls) rather than a squeezed plot


def min_figure_width(fig):
    """The smallest width of the figure (px) that leaves MIN_PLOT_PX for the plot between its margins (the names on
    the left, the value columns on the right)."""
    m = fig.layout.margin
    return int((m.l or 0) + (m.r or 0) + MIN_PLOT_PX)
NAME_GAP = 14        # space between the row names and the plot
BADGE_R = 9          # radius (px) of the coloured circles of a symbol column (e.g. risk of bias)


def _finite(v):
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def _fmt(v, digits=2):
    return f"{float(v):.{digits}f}" if _finite(v) else "–"


def fmt_interval(lo, hi, digits=2):
    if not (_finite(lo) and _finite(hi)):
        return "–"
    return f"({float(lo):.{digits}f}, {float(hi):.{digits}f})"


def _log_ticks(lo, hi):
    """Readable ticks (1-2-5 series) inside [lo, hi] (data units)."""
    ticks = []
    for exp in range(-4, 5):
        for m in (1, 2, 5):
            t = m * 10 ** exp
            if lo <= t <= hi:
                ticks.append(t)
    if len(ticks) > 9:  # wide ranges: powers of ten (and the line of no effect) only
        ticks = [t for t in ticks if math.log10(t).is_integer()]
    return ticks


def forest_figure(rows, *, effect_label, log, columns, name_header,
                  left_label, right_label, summary=None, show_pi=False,
                  footnote=None, ref_line=None, title=None, download_title=None):
    """Build a forest plot.

    rows: list of dicts with label, est, lo, hi and optionally weight, pi_lo, pi_hi (top to bottom).
    columns: list of (header, row_values, summary_value) shown to the right of the plot; an optional fourth
    item gives a colour per row, and an optional fifth a symbol per row: the row is then drawn as a coloured
    circle with the symbol (e.g. the risk of bias: green "+", amber "−", red "×"), and an optional sixth item,
    a list of (symbol, colour, label), is the key shown under the column.
    summary: optional dict with label, est, lo, hi and optionally pi_lo, pi_hi and colour (diamond row); or a list
    of them (several diamond rows, e.g. common and random effects); a column's summary_value is then a list too.
    left_label / right_label: text under the axis on each side of the line of no effect.
    ref_line: optional x value of a dashed vertical line (e.g. the pooled estimate).
    title: optional title shown above the plot (editable in the browser, included in downloads).
    download_title: optional title added only to downloaded images (assets/results_figures.js).
    Returns (figure, height in px).
    """
    null = 1.0 if log else 0.0
    n = len(rows)
    y_rows = [n - i for i in range(n)]  # first row at the top
    sums = (list(summary) if isinstance(summary, (list, tuple)) else [summary]) if summary else []
    y_sums = [-j for j in range(len(sums))]   # (the summary rows under the separator line)
    y_sum = 0 if sums else None

    def sum_values(v):
        """The summary value(s) of a column, one per summary row."""
        if isinstance(v, (list, tuple)):
            return list(v) + [None] * (len(sums) - len(v))
        return [v] + [None] * (len(sums) - 1)

    # ---------- x range: every interval and the line of no effect ----------
    xs = [null]
    for r in rows + sums:
        for k in ("lo", "hi", "est") + (("pi_lo", "pi_hi") if show_pi else ()):
            v = r.get(k)
            if _finite(v) and (not log or float(v) > 0):
                xs.append(float(v))
    if log:
        a, b = math.log10(min(xs)), math.log10(max(xs))
        pad = max(0.07 * (b - a), 0.05)
        x_range = [a - pad, b + pad]
        to_axis = math.log10  # annotations on a log axis use log10 units
    else:
        a, b = min(xs), max(xs)
        pad = max(0.07 * (b - a), 1e-6)
        x_range = [a - pad, b + pad]
        to_axis = float

    fig = go.Figure()

    # ---------- prediction intervals: light band behind the CI ----------
    if show_pi:
        px_, py_ = [], []
        for r, y in zip(rows, y_rows):
            if _finite(r.get("pi_lo")) and _finite(r.get("pi_hi")):
                px_ += [r["pi_lo"], r["pi_hi"], None]
                py_ += [y, y, None]
        for s_, ys in zip(sums, y_sums):
            if _finite(s_.get("pi_lo")) and _finite(s_.get("pi_hi")):
                px_ += [s_["pi_lo"], s_["pi_hi"], None]
                py_ += [ys, ys, None]
        fig.add_trace(go.Scatter(x=px_, y=py_, mode="lines", name="95% prediction interval",
                                 line=dict(color=PI_BAND, width=9), hoverinfo="skip"))

    # ---------- confidence intervals ----------
    cx, cy = [], []
    for r, y in zip(rows, y_rows):
        if _finite(r.get("lo")) and _finite(r.get("hi")):
            cx += [r["lo"], r["hi"], None]
            cy += [y, y, None]
    fig.add_trace(go.Scatter(x=cx, y=cy, mode="lines", name="95% confidence interval",
                             line=dict(color=INK, width=1.8), hoverinfo="skip",
                             showlegend=show_pi))

    # ---------- estimates: squares sized by weight ----------
    weights = [r.get("weight") for r in rows]
    w_ok = [float(w) for w in weights if _finite(w) and float(w) > 0]
    w_max = max(w_ok) if w_ok else None

    def size(w):
        if not w_max or not _finite(w) or float(w) <= 0:
            return 10
        return 7 + 10 * math.sqrt(float(w) / w_max)

    fig.add_trace(go.Scatter(
        x=[r["est"] for r in rows], y=y_rows, mode="markers", showlegend=False,
        marker=dict(symbol="square", size=[size(w) for w in weights], color=TEAL,
                    line=dict(color=TEAL_DARK, width=1)),
        customdata=[[r["label"], _fmt(r["est"]), fmt_interval(r.get("lo"), r.get("hi"))] for r in rows],
        hovertemplate="<b>%{customdata[0]}</b><br>" + effect_label + " %{customdata[1]} %{customdata[2]}<extra></extra>",
    ))

    # ---------- summary diamond ----------
    for s_, ys in zip(sums, y_sums):
        if not all(_finite(s_.get(k)) for k in ("est", "lo", "hi")):
            continue
        h = 0.32
        colour = s_.get("colour") or TEAL_DARK
        fig.add_trace(go.Scatter(
            x=[s_["lo"], s_["est"], s_["hi"], s_["est"], s_["lo"]],
            y=[ys, ys + h, ys, ys - h, ys],
            fill="toself", mode="lines", fillcolor=colour, line=dict(color=colour, width=1),
            showlegend=False, hoverinfo="skip",
        ))

    # ---------- lines ----------
    shapes = [dict(type="line", xref="x", yref="paper", x0=null, x1=null, y0=0, y1=1,
                   line=dict(color=MUTED, width=1.2), layer="below")]
    if ref_line is not None and _finite(ref_line):
        shapes.append(dict(type="line", xref="x", yref="paper", x0=ref_line, x1=ref_line, y0=0, y1=1,
                           line=dict(color="#9fb0bf", width=1, dash="dash"), layer="below"))
    if summary:
        shapes.append(dict(type="line", xref="paper", yref="y", x0=0, x1=1, y0=0.55, y1=0.55,
                           line=dict(color=LINE, width=1), layer="below"))

    # ---------- row names (left) ----------
    ann = []
    names = [r["label"] for r in rows] + [s_["label"] for s_ in sums]
    name_y = y_rows + y_sums
    for i, (label, y) in enumerate(zip(names, name_y)):
        is_sum = i >= len(rows)
        ann.append(dict(x=0, y=y, xref="paper", yref="y", xanchor="right", yanchor="middle",
                        xshift=-NAME_GAP, text=f"<b>{label}</b>" if is_sum else str(label),
                        showarrow=False))
    ann.append(dict(x=0, y=1, xref="paper", yref="paper", xanchor="right", yanchor="bottom",
                    xshift=-NAME_GAP, yshift=4, text=f"<b>{name_header}</b>", showarrow=False))
    foot_lines = []
    if footnote:
        # (wrapped to about the width of the row names: a long footnote, e.g. the model of the analysis, would
        # otherwise widen the left margin and push the plot out of its box)
        import textwrap
        wrap_chars = max(26, int(max(len(str(t)) for t in names + [name_header]) * CHAR_PX / 6.4))
        foot_lines = [line for part in str(footnote).split("<br>") for line in (textwrap.wrap(part, wrap_chars) or [""])]
        ann.append(dict(x=0, y=0, xref="paper", yref="paper", xanchor="right", yanchor="top", align="right",
                        xshift=-NAME_GAP, yshift=-8, text="<br>".join(foot_lines), showarrow=False,
                        font=dict(color=MUTED, size=11)))

    # ---------- value columns (right) ----------
    widths = []
    for header, values, sum_value, *_ in columns:
        texts = [header] + [str(v) for v in values] + [str(v) for v in sum_values(sum_value) if sums and v]
        widths.append((max(len(t) for t in texts) + 2) * CHAR_PX)
    x_shift = 16
    for (header, values, sum_value, *more), w in zip(columns, widths):
        colours = more[0] if more else None
        symbols = more[1] if len(more) > 1 else None
        if symbols:
            # coloured circles with a symbol, centred under the column title (pixel positions next to the plot)
            cx = x_shift + max(len(header) * CHAR_PX * 0.9, 2 * BADGE_R) / 2
            ann.append(dict(x=1, y=1, xref="paper", yref="paper", xanchor="center", yanchor="bottom",
                            xshift=cx, yshift=4, text=f"<b>{header}</b>", showarrow=False))
            for i, y in enumerate(y_rows[:len(values)]):
                sym = symbols[i] if i < len(symbols) else None
                colour = colours[i] if colours and i < len(colours) else None
                if not sym or not colour:
                    ann.append(dict(x=1, y=y, xref="paper", yref="y", xanchor="center", yanchor="middle",
                                    xshift=cx, text="–", showarrow=False, font=dict(color=MUTED)))
                    continue
                shapes.append(dict(type="circle", xref="paper", yref="y", xsizemode="pixel", ysizemode="pixel",
                                   xanchor=1, yanchor=y, x0=cx - BADGE_R, x1=cx + BADGE_R,
                                   y0=-BADGE_R, y1=BADGE_R, fillcolor=colour, line=dict(color="#ffffff", width=1),
                                   layer="above"))
                ann.append(dict(x=1, y=y, xref="paper", yref="y", xanchor="center", yanchor="middle",
                                xshift=cx, yshift=1, text=f"<b>{sym}</b>", showarrow=False,
                                font=dict(color="#ffffff", size=13)))
            key = more[2] if len(more) > 2 else None
            if key:
                ann.append(dict(x=1, y=0, xref="paper", yref="paper", xanchor="left", yanchor="top",
                                xshift=x_shift, yshift=-8, align="left", showarrow=False,
                                font=dict(color=MUTED, size=11),
                                text="<br>".join(f"<span style='color:{c}'><b>{s}</b></span> {lab}"
                                                 for s, c, lab in key)))
            x_shift += w
            continue
        ann.append(dict(x=1, y=1, xref="paper", yref="paper", xanchor="left", yanchor="bottom",
                        xshift=x_shift, yshift=4, text=f"<b>{header}</b>", showarrow=False))
        for i, (v, y) in enumerate(zip(values, y_rows)):
            colour = colours[i] if colours and i < len(colours) and colours[i] else None
            ann.append(dict(x=1, y=y, xref="paper", yref="y", xanchor="left", yanchor="middle",
                            xshift=x_shift, text=f"<b>{v}</b>" if colour else str(v), showarrow=False,
                            **({"font": dict(color=colour)} if colour else {})))
        for v, ys in zip(sum_values(sum_value) if sums else [], y_sums):
            if v:
                ann.append(dict(x=1, y=ys, xref="paper", yref="y", xanchor="left", yanchor="middle",
                                xshift=x_shift, text=f"<b>{v}</b>", showarrow=False))
        x_shift += w

    # ---------- direction labels on both sides of the line of no effect ----------
    for text, anchor, shift in ((f"◀  {left_label}", "right", -10), (f"{right_label}  ▶", "left", 10)):
        ann.append(dict(x=to_axis(null), y=0, xref="x", yref="paper", xanchor=anchor, yanchor="top",
                        xshift=shift, yshift=-58, text=text, showarrow=False,
                        font=dict(color=MUTED, size=12)))

    # ---------- layout ----------
    left = int(max(len(str(t)) for t in names + [name_header]) * CHAR_PX + NAME_GAP + 12)
    if foot_lines:  # small font, under the row names (wrapped above)
        left = max(left, int(max(len(line) for line in foot_lines) * 6.4 + NAME_GAP + 12))
    right = int(sum(widths) + 24)
    top = (56 if show_pi else 34) + (34 if title else 0)
    bottom = 92
    height = int(top + bottom + ROW_PX * (n + (0.4 + len(sums) if sums else 0.6)))

    y_low = -(len(sums) - 1) - 0.8 if sums else 0.4
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=INK, size=FONT_PX),
        meta={"nmaFixedFont": FONT_PX, **({"nmaDownloadTitle": download_title} if download_title else {})},
        title=dict(text=f"<b>{title}</b>", x=0.01, xref="container", xanchor="left",
                   y=1, yref="container", yanchor="top", pad=dict(t=8), font=dict(size=15)) if title else None,
        margin=dict(l=left, r=right, t=top, b=bottom),
        height=None,
        autosize=True,
        showlegend=show_pi,
        legend=dict(orientation="h", x=1, xanchor="right", y=1, yanchor="bottom", yref="container",
                    font=dict(size=11), bgcolor="rgba(0,0,0,0)"),
        hovermode="closest",
        clickmode="event+select",
        shapes=shapes,
        annotations=ann,
        modebar=dict(orientation="v", bgcolor="rgba(255,255,255,0.7)", color=MUTED),
        xaxis=dict(
            type="log" if log else "linear", range=x_range, autorange=False,
            showgrid=False, zeroline=False, showline=True, linecolor=LINE,
            ticks="outside", ticklen=4, tickcolor=LINE,
            title=dict(text=effect_label, standoff=6),
            fixedrange=False,
        ),
        yaxis=dict(range=[y_low, n + 0.7], autorange=False, visible=False, fixedrange=True),
    )
    if log:
        lo_t, hi_t = 10 ** x_range[0], 10 ** x_range[1]
        ticks = _log_ticks(lo_t, hi_t)
        fig.update_xaxes(tickmode="array", tickvals=ticks, ticktext=[f"{t:g}" for t in ticks])
    return fig, height

from tools.effect_measures import is_ratio
import numpy as np, pandas as pd
import plotly.express as px, plotly.graph_objects as go
from tools.utils import get_net_data_json
from tools.plot_prompt import PROMPT_STYLE, prompt_text, empty_prompt_figure
from tools.forest_plot_builder import forest_figure, fmt_interval


def model_footnote(net_storage, i, tau2):
    """The model of the network forest plot of outcome i: the options of the analysis run (kept with the data by
    "Run analysis"); without them (e.g. imported results, older projects) random effects with its tau2."""
    from tools.analysis_options import MODELS
    opts = (((net_storage or {}).get("analysis_opts") or {}).get(str(int(i)))
            if isinstance(net_storage, dict) else None)
    tau = f"τ² = {'NA' if tau2 is None or np.isnan(tau2) else tau2}"
    if not isinstance(opts, dict):
        return f"Random-effects model, {tau}"
    model, random = opts.get("model", "Inverse"), opts.get("effects", "random") == "random"
    if model in ("MH", "NCH"):
        return f"Common-effect model ({MODELS[model]})"
    if model == "LRP":
        return ("Penalised likelihood, random effects (heterogeneity as a multiplicative overdispersion)" if random
                else "Penalised likelihood, common effect")
    return f"Random-effects model, {tau}" if random else "Common-effect model"


def __TapNodeData_fig(
    data, outcome_idx, forest_data, pw_forest_data, style, pi, add_tau, net_storage
):
    # Initialize style as dict if None
    if style is None:
        style = {}

    # nothing selected yet: ask the user to pick a treatment
    if not data:
        style.update({"height": "100%"})
        return empty_prompt_figure(
            "Click a treatment (node) in the network graph<br>to use it as the reference in the network forest plot"
        ), style

    # Initialize default values
    treatment = ""
    effect_size = ""
    outcome_direction = False

    # Guard: Check if data exists and lists are not empty
    # (the pairwise meta-analyses are optional: uploaded results may come without them)
    if not data or not forest_data:
        # Return empty figure if no data
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        style.update({"height": "100%"})
        return fig, style

    # Additional guard: check lists have elements
    if len(forest_data) == 0:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        style.update({"height": "100%"})
        return fig, style

    if data:
        treatment = data[0]["label"]
        # Handle outcome_idx - use 0 if None or falsy (but 0 is valid!)
        if outcome_idx is not None and outcome_idx != "":
            i = int(outcome_idx)
        else:
            i = 0

        # Guard: Check if index is valid - must be within bounds
        if i < 0 or i >= len(forest_data):
            i = 0

        # Try to parse the forest data, handle invalid JSON gracefully
        try:
            forest_data_df = pd.read_json(forest_data[i], orient="split")
            pw_forest_data_df = (pd.read_json(pw_forest_data[i], orient="split")
                                 if pw_forest_data and i < len(pw_forest_data) and pw_forest_data[i]
                                 else pd.DataFrame(columns=["treat1", "treat2", "tau2"]))
        except (ValueError, TypeError, KeyError) as e:
            print(f"[ERROR] Failed to parse forest data: {e}")
            fig = go.Figure()
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            style.update({"height": "100%"})
            return fig, style

        # Rename local vars to match rest of function
        forest_data = forest_data_df
        pw_forest_data = pw_forest_data_df

        df = forest_data[forest_data.Reference == treatment]

        # Guard: Check if df is empty after filtering
        if df.empty:
            fig = go.Figure()
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            style.update({"height": "100%"})
            return fig, style

        # Step 1: Create sorted keys for both dataframes
        df["key"] = df.apply(
            lambda x: tuple(sorted([x["Treatment"], x["Reference"]])), axis=1
        )
        pw_forest_data["key"] = [tuple(sorted([a, b])) for a, b in
                                 zip(pw_forest_data["treat1"], pw_forest_data["treat2"])]

        # Step 2: Drop duplicates in data2 since tau2 is same for each pair
        # Guard: Check if 'tau2' column exists in pw_forest_data
        if "tau2" in pw_forest_data.columns:
            pw_forest_unique = pw_forest_data.drop_duplicates(subset=["key"])[
                ["key", "tau2"]
            ].rename(columns={"tau2": "tau2_pw"})
        else:
            # Create tau2_pw column with NaN if tau2 doesn't exist
            pw_forest_unique = pw_forest_data.drop_duplicates(subset=["key"])[
                ["key"]
            ].copy()
            pw_forest_unique["tau2_pw"] = np.nan

        # Step 3: Merge
        df = df.merge(pw_forest_unique, on="key", how="left").drop(columns="key")

        # Guard: Safe access to net_data and outcome direction
        try:
            net_data = pd.read_json(get_net_data_json(net_storage), orient="split")
            outcome_col = f"outcome{i + 1}_direction"
            if outcome_col in net_data.columns and len(net_data) > 1:
                outcome_direction_data = net_data[outcome_col].iloc[1]
                outcome_direction = (
                    False if outcome_direction_data == "beneficial" else True
                )
            else:
                outcome_direction = False
        except Exception as e:
            print(f"[ERROR] Failed to get outcome direction: {e}")
            outcome_direction = False

        effect_size = df.columns[1]

        # Guard: Safe tau2 access
        try:
            if "tau2" in df.columns and len(df) > 1 and not pd.isna(df["tau2"].iloc[1]):
                tau2 = round(df["tau2"].iloc[1], 2)
            else:
                tau2 = np.nan
        except Exception as e:
            print(f"[ERROR] Failed to access tau2: {e}")
            tau2 = np.nan

        # ---------- draw (shared look: tools/forest_plot_builder.py) ----------
        df = df.sort_values(by=effect_size, ascending=True)
        log = is_ratio(effect_size)
        rows = [
            {
                "label": r["Treatment"], "est": r[effect_size], "lo": r["CI_lower"], "hi": r["CI_upper"],
                "weight": r.get("WEIGHT"), "pi_lo": r.get("pre_lower"), "pi_hi": r.get("pre_upper"),
            }
            for _, r in df.iterrows()
        ]
        columns = [
            (effect_size, [f"{v:.2f}" for v in df[effect_size]], None),
            ("95% CI", [fmt_interval(lo, hi) for lo, hi in zip(df["CI_lower"], df["CI_upper"])], None),
        ]
        if pi:
            columns.append(("95% PI", [fmt_interval(lo, hi) for lo, hi in zip(df["pre_lower"], df["pre_upper"])], None))
        if add_tau:
            columns.append(("τ² (pairwise)", [("–" if pd.isna(t) else f"{t:.2f}") for t in df["tau2_pw"]], None))

        # effect = treatment vs reference; for a beneficial outcome, values above the line of no
        # effect favour the treatment (for a harmful outcome, the reference)
        favours_ref, favours_treat = f"Favours {treatment}", "Favours the other treatment"
        left, right = (favours_treat, favours_ref) if outcome_direction else (favours_ref, favours_treat)

        fig, height = forest_figure(
            rows,
            effect_label=effect_size,
            log=log,
            columns=columns,
            name_header="Treatment",
            left_label=left,
            right_label=right,
            show_pi=bool(pi),
            footnote=model_footnote(net_storage, i, tau2),
            # the box shows the reference above the plot; downloaded images get it as a title
            download_title=f"Network forest plot – reference treatment: {treatment}",
        )
        # the comparison-specific τ² column: the figure is made wider by the width of the column (the box scrolls left /
        # right) instead of the plot getting narrower (forest_figure takes the columns from the plot's width)
        from tools.forest_plot_builder import min_figure_width
        if add_tau:
            from tools.forest_plot_builder import CHAR_PX
            texts = ["τ² (pairwise)"] + [("–" if pd.isna(t) else f"{t:.2f}") for t in df["tau2_pw"]]
            extra = int((max(len(t) for t in texts) + 2) * CHAR_PX)
            style.update({"height": height, "width": f"calc(98% + {extra}px)",
                          "minWidth": f"max(calc(98% + {extra}px), {min_figure_width(fig)}px)"})
        else:
            style.update({"height": height, "width": "98%", "minWidth": f"{min_figure_width(fig)}px"})
        return fig, style

    return empty_prompt_figure(
        "Click a treatment (node) in the network graph<br>to use it as the reference in the network forest plot"
    ), style


###### BIDIMENSIONAL PLOT


def __TapNodeData_fig_bidim(
    data, forest_data_store, out_idx1, out_idx2, options, directions
):
    """If click on node uses node as reference to produce both forest plots."""
    # nothing selected yet: ask the user to pick a treatment
    if not data:
        return empty_prompt_figure(
            "Click a treatment (node) in the network graph<br>to use it as the reference in the forest plot for two outcomes"
        )
    ##  ranking data used to check if second outcome is present (easier to check than using dataselectors)
    # df_ranking = pd.read_json(ranking_data, orient='split')
    # df_ranking = df_ranking.loc[:, ~df_ranking.columns.str.contains('^Unnamed')]  # Remove unnamed columns

    # Guard: Return empty figure early if no forest_data_store
    if not forest_data_store or len(forest_data_store) == 0:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return fig

    if not out_idx1:
        out_idx1 = 0
    if not out_idx2:
        out_idx2 = 0

    directions = directions if directions else ["beneficial", "harmful"]
    # Bounds check for directions list
    direct1 = directions[out_idx1] if out_idx1 < len(directions) else "beneficial"
    direct2 = directions[out_idx2] if out_idx2 < len(directions) else "harmful"

    # Guard against None options
    if not options or len(options) == 0:
        label1 = f"outcome{out_idx1 + 1}"
        label2 = f"outcome{out_idx2 + 1}"
    else:
        label1 = (
            options[out_idx1]["label"]
            if out_idx1 < len(options)
            else f"outcome{out_idx1 + 1}"
        )
        label2 = (
            options[out_idx2]["label"]
            if out_idx2 < len(options)
            else f"outcome{out_idx2 + 1}"
        )

    if data:
        # Bounds check for forest_data_store
        if out_idx1 < 0 or out_idx1 >= len(forest_data_store):
            out_idx1 = 0
        if out_idx2 < 0 or out_idx2 >= len(forest_data_store):
            out_idx2 = min(max(0, out_idx2), len(forest_data_store) - 1)

        # Try to parse forest data with error handling
        try:
            forest_data = pd.read_json(forest_data_store[out_idx1], orient="split")
            forest_data_out2 = pd.read_json(forest_data_store[out_idx2], orient="split")
        except (ValueError, TypeError, KeyError) as e:
            print(f"[ERROR] Failed to parse forest data in bidim: {e}")
            fig = go.Figure()
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            return fig

        treatment = data[0]["label"]
        df = forest_data[forest_data.Reference == treatment]

        # Guard: Check if df is empty after filtering
        if df.empty:
            fig = go.Figure()
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            return fig

        effect_size = df.columns[1]
        df["lower_error_1"] = df[effect_size] - df.CI_lower
        df["CI_width"] = (df.CI_upper - df.CI_lower) / 2
        df["CI_width_hf"] = df.CI_upper - df[effect_size]
        df["WEIGHT"] = round(df["WEIGHT"], 3)
        CI_lower, CI_upper = (
            df["CI_lower"].map("{:,.2f}".format),
            df["CI_upper"].map("{:,.2f}".format),
        )
        df["CI"] = "(" + CI_lower.astype(str) + ", " + CI_upper.astype(str) + ")"
        df = df.sort_values(by=effect_size, ascending=False)

        # second outcome
        df_second = forest_data_out2[forest_data_out2.Reference == treatment]
        effect_size_2 = df_second.columns[1]
        df_second["CI_width"] = df_second.CI_upper - df_second.CI_lower
        df_second["lower_error_2"] = df_second[effect_size_2] - df_second.CI_lower
        df_second["CI_width_hf"] = df_second["CI_width"] / 2
        CI_lower2, CI_upper2 = (
            df_second["CI_lower"].map("{:,.2f}".format),
            df_second["CI_upper"].map("{:,.2f}".format),
        )
        df_second["CI"] = (
            "(" + CI_lower2.astype(str) + ", " + CI_upper2.astype(str) + ")"
        )
        # else:
        #     effect_size = effect_size_2 = ''
        #     df = pd.DataFrame([[0] * 7], columns=['Treatment', effect_size, 'CI_lower', 'CI_upper', 'WEIGHT',
        #                                           'CI_width', 'CI_width_hf'])
        #     df_second = pd.DataFrame([[0] * 7], columns=['Treatment', effect_size, 'CI_lower', 'CI_upper', 'WEIGHT',
        #                                                  'CI_width', 'CI_width_hf'])
    else:
        effect_size = effect_size_2 = ""
        df = pd.DataFrame(
            [[0] * 8],
            columns=[
                "Treatment",
                effect_size,
                "CI_lower",
                "CI_upper",
                "WEIGHT",
                "CI_width",
                "CI_width_hf",
                "CI",
            ],
        )
        df_second = pd.DataFrame(
            [[0] * 8],
            columns=[
                "Treatment",
                effect_size_2,
                "CI_lower",
                "CI_upper",
                "WEIGHT",
                "CI_width",
                "CI_width_hf",
                "CI",
            ],
        )

    xlog = is_ratio(effect_size)
    xlog2 = is_ratio(effect_size_2)
    up_rng_raw, low_rng_raw = df.CI_upper.max(), df.CI_lower.min()
    up_rng = 10 ** np.floor(np.log10(up_rng_raw)) if xlog else up_rng_raw
    low_rng = 10 ** np.floor(np.log10(low_rng_raw)) if xlog else low_rng_raw
    # if len(df_second.Treatment) > len(df.Treatment):
    #     trts_rmd = set(df_second.Treatment).difference(df.Treatment)
    #     df_second[df_second['Treatment'].isin(trts_rmd) == False]
    # else:
    #     trts_rmd = set(df.Treatment).difference(df_second.Treatment)
    #     df[df['Treatment'].isin(trts_rmd) == False]
    common_treatments = set(df.Treatment).intersection(df_second.Treatment)
    # Filter each dataset to keep only the common treatments
    df = df[df["Treatment"].isin(common_treatments)]
    df_second = df_second[df_second["Treatment"].isin(common_treatments)]
    df = df.sort_values(by="Treatment")
    df_second = df_second.sort_values(by="Treatment")

    # Guard: Check if either dataframe is empty after filtering by common treatments
    if df.empty or df_second.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No common treatments found between the two outcomes.<br>Select a different node.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=14, color="gray"),
            align="center",
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
        )
        return fig

    df["size"] = df.Treatment.astype("category").cat.codes

    df["label1"] = [label1] * len(df)
    df["label2"] = [label2] * len(df)
    df["value1"] = [
        "" + "{:.2f} {:<17}".format(x, y)
        for x, y in zip(df[effect_size].values, df["CI"].values)
    ]
    df["value2"] = [
        "" + "{:.2f} {:<17}".format(x, y)
        for x, y in zip(df_second[effect_size_2].values, df_second["CI"].values)
    ]

    return _bidim_figure(df, df_second, effect_size, effect_size_2, xlog, xlog2, label1, label2,
                         direct1, direct2, treatment)


# ---------- forest plot for two outcomes: one dot per intervention (outcome 1 across, outcome 2 up) ----------
_BIDIM_COLOURS = px.colors.qualitative.Dark24 + px.colors.qualitative.Light24
_INK, _MUTED, _LINE = "#1d2b3a", "#5b6b7b", "#c9d3dc"


def _rgba(colour, alpha):
    c = colour.lstrip("#")
    if len(c) == 6:
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"
    return colour


def _nice_log_ticks(lo, hi):
    """Ticks 0.01, 0.02, 0.05, 0.1 ... between 10**lo and 10**hi (log10 units), at most ~8."""
    vals = [m * 10.0 ** e for e in range(-4, 5) for m in (1, 2, 5)]
    vals = [v for v in vals if 10 ** lo <= v <= 10 ** hi]
    if len(vals) > 8:
        vals = [v for v in vals if abs(np.log10(v) - round(np.log10(v))) < 1e-9]
    return vals


def _label_positions(xs, ys):
    """Text position of each label so that neighbouring labels do not cover each other
    (xs, ys in axis units already scaled to 0-1)."""
    order = sorted(range(len(xs)), key=lambda i: (xs[i], ys[i]))
    choices = ["top right", "bottom right", "top left", "bottom left", "middle right", "middle left"]
    offset = {"top right": (1, 1), "bottom right": (1, -1), "top left": (-1, 1), "bottom left": (-1, -1),
              "middle right": (1, 0), "middle left": (-1, 0)}
    placed, pos = [], [None] * len(xs)
    for i in order:
        best, best_hits = choices[0], None
        for c in choices:
            dx, dy = offset[c]
            lx, ly = xs[i] + dx * 0.05, ys[i] + dy * 0.035
            hits = sum(1 for (px_, py_) in placed if abs(px_ - lx) < 0.09 and abs(py_ - ly) < 0.045)
            hits += sum(1 for j in range(len(xs)) if j != i and abs(xs[j] - lx) < 0.03 and abs(ys[j] - ly) < 0.03)
            if best_hits is None or hits < best_hits:
                best, best_hits = c, hits
            if hits == 0:
                break
        dx, dy = offset[best]
        placed.append((xs[i] + dx * 0.05, ys[i] + dy * 0.035))
        pos[i] = best
    return pos


def _bidim_figure(df, df2, es1, es2, log1, log2, label1, label2, direct1, direct2, reference):
    d = df.set_index("Treatment")
    d2 = df2.set_index("Treatment")
    names = [t for t in d.index if t in d2.index]
    tr = lambda v, log: np.log10(v) if log else v

    x = np.array([float(d.loc[t, es1]) for t in names])
    y = np.array([float(d2.loc[t, es2]) for t in names])
    xlo = np.array([float(d.loc[t, "CI_lower"]) for t in names])
    xhi = np.array([float(d.loc[t, "CI_upper"]) for t in names])
    ylo = np.array([float(d2.loc[t, "CI_lower"]) for t in names])
    yhi = np.array([float(d2.loc[t, "CI_upper"]) for t in names])
    null1, null2 = (1.0 if log1 else 0.0), (1.0 if log2 else 0.0)

    # axis ranges from the estimates (wider intervals continue to the edge of the frame), always with the
    # line of no effect
    def rng(vals, null, log):
        t = np.array([tr(v, log) for v in vals if (v > 0 or not log)] + [tr(null, log)])
        a, b = float(t.min()), float(t.max())
        pad = max(0.18 * (b - a), 0.15 if log else 0.05 * max(abs(a), abs(b), 1))
        return [a - pad, b + pad]

    rx, ry = rng(x, null1, log1), rng(y, null2, log2)
    # "better" to the right / up: a harmful outcome (lower is better for ratio measures) is drawn reversed
    rev1, rev2 = direct1 == "harmful", direct2 == "harmful"

    # label positions in 0-1 units of each axis (as drawn)
    def unit(v, r, log, rev):
        u = (tr(v, log) - r[0]) / (r[1] - r[0])
        return 1 - u if rev else u

    ux = [unit(v, rx, log1, rev1) for v in x]
    uy = [unit(v, ry, log2, rev2) for v in y]
    positions = _label_positions(ux, uy)

    fig = go.Figure()
    for i, t in enumerate(names):
        colour = _BIDIM_COLOURS[i % len(_BIDIM_COLOURS)]
        fig.add_trace(go.Scatter(
            x=[x[i]], y=[y[i]], mode="markers+text", name=str(t), legendgroup=str(t),
            text=[str(t)], textposition=positions[i], textfont=dict(size=11, color=colour),
            marker=dict(size=11, color=colour, line=dict(color="#ffffff", width=1.5)),
            error_x=dict(type="data", array=[xhi[i] - x[i]], arrayminus=[x[i] - xlo[i]],
                         color=_rgba(colour, 0.55), thickness=1.4, width=0),
            error_y=dict(type="data", array=[yhi[i] - y[i]], arrayminus=[y[i] - ylo[i]],
                         color=_rgba(colour, 0.55), thickness=1.4, width=0),
            cliponaxis=True,
            hovertemplate=(f"<b>{t}</b> vs {reference}<br>"
                           f"{label1}: {es1} %{{x:.2f}} ({xlo[i]:.2f}, {xhi[i]:.2f})<br>"
                           f"{label2}: {es2} %{{y:.2f}} ({ylo[i]:.2f}, {yhi[i]:.2f})<extra></extra>"),
        ))

    # lines of no effect: dark, labelled; the "better on both" / "worse on both" quadrants lightly tinted
    n1, n2 = unit(null1, rx, log1, rev1), unit(null2, ry, log2, rev2)   # in 0-1 units of the plot area
    n1, n2 = min(max(n1, 0), 1), min(max(n2, 0), 1)
    fig.add_shape(type="rect", xref="paper", yref="paper", x0=n1, x1=1, y0=n2, y1=1,
                  fillcolor="rgba(90, 164, 105, 0.08)", line_width=0, layer="below")
    fig.add_shape(type="rect", xref="paper", yref="paper", x0=0, x1=n1, y0=0, y1=n2,
                  fillcolor="rgba(211, 93, 110, 0.07)", line_width=0, layer="below")
    fig.add_vline(x=null1, line=dict(color="#3d4f60", width=1.8), layer="below")
    fig.add_hline(y=null2, line=dict(color="#3d4f60", width=1.8), layer="below")
    lab = dict(showarrow=False, font=dict(size=11, color="#3d4f60"), bgcolor="rgba(255,255,255,0.85)")
    fig.add_annotation(text=f"no effect on {label1}", xref="paper", yref="paper", x=n1, y=1, xanchor="left",
                       yanchor="top", xshift=4, **lab)
    fig.add_annotation(text=f"no effect on {label2}", xref="paper", yref="paper", x=1, y=n2, xanchor="right",
                       yanchor="bottom", yshift=3, **lab)

    # what each corner means (right / up = better than the reference)
    corner = dict(xref="paper", yref="paper", showarrow=False, font=dict(size=11, color=_MUTED))
    fig.add_annotation(text=f"better than {reference} on both", x=0.99, y=0.93, xanchor="right", yanchor="top",
                       **{**corner, "font": dict(size=11, color="#1e6b45")})
    fig.add_annotation(text=f"worse than {reference} on both", x=0.01, y=0.01, xanchor="left", yanchor="bottom",
                       **{**corner, "font": dict(size=11, color="#a3352a")})

    def axis(title, r, log, rev):
        ax = dict(title=dict(text=title, standoff=8), showgrid=True, gridcolor="#eef2f6", zeroline=False,
                  showline=True, linecolor=_LINE, ticks="outside", tickcolor=_LINE, ticklen=4,
                  tickfont=dict(color=_MUTED), type="log" if log else "linear",
                  range=(r[::-1] if rev else r), autorange=False)
        if log:
            ticks = _nice_log_ticks(min(r), max(r))
            ax.update(tickmode="array", tickvals=ticks, ticktext=[f"{v:g}" for v in ticks])
        return ax

    arrow1 = "→ better"
    fig.update_layout(
        xaxis=axis(f"{label1} ({es1} vs {reference})  {arrow1}", rx, log1, rev1),
        yaxis=axis(f"{label2} ({es2} vs {reference})  {arrow1}", ry, log2, rev2),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        height=600, autosize=True, hovermode="closest", clickmode="event+select",
        margin=dict(l=70, r=20, t=20, b=40),
        font=dict(color=_INK),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.14, yanchor="top", font=dict(size=10),
                    itemclick="toggle", itemdoubleclick="toggleothers", title=dict(text="")),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=_LINE, font=dict(color=_INK), align="left"),
    )
    return fig

from tools.effect_measures import is_ratio
import numpy as np, pandas as pd
import plotly.express as px, plotly.graph_objects as go
from pandas.api.types import is_numeric_dtype
from tools.utils import get_net_data_json
from tools.plot_prompt import PROMPT_STYLE, prompt_text, empty_prompt_figure
from tools.forest_plot_builder import forest_figure, fmt_interval


def __update_forest_pairwise(
    edge, outcome_idx, forest_data_prws, style_pair, net_storage, orient=None
):
    """Pairwise forest plot of edge[0] (source - target). orient=(a, b): draw the comparison as a vs b
    (studies stored as b vs a are inverted), e.g. intervention vs comparator in NMA-KIT; without it the
    order of the data (treat1 vs treat2) is kept."""
    # Initialize style as dict if None
    if style_pair is None:
        style_pair = {}

    # nothing selected yet: ask the user to pick a comparison
    if not edge:
        return empty_prompt_figure(
            "Click a comparison (edge) in the network graph<br>to see its pairwise forest plot"
        ), style_pair

    _HEIGHT_ROMB = 0.3
    slctd_comps = []
    slctd_compsinv = []
    outcome_idx = 0 if not outcome_idx else int(outcome_idx)

    # Guard: Check if forest_data_prws exists and has elements
    if not forest_data_prws or len(forest_data_prws) == 0:
        fig = go.Figure()
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        style_pair.update({"height": "99%"})
        return fig, style_pair

    # Guard: Check if outcome_idx is within bounds
    if outcome_idx < 0 or outcome_idx >= len(forest_data_prws):
        outcome_idx = 0

    if edge:
        src, trgt = edge[0]["source"], edge[0]["target"]
        slctd_comps += [f"{src} vs {trgt}"]
        slctd_compsinv += [f"{trgt} vs {src}"]

        # Try to parse forest data with error handling
        try:
            df = pd.read_json(forest_data_prws[outcome_idx], orient="split")
            df = df.reset_index(drop=True)
        except (ValueError, TypeError, KeyError) as e:
            print(f"[ERROR] Failed to parse pairwise forest data: {e}")
            fig = go.Figure()
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            style_pair.update({"height": "99%"})
            return fig, style_pair

        # Try to get outcome direction with error handling
        net_data = pd.DataFrame()  # (used later for the study names and the risk of bias)
        try:
            net_data = pd.read_json(
                net_storage[0]
                if isinstance(net_storage, list)
                else get_net_data_json(net_storage),
                orient="split",
            )
            outcome_col = f"outcome{outcome_idx + 1}_direction"
            if outcome_col in net_data.columns and len(net_data) > 1:
                outcome_direction_data = net_data[outcome_col].iloc[1]
                outcome_direction = (
                    False if outcome_direction_data == "beneficial" else True
                )
            else:
                outcome_direction = False
        except Exception as e:
            print(f"[ERROR] Failed to get outcome direction in pairwise: {e}")
            outcome_direction = False
        df["Comparison"] = df["treat1"] + " vs " + df["treat2"]
        # df = df[df.Comparison.isin(slctd_comps)]
        df = df[
            df["Comparison"].isin(slctd_comps) | df["Comparison"].isin(slctd_compsinv)
        ]
        if is_numeric_dtype(df["studlab"]):
            df["studlab"] = df["studlab"].astype("str")
        if df.empty:
            return empty_prompt_figure(
                "No study results for this comparison and outcome"
            ), style_pair

        # ---------- draw (shared look: tools/forest_plot_builder.py) ----------
        effect_size = df.columns[0]
        log = is_ratio(effect_size)
        if orient:
            df = _orient_pairwise(df, orient, effect_size, log)
        first = df.iloc[0]

        def num(v):
            try:
                v = float(v)
            except (TypeError, ValueError):
                return np.nan
            return v

        tau2, I2 = num(first.get("tau2")), num(first.get("I2"))
        pred_lo, pred_up = num(first.get("Predict_lo")), num(first.get("Predict_up"))
        if not (np.isfinite(pred_lo) and np.isfinite(pred_up)) or abs(pred_lo) > 1000 or abs(pred_up) > 1000:
            pred_lo = pred_up = np.nan
        center = num(first.get("TE_diamond"))
        d_lo, d_hi = num(first.get("CI_lower_diamond")), num(first.get("CI_upper_diamond"))
        # the common-effect model (results computed before it was added: the random-effects model only)
        c_center = num(first.get("TE_diamond_common"))
        c_lo, c_hi = num(first.get("CI_lower_diamond_common")), num(first.get("CI_upper_diamond_common"))

        df = df.sort_values(by=effect_size, ascending=True)
        # study names (chosen in Setup) instead of the study IDs
        try:
            from tools.utils import study_names
            names = study_names(net_data)
        except Exception:
            names = {}
        rows = [
            {"label": names.get(str(r["studlab"]), str(r["studlab"])), "est": r[effect_size], "lo": r["CI_lower"], "hi": r["CI_upper"],
             "weight": r.get("WEIGHT")}
            for _, r in df.iterrows()
        ]
        many = len(df) > 1
        random_sum = {
            "label": "Random-effects model" if many else "Summary (one study)",
            "est": center, "lo": d_lo, "hi": d_hi, "pi_lo": pred_lo, "pi_hi": pred_up,
        }
        both = many and np.isfinite(c_center)
        # several studies: the common-effect and the random-effects models (the common one in grey)
        summary = ([{"label": "Common-effect model", "est": c_center, "lo": c_lo, "hi": c_hi, "colour": "#8a99a8"},
                    random_sum] if both else random_sum)
        est_txt = lambda v: f"{v:.2f}" if np.isfinite(v) else "–"
        columns = [
            (effect_size, [f"{v:.2f}" for v in df[effect_size]],
             [est_txt(c_center), est_txt(center)] if both else est_txt(center)),
            ("95% CI", [fmt_interval(lo, hi) for lo, hi in zip(df["CI_lower"], df["CI_upper"])],
             [fmt_interval(c_lo, c_hi), fmt_interval(d_lo, d_hi)] if both else fmt_interval(d_lo, d_hi)),
        ]
        show_pi = bool(many and np.isfinite(pred_lo) and np.isfinite(pred_up))
        if show_pi:
            columns.append(("95% PI", [""] * len(df), ["", fmt_interval(pred_lo, pred_up)] if both
                            else fmt_interval(pred_lo, pred_up)))
        # risk of bias of each study for this outcome (Setup), coloured as in the study tables
        rob = _study_rob(df, net_data, outcome_idx)
        if rob is not None:
            columns.append(("Risk of bias", [r or "–" for r in rob], "",
                            [ROB_COLOURS.get(r) for r in rob], [ROB_SYMBOLS.get(r) for r in rob],
                            [(ROB_SYMBOLS[k], ROB_COLOURS[k], k) for k in ("Low", "Moderate", "High")
                             if k in rob]))

        # effect = treat1 vs treat2: for a beneficial outcome, values above the line of no effect
        # favour treat1 (for a harmful outcome, treat2)
        t1, t2 = str(first["treat1"]), str(first["treat2"])
        left, right = (f"Favours {t1}", f"Favours {t2}") if outcome_direction else (f"Favours {t2}", f"Favours {t1}")

        heterogeneity = (
            f"Heterogeneity: I² = {'NA' if not np.isfinite(I2) else f'{100 * I2:.1f}%'}, "
            f"τ² = {'NA' if not np.isfinite(tau2) else f'{tau2:.3f}'}"
        ) if many else None

        fig, height = forest_figure(
            rows,
            effect_label=effect_size,
            log=log,
            columns=columns,
            name_header="Study",
            left_label=left,
            right_label=right,
            summary=summary if many else None,  # one study: its own result is the summary
            show_pi=show_pi,
            footnote=heterogeneity,
            ref_line=center if many else None,
            title=f"{t1} vs {t2}",  # the comparison, also in the downloaded image
        )
        from tools.forest_plot_builder import min_figure_width
        # (the plot keeps at least MIN_PLOT_PX: with many columns the figure is wider and the box scrolls)
        style_pair.update({"height": height, "minWidth": f"{min_figure_width(fig)}px"})
        return fig, style_pair

    return empty_prompt_figure(
        "Click a comparison (edge) in the network graph<br>to see its pairwise forest plot"
    ), style_pair


ROB_COLOURS = {"Low": "#3f8a4f", "Moderate": "#d69e2e", "High": "#B85042"}
ROB_SYMBOLS = {"Low": "+", "Moderate": "\u2212", "High": "\u00d7"}  # as in the Cochrane risk-of-bias figures


def _study_rob(df, net_data, outcome_idx):
    """Risk of bias (Low / Moderate / High) of the studies of a pairwise forest plot for the outcome, in the
    order of df's rows: the outcome's own column (rob_o<k>) or the general one, matched by study and
    comparison. None when no study has one (e.g. not given in Setup, or uploaded results without studies)."""
    try:
        from tools.utils import rob_column
        col = rob_column(net_data, outcome_idx)
        if col not in net_data.columns or "studlab" not in net_data.columns:
            return None
        words = {"1": "Low", "l": "Low", "low": "Low",
                 "2": "Moderate", "m": "Moderate", "medium": "Moderate", "moderate": "Moderate",
                 "some concerns": "Moderate",
                 "3": "High", "h": "High", "high": "High"}

        def word(v):
            if v is None or (isinstance(v, float) and np.isnan(v)):
                return None
            t = str(v).strip().lower()
            t = t[:-2] if t.endswith(".0") else t
            return words.get(t)

        nd = net_data[["studlab", "treat1", "treat2", col]].copy()
        nd["studlab"] = nd["studlab"].astype(str)
        by_pair, by_study = {}, {}
        for s, a, b, v in nd.itertuples(index=False):
            w = word(v)
            if w:
                by_pair.setdefault((s, frozenset((str(a), str(b)))), w)
                by_study.setdefault(s, w)
        if not by_study:
            return None
        out = []
        for _, r in df.iterrows():
            s = str(r["studlab"])
            out.append(by_pair.get((s, frozenset((str(r["treat1"]), str(r["treat2"])))), by_study.get(s)))
        return out if any(out) else None
    except Exception:
        return None


def _orient_pairwise(df, orient, effect_size, log):
    """Rows of a pairwise meta-analysis as orient[0] vs orient[1]: the rows stored the other way round get
    their estimates inverted (1/x on the ratio scale, -x otherwise), lower and upper limits swapped, and
    treat1/treat2 exchanged; the summary (diamond, prediction interval) follows the first row."""
    a, b = str(orient[0]), str(orient[1])
    df = df.copy()
    flip = (df["treat1"].astype(str) == b) & (df["treat2"].astype(str) == a)
    if not flip.any():
        return df

    def inv(v):
        v = pd.to_numeric(v, errors="coerce")
        return 1 / v if log else -v

    pairs = [(effect_size, None), ("CI_lower", "CI_upper")]
    if bool(flip.iloc[0]):
        pairs += [("TE_diamond", None), ("CI_lower_diamond", "CI_upper_diamond"), ("Predict_lo", "Predict_up"),
                  ("TE_diamond_common", None), ("CI_lower_diamond_common", "CI_upper_diamond_common")]
    for lo, hi in pairs:
        rows = flip if lo in (effect_size, "CI_lower") else pd.Series(True, index=df.index)
        if lo not in df.columns or (hi and hi not in df.columns):
            continue
        df[lo] = pd.to_numeric(df[lo], errors="coerce").astype(float)
        if hi is None:
            df.loc[rows, lo] = inv(df.loc[rows, lo])
        else:
            df[hi] = pd.to_numeric(df[hi], errors="coerce").astype(float)
            new_lo, new_hi = inv(df.loc[rows, hi]), inv(df.loc[rows, lo])
            df.loc[rows, lo], df.loc[rows, hi] = new_lo, new_hi
    t1 = df["treat1"].copy()
    df.loc[flip, "treat1"] = df.loc[flip, "treat2"]
    df.loc[flip, "treat2"] = t1[flip]
    return df


def pairwise_heterogeneity(src, trgt, outcome_idx, forest_data_prws):
    """Heterogeneity of the pairwise meta-analysis of src vs trgt (NMA-KIT pairwise window):
    "Pairwise meta-analysis of k studies: tau2 = ..., I2 = ...", or a note when there is one study."""
    try:
        k_out = int(outcome_idx or 0)
        df = pd.read_json(forest_data_prws[k_out], orient="split")
        comp = df["treat1"].astype(str) + " vs " + df["treat2"].astype(str)
        df = df[comp.isin([f"{src} vs {trgt}", f"{trgt} vs {src}"])]
    except Exception:
        return None
    if df.empty:
        return None
    k = df["studlab"].nunique() if "studlab" in df.columns else len(df)
    if k < 2:
        return "One study: the heterogeneity (τ²) cannot be estimated."
    first = df.iloc[0]
    try:
        tau2 = float(first.get("tau2"))
    except (TypeError, ValueError):
        tau2 = np.nan
    try:
        i2 = float(first.get("I2"))
    except (TypeError, ValueError):
        i2 = np.nan
    tau_txt = "NA" if not np.isfinite(tau2) else ("< 0.001" if 0 < tau2 < 0.001 else f"{tau2:.3f}")
    i2_txt = "NA" if not np.isfinite(i2) else f"{100 * i2:.1f}%"   # (meta gives I² as a proportion)
    return f"Pairwise meta-analysis of {k} studies (random effects): τ² = {tau_txt}, I² = {i2_txt}"

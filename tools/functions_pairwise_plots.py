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
        log = effect_size in ("RR", "OR", "HR")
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
        summary = {
            "label": "Random-effects model" if many else "Summary (one study)",
            "est": center, "lo": d_lo, "hi": d_hi, "pi_lo": pred_lo, "pi_hi": pred_up,
        }
        columns = [
            (effect_size, [f"{v:.2f}" for v in df[effect_size]], f"{center:.2f}" if np.isfinite(center) else "–"),
            ("95% CI", [fmt_interval(lo, hi) for lo, hi in zip(df["CI_lower"], df["CI_upper"])],
             fmt_interval(d_lo, d_hi)),
        ]
        show_pi = bool(many and np.isfinite(pred_lo) and np.isfinite(pred_up))
        if show_pi:
            columns.append(("95% PI", [""] * len(df), fmt_interval(pred_lo, pred_up)))

        # effect = treat1 vs treat2: for a beneficial outcome, values above the line of no effect
        # favour treat1 (for a harmful outcome, treat2)
        t1, t2 = str(first["treat1"]), str(first["treat2"])
        left, right = (f"Favours {t1}", f"Favours {t2}") if outcome_direction else (f"Favours {t2}", f"Favours {t1}")

        heterogeneity = (
            f"Heterogeneity: I² = {'NA' if not np.isfinite(I2) else f'{I2:g}%'}, "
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
        style_pair.update({"height": height})
        return fig, style_pair

    return empty_prompt_figure(
        "Click a comparison (edge) in the network graph<br>to see its pairwise forest plot"
    ), style_pair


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
        pairs += [("TE_diamond", None), ("CI_lower_diamond", "CI_upper_diamond"), ("Predict_lo", "Predict_up")]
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
    i2_txt = "NA" if not np.isfinite(i2) else f"{i2:g}%"
    return f"Pairwise meta-analysis of {k} studies (random effects): τ² = {tau_txt}, I² = {i2_txt}"

import numpy as np, pandas as pd
import plotly.express as px
import plotly.figure_factory as ff

# Conditional sklearn import to handle scipy compatibility issues
try:
    from sklearn.cluster import KMeans

    SKLEARN_AVAILABLE = True
except (ImportError, TypeError) as e:
    SKLEARN_AVAILABLE = False
    KMeans = None
    print(f"Warning: sklearn not available: {e}")

from collections import Counter
from io import StringIO
from functools import lru_cache
from tools.utils import get_net_data_json
from tools.plot_prompt import PROMPT_STYLE, prompt_text



def __ranking_plot(ranking_data, out_number, out_idx1, options, out_idx2, net_data):
    """Generate ranking heatmap and scatter plot for outcomes.

    Args:
        ranking_data: List of JSON strings with ranking data for each outcome
        out_number: Number of outcomes
        out_idx1: Index of primary outcome (0-based)
        options: List of dicts with 'label' key for outcome names
        out_idx2: Index of secondary outcome (0-based)
        net_data: Network data storage dict
    """
    # Guard against missing data
    if not ranking_data or not net_data:
        empty_fig = px.scatter()
        empty_fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return empty_fig, empty_fig

    try:
        df = pd.read_json(StringIO(ranking_data[0]), orient="split")
        # merged_ranking_data = df
        for i, json_path in enumerate(ranking_data[1:], start=2):
            df2 = pd.read_json(StringIO(json_path), orient="split")
            # Rename the pscore column to pscorei, where i is the loop index
            df2 = df2.rename(columns={"pscore": f"pscore{i}"})
            df = pd.merge(df, df2, on="treatment", how="outer")

        out_number = len(ranking_data)

        df = df.rename(columns={"pscore": "pscore1"})
        df = df.loc[:, ~df.columns.str.contains("^Unnamed")]  # Remove unnamed columns

        # Use outcome names from options if available
        if options and len(options) >= out_number:
            outcomes = tuple(f"{options[i]['label']}" for i in range(out_number))
        else:
            outcomes = tuple(f"Outcome {i + 1}" for i in range(out_number))

        net_storage = pd.read_json(
            StringIO(get_net_data_json(net_data)), orient="split"
        )

        df1 = df.copy(deep=True)

        # Only access direction columns that exist in net_storage
        # The net_storage only has outcome1_direction, outcome2_direction etc. based on setup
        outcome_direction = [
            False for _ in range(out_number)
        ]  # Default to beneficial (False)
        for i in range(out_number):
            direction_col = f"outcome{i + 1}_direction"
            if direction_col in net_storage.columns:
                outcome_direction[i] = net_storage[direction_col].iloc[1]
                outcome_direction[i] = (
                    False if outcome_direction[i] == "beneficial" else True
                )
            # else: keep default False (beneficial)
            if outcome_direction[i]:
                df1[f"pscore{i + 1}"] = 1 - df1[f"pscore{i + 1}"].values

        df1 = df1.sort_values(by="pscore1", ascending=False)
        treatments = tuple(df1.treatment)
        # Check if treatments are integers (need to convert to strings for display)
        if len(treatments) > 1 and isinstance(treatments[1], (int, np.integer)):
            treatments = tuple([str(c) + "\0" for c in treatments])
        elif len(treatments) > 0 and isinstance(treatments[0], (int, np.integer)):
            treatments = tuple([str(c) + "\0" for c in treatments])
        z_text = (
            tuple(
                tuple(df1[f"pscore{i + 1}"].round(2).astype(str).values)
                for i in range(out_number)
            )
            if len(treatments) < 22
            else tuple(tuple([""] * len(treatments)) for _ in range(out_number))
        )
        pscores = tuple(tuple(df1[f"pscore{i + 1}"]) for i in range(out_number))

        # pscores = (pscores[out_idx1], pscores[out_idx2])
        # z_text = (z_text[out_idx1], z_text[out_idx2])
        #################### heatmap ####################
        fig = __ranking_heatmap(treatments, pscores, outcomes, z_text)

        ######################### scatter plot #########################
        # Get outcome labels for scatter plot axes
        if options and len(options) > out_idx1:
            label1 = options[out_idx1]["label"]
        else:
            label1 = f"Outcome {out_idx1 + 1}"
        if options and len(options) > out_idx2:
            label2 = options[out_idx2]["label"]
        else:
            label2 = f"Outcome {out_idx2 + 1}"
        outcomes2 = (label1, label2)

        if out_number < 2:
            fig2 = px.scatter()
            fig2.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
                plot_bgcolor="rgba(0,0,0,0)",
            )
        else:
            # Ensure indices are within bounds
            safe_idx1 = min(out_idx1, out_number - 1) if out_idx1 is not None else 0
            safe_idx2 = (
                min(out_idx2, out_number - 1)
                if out_idx2 is not None
                else min(1, out_number - 1)
            )

            fig2 = __ranking_scatter(
                df,
                net_data,
                outcome_direction[safe_idx1],
                outcome_direction[safe_idx2],
                safe_idx1,
                safe_idx2,
                outcomes2,
            )

        return fig, fig2
    except Exception as e:
        print(f"[ERROR] __ranking_plot failed: {e}")
        import traceback

        traceback.print_exc()
        empty_fig = px.scatter()
        empty_fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        return empty_fig, empty_fig



def __ranking_heatmap(treatments, pscores, outcomes, z_text):
    """P-score heatmap (Results and NMA-KIT): one row per outcome, one column per intervention (best ranked
    first for the first outcome). Red = low, yellow = middle, green = high P-score (as the confidence colours)."""
    import plotly.graph_objects as go
    treatments, outcomes = list(treatments), list(outcomes)
    z = np.array([[np.nan if v is None else float(v) for v in row] for row in pscores], dtype=float)
    n_t = len(treatments)
    # rank of each intervention within each outcome (1 = best)
    ranks = np.full(z.shape, np.nan)
    for i in range(z.shape[0]):
        order = pd.Series(z[i]).rank(ascending=False, method="min")
        ranks[i] = order.values
    text = [[("" if np.isnan(v) else f"{v:.2f}") for v in row] for row in z]
    show_text = n_t <= 30
    # readable text: white on the dark ends of the scale, dark in the middle
    fig = go.Figure(go.Heatmap(
        z=z, x=treatments, y=outcomes, zmin=0, zmax=1, xgap=2, ygap=2,
        colorscale=[[0.0, "#c4473a"], [0.25, "#e8956b"], [0.5, "#f8d49d"], [0.75, "#8fc79a"], [1.0, "#2e8b57"]],
        text=text, texttemplate="%{text}" if show_text else None,
        textfont=dict(size=11 if n_t <= 12 else 10 if n_t <= 18 else 9, color="#1d2b3a"),
        customdata=ranks, hoverongaps=False,
        hovertemplate=("<b>%{x}</b><br>%{y}: P-score <b>%{z:.2f}</b><br>rank %{customdata:.0f} of "
                       + str(n_t) + "<extra></extra>"),
        colorbar=dict(title=dict(text="P-score<br>(higher = better)", side="right", font=dict(size=11)),
                      tickvals=[0, 0.25, 0.5, 0.75, 1], thickness=12, len=0.9, outlinewidth=0),
    ))
    fig.update_layout(
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", font=dict(color="#1d2b3a"),
        margin=dict(l=10, r=10, t=36, b=10),
        height=190 + 100 * len(outcomes),   # one row per outcome (not one very tall row)
        xaxis=dict(side="bottom", type="category", tickangle=-45 if n_t > 10 else 0, showgrid=False,
                   tickfont=dict(size=11, color="#5b6b7b"), title=""),
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=12, color="#1d2b3a"), title=""),
        annotations=[dict(text="Interventions ordered from best to worst ranked for " + str(outcomes[0]),
                          x=0, y=1.02, xref="paper", yref="paper", xanchor="left", yanchor="bottom",
                          showarrow=False, font=dict(size=11.5, color="#5b6b7b"))],
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c9d3dc", font=dict(color="#1d2b3a")),
    )
    return fig


def __ranking_scatter(
    df,
    net_data_storage,
    outcome_direction_1,
    outcome_direction_2,
    out_idx1,
    out_idx2,
    outcomes,
):
    """Generate ranking scatter plot comparing two outcomes.

    Args:
        df: DataFrame with pscore columns
        net_data_storage: Network data storage dict with "data" key
        outcome_direction_1: Direction for outcome 1 (True=harmful, False=beneficial)
        outcome_direction_2: Direction for outcome 2 (True=harmful, False=beneficial)
        out_idx1: Index of outcome 1 (0-based)
        out_idx2: Index of outcome 2 (0-based)
        outcomes: Tuple of (label1, label2) for axis labels
    """
    net_data = pd.read_json(
        StringIO(get_net_data_json(net_data_storage)), orient="split"
    )

    if out_idx1 != out_idx2:
        df = df.dropna()
        if outcome_direction_1:
            df[f"pscore{out_idx1 + 1}"] = 1 - df[f"pscore{out_idx1 + 1}"]
        if outcome_direction_2:
            df[f"pscore{out_idx2 + 1}"] = 1 - df[f"pscore{out_idx2 + 1}"]

        if SKLEARN_AVAILABLE and KMeans is not None:
            # about one group per 5 interventions; at least 1 (e.g. with only 2 interventions) and never more
            # groups than interventions
            n_groups = max(1, min(len(df), int(round(len(df.treatment) / float(5.0), 0))))
            kmeans = KMeans(
                n_clusters=n_groups,
                init="k-means++",
                max_iter=300,
                n_init=10,
                random_state=0,
            )
            labels = kmeans.fit(df[[f"pscore{out_idx1 + 1}", f"pscore{out_idx2 + 1}"]])
            df["Trt groups"] = labels.labels_.astype(str)
        else:
            # Fallback: assign all to same group if sklearn unavailable
            df["Trt groups"] = "0"
        df_full = (
            net_data.groupby(["treat1", "treat2"])[f"TE{out_idx1 + 1}"]
            .count()
            .reset_index()
        )
        df_full_2 = (
            net_data.groupby(["treat1", "treat2"])[f"TE{out_idx2 + 1}"]
            .count()
            .reset_index()
        )
        node_weight, node_weight_2 = {}, {}
        for treat in df.treatment:
            n1 = df_full[df_full.treat1 == treat][f"TE{out_idx1 + 1}"].sum()
            n2 = df_full[df_full.treat2 == treat][f"TE{out_idx1 + 1}"].sum()
            node_weight[treat] = (n1 + n2) / float(np.shape(df)[0])

            n1 = df_full_2[df_full_2.treat1 == treat][f"TE{out_idx2 + 1}"].sum()
            n2 = df_full_2[df_full_2.treat2 == treat][f"TE{out_idx2 + 1}"].sum()
            node_weight_2[treat] = (n1 + n2) / float(np.shape(df)[0])

        sum_weight = dict((Counter(node_weight) + Counter(node_weight_2)))
        mean_weight = {
            k: v / 2.0 for k, v in sum_weight.items()
        }  # Node size prop to mean count of node size in outcome 1 and outcome 2
        df["node weight"] = df["treatment"].map(mean_weight)

        # pop-up of a dot: the intervention, its P-score and rank for each outcome, and its studies
        p1, p2 = f"pscore{out_idx1 + 1}", f"pscore{out_idx2 + 1}"
        df["rank1"] = df[p1].rank(ascending=False, method="min").astype(int)
        df["rank2"] = df[p2].rank(ascending=False, method="min").astype(int)

        def n_studies(treat, k):
            te = f"TE{k + 1}"
            rows = net_data[((net_data.treat1 == treat) | (net_data.treat2 == treat))]
            if te in rows.columns:
                rows = rows[rows[te].notna()]
            return int(rows["studlab"].nunique()) if "studlab" in rows.columns else len(rows)

        df["studies1"] = [n_studies(t, out_idx1) for t in df.treatment]
        df["studies2"] = [n_studies(t, out_idx2) for t in df.treatment]
        n_t = len(df)
        o1, o2 = outcomes[0], outcomes[1]

        fig2 = _ranking_scatter_figure(df, p1, p2, o1, o2, n_t)

    else:  # Empty scatter
        df = pd.DataFrame([[0] * 2], columns=["pscore1", "pscore2"])
        fig2 = px.scatter(df, x="pscore1", y="pscore2")
        fig2.update_shapes(dict(xref="x", yref="y"))
        fig2.update_xaxes(tickvals=[], ticktext=[], visible=False, zeroline=False)
        fig2.update_yaxes(tickvals=[], ticktext=[], visible=False, zeroline=False)
        (
            fig2.update_layout(
                margin=dict(l=100, r=100, t=12, b=80),
                xaxis=dict(showgrid=False, title=""),
                modebar=dict(orientation="h", bgcolor="rgba(0,0,0,0.5)"),
                yaxis=dict(showgrid=False, title=""),
                showlegend=False,
                coloraxis_showscale=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                autosize=True,
                annotations=[
                    {
                        "text": prompt_text("The P-scores scatter plot needs a second outcome:<br>add one in Setup to see it"),
                        **PROMPT_STYLE,
                        "xref": "paper",
                        "yref": "paper",
                        "showarrow": False,
                    },
                ],
            ),
        )
        fig2.update_annotations(align="center")
    return fig2



def __ranking_plot_skt(ranking_list, net_data, outcomes, indices=None):
    """P-score heatmap of NMA-KIT. indices: only these outcomes (0-based), e.g. the selected one."""
    all_idx = list(range(len(ranking_list)))
    idx = [k for k in (indices if indices is not None else all_idx) if 0 <= k < len(ranking_list)] or all_idx
    outcomes = [outcomes[k] if outcomes and k < len(outcomes) else f"Outcome {k + 1}" for k in idx]
    ranking_list = [ranking_list[k] for k in idx]
    # Load ranking CSVs
    ranking_data = [pd.read_json(StringIO(r), orient="split") for r in ranking_list]

    # Start with the first ranking file
    df = ranking_data[0].copy()

    # Merge remaining ranking files
    for i, rank_df in enumerate(ranking_data[1:], start=2):
        rank_df = rank_df.rename(columns={"pscore": f"pscore{i}"})
        df = pd.merge(df, rank_df, on="treatment", how="outer")

    out_number = len(ranking_data)

    # Clean up and rename columns
    df = df.rename(columns={"pscore": "pscore1"})
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]

    # Outcomes and additional data
    from tools.utils import get_net_data_json
    net_storage = pd.read_json(get_net_data_json(net_data), orient="split").round(3)

    # Adjust scores based on outcome direction
    df1 = df.copy(deep=True)
    outcome_direction = []
    for i in range(out_number):
        direction = net_storage[f"outcome{idx[i]+1}_direction"].iloc[1]  # the outcome's own direction
        reverse = direction != "beneficial"
        outcome_direction.append(reverse)
        if reverse:
            df1[f"pscore{i+1}"] = 1 - df1[f"pscore{i+1}"]

    # Sort and prepare data for plotting
    df1 = df1.sort_values(by="pscore1", ascending=False)
    treatments = tuple(str(t) for t in df1.treatment)

    # Add text annotations if manageable size
    if len(treatments) < 22:
        z_text = tuple(
            tuple(df1[f"pscore{i+1}"].round(2).astype(str).values)
            for i in range(out_number)
        )
    else:
        z_text = tuple(tuple([""] * len(treatments)) for _ in range(out_number))

    pscores = tuple(tuple(df1[f"pscore{i+1}"]) for i in range(out_number))

    # Generate and return heatmap
    fig = __ranking_heatmap(treatments, pscores, outcomes, z_text)
    return fig




# ---------- P-scores of two outcomes, one dot per intervention ----------
def _ranking_scatter_figure(df, p1, p2, o1, o2, n_t):
    import plotly.graph_objects as go
    from tools.functions_nmaforest_plot import _label_positions
    ink, muted, line = "#1d2b3a", "#5b6b7b", "#c9d3dc"
    colours = px.colors.qualitative.Dark24
    df = df.reset_index(drop=True)
    w = df["node weight"].astype(float).fillna(0)
    sizes = (10 + 22 * (w - w.min()) / (w.max() - w.min())) if w.max() > w.min() else pd.Series([16] * len(df))
    positions = _label_positions(list(df[p1].astype(float)), list(df[p2].astype(float)))
    df["pos"] = positions
    df["msize"] = list(sizes)

    fig = go.Figure()
    # quadrants: ranked high / low for both outcomes (0.5 = middle of the ranking)
    fig.add_shape(type="rect", x0=0.5, x1=1, y0=0.5, y1=1, fillcolor="rgba(90, 164, 105, 0.08)",
                  line_width=0, layer="below")
    fig.add_shape(type="rect", x0=0, x1=0.5, y0=0, y1=0.5, fillcolor="rgba(211, 93, 110, 0.07)",
                  line_width=0, layer="below")
    for v in (0.5,):
        fig.add_vline(x=v, line=dict(color=muted, width=1.2, dash="dash"), layer="below")
        fig.add_hline(y=v, line=dict(color=muted, width=1.2, dash="dash"), layer="below")
    groups = sorted(df["Trt groups"].astype(str).unique(), key=lambda g: -df[df["Trt groups"].astype(str) == g][[p1, p2]].mean().mean())
    for gi, g in enumerate(groups):
        d = df[df["Trt groups"].astype(str) == g]
        colour = colours[gi % len(colours)]
        fig.add_trace(go.Scatter(
            x=d[p1], y=d[p2], mode="markers+text", name=f"Group {gi + 1}",
            text=d["treatment"], textposition=list(d["pos"]), textfont=dict(size=11, color=colour),
            marker=dict(size=list(d["msize"]), color=colour, opacity=0.9, line=dict(color="#ffffff", width=1.5)),
            customdata=d[["treatment", p1, "rank1", p2, "rank2", "studies1", "studies2"]].values,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                f"{o1}: P-score <b>%{{customdata[1]:.2f}}</b> (rank %{{customdata[2]}} of {n_t})<br>"
                f"{o2}: P-score <b>%{{customdata[3]:.2f}}</b> (rank %{{customdata[4]}} of {n_t})<br>"
                f"Studies: %{{customdata[5]}} ({o1}), %{{customdata[6]}} ({o2})<extra></extra>"),
            cliponaxis=False,
        ))
    lab = dict(xref="paper", yref="paper", showarrow=False, font=dict(size=11))
    fig.add_annotation(text="ranked high for both", x=0.99, y=0.99, xanchor="right", yanchor="top",
                       **{**lab, "font": dict(size=11, color="#1e6b45")})
    fig.add_annotation(text="ranked low for both", x=0.01, y=0.01, xanchor="left", yanchor="bottom",
                       **{**lab, "font": dict(size=11, color="#a3352a")})
    fig.add_annotation(text="Dot size: amount of evidence · colours: groups with similar P-scores",
                       x=0, y=1.02, xanchor="left", yanchor="bottom", **{**lab, "font": dict(size=11.5, color=muted)})
    axis = lambda title: dict(title=dict(text=title, standoff=8), range=[-0.04, 1.04], autorange=False,
                              tickvals=[0, 0.2, 0.4, 0.6, 0.8, 1], showgrid=True, gridcolor="#eef2f6",
                              zeroline=False, showline=True, linecolor=line, ticks="outside", tickcolor=line,
                              tickfont=dict(color=muted))
    fig.update_layout(
        xaxis=axis(f"{o1} P-score  → better ranked"), yaxis=axis(f"{o2} P-score  → better ranked"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", font=dict(color=ink), hovermode="closest",
        autosize=True, margin=dict(l=70, r=30, t=34, b=40),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.14, yanchor="top", font=dict(size=10),
                    itemclick="toggle", itemdoubleclick="toggleothers", itemsizing="constant"),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=line, font=dict(color=ink), align="left"),
    )
    return fig

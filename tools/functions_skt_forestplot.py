import pandas as pd
import plotly.express as px, plotly.graph_objects as go
import numpy as np


def update_indirect_direct(row):
    """Estimates of the forest plot of a comparison: the direct and the indirect estimate are both drawn
    whenever they exist, as in the Direct / Indirect columns of the table. (They used to be drawn only when
    both existed: an indirect estimate without direct evidence was not plotted.)"""
    return row



def _interval_limits(data_ex, effect_size):
    """(upper, lower) limits of the automatic scale of a nested table: wide enough for every interval
    shown (confidence, prediction, direct and indirect), so none is cut on one side only; on the log
    scale kept within 0.01 to 100 (wider intervals get an arrow at the edge: assets/
    dashAgGridComponentFunctions.js)."""
    lows, highs = [], []
    for lo_col, hi_col in (("CI_lower", "CI_upper"), ("pre_lower", "pre_upper"),
                           ("direct_lower", "direct_upper"), ("indirect_lower", "indirect_upper")):
        if lo_col in data_ex.columns:
            lows.append(pd.to_numeric(data_ex[lo_col], errors="coerce"))
        if hi_col in data_ex.columns:
            highs.append(pd.to_numeric(data_ex[hi_col], errors="coerce"))
    lo = pd.concat(lows).min() if lows else np.nan
    hi = pd.concat(highs).max() if highs else np.nan
    log = effect_size in ("RR", "OR", "HR")
    if log:
        lo = 0.1 if not np.isfinite(lo) or lo <= 0 else max(lo, 0.01)
        hi = 10 if not np.isfinite(hi) else min(hi, 100)
    else:
        lo = 0 if not np.isfinite(lo) else lo
        hi = 0 if not np.isfinite(hi) else hi
    return hi, lo

def __skt_options_forstplot(
    value_effect, df, consistency_data,lower, effect_size, n_treatments, scale_lower, scale_upper, refer_name
):
    # df = df.sort_values(by='Reference')
    n_rows = len(df)
    pval = pd.to_numeric(pd.Series(consistency_data['p-value'].values[:1]), errors="coerce").iloc[0]
    # no global test (e.g. two interventions, no closed loop): a dash, not a number
    pval = round(float(pval), 2) if pd.notna(pval) and 0 <= float(pval) <= 1 else "\u2013"
    new_rows = pd.DataFrame(columns=df.columns)
    for idx in range(0, n_rows, n_treatments-1):
        new_rows.loc[idx / n_treatments-1, "Reference"] = df.loc[idx, "Reference"]
    n_new = len(new_rows)
    n_total = n_rows + n_new
    # new_rows['Treatment'] = 'Scale'
    new_rows["risk"] = "Enter a number"
    new_rows["Scale_lower"] = "Enter a value for lower"
    new_rows["Scale_upper"] = "Enter a value for upper"
    new_rows[f"{effect_size}"] = f"{effect_size}"
    new_rows["direct"] = f"{effect_size}"
    new_rows["indirect"] = f"{effect_size}"
    new_rows["p-value"] = f"{pval}\n(Global)"
    interval = n_treatments-1
    insert_index = 0
    # lower = float(lower)
    for _, row in new_rows.iterrows():
        df = pd.concat(
            [df.iloc[:insert_index], row.to_frame().T, df.iloc[insert_index:]]
        ).reset_index(drop=True)
        insert_index += interval + 1  # Move to the next insertion position

    for j in range(0, n_total, n_treatments):
        data_ex = df[j + 1 : j + n_treatments]
        up_rng_max, low_rng_min = _interval_limits(data_ex, effect_size)  # every interval fits (PI too)
        # up_rng_max = 10**np.floor(np.log10(up_rng_max))
        # low_rng_min = 10 ** np.floor(np.log10(low_rng_min))

        up_mix_max, low_mix_min = data_ex[f"{effect_size}"].max(), data_ex[f"{effect_size}"].min()
        # up_mix_max = 10**np.floor(np.log10(up_mix_max))
        # low_mix_min = 10 ** np.floor(np.log10(low_mix_min))

        if (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is not None
        ):
            range_scale = [np.log10(scale_lower), np.log10(scale_upper)] if effect_size in ["RR", "OR", "HR"] else [scale_lower, scale_upper]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is None
        ):
            range_scale = [np.log10(scale_lower), np.log10(max(up_rng_max, up_mix_max))] if effect_size in ["RR", "OR", "HR"] else [scale_lower, max(up_rng_max, up_mix_max)]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is None
            and scale_upper is not None
        ):
            range_scale = [
                np.log10(min(low_rng_min, 0.1, low_mix_min)),
                np.log10(scale_upper),
            ] if effect_size in ["RR", "OR", "HR"] else [min(low_rng_min, low_mix_min), scale_upper]
        else:
            range_scale = [
                np.log10(min(low_rng_min, 0.1, low_mix_min)),
                np.log10(max(up_rng_max, 10, up_mix_max)),
            ] if effect_size in ["RR", "OR", "HR"] else [min(low_rng_min, low_mix_min), max(up_rng_max, up_mix_max)]

        # print(range_scale) if j == 0  else 0
        fig = go.Figure(go.Scatter(y=[], x=[]))

        tick0 = 10 ** range_scale[0] + 0.1
        tick_end = 10 ** range_scale[1] - 1

        tick_values1 = np.linspace(tick0, 1, num=5).round(2)
        tick_values2 = np.linspace(1, tick_end, num=5).astype(int)
        tick_values = np.concatenate((tick_values1, tick_values2[1:]))
        # Insert 1 at the beginning of the array
        # tick_values = np.insert(tick_values, 0, 1)
        # dtick=(tick_end - tick0) / 9
        fig.update_layout(
            xaxis=dict(
                range=range_scale,
                tickmode="auto",
                tickformat=".1f",
                # tickvals=tick_values
            ),
            dragmode=False,
            showlegend=False,
            yaxis_visible=False,
            yaxis_showticklabels=False,
            autosize=True,
            paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
            plot_bgcolor="rgba(0,0,0,0)",
            height=100,
            margin=dict(l=0, r=0),
        )
        fig.update_xaxes(
            ticks="outside",
            type="log" if effect_size in ["RR", "OR", "HR"] else "linear",
            showgrid=False,
            # autorange=True,
            showline=True,
            # tickcolor='rgba(0,0,0,0)',
            linecolor="black",
        )

        df.at[j, "Graph"] = fig

        num_line = len(value_effect) + 1

        for i in range(j + 1, j + n_treatments):
            filterDf = df.iloc[i]
            filter_df = pd.DataFrame([filterDf])
            filter_df = filter_df.apply(update_indirect_direct, axis=1)

            filter_df = pd.concat([filter_df] * num_line, ignore_index=True)
            filter_df["name"] = ""
            for index, value in enumerate(reversed(value_effect)):
                if value == "PI":
                    filter_df["CI_width_hf"][index] = filter_df["pre_upper"][index] - filter_df[f"{effect_size}"][index]
                    filter_df["lower_error"][index] = filter_df[f"{effect_size}"][index] - filter_df["pre_lower"][index]
                    filter_df["name"][index] = "PI"

                else:
                    filter_df["Treatment"][index] = value
                    filter_df[f"{effect_size}"][index] = filter_df[value][index]
                    filter_df["CI_width_hf"][index] = (
                        filter_df[f"{value}_upper"][index] - filter_df[value][index]
                    )
                    filter_df["lower_error"][index] = (
                        filter_df[value][index] - filter_df[f"{value}_lower"][index]
                    )
                    filter_df["name"][index] = value

            up_rng, low_rng = df.CI_upper.max(), df.CI_lower.min()
            up_rng = 10 ** np.floor(np.log10(up_rng))

            colors = {
                "indirect": "#ABB2B9",
                "direct": "#707B7C",
                "PI": "red",
                "other": "black",
            }

            hovert_template = {
                "indirect": "indirect estimate with CI" + "<extra></extra>",
                "direct": "direct estimate with CI" + "<extra></extra>",
                "PI": "mixed estimate with CI & PI" + "<extra></extra>",
                "other": "mixed estimate with CI & PI" + "<extra></extra>",
            }

            fig = go.Figure()
            for idx in range(filter_df.shape[0]):
                data_point = filter_df.iloc[idx]
                if np.isnan(data_point[f"{effect_size}"]):
                    continue
                name = data_point["name"]
                (
                    fig.add_trace(
                        go.Scatter(
                            x=[data_point[f"{effect_size}"]],
                            y=[data_point["Treatment"]],
                            # error_x_minus=dict(type='data',color = colors[i],array='lower_error',visible=True),
                            error_x=dict(
                                type="data",
                                color=colors[name]
                                if name in colors
                                else colors["other"],
                                array=[data_point["CI_width_hf"]],
                                arrayminus=[data_point["lower_error"]],
                                visible=True,
                            ),
                            marker=dict(
                                color=colors[name]
                                if name in colors
                                else colors["other"],
                                size=8,
                            ),
                            showlegend=False,
                            hovertemplate=hovert_template[name]
                            if name in hovert_template
                            else hovert_template["other"],
                        )
                    ),
                )
                fig.update_xaxes(
                    ticks="outside",
                    type="log" if effect_size in ["RR", "OR", "HR"] else "linear",
                    range=range_scale,
                )

            fig.update_layout(
                barmode="group",
                bargap=0.25,
                xaxis=dict(range=range_scale, type="log" if effect_size in ["RR", "OR", "HR"] else "linear"),
                # xaxis=dict(range=[min(low_rng_min, -10), up_rng_max]),
                showlegend=False,
                yaxis_visible=False,
                yaxis_showticklabels=False,
                xaxis_visible=False,
                xaxis_showticklabels=False,
                margin=dict(l=0, r=0, t=0, b=0),
                autosize=True,
                height=80,  # Set the height to 82 pixels
                # width=200,  # Set the width to 200 pixels
                shapes=[
                    dict(
                        type="rect",
                        xref="x",
                        yref="paper",
                        x0=f"{1/(1-lower) if effect_size in ['RR','OR','HR'] else 0 + lower}",
                        y0="0",
                        x1=f"{1-lower if effect_size in ['RR','OR','HR'] else 0 - lower}",
                        y1="1",
                        fillcolor="orange",
                        opacity=0.4,
                        line_width=0,
                        layer="below",
                    ),
                ],
                # template="plotly_dark",
            )

            fig.add_trace(
                go.Scatter(
                    x=[1/(1-lower), 1-lower] if effect_size in ["RR", "OR", "HR"] else [0 - lower, 0 + lower],  # x-coordinate in the middle of the shape
                    y=[
                        0,
                        0,
                    ],  # y-coordinate (doesn't matter, since it's vertical shape)
                    mode="markers",
                    marker=dict(color="rgba(0, 0, 0, 0)", size=5),
                    hovertemplate="<b>Range of equivalence</b>: %{x} <extra></extra>",
                    hoverlabel=dict(bgcolor="rgba(255, 165, 0, 0.4)"),
                )
            )

            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
                plot_bgcolor="rgba(0,0,0,0)",
            )

            fig.add_shape(
                type="line",
                yref="paper",
                y0=0,
                y1=1,
                xref="x",
                x0=1 if effect_size in ["RR", "OR", "HR"] else 0,
                x1=1 if effect_size in ["RR", "OR", "HR"] else 0,
                line=dict(color="green", width=2, dash="dot"),
                layer="below",
            )

            # fig.update_xaxes(type="log")

            df.at[i, "Graph"] = fig

    return df


def __skt_mix_forstplot(df, lower, scale_lower, scale_upper, refer_name):
    new_rows = pd.DataFrame(columns=df.columns)
    for idx in range(0, 380, 19):
        new_rows.loc[idx / 19, "Reference"] = df.loc[idx, "Reference"]
    new_rows["Treatment"] = "Scale"
    new_rows["risk"] = "Enter a number"
    new_rows["Scale_lower"] = "Enter a value for lower"
    new_rows["Scale_upper"] = "Enter a value for upper"
    new_rows["RR"] = "RR"
    lower = float(lower)
    interval = 19
    insert_index = 0
    for _, row in new_rows.iterrows():
        df = pd.concat(
            [df.iloc[:insert_index], row.to_frame().T, df.iloc[insert_index:]]
        ).reset_index(drop=True)
        insert_index += interval + 1  # Move to the next insertion position

    for j in range(0, 400, 20):
        data_ex = df[j + 1 : j + 20]
        up_rng_max, low_rng_min = _interval_limits(data_ex, "RR")  # every interval fits (PI too)
        up_mix_max, low_mix_min = data_ex.RR.max(), data_ex.RR.min()

        if (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is not None
        ):
            range_scale = [np.log10(scale_lower), np.log10(scale_upper)]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is None
        ):
            range_scale = [
                np.log10(scale_lower),
                np.log10(max(up_rng_max, 10, up_mix_max)),
            ]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is None
            and scale_upper is not None
        ):
            range_scale = [
                np.log10(min(low_rng_min, 0.1, low_mix_min)),
                np.log10(scale_upper),
            ]
        else:
            range_scale = [
                np.log10(min(low_rng_min, 0.1, low_mix_min)),
                np.log10(max(up_rng_max, 10, up_mix_max)),
            ]

        tick0 = 10 ** range_scale[0] + 0.1
        tick_end = 10 ** range_scale[1] - 1

        tick_values1 = np.linspace(tick0, 1, num=5).round(2)
        tick_values2 = np.linspace(1, tick_end, num=5).astype(int)
        tick_values = np.concatenate((tick_values1, tick_values2[1:]))

        fig = go.Figure(go.Scatter(y=[], x=[]))
        fig.update_layout(
            xaxis=dict(range=range_scale, type="log", tickvals=tick_values),
            dragmode=False,
            showlegend=False,
            yaxis_visible=False,
            yaxis_showticklabels=False,
            autosize=True,
            paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
            plot_bgcolor="rgba(0,0,0,0)",
            height=100,
            margin=dict(l=0, r=0),
        )
        fig.update_xaxes(
            ticks="outside",
            showgrid=False,
            autorange=True,
            showline=True,
            # tickcolor='rgba(0,0,0,0)',
            linecolor="black",
        )

        df.at[j, "Graph"] = fig

        for i in range(j + 1, j + 20):
            filterDf = df.iloc[i]
            filter_df = pd.DataFrame([filterDf])
            filter_df = filter_df.apply(update_indirect_direct, axis=1)

            hovert_template = [
                "mixed estimate with CI" + "<extra></extra>",
            ]

            fig = go.Figure()
            for idx in range(filter_df.shape[0]):
                data_point = filter_df.iloc[idx]
                if np.isnan(data_point["RR"]):
                    continue
                fig.add_trace(
                    go.Scatter(
                        x=[data_point["RR"]],
                        y=[data_point["Treatment"]],
                        # error_x_minus=dict(type='data',color = colors[i],array='lower_error',visible=True),
                        error_x=dict(
                            type="data",
                            color="black",
                            array=[data_point["CI_width_hf"]],
                            arrayminus=[data_point["lower_error"]],
                            visible=True,
                        ),
                        marker=dict(color="black", size=8),
                        showlegend=False,
                        hovertemplate=hovert_template[idx],
                    )
                )

            fig.update_layout(
                barmode="group",
                bargap=0.25,
                xaxis=dict(range=range_scale, type="log"),
                # xaxis=dict(range=[min(low_rng_min, -10), up_rng_max]),
                showlegend=False,
                yaxis_visible=False,
                yaxis_showticklabels=False,
                xaxis_visible=False,
                xaxis_showticklabels=False,
                margin=dict(l=0, r=0, t=0, b=0),
                autosize=True,
                height=95,  # Set the height to 82 pixels
                # width=200,  # Set the width to 200 pixels
                shapes=[
                    dict(
                        type="rect",
                        xref="x",
                        yref="paper",
                        x0=f"{1 + lower}",
                        y0="0",
                        x1=f"{1 - lower}",
                        y1="1",
                        fillcolor="orange",
                        opacity=0.4,
                        line_width=0,
                        layer="below",
                    ),
                ],
                # template="plotly_dark",
            )

            fig.add_trace(
                go.Scatter(
                    x=[1 - lower, 1 + lower],  # x-coordinate in the middle of the shape
                    y=[
                        0,
                        0,
                    ],  # y-coordinate (doesn't matter, since it's vertical shape)
                    mode="markers",
                    marker=dict(color="rgba(0, 0, 0, 0)", size=5),
                    hovertemplate="<b>Range of equivalence</b>: %{x} <extra></extra>",
                    hoverlabel=dict(bgcolor="rgba(255, 165, 0, 0.4)"),
                )
            )

            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
                plot_bgcolor="rgba(0,0,0,0)",
            )

            fig.add_shape(
                type="line",
                yref="paper",
                y0=0,
                y1=1,
                xref="x",
                x0=1,
                x1=1,
                line=dict(color="green", width=2, dash="dot"),
                layer="below",
            )

            fig.update_xaxes(type="log")

            df.at[i, "Graph"] = fig

    # new_row.loc[0, 'Graph'] = df.iloc[1]['Graph']
    return df


def __skt_ab_forstplot(
    risk, value_effect, df, lower, scale_lower, scale_upper, refer_name
):
    # df = df.sort_values(by='Reference')
    new_rows = pd.DataFrame(columns=df.columns)
    for idx in range(0, 380, 19):
        new_rows.loc[idx / 19, "Reference"] = df.loc[idx, "Reference"]

    # new_rows['Treatment'] = 'Scale'
    new_rows["risk"] = "Enter a number"
    new_rows["Scale_lower"] = "Enter a value for lower"
    new_rows["Scale_upper"] = "Enter a value for upper"
    new_rows["RR"] = "RR"
    new_rows["direct"] = "RR"
    new_rows["indirect"] = "RR"
    new_rows["p-value"] = "0.75\n(Global)"
    interval = 19
    insert_index = 0
    lower = float(lower)
    for _, row in new_rows.iterrows():
        df = pd.concat(
            [df.iloc[:insert_index], row.to_frame().T, df.iloc[insert_index:]]
        ).reset_index(drop=True)
        insert_index += interval + 1  # Move to the next insertion position

    for j in range(0, 400, 20):
        data_ex = df[j + 1 : j + 20]
        risk = (
            risk
            if refer_name is not None and data_ex["Reference"].iloc[0] == refer_name
            else 20
        )
        data_ex["abs"] = data_ex["RR"] * risk - risk
        data_ex["abs_low"] = data_ex["CI_lower"] * risk - risk
        data_ex["abs_up"] = data_ex["CI_upper"] * risk - risk
        up_rng_max, low_rng_min = data_ex.abs_up.max(), data_ex.abs_low.min()
        # up_rng_max = 10**np.floor(np.log10(up_rng_max))
        # low_rng_min = 10 ** np.floor(np.log10(low_rng_min))
        up_mix_max, low_mix_min = data_ex["abs"].max(), data_ex["abs"].min()
        # up_mix_max = 10**np.floor(np.log10(up_mix_max))
        # low_mix_min = 10 ** np.floor(np.log10(low_mix_min))
        if (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is not None
        ):
            range_scale = [scale_lower, scale_upper]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is not None
            and scale_upper is None
        ):
            range_scale = [scale_lower, max(up_rng_max, up_mix_max)]
        elif (
            refer_name is not None
            and refer_name == df["Reference"][j + 1]
            and scale_lower is None
            and scale_upper is not None
        ):
            range_scale = [min(low_rng_min, low_mix_min), scale_upper]
        else:
            range_scale = [min(low_rng_min, low_mix_min), max(up_rng_max, up_mix_max)]

        fig = go.Figure(go.Scatter(y=[], x=[]))

        # tick0 = range_scale[0] + 1
        # tick_end = range_scale[1] - 1

        # tick_values1 = np.linspace(tick0, 1, num=5).round(2)
        # tick_values2 = np.linspace(1, tick_end, num=5).astype(int)
        # tick_values = np.concatenate((tick_values1, tick_values2[1:]))
        # Insert 1 at the beginning of the array
        # tick_values = np.insert(tick_values, 0, 1)
        # dtick=(tick_end - tick0) / 9

        fig.update_layout(
            xaxis=dict(
                range=range_scale,
                # tickvals=tick_values
            ),
            dragmode=False,
            showlegend=False,
            yaxis_visible=False,
            yaxis_showticklabels=False,
            autosize=True,
            paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
            plot_bgcolor="rgba(0,0,0,0)",
            height=100,
            margin=dict(l=0, r=0),
        )
        fig.update_xaxes(
            ticks="outside",
            #  type="log",
            showgrid=False,
            # autorange=True,
            showline=True,
            # tickcolor='rgba(0,0,0,0)',
            linecolor="black",
        )

        df.at[j, "Graph"] = fig

        num_line = len(value_effect) + 1

        for i in range(j + 1, j + 20):
            filterDf = df.iloc[i]
            risk = (
                risk
                if refer_name is not None and filterDf["Reference"] == refer_name
                else 20
            )
            filter_df = pd.DataFrame([filterDf])
            filter_df = filter_df.apply(update_indirect_direct, axis=1)
            filter_df["direct"]
            filter_df = pd.concat([filter_df] * num_line, ignore_index=True)
            filter_df["abs"] = filter_df["RR"] * risk - risk
            filter_df["abs_low"] = filter_df["CI_lower"] * risk - risk
            filter_df["abs_up"] = filter_df["CI_upper"] * risk - risk
            filter_df["CI_width_hf"] = filter_df.abs_up - filter_df["abs"]
            filter_df["lower_error"] = filter_df["abs"] - filter_df.abs_low
            filter_df["name"] = ""
            for index, value in enumerate(reversed(value_effect)):
                if value == "PI":
                    CI_upper = filter_df["abs_up"][index] + 0.2
                    CI_lower = filter_df["abs_low"][index] - 0.2
                    filter_df["CI_width_hf"][index] = CI_upper - filter_df["abs"][index]
                    filter_df["lower_error"][index] = filter_df["abs"][index] - CI_lower
                    filter_df["name"][index] = "PI"

                else:
                    filter_df["Treatment"][index] = value
                    filter_df["abs"][index] = filter_df[value][index]
                    filter_df["CI_width_hf"][index] = (
                        filter_df[f"{value}_upper"][index] * risk
                        - filter_df[value][index] * risk
                    )
                    filter_df["lower_error"][index] = (
                        filter_df[value][index] * risk
                        - filter_df[f"{value}_lower"][index] * risk
                    )
                    filter_df["name"][index] = value

            # up_rng, low_rng = df.CI_upper.max(), df.CI_lower.min()
            # up_rng = up_rng+1

            colors = {
                "indirect": "#ABB2B9",
                "direct": "#707B7C",
                "PI": "red",
                "other": "black",
            }

            hovert_template = {
                "indirect": "indirect estimate with CI" + "<extra></extra>",
                "direct": "direct estimate with CI" + "<extra></extra>",
                "PI": "mixed estimate with CI & PI" + "<extra></extra>",
                "other": "mixed estimate with CI & PI" + "<extra></extra>",
            }

            fig = go.Figure()
            for idx in range(filter_df.shape[0]):
                data_point = filter_df.iloc[idx]
                if np.isnan(data_point["abs"]):
                    continue
                name = data_point["name"]
                (
                    fig.add_trace(
                        go.Scatter(
                            x=[data_point["abs"]],
                            y=[data_point["Treatment"]],
                            # error_x_minus=dict(type='data',color = colors[i],array='lower_error',visible=True),
                            error_x=dict(
                                type="data",
                                color=colors[name]
                                if name in colors
                                else colors["other"],
                                array=[data_point["CI_width_hf"]],
                                arrayminus=[data_point["lower_error"]],
                                visible=True,
                            ),
                            marker=dict(
                                color=colors[name]
                                if name in colors
                                else colors["other"],
                                size=8,
                            ),
                            showlegend=False,
                            hovertemplate=hovert_template[name]
                            if name in hovert_template
                            else hovert_template["other"],
                        )
                    ),
                )
                fig.update_xaxes(
                    ticks="outside",
                    # type="log",
                    range=range_scale,
                )

            fig.update_layout(
                barmode="group",
                bargap=0.25,
                xaxis=dict(range=range_scale),
                # xaxis=dict(range=[min(low_rng_min, -10), up_rng_max]),
                showlegend=False,
                yaxis_visible=False,
                yaxis_showticklabels=False,
                xaxis_visible=False,
                xaxis_showticklabels=False,
                margin=dict(l=0, r=0, t=0, b=0),
                autosize=True,
                height=80,  # Set the height to 82 pixels
                # width=200,  # Set the width to 200 pixels
                shapes=[
                    dict(
                        type="rect",
                        xref="x",
                        yref="paper",
                        x0=f"{0 + lower}",
                        y0="0",
                        x1=f"{0 - lower}",
                        y1="1",
                        fillcolor="orange",
                        opacity=0.4,
                        line_width=0,
                        layer="below",
                    ),
                ],
                # template="plotly_dark",
            )

            fig.add_trace(
                go.Scatter(
                    x=[0 - lower, 0 + lower],  # x-coordinate in the middle of the shape
                    y=[
                        0,
                        0,
                    ],  # y-coordinate (doesn't matter, since it's vertical shape)
                    mode="markers",
                    marker=dict(color="rgba(0, 0, 0, 0)", size=5),
                    hovertemplate="<b>Range of equivalence</b>: %{x} <extra></extra>",
                    hoverlabel=dict(bgcolor="rgba(255, 165, 0, 0.4)"),
                )
            )

            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",  # transparent bg
                plot_bgcolor="rgba(0,0,0,0)",
            )

            fig.add_shape(
                type="line",
                yref="paper",
                y0=0,
                y1=1,
                xref="x",
                x0=0,
                x1=0,
                line=dict(color="green", width=2, dash="dot"),
                layer="below",
            )

            # fig.update_xaxes(type="log")

            df.at[i, "Graph"] = fig

    return df

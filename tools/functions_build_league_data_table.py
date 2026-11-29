import numpy as np, pandas as pd
import dash
from dash import html
from dash import dash_table
from tools.utils import (
    set_slider_marks,
    get_net_data_json,
    get_raw_data_json,
    get_league_table_data_list,
    get_league_table_outcomes,
    get_league_table_both,
)
from assets.COLORS import *

# def __update_output(store_node, net_data, store_edge, toggle_cinema, toggle_cinema_modal, slider_value,
#                    league_table_data, cinema_net_data1, cinema_net_data2, data_and_league_table_DATA,
#                    forest_data, forest_data_out2, reset_btn, ranking_data, net_storage, net_data_STORAGE_TIMESTAMP,
#                    data_filename, league_table_data_STORAGE_TIMESTAMP, filename_cinema1, filename_cinema2,  filename_cinema2_disabled):


#     YEARS_DEFAULT = np.array([1963, 1990, 1997, 2001, 2003, 2004, 2005, 2006, 2007, 2008, 2010,
#                               2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021])

#     reset_btn_triggered = False
#     triggered = [tr['prop_id'] for tr in dash.callback_context.triggered]
#     if 'reset_project.n_clicks' in triggered: reset_btn_triggered = True

#     net_data = pd.read_json(net_data, orient='split').round(3)

#     years = net_data.year #if (not reset_btn_triggered) else YEARS_DEFAULT
#     slider_min, slider_max = years.min(), years.max()
#     slider_marks = set_slider_marks(slider_min, slider_max, years)
#     _out_slider = [slider_min, slider_max, slider_marks]


#     triggered = [tr['prop_id'] for tr in dash.callback_context.triggered]
#     if 'rob_vs_cinema.value' in triggered: toggle_cinema_modal = toggle_cinema
#     elif 'rob_vs_cinema_modal.value' in triggered: toggle_cinema = toggle_cinema_modal

#     if 'slider-year.value' in triggered:
#         _data = pd.read_json(data_and_league_table_DATA['FULL_DATA'], orient='split').round(3)
#         data_output = _data[_data.year <= slider_value].to_dict('records')
#         _OUTPUT0 = data_and_league_table_DATA['OUTPUT']
#         _output = [data_output] + [_OUTPUT0[1]] + [data_output] + _OUTPUT0[3: ]
#         return _output + _out_slider + [data_and_league_table_DATA]


#     ranking_data = pd.read_json(ranking_data, orient='split')
#     leaguetable = pd.read_json(league_table_data, orient='split')
#     confidence_map = {k : n for n, k in enumerate(['low', 'medium', 'high'])}
#     treatments = np.unique(net_data[['treat1', 'treat2']].dropna().values.flatten())


#     net_data['rob'] = net_data['rob'].replace('__none__', '')
#     net_data['rob'] = net_data['rob'].replace('.', np.nan)
#     net_data['rob'] = net_data['rob'].replace('', np.nan)
#     #net_data['rob'] = net_data['rob'].astype(int)

#     robs = (net_data.groupby(['treat1', 'treat2']).rob.mean().reset_index()
#             .pivot_table(index='treat2', columns='treat1', values='rob')
#             .reindex(index=treatments, columns=treatments, fill_value=np.nan))


#     robs = robs.fillna(robs.T) if not toggle_cinema else robs
#     robs_slct = robs #robs + robs.T - np.diag(np.diag(robs))  if not toggle_cinema else robs ## full rob table

#     comprs_downgrade  = pd.DataFrame()
#     comprs_conf_lt = comprs_conf_ut = None


#     if toggle_cinema:

#         cinema_net_data1 = pd.read_json(cinema_net_data1, orient='split')
#         cinema_net_data2 = pd.read_json(cinema_net_data2, orient='split')
#         confidence_map = {k : n for n, k in enumerate(['very low', 'low', 'moderate', 'high'])}
#         comparisons1 = cinema_net_data1.Comparison.str.split(':', expand=True)
#         confidence1 = cinema_net_data1['Confidence rating'].str.lower().map(confidence_map)
#         if filename_cinema2 is not None or (filename_cinema2 is None and "Default_data" in cinema_net_data2.columns):
#             confidence2 = cinema_net_data2['Confidence rating'].str.lower().map(confidence_map)
#         else:
#             confidence2 = pd.Series(np.array([np.nan]*len(confidence1)), copy=False)
#         comparisons2 = cinema_net_data2.Comparison.str.split(':', expand=True) if filename_cinema2 is not None or (filename_cinema2 is None and "Default_data" not in cinema_net_data2.columns) else comparisons1
#         comprs_conf_ut = comparisons2.copy()  # Upper triangle
#         comparisons1.columns = [1, 0]  # To get lower triangle
#         comprs_conf_lt = comparisons1  # Lower triangle
#         comprs_downgrade_lt = comprs_conf_lt
#         comprs_downgrade_ut = comprs_conf_ut
#         if "Reason(s) for downgrading" in cinema_net_data1.columns:
#             downgrading1 = cinema_net_data1["Reason(s) for downgrading"]
#             comprs_downgrade_lt['Downgrading'] = downgrading1
#             if (filename_cinema2 is not None) or (filename_cinema2 is None and "Default_data" in cinema_net_data2.columns) and ("Reason(s) for downgrading" in cinema_net_data2.columns):
#                 downgrading2 = cinema_net_data2["Reason(s) for downgrading"]
#             else:
#                 downgrading2 = pd.Series(np.array([np.nan]*len(downgrading1)), copy=False)
#             comprs_downgrade_ut['Downgrading'] = downgrading2
#             comprs_downgrade = pd.concat([comprs_downgrade_ut, comprs_downgrade_lt])
#             comprs_downgrade = comprs_downgrade.pivot(index=0, columns=1, values='Downgrading')
#         comprs_conf_lt['Confidence'] = confidence1
#         comprs_conf_ut['Confidence'] = confidence2
#         comprs_conf = pd.concat([comprs_conf_ut, comprs_conf_lt])
#         comprs_conf = comprs_conf.pivot_table(index=0, columns=1, values='Confidence')

#         if filename_cinema2 is None and "pscore2" not in ranking_data.columns:
#             ut = np.triu(np.ones(comprs_conf.shape), 1).astype(bool)
#             comprs_conf = comprs_conf.where(ut == False, np.nan)

#         robs = comprs_conf
#     # Filter according to cytoscape selection

#     if store_node:
#         slctd_trmnts = [nd['id'] for nd in store_node]
#         if len(slctd_trmnts) > 0:
#             forest_data = pd.read_json(forest_data, orient='split')
#             net_data = pd.read_json(net_storage, orient='split')
#             forest_data_out2 = pd.read_json(forest_data_out2, orient='split') if 'pscore2' in ranking_data.columns else None
#             dataselectors = []
#             dataselectors += [forest_data.columns[1], net_data["outcome1_direction"].iloc[1]]
#             if 'pscore2' in ranking_data.columns:
#                 dataselectors += [forest_data_out2.columns[1], net_data["outcome2_direction"].iloc[1]]

#             leaguetable = leaguetable.loc[slctd_trmnts, slctd_trmnts]
#             robs_slct = robs.loc[slctd_trmnts, slctd_trmnts]
#             leaguetable_bool = pd.DataFrame(np.triu(np.ones(leaguetable.shape)).astype(bool),
#                                             columns=slctd_trmnts,
#                                             index=slctd_trmnts) #define upper and lower triangle

#             ### pick correct comparison from FOREST_DATA and FOREST_DATA_OUT2
#             for treat_c in slctd_trmnts:
#                 for treat_r in slctd_trmnts:
#                     if treat_c != treat_r:
#                         if not leaguetable_bool.loc[treat_r][treat_c]:
#                             effcsze = round(forest_data[dataselectors[0]][(forest_data.Treatment == treat_c) & (forest_data.Reference == treat_r)].values[0], 2)
#                             ci_lower = round(forest_data['CI_lower'][(forest_data.Treatment == treat_c) & (forest_data.Reference == treat_r)].values[0], 2)
#                             ci_upper = round(forest_data['CI_upper'][(forest_data.Treatment == treat_c) & (forest_data.Reference == treat_r)].values[0], 2)
#                             leaguetable.loc[treat_r][treat_c] = f'{effcsze}\n{ci_lower, ci_upper}'
#                         else:
#                             pass
#                             #direct = round(float(leaguetable.loc[treat_r][treat_c].strip().split("\n")[0]), 2) if leaguetable[treat_r][treat_c] != "." else None
#                             #leaguetable.loc[treat_r][treat_c] = np.exp( -np.log(direct)) if leaguetable[treat_r][treat_c] != "." else  "." # TODO: might want to save direct evidence from R and update it upoon filtering, so far it is removed iif nodes are filtered
#                             # leaguetable = pd.DataFrame(np.tril(leaguetable), columns=slctd_trmnts, index=slctd_trmnts)
#                         if 'pscore2' in ranking_data.columns:
#                             effcsze2 = round(forest_data_out2[dataselectors[2]][(forest_data_out2.Treatment == treat_r) & (forest_data_out2.Reference == treat_c)].values[0], 2)
#                             ci_lower2 = round(forest_data_out2['CI_lower'][(forest_data_out2.Treatment == treat_r) & (forest_data_out2.Reference == treat_c)].values[0], 2)
#                             ci_upper2 = round(forest_data_out2['CI_upper'][(forest_data_out2.Treatment == treat_r) & (forest_data_out2.Reference == treat_c)].values[0], 2)

#                             if leaguetable_bool.loc[treat_r][treat_c]:
#                                 leaguetable.loc[treat_r][treat_c] = f'{effcsze2}\n{ci_lower2, ci_upper2}'
#                                 if toggle_cinema: robs_slct.loc[treat_r][treat_c] = comprs_conf_ut['Confidence'][(comprs_conf_ut[0] == treat_c) & (comprs_conf_ut[1] == treat_r) |
#                                                                                     (comprs_conf_ut[0] == treat_r) & (comprs_conf_ut[1] == treat_c)].values[0]
#                                 else:
#                                     robs_slct.loc[treat_r][treat_c] = robs_slct[treat_r][treat_c] if not np.isnan(robs_slct[treat_r][treat_c]) else robs_slct[treat_c][treat_r]

#                             else:
#                                 if toggle_cinema: robs_slct.loc[treat_r][treat_c] = comprs_conf_lt['Confidence'][(comprs_conf_lt[0] == treat_c) & (comprs_conf_lt[1] == treat_r) |
#                                                                                     (comprs_conf_lt[0] == treat_r) & (comprs_conf_lt[1] == treat_c)].values[0]
#                                 else:
#                                     robs_slct.loc[treat_r][treat_c] = robs_slct[treat_r][treat_c] if not np.isnan(robs_slct[treat_r][treat_c]) else robs_slct[treat_c][treat_r]
#                         else:
#                             if toggle_cinema:
#                                 robs_slct.loc[treat_r][treat_c] = comprs_conf_lt['Confidence'][
#                                     (comprs_conf_lt[0] == treat_c) & (comprs_conf_lt[1] == treat_r) |
#                                     (comprs_conf_lt[0] == treat_r) & (comprs_conf_lt[1] == treat_c)].values[0]
#                             else:
#                                 robs_slct.loc[treat_r][treat_c] = robs_slct[treat_r][treat_c] if not np.isnan(
#                                     robs_slct[treat_r][treat_c]) else robs_slct[treat_c][treat_r]

#             if 'pscore2' not in ranking_data.columns:
#                 if not toggle_cinema:
#                     robs_slct = robs_slct[leaguetable_bool.T]
#                     leaguetable = leaguetable[leaguetable_bool.T]
#                 else:
#                     robs_slct = robs_slct[leaguetable_bool.T]
#                     leaguetable = leaguetable[leaguetable_bool.T]


#             leaguetable.replace(0, np.nan) #inplace

#             tril_order = pd.DataFrame(np.tril(np.ones(leaguetable.shape)),
#                                       columns=leaguetable.columns,
#                                       index=leaguetable.columns)
#             tril_order = tril_order.loc[slctd_trmnts, slctd_trmnts]
#             filter = np.tril(tril_order == 0)
#             filter += filter.T  # inverting of rows and columns common in meta-analysis visualissation

#             robs = robs.loc[slctd_trmnts, slctd_trmnts]
#             robs_values = robs.values
#             #robs_values[filter] = robs_values.T[filter]
#             robs = pd.DataFrame(robs_values,
#                                 columns=robs.columns,
#                                 index=robs.columns)

#             robs = robs.T if 'pscore2' not in ranking_data.columns else robs

#             treatments = slctd_trmnts

#     #####   Add style colouring and legend
#     N_BINS = 3 if not toggle_cinema else 4
#     bounds = np.arange(N_BINS + 1) / N_BINS
#     leaguetable_colr = robs.copy(deep=True)
#     np.fill_diagonal(leaguetable_colr.values, np.nan)
#     leaguetable_colr = leaguetable_colr.astype(np.float64)

#     cmap = [CINEMA_g, CINEMA_y, CINEMA_r] if not toggle_cinema else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
#     legend_height = '4px'
#     legend = [html.Div(style={'display': 'inline-block', 'width': '100px'},
#                        children=[html.Div(),
#                                  html.Small('Risk of bias: ' if not toggle_cinema else 'CINeMA rating: ',
#                                             style={'color': 'black'})])]
#     legend += [html.Div(style={'display': 'inline-block', 'width': '60px'},
#                         children=[html.Div(style={'backgroundColor': cmap[n],
#                                                   'height': legend_height}), html.Small(
#                             ('Very Low' if toggle_cinema else 'Low') if n == 0 else 'High' if n == N_BINS - 1 else None,
#                             style={'paddingLeft': '2px', 'color': 'black'})])
#                for n in range(N_BINS)]

#     cmap = [CINEMA_g, CINEMA_y, CINEMA_r] if not toggle_cinema else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]

#     df_max, df_min = max(confidence_map.values()), min(confidence_map.values())
#     ranges = (df_max - df_min) * bounds + df_min
#     ranges[-1] *= 1.001
#     ranges = ranges + 1 if not toggle_cinema else ranges
#     league_table_styles = []


#     for treat_c in treatments:
#         for treat_r in treatments:
#             if treat_r!=treat_c:

#                 rob = robs.loc[treat_r, treat_c] if not store_node else robs_slct.loc[treat_r, treat_c]
#                 indxs = np.where(rob < ranges)[0] if rob == rob else [0]
#                 clr_indx = indxs[0] - 1 if len(indxs) else 0
#                 diag, empty = treat_r == treat_c, rob != rob
#                 league_table_styles.append({'if': {'filter_query': f'{{Treatment}} = {{{treat_r}}}',
#                                                 'column_id': treat_c},
#                                                 'backgroundColor': cmap[clr_indx] if not empty else CLR_BCKGRND2,
#                                                 'color': 'white' if not empty else CX2 if diag else 'black'})
#     league_table_styles.append({'if': {'column_id': 'Treatment'}, 'backgroundColor': CX1})


#     # Prepare for output
#     tips = robs

#     leaguetable = leaguetable.reset_index().rename(columns={'index': 'Treatment'})
#     leaguetable_cols = [{"name": c, "id": c} for c in leaguetable.columns]
#     leaguetable = leaguetable.to_dict('records')

#     tooltip_values = [{col['id']: {'value': f"**Average ROB:** {tip[col['id']]}",
#                                    'type': 'markdown'} if col['id'] != 'Treatment' else None
#                            for col in leaguetable_cols} for rn, (_, tip) in enumerate(tips.iterrows())]
#     if toggle_cinema:
#         tooltip_values = [{col['id']: {'value': f"**Reason for Downgrading:**{tip[col['id']]}" if not comprs_downgrade.empty and not store_node else f"**Reason for Downgrading:**",
#                                        'type': 'markdown'} if col['id'] != 'Treatment' else None
#                        for col in leaguetable_cols} for rn, (_, tip) in enumerate(comprs_downgrade.iterrows())]


#     if store_edge or store_node:
#         slctd_nods = {n['id'] for n in store_node} if store_node else set()
#         slctd_edgs = [e['source'] + e['target'] for e in store_edge] if store_edge else []
#         net_data = net_data[net_data.treat1.isin(slctd_nods) | net_data.treat2.isin(slctd_nods)
#                     | (net_data.treat1 + net_data.treat2).isin(slctd_edgs) | (net_data.treat2 + net_data.treat1).isin(slctd_edgs)]


#     data_cols = [{"name": c, "id": c} for c in net_data.columns]
#     data_output = net_data[net_data.year <= slider_value].to_dict('records')
#     league_table = build_league_table(leaguetable, leaguetable_cols, league_table_styles, tooltip_values)
#     league_table_modal = build_league_table(leaguetable, leaguetable_cols, league_table_styles, tooltip_values, modal=True)
#     _output = [data_output, data_cols] * 2 + [league_table, league_table_modal] + [legend] * 2 + [toggle_cinema, toggle_cinema_modal]

#     data_and_league_table_DATA['FULL_DATA'] = net_data.to_json( orient='split')
#     data_and_league_table_DATA['OUTPUT'] = _output

#     return  _output + _out_slider + [data_and_league_table_DATA]


# def __update_output_new(store_node, net_data, store_edge,slider_value,reset_btn, data_and_league_table_DATA,
#                         net_storage, net_data_STORAGE_TIMESTAMP,
#                   data_filename, league_table_data_STORAGE_TIMESTAMP, filename_cinema1):


#     YEARS_DEFAULT = np.array([1963, 1990, 1997, 2001, 2003, 2004, 2005, 2006, 2007, 2008, 2010,
#                               2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021])

#     reset_btn_triggered = False
#     triggered = [tr['prop_id'] for tr in dash.callback_context.triggered]
#     if 'reset_project.n_clicks' in triggered: reset_btn_triggered = True
#     # net_data = net_data[0]
#     # df = pd.read_json(net_data[0], orient='split')
#     net_data = pd.read_json(net_data[0], orient='split').round(3)

#     years = net_data.year #if (not reset_btn_triggered) else YEARS_DEFAULT
#     slider_min, slider_max = years.min(), years.max()
#     slider_marks = set_slider_marks(slider_min, slider_max, years)
#     _out_slider = [slider_min, slider_max, slider_marks]


#     triggered = [tr['prop_id'] for tr in dash.callback_context.triggered]

#     # if 'slider-year.value' in triggered:
#     #     _data = pd.read_json(data_and_league_table_DATA['FULL_DATA'], orient='split').round(3)
#     #     data_output = _data[_data.year <= slider_value].to_dict('records')
#     #     _OUTPUT0 = data_and_league_table_DATA['OUTPUT']
#     #     _output = [data_output, _OUTPUT0[1]]*2
#     #     return _output + _out_slider + [data_and_league_table_DATA]


#     # net_data['rob'] = net_data['rob'].replace('__none__', '')
#     # net_data['rob'] = net_data['rob'].replace('.', np.nan)
#     # net_data['rob'] = net_data['rob'].replace('', np.nan)


#     if store_edge or store_node:
#         slctd_nods = {n['id'] for n in store_node} if store_node else set()
#         slctd_edgs = [e['source'] + e['target'] for e in store_edge] if store_edge else []
#         net_data = net_data[net_data.treat1.isin(slctd_nods) | net_data.treat2.isin(slctd_nods)
#                     | (net_data.treat1 + net_data.treat2).isin(slctd_edgs) | (net_data.treat2 + net_data.treat1).isin(slctd_edgs)]

#     net_data2 = net_data.copy()
#     data_cols = [{"name": c, "id": c} for c in net_data2.columns]
#     data_output = net_data2.to_dict('records')
#     # data_output = net_data[net_data.year <= slider_value].to_dict('records')
#     _output = [data_output, data_cols] * 2
#     data_and_league_table_DATA['FULL_DATA'] = net_data2.to_json( orient='split')
#     data_and_league_table_DATA['OUTPUT'] = _output

#     return [data_output, data_cols] * 2 + _out_slider + [data_and_league_table_DATA]


# def __update_output_(slider_value,


# THIS FUNCTION UPDATES ALMOST EVERYTHING

# ---------- league table colours: the same soft colours as the confidence ratings of NMA-KIT ----------
LT_INK = "#1d2b3a"
LT_CELL_BG = "#ffffff"          # cells without a rating
LT_HEAD_BG = "#f6f8fa"          # header row and first column (intervention names)
LT_DIAG_BG = "#e3e8ed"          # diagonal: soft grey
LT_DIAG_INK = "#3d4f60"
_LT_HIGH = ("#dff2e7", "#1e6b45")
_LT_MODERATE = ("#fcefd4", "#8a5a00")
_LT_LOW = ("#fbe2dc", "#a3352a")
_LT_VERY_LOW = ("#c4473a", "#ffffff")  # clearly darker than low (same as NMA-KIT)


def _lt_colors(colour, cinema):
    """(background, text) for a league table cell coloured with the old palette (assets/COLORS.py):
    CINeMA: very low / low / moderate / high; risk of bias: low (green) / some concerns / high (red)."""
    if cinema:
        table = {CINEMA_r: _LT_VERY_LOW, CINEMA_y: _LT_LOW, CINEMA_lb: _LT_MODERATE, CINEMA_g: _LT_HIGH}
    else:
        table = {CINEMA_g: _LT_HIGH, CINEMA_y: _LT_MODERATE, CINEMA_r: _LT_LOW}
    return table.get(colour, (colour, "white"))


def _lt_legend(cinema):
    """Legend of the league table colours: one labelled chip per category, coloured like the cells."""
    if cinema:
        title, items = "CINeMA rating:", [("Very low", _LT_VERY_LOW), ("Low", _LT_LOW),
                                          ("Moderate", _LT_MODERATE), ("High", _LT_HIGH)]
    else:
        # same direction as CINeMA: from the worst (red, left) to the best (green, right)
        title, items = "Risk of bias:", [("High risk", _LT_LOW), ("Some concerns", _LT_MODERATE),
                                         ("Low risk", _LT_HIGH)]
    chip = {"display": "inline-block", "padding": "2px 10px", "borderRadius": "6px", "fontSize": "12.5px",
            "fontWeight": 600, "lineHeight": "1.6", "border": "1px solid rgba(29, 43, 58, 0.12)"}
    return [
        html.Span(title, style={"fontSize": "13px", "fontWeight": 700, "color": LT_INK, "marginRight": "4px"}),
        *[html.Span(label, style={**chip, "backgroundColor": bg, "color": fg}) for label, (bg, fg) in items],
        html.Span("Not rated", style={**chip, "backgroundColor": LT_CELL_BG, "color": "#5b6b7b"}),
    ]


def _lt_legend_colour(colour, cinema):
    """Colour of a legend bar: the strong (text) colour, or the background when the text is white."""
    bg, fg = _lt_colors(colour, cinema)
    return bg if fg.lower() in ("#ffffff", "white") else fg

def __update_output_new(
    slider_value,
    store_node,
    store_edge,
    net_data,
    raw_data,
    toggle_cinema,
    toggle_cinema_modal,
    league_table_data,
    cinema_net_data,
    data_and_league_table_DATA,
    forest_data,
    reset_btn,
    outcome_idx,
    net_storage,
    raw_storage,
):
    YEARS_DEFAULT = np.array(
        [
            1963,
            1990,
            1997,
            2001,
            2003,
            2004,
            2005,
            2006,
            2007,
            2008,
            2010,
            2011,
            2012,
            2013,
            2014,
            2015,
            2016,
            2017,
            2018,
            2019,
            2020,
            2021,
        ]
    )

    reset_btn_triggered = False
    try:
        triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]
        if "reset_project.n_clicks" in triggered:
            reset_btn_triggered = True
    except:
        # We're not in a callback context (e.g., testing), so skip trigger checks
        triggered = []

    # Use helper functions to extract JSON from storage dict
    net_data_json = get_net_data_json(net_data)
    raw_data_json = get_raw_data_json(raw_data)
    net_data = pd.read_json(net_data_json, orient="split").round(3)
    raw_data = pd.read_json(raw_data_json, orient="split").round(3)

    # Set up slider values based on year column if it exists and has valid values
    if "year" in net_data.columns and not net_data.year.isna().all():
        years = net_data.year.dropna()  # Exclude NaN values for slider calculation
        slider_min, slider_max = years.min(), years.max()
        slider_marks = set_slider_marks(slider_min, slider_max, years)
        slider_disabled = False
        # Show the slider container (contains slider + infoYear)
        slider_container_style = {"display": "block"}
    else:
        # Hide slider when year data is not available
        # Use valid default values to prevent NaN in SVG path rendering
        years = None
        slider_min = 2000
        slider_max = 2025
        slider_marks = {}  # Empty marks since slider is hidden
        slider_disabled = True
        slider_container_style = {"display": "none"}

    try:
        triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]
        if "rob_vs_cinema.value" in triggered:
            toggle_cinema_modal = toggle_cinema
        elif "rob_vs_cinema_modal.value" in triggered:
            toggle_cinema = toggle_cinema_modal
    except:
        # We're not in a callback context (e.g., testing), so skip trigger checks
        triggered = []

    # Only update slider value on initial load or data change, not when slider itself changes
    # This prevents resetting the user's slider position
    slider_triggered = "slider-year.value" in triggered
    # reset to the last year only on the first load or when the data change (not when e.g. the network
    # graph is redrawn after the user moved the slider, which made the slider jump back to the last year)
    data_triggered = (not triggered or "." in triggered
                      or any(t.startswith(("net_data_STORAGE", "raw_data_STORAGE")) for t in triggered))
    if slider_triggered or not data_triggered:
        # User moved the slider (or something else changed) - don't update the value output
        slider_value_out = dash.no_update
    elif years is not None:
        # Initial load or data change - set to max year from actual data
        slider_value_out = int(slider_max)
    else:
        # No year data - use default value matching slider_max
        slider_value_out = slider_max

    _out_slider = [
        slider_min,
        slider_max,
        slider_marks,
        slider_value_out,
        slider_disabled,
        slider_container_style,
    ]

    # Optimization for slider changes - DISABLED to avoid circular reference issues
    # Since we no longer cache OUTPUT (it contains Dash components), we need to regenerate
    # if "slider-year.value" in triggered:
    #     _data = pd.read_json(
    #         data_and_league_table_DATA["FULL_DATA"], orient="split"
    #     ).round(3)
    #     data_output = _data[_data.year <= slider_value].to_dict("records")
    #     _OUTPUT0 = data_and_league_table_DATA["OUTPUT"]
    #     _output = [data_output] + [_OUTPUT0[1]] + [data_output] + _OUTPUT0[3:]
    #     return _output + _out_slider + [data_and_league_table_DATA]

    # Apply cytoscape filtering BEFORE any returns
    if store_edge or store_node:
        slctd_nods = {n["id"] for n in store_node} if store_node else set()
        slctd_edgs = (
            [e["source"] + e["target"] for e in store_edge] if store_edge else []
        )
        treat1_str = net_data["treat1"].astype(str)
        treat2_str = net_data["treat2"].astype(str)
        # Filter net_data (converted data) ONLY - matching NMAstudio-app-main behavior
        net_data = net_data[
            treat1_str.isin(slctd_nods)
            | treat2_str.isin(slctd_nods)
            | (treat1_str + treat2_str).isin(slctd_edgs)
            | (treat2_str + treat1_str).isin(slctd_edgs)
        ]

        # DO NOT filter raw_data - keep it unfiltered as in NMAstudio-app-main

    # If league_table_data is None, return just the data tables without league table processing
    if league_table_data is None or data_and_league_table_DATA is None:
        # Simple return for data tables only
        data_cols = [{"name": c, "id": c} for c in net_data.columns]
        if "year" in net_data.columns and not net_data.year.isna().all():
            # Include rows where year is NaN OR year <= slider_value
            data_output = net_data[
                (net_data.year.isna()) | (net_data.year <= slider_value)
            ].to_dict("records")
        else:
            data_output = net_data.to_dict("records")
        data_raw_output = raw_data.to_dict("records")
        data_raw_cols = [{"name": c, "id": c} for c in raw_data.columns]

        # Return: data, cols, data, cols, slider_min, slider_max, slider_marks, slider_value, slider_disabled, slider_style, raw_data, raw_cols
        return (
            [data_output, data_cols]
            * 2  # For both upload-container and upload-container-expanded
            + _out_slider  # [slider_min, slider_max, slider_marks, slider_value, slider_disabled, slider_container_style]
            + [data_raw_output, data_raw_cols]  # For raw-container
        )

    # ranking_data = pd.read_json(ranking_data, orient='split')
    league_data_list = get_league_table_data_list(league_table_data)
    leaguetable = pd.read_json(league_data_list[outcome_idx], orient="split")
    confidence_map = {k: n for n, k in enumerate(["low", "medium", "high"])}
    treatments = np.unique(net_data[["treat1", "treat2"]].dropna().values.flatten())

    from tools.utils import rob_column
    net_data["rob"] = net_data[rob_column(net_data, outcome_idx)]  # this outcome's risk of bias
    # Process ROB data only if column exists and has non-NaN values
    if "rob" in net_data.columns and not net_data["rob"].isna().all():
        net_data["rob"] = net_data["rob"].replace("__none__", "")
        net_data["rob"] = net_data["rob"].replace(".", np.nan)
        net_data["rob"] = net_data["rob"].replace("", np.nan)
        # net_data['rob'] = net_data['rob'].astype(int)

        robs = (
            net_data.groupby(["treat1", "treat2"])
            .rob.mean()
            .reset_index()
            .pivot_table(index="treat2", columns="treat1", values="rob")
            .reindex(index=treatments, columns=treatments, fill_value=np.nan)
        )

        robs = robs.fillna(robs.T) if not toggle_cinema else robs
    else:
        # Create empty ROB DataFrame when no ROB data available
        robs = pd.DataFrame(np.nan, index=treatments, columns=treatments)

    robs_slct = robs  # robs + robs.T - np.diag(np.diag(robs))  if not toggle_cinema else robs ## full rob table

    comprs_downgrade = pd.DataFrame()
    comprs_conf_lt = comprs_conf_ut = None

    if toggle_cinema:
        # print(cinema_net_data)
        cinema_net_data = pd.read_json(cinema_net_data[outcome_idx], orient="split")
        # cinema_net_data2 = pd.read_json(cinema_net_data2[0], orient='split')
        confidence_map = {
            k: n for n, k in enumerate(["very low", "low", "moderate", "high"])
        }
        comparisons1 = cinema_net_data.Comparison.str.split(":", expand=True)
        confidence1 = (
            cinema_net_data["Confidence rating"].str.lower().map(confidence_map)
        )

        confidence2 = pd.Series(np.array([np.nan] * len(confidence1)), copy=False)
        comparisons2 = comparisons1
        comprs_conf_ut = comparisons2.copy()  # Upper triangle
        comparisons1.columns = [1, 0]  # To get lower triangle
        comprs_conf_lt = comparisons1  # Lower triangle
        comprs_downgrade_lt = comprs_conf_lt
        comprs_downgrade_ut = comprs_conf_ut

        if "Reason(s) for downgrading" in cinema_net_data.columns:
            downgrading1 = cinema_net_data["Reason(s) for downgrading"]
            comprs_downgrade_lt["Downgrading"] = downgrading1

            downgrading2 = pd.Series(np.array([np.nan] * len(downgrading1)), copy=False)
            comprs_downgrade_ut["Downgrading"] = downgrading2
            comprs_downgrade = pd.concat([comprs_downgrade_ut, comprs_downgrade_lt])
            comprs_downgrade = comprs_downgrade.pivot(
                index=0, columns=1, values="Downgrading"
            )
        comprs_conf_lt["Confidence"] = confidence1
        comprs_conf_ut["Confidence"] = confidence2
        comprs_conf = pd.concat([comprs_conf_ut, comprs_conf_lt])
        comprs_conf = comprs_conf.pivot_table(index=0, columns=1, values="Confidence")

        ut = np.triu(np.ones(comprs_conf.shape), 1).astype(bool)
        comprs_conf = comprs_conf.where(ut == False, np.nan)

        robs = comprs_conf

    if store_node and any("id" in nd for nd in store_node):
        slctd_trmnts = [nd["id"] for nd in store_node]
        if len(slctd_trmnts) > 0:
            forest_data = pd.read_json(forest_data[outcome_idx], orient="split")
            net_data = pd.read_json(net_storage[0], orient="split")
            # forest_data_out2 =  None
            dataselectors = []
            dataselectors += [
                forest_data.columns[1],
                net_data["outcome1_direction"].iloc[1],
            ]
            # if 'pscore2' in ranking_data.columns:
            #     dataselectors += [forest_data_out2.columns[1], net_data["outcome2_direction"].iloc[1]]

            # Filter selected treatments to only include those present in the league table
            slctd_trmnts = [t for t in slctd_trmnts if t in leaguetable.index]
            if len(slctd_trmnts) >= 2:
                # Enough treatments to show comparisons - apply filtering
                leaguetable = leaguetable.loc[slctd_trmnts, slctd_trmnts]
                robs_slct = robs.loc[slctd_trmnts, slctd_trmnts]
                leaguetable_bool = pd.DataFrame(
                    np.triu(np.ones(leaguetable.shape)).astype(bool),
                    columns=slctd_trmnts,
                    index=slctd_trmnts,
                )  # define upper and lower triangle

                ### pick correct comparison from FOREST_DATA and FOREST_DATA_OUT2
                for treat_c in slctd_trmnts:
                    for treat_r in slctd_trmnts:
                        if treat_c != treat_r:
                            if not leaguetable_bool.loc[treat_r][treat_c]:
                                effcsze = round(
                                    forest_data[dataselectors[0]][
                                        (forest_data.Treatment == treat_c)
                                        & (forest_data.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                ci_lower = round(
                                    forest_data["CI_lower"][
                                        (forest_data.Treatment == treat_c)
                                        & (forest_data.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                ci_upper = round(
                                    forest_data["CI_upper"][
                                        (forest_data.Treatment == treat_c)
                                        & (forest_data.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                leaguetable.loc[treat_r][treat_c] = (
                                    f"{effcsze}\n{ci_lower, ci_upper}"
                                )
                            else:
                                pass

                            if toggle_cinema:
                                robs_slct.loc[treat_r][treat_c] = comprs_conf_lt[
                                    "Confidence"
                                ][
                                    (comprs_conf_lt[0] == treat_c)
                                    & (comprs_conf_lt[1] == treat_r)
                                    | (comprs_conf_lt[0] == treat_r)
                                    & (comprs_conf_lt[1] == treat_c)
                                ].values[0]
                            else:
                                robs_slct.loc[treat_r][treat_c] = (
                                    robs_slct[treat_r][treat_c]
                                    if not np.isnan(robs_slct[treat_r][treat_c])
                                    else robs_slct[treat_c][treat_r]
                                )

                if not toggle_cinema:
                    robs_slct = robs_slct[leaguetable_bool.T]
                    leaguetable = leaguetable[leaguetable_bool.T]
                else:
                    robs_slct = robs_slct[leaguetable_bool.T]
                    leaguetable = leaguetable[leaguetable_bool.T]

                leaguetable.replace(0, np.nan)  # inplace

                tril_order = pd.DataFrame(
                    np.tril(np.ones(leaguetable.shape)),
                    columns=leaguetable.columns,
                    index=leaguetable.columns,
                )
                tril_order = tril_order.loc[slctd_trmnts, slctd_trmnts]
                filter = np.tril(tril_order == 0)
                filter += filter.T  # inverting of rows and columns common in meta-analysis visualissation

                robs = robs.loc[slctd_trmnts, slctd_trmnts]
                robs_values = robs.values
                # robs_values[filter] = robs_values.T[filter]
                robs = pd.DataFrame(
                    robs_values, columns=robs.columns, index=robs.columns
                )

                treatments = slctd_trmnts
            # else: Not enough selected treatments in league table - skip filtering, use default table

    #####   Add style colouring and legend
    N_BINS = 3 if not toggle_cinema else 4
    bounds = np.arange(N_BINS + 1) / N_BINS

    # Ensure robs contains only numeric values to prevent recursion in comparisons
    robs = robs.apply(pd.to_numeric, errors="coerce")

    leaguetable_colr = robs.copy(deep=True)
    np.fill_diagonal(leaguetable_colr.values, np.nan)
    leaguetable_colr = leaguetable_colr.astype(np.float64)

    cmap = (
        [CINEMA_g, CINEMA_y, CINEMA_r]
        if not toggle_cinema
        else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
    )
    legend = _lt_legend(toggle_cinema)  # labelled colour chips, one per category

    cmap = (
        [CINEMA_g, CINEMA_y, CINEMA_r]
        if not toggle_cinema
        else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
    )

    df_max, df_min = max(confidence_map.values()), min(confidence_map.values())
    ranges = (df_max - df_min) * bounds + df_min
    ranges[-1] *= 1.001
    ranges = ranges + 1 if not toggle_cinema else ranges
    league_table_styles = []

    for treat_c in treatments:
        for treat_r in treatments:
            if treat_r != treat_c:
                try:
                    rob_val = (
                        robs.loc[treat_r, treat_c]
                        if not store_node
                        else robs_slct.loc[treat_r, treat_c]
                    )
                    # Ensure rob is a scalar numeric value to prevent recursion
                    # Handle case where loc returns Series/DataFrame instead of scalar
                    if isinstance(rob_val, (pd.Series, pd.DataFrame)):
                        rob_val = rob_val.iloc[0] if len(rob_val) > 0 else np.nan
                    rob = float(rob_val) if pd.notna(rob_val) else np.nan
                except (KeyError, TypeError, ValueError, IndexError):
                    rob = np.nan
                indxs = np.where(rob < ranges)[0] if rob == rob else [0]
                clr_indx = indxs[0] - 1 if len(indxs) else 0
                diag, empty = treat_r == treat_c, rob != rob
                league_table_styles.append(
                    {
                        "if": {
                            "filter_query": f"{{Treatment}} = {{{treat_r}}}",
                            "column_id": treat_c,
                        },
                        # same soft colours as the confidence ratings of NMA-KIT (_lt_colors)
                        "backgroundColor": _lt_colors(cmap[clr_indx], toggle_cinema)[0] if not empty else LT_CELL_BG,
                        "color": _lt_colors(cmap[clr_indx], toggle_cinema)[1] if not empty else LT_INK,
                        "fontWeight": 600 if not empty else 400,
                    }
                )
    league_table_styles.append(
        {"if": {"column_id": "Treatment"}, "backgroundColor": LT_HEAD_BG, "color": LT_INK, "fontWeight": 700}
    )
    # the diagonal (intervention names): its own colour
    league_table_styles += [
        {"if": {"filter_query": f"{{Treatment}} = {{{t}}}", "column_id": t},
         "backgroundColor": LT_DIAG_BG, "color": LT_DIAG_INK, "fontWeight": 700}
        for t in treatments
    ]
    # cells without an estimate: no colour
    league_table_styles += [
        {"if": {"filter_query": f"{{{t}}} is blank", "column_id": t}, "backgroundColor": LT_CELL_BG}
        for t in treatments
    ]

    # Prepare for output
    tips = robs

    leaguetable = leaguetable.reset_index().rename(columns={"index": "Treatment"})
    # no dots for missing values: empty cells
    leaguetable = leaguetable.replace(to_replace=r"^\s*\.\s*$", value="", regex=True)
    leaguetable_cols = [{"name": c, "id": c} for c in leaguetable.columns]
    leaguetable = leaguetable.to_dict("records")

    tooltip_values = [
        {
            col["id"]: {
                "value": f"**Average ROB:** {tip[col['id']]:.1f}"
                if pd.notna(tip[col["id"]])
                else "**Average ROB:** N/A",
                "type": "markdown",
            }
            if col["id"] != "Treatment"
            else None
            for col in leaguetable_cols
        }
        for rn, (_, tip) in enumerate(tips.iterrows())
    ]
    if toggle_cinema:
        # pop-up of each rated cell: comparison, confidence rating and reasons for downgrading
        tooltip_values = _downgrading_tooltips(leaguetable, leaguetable_cols, comprs_downgrade, comprs_conf)

    data_cols = [{"name": c, "id": c} for c in net_data.columns]
    # Include rows where year is NaN OR year <= slider_value
    if "year" in net_data.columns and not net_data.year.isna().all():
        data_output = net_data[
            (net_data.year.isna()) | (net_data.year <= slider_value)
        ].to_dict("records")
    else:
        data_output = net_data.to_dict("records")
    league_table = build_league_table(
        leaguetable, leaguetable_cols, league_table_styles, tooltip_values
    )
    league_table_modal = build_league_table(
        leaguetable, leaguetable_cols, league_table_styles, tooltip_values, modal=True
    )
    _output = (
        [data_output, data_cols] * 2
        + [league_table, league_table_modal]
        + [legend] * 2
        + [toggle_cinema, toggle_cinema_modal]
    )

    # Create a fresh dict with only serializable data to avoid circular references
    # DO NOT reuse the incoming data_and_league_table_DATA as it may contain problematic refs
    fresh_data_dict = {"FULL_DATA": net_data.to_json(orient="split")}

    data_raw_output = raw_data.to_dict("records")
    data_raw_cols = [{"name": c, "id": c} for c in raw_data.columns]

    return (
        _output
        + _out_slider
        + [fresh_data_dict]  # Return fresh dict instead of reusing input
        + [data_raw_output, data_raw_cols]
    )


# ---------- league tables with CINeMA ratings: the pop-up of a cell (reasons for downgrading) ----------
_CONF_LABELS = {0: "Very low", 1: "Low", 2: "Moderate", 3: "High"}


def _reasons_list(value):
    """Reasons for downgrading as written in the CINeMA report (e.g. '["Imprecision","Heterogeneity"]')."""
    import ast, json
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    text = str(value).strip()
    if text in ("", "nan", "None"):
        return None
    for parse in (json.loads, ast.literal_eval):
        try:
            v = parse(text)
            if isinstance(v, (list, tuple)):
                return [str(x).strip() for x in v if str(x).strip()]
        except (ValueError, SyntaxError, TypeError):
            pass
    return [p.strip(" '\"") for p in text.strip("[]").split(",") if p.strip(" '\"")]


def _downgrading_tooltips(table_rows, table_cols, downgrade, confidence):
    """One pop-up per rated cell, looked up by the cell's own row and column intervention (not by position):
    the comparison, its confidence rating and the reasons for downgrading as a list. Cells without a
    CINeMA rating get no pop-up."""
    def at(m, r, c):
        try:
            return m.loc[r, c]
        except (KeyError, AttributeError, TypeError):
            return None

    tips = []
    for row in table_rows:
        r = row.get("Treatment")
        out = {}
        for col in table_cols:
            c = col["id"]
            if c == "Treatment" or c == r:
                out[c] = None
                continue
            conf = at(confidence, r, c)
            if conf is None or pd.isna(conf):
                out[c] = None
                continue
            reasons = _reasons_list(at(downgrade, r, c))
            lines = [f"**{r} vs {c}**", "", f"Confidence rating: **{_CONF_LABELS.get(int(conf), '')}**", ""]
            if reasons:
                lines += ["Downgraded for:", ""] + [f"- {x}" for x in reasons]
            elif reasons is not None:
                lines.append("No downgrading")
            out[c] = {"value": "\n".join(lines), "type": "markdown"}
        tips.append(out)
    return tips


def build_league_table(
    data, columns, style_data_conditional, tooltip_values, modal=False
):
    return dash_table.DataTable(
        style_cell={
            "backgroundColor": LT_CELL_BG,
            "color": LT_INK,
            "border": "1px solid #5d6d95",
            "fontFamily": "sans-serif",
            "fontSize": 11,
            "minWidth": "55px",
            "textAlign": "center",
            "whiteSpace": "pre-line",  # 'inherit', nowrap
            "textOverflow": "string",
        },  # 'ellipsis'
        fixed_rows={"headers": True, "data": 0},
        data=data,
        columns=columns,
        # export_format="csv", #xlsx
        # state='active',
        tooltip_data=tooltip_values,
        tooltip_delay=200,
        tooltip_duration=None,
        style_data_conditional=style_data_conditional,
        # fixed_rows={'headers': True, 'data': 0},    # DOES NOT WORK / LEADS TO BUG
        # fixed_columns={'headers': True, 'data': 1}, # DOES NOT WORK / LEADS TO BUG
        style_header={"backgroundColor": LT_HEAD_BG, "color": LT_INK, "border": "1px solid #dfe6ec"},
        style_header_conditional=[
            {"if": {"column_id": "Treatment", "header_index": 0}, "fontWeight": "bold"}
        ],
        style_table={
            "overflow": "auto",
            "width": "100%",
            #  'max-height': 'calc(50vh)',
            #  'max-width': 'calc(52vw)'
        }
        if not modal
        else {
            "overflowX": "scroll",
            "overflowY": "scroll",
            "height": "99%",
            "minWidth": "100%",
            "max-height": "calc(85vh)",
            "width": "99%",
            "marginTop": "10px",
            "padding": "5px 5px 5px 5px",
        },
        css=[
            {
                "selector": ".dash-cell div.dash-cell-value",  # "table",
                "rule": "width: 100%; ",
            },
            {"selector": "tr:hover", "rule": "background-color: rgba(0, 0, 0, 0);"},
            {
                "selector": "td:hover",
                "rule": "background-color: rgba(0, 116, 217, 0.3) !important;",
            },
        ],
    )


def __update_output_bothout(
    store_node,
    store_edge,
    toggle_cinema,
    league_table_data,
    cinema_net_data,
    forest_data,
    reset_btn,
    net_storage,
):
    # Guard: Check if required data is available
    if not net_storage or not league_table_data:
        return [], [], toggle_cinema if toggle_cinema is not None else False

    # Handle net_storage structure (can be dict with 'data' key or list)
    if isinstance(net_storage, dict) and "data" in net_storage:
        net_storage_data = net_storage["data"]
    elif isinstance(net_storage, list) and len(net_storage) > 0:
        net_storage_data = net_storage[0]
    else:
        return [], [], toggle_cinema if toggle_cinema is not None else False

    # Read outcome indices from league_table_data["compared_outcomes"]["indices"]
    outcome_idx1 = 0
    outcome_idx2 = 1
    if isinstance(league_table_data, dict):
        compared = league_table_data.get("compared_outcomes", {})
        indices = compared.get("indices", []) if isinstance(compared, dict) else []
        if len(indices) >= 2:
            outcome_idx1 = indices[0]
            outcome_idx2 = indices[1]
        elif len(indices) == 1:
            outcome_idx1 = indices[0]

    # Guard: need a valid combined league table to render
    if not isinstance(league_table_data, dict):
        return [], [], toggle_cinema if toggle_cinema is not None else False
    compared_check = league_table_data.get("compared_outcomes", {})
    if not isinstance(compared_check, dict) or not compared_check.get("league_table"):
        return [], [], toggle_cinema if toggle_cinema is not None else False

    reset_btn_triggered = False
    triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]
    if "reset_project.n_clicks" in triggered:
        reset_btn_triggered = True

    net_data = pd.read_json(net_storage_data, orient="split").round(3)

    try:
        triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]
        if "rob_vs_cinema.value" in triggered:
            toggle_cinema_modal = toggle_cinema
        elif "rob_vs_cinema_modal.value" in triggered:
            toggle_cinema = toggle_cinema_modal
        else:
            # If no relevant trigger, keep toggle_cinema as is
            toggle_cinema_modal = toggle_cinema
    except:
        # We're not in a callback context (e.g., testing), so skip trigger checks
        triggered = []
        toggle_cinema_modal = toggle_cinema

    league_both_json = get_league_table_both(league_table_data)
    leaguetable = pd.read_json(league_both_json, orient="split")
    confidence_map = {k: n for n, k in enumerate(["low", "medium", "high"])}
    treatments = np.unique(net_data[["treat1", "treat2"]].dropna().values.flatten())

    # Process ROB data only if column exists and has non-NaN values
    if "rob" in net_data.columns and not net_data["rob"].isna().all():
        net_data["rob"] = net_data["rob"].replace("__none__", "")
        net_data["rob"] = net_data["rob"].replace(".", np.nan)
        net_data["rob"] = net_data["rob"].replace("", np.nan)
        # net_data['rob'] = net_data['rob'].astype(int)

        robs = (
            net_data.groupby(["treat1", "treat2"])
            .rob.mean()
            .reset_index()
            .pivot_table(index="treat2", columns="treat1", values="rob")
            .reindex(index=treatments, columns=treatments, fill_value=np.nan)
        )

        robs = robs.fillna(robs.T) if not toggle_cinema else robs
    else:
        # Create empty ROB DataFrame when no ROB data available
        robs = pd.DataFrame(np.nan, index=treatments, columns=treatments)

    # each outcome's own risk of bias (given in Setup): outcome 1 in the lower triangle, outcome 2 in the upper
    from tools.utils import rob_column
    col1, col2 = rob_column(net_data, outcome_idx1), rob_column(net_data, outcome_idx2)
    if not toggle_cinema and (col1 != "rob" or col2 != "rob"):
        def _rob_mean(col):
            d = net_data[["treat1", "treat2", col]].copy()
            d[col] = pd.to_numeric(d[col], errors="coerce")
            m = d.groupby(["treat1", "treat2"])[col].mean().reset_index()
            mat = m.pivot_table(index="treat2", columns="treat1", values=col).reindex(
                index=treatments, columns=treatments)
            return mat.fillna(mat.T)
        r1, r2 = _rob_mean(col1), _rob_mean(col2)
        order = [t for t in leaguetable.index if t in treatments] or list(treatments)
        pos = {t: k for k, t in enumerate(order)}
        robs = pd.DataFrame(np.nan, index=treatments, columns=treatments)
        for a in treatments:
            for b in treatments:
                if a != b and a in pos and b in pos:
                    robs.loc[a, b] = r1.loc[a, b] if pos[a] > pos[b] else r2.loc[a, b]

    robs_slct = robs  # robs + robs.T - np.diag(np.diag(robs))  if not toggle_cinema else robs ## full rob table

    comprs_downgrade = pd.DataFrame()
    comprs_conf_lt = comprs_conf_ut = None

    if toggle_cinema:
        # Use outcome_idx1 and outcome_idx2 to index into the shared cinema_net_data storage
        if (
            not cinema_net_data
            or not isinstance(cinema_net_data, list)
            or len(cinema_net_data) <= max(outcome_idx1, outcome_idx2)
            or cinema_net_data[outcome_idx1] is None
            or cinema_net_data[outcome_idx2] is None
        ):
            # Not enough cinema data for both outcomes – fall back to ROB mode
            toggle_cinema = False
        else:
            cinema_net_data1 = pd.read_json(cinema_net_data[outcome_idx1], orient="split")
            cinema_net_data2 = pd.read_json(cinema_net_data[outcome_idx2], orient="split")
            confidence_map = {
                k: n for n, k in enumerate(["very low", "low", "moderate", "high"])
            }
            # each rating in its outcome's triangle: outcome 1 in the lower triangle (row after column in
            # the table's order), outcome 2 in the upper triangle; the order of the two interventions in the
            # CINeMA file ("A:B") does not matter
            order = [str(t) for t in leaguetable.index]
            pos = {t: i for i, t in enumerate(order)}
            conf_m = pd.DataFrame(np.nan, index=order, columns=order)
            down_m = pd.DataFrame(np.nan, index=order, columns=order, dtype=object)

            def place(cdata, lower):
                for _, r in cdata.iterrows():
                    parts = str(r.get("Comparison", "")).split(":")
                    if len(parts) != 2:
                        continue
                    a, b = parts[0].strip(), parts[1].strip()
                    if a not in pos or b not in pos or a == b:
                        continue
                    late, early = (a, b) if pos[a] > pos[b] else (b, a)
                    row, col = (late, early) if lower else (early, late)
                    conf_m.loc[row, col] = confidence_map.get(str(r.get("Confidence rating", "")).strip().lower(), np.nan)
                    if "Reason(s) for downgrading" in cdata.columns:
                        down_m.loc[row, col] = r.get("Reason(s) for downgrading")

            place(cinema_net_data1, True)
            place(cinema_net_data2, False)
            comprs_conf = conf_m
            comprs_downgrade = down_m
            robs = comprs_conf

    # Filter according to cytoscape selection

    if store_node and any("id" in nd for nd in store_node):
        slctd_trmnts = [nd["id"] for nd in store_node]
        if len(slctd_trmnts) > 0:
            forest_data1 = pd.read_json(forest_data[outcome_idx1], orient="split")
            net_data = pd.read_json(net_storage_data, orient="split")
            forest_data_out2 = pd.read_json(forest_data[outcome_idx2], orient="split")
            dataselectors = []
            dataselectors += [
                forest_data1.columns[1],
                net_data["outcome1_direction"].iloc[1],
            ]
            dataselectors += [
                forest_data_out2.columns[1],
                net_data["outcome2_direction"].iloc[1],
            ]

            # Filter selected treatments to only include those present in the league table
            # (league table for "both" outcomes may have fewer treatments than the network)
            slctd_trmnts = [t for t in slctd_trmnts if t in leaguetable.index]
            if len(slctd_trmnts) >= 2:
                # Enough treatments to show comparisons - apply filtering
                leaguetable = leaguetable.loc[slctd_trmnts, slctd_trmnts]
                robs_slct = robs.loc[slctd_trmnts, slctd_trmnts]
                leaguetable_bool = pd.DataFrame(
                    np.triu(np.ones(leaguetable.shape)).astype(bool),
                    columns=slctd_trmnts,
                    index=slctd_trmnts,
                )  # define upper and lower triangle

                ### pick correct comparison from FOREST_DATA and FOREST_DATA_OUT2
                for treat_c in slctd_trmnts:
                    for treat_r in slctd_trmnts:
                        if treat_c != treat_r:
                            if not leaguetable_bool.loc[treat_r][treat_c]:
                                effcsze = round(
                                    forest_data1[dataselectors[0]][
                                        (forest_data1.Treatment == treat_c)
                                        & (forest_data1.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                ci_lower = round(
                                    forest_data1["CI_lower"][
                                        (forest_data1.Treatment == treat_c)
                                        & (forest_data1.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                ci_upper = round(
                                    forest_data1["CI_upper"][
                                        (forest_data1.Treatment == treat_c)
                                        & (forest_data1.Reference == treat_r)
                                    ].values[0],
                                    2,
                                )
                                leaguetable.loc[treat_r][treat_c] = (
                                    f"{effcsze}\n{ci_lower, ci_upper}"
                                )
                            else:
                                pass

                            effcsze2 = round(
                                forest_data_out2[dataselectors[2]][
                                    (forest_data_out2.Treatment == treat_r)
                                    & (forest_data_out2.Reference == treat_c)
                                ].values[0],
                                2,
                            )
                            ci_lower2 = round(
                                forest_data_out2["CI_lower"][
                                    (forest_data_out2.Treatment == treat_r)
                                    & (forest_data_out2.Reference == treat_c)
                                ].values[0],
                                2,
                            )
                            ci_upper2 = round(
                                forest_data_out2["CI_upper"][
                                    (forest_data_out2.Treatment == treat_r)
                                    & (forest_data_out2.Reference == treat_c)
                                ].values[0],
                                2,
                            )

                            if leaguetable_bool.loc[treat_r][treat_c]:
                                leaguetable.loc[treat_r][treat_c] = (
                                    f"{effcsze2}\n{ci_lower2, ci_upper2}"
                                )
                                if toggle_cinema:
                                    robs_slct.loc[treat_r][treat_c] = comprs_conf_ut[
                                        "Confidence"
                                    ][
                                        (comprs_conf_ut[0] == treat_c)
                                        & (comprs_conf_ut[1] == treat_r)
                                        | (comprs_conf_ut[0] == treat_r)
                                        & (comprs_conf_ut[1] == treat_c)
                                    ].values[0]
                                else:
                                    robs_slct.loc[treat_r][treat_c] = (
                                        robs_slct[treat_r][treat_c]
                                        if not np.isnan(robs_slct[treat_r][treat_c])
                                        else robs_slct[treat_c][treat_r]
                                    )

                            else:
                                if toggle_cinema:
                                    robs_slct.loc[treat_r][treat_c] = comprs_conf_lt[
                                        "Confidence"
                                    ][
                                        (comprs_conf_lt[0] == treat_c)
                                        & (comprs_conf_lt[1] == treat_r)
                                        | (comprs_conf_lt[0] == treat_r)
                                        & (comprs_conf_lt[1] == treat_c)
                                    ].values[0]
                                else:
                                    robs_slct.loc[treat_r][treat_c] = (
                                        robs_slct[treat_r][treat_c]
                                        if not np.isnan(robs_slct[treat_r][treat_c])
                                        else robs_slct[treat_c][treat_r]
                                    )

                leaguetable.replace(0, np.nan)  # inplace

                tril_order = pd.DataFrame(
                    np.tril(np.ones(leaguetable.shape)),
                    columns=leaguetable.columns,
                    index=leaguetable.columns,
                )
                tril_order = tril_order.loc[slctd_trmnts, slctd_trmnts]
                filter = np.tril(tril_order == 0)
                filter += filter.T  # inverting of rows and columns common in meta-analysis visualissation

                robs = robs.loc[slctd_trmnts, slctd_trmnts]
                robs_values = robs.values
                # robs_values[filter] = robs_values.T[filter]
                robs = pd.DataFrame(
                    robs_values, columns=robs.columns, index=robs.columns
                )

                treatments = slctd_trmnts
            # else: Not enough selected treatments in league table - skip filtering, use default table

    #####   Add style colouring and legend
    N_BINS = 3 if not toggle_cinema else 4

    # Ensure robs contains only numeric values to prevent recursion in comparisons
    robs = robs.apply(pd.to_numeric, errors="coerce")

    bounds = np.arange(N_BINS + 1) / N_BINS
    leaguetable_colr = robs.copy(deep=True)
    np.fill_diagonal(leaguetable_colr.values, np.nan)
    leaguetable_colr = leaguetable_colr.astype(np.float64)

    cmap = (
        [CINEMA_g, CINEMA_y, CINEMA_r]
        if not toggle_cinema
        else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
    )
    legend = _lt_legend(toggle_cinema)  # labelled colour chips, one per category

    cmap = (
        [CINEMA_g, CINEMA_y, CINEMA_r]
        if not toggle_cinema
        else [CINEMA_r, CINEMA_y, CINEMA_lb, CINEMA_g]
    )

    df_max, df_min = max(confidence_map.values()), min(confidence_map.values())
    ranges = (df_max - df_min) * bounds + df_min
    ranges[-1] *= 1.001
    ranges = ranges + 1 if not toggle_cinema else ranges
    league_table_styles = []

    for treat_c in treatments:
        for treat_r in treatments:
            if treat_r != treat_c:
                try:
                    rob = (
                        robs.loc[treat_r, treat_c]
                        if not store_node
                        else robs_slct.loc[treat_r, treat_c]
                    )  # Try to access the value in `robs`
                    # Ensure rob is a scalar numeric value to prevent recursion
                    rob = float(rob) if pd.notna(rob) else np.nan
                except (
                    KeyError,
                    TypeError,
                    ValueError,
                ):  # Handle errors if the value is not found or cannot be converted
                    rob = np.nan
                # rob = robs.loc[treat_r, treat_c] if not store_node else robs_slct.loc[treat_r, treat_c]
                indxs = np.where(rob < ranges)[0] if rob == rob else [0]
                clr_indx = indxs[0] - 1 if len(indxs) else 0
                diag, empty = treat_r == treat_c, rob != rob
                league_table_styles.append(
                    {
                        "if": {
                            "filter_query": f"{{Treatment}} = {{{treat_r}}}",
                            "column_id": treat_c,
                        },
                        # same soft colours as the confidence ratings of NMA-KIT (_lt_colors)
                        "backgroundColor": _lt_colors(cmap[clr_indx], toggle_cinema)[0] if not empty else LT_CELL_BG,
                        "color": _lt_colors(cmap[clr_indx], toggle_cinema)[1] if not empty else LT_INK,
                        "fontWeight": 600 if not empty else 400,
                    }
                )

    league_table_styles.append(
        {"if": {"column_id": "Treatment"}, "backgroundColor": LT_HEAD_BG, "color": LT_INK, "fontWeight": 700}
    )
    # the diagonal (intervention names): its own colour
    league_table_styles += [
        {"if": {"filter_query": f"{{Treatment}} = {{{t}}}", "column_id": t},
         "backgroundColor": LT_DIAG_BG, "color": LT_DIAG_INK, "fontWeight": 700}
        for t in treatments
    ]
    # cells without an estimate: no colour
    league_table_styles += [
        {"if": {"filter_query": f"{{{t}}} is blank", "column_id": t}, "backgroundColor": LT_CELL_BG}
        for t in treatments
    ]

    # Prepare for output
    tips = robs

    leaguetable = leaguetable.reset_index().rename(columns={"index": "Treatment"})
    # no dots for missing values: empty cells
    leaguetable = leaguetable.replace(to_replace=r"^\s*\.\s*$", value="", regex=True)
    leaguetable_cols = [{"name": c, "id": c} for c in leaguetable.columns]
    leaguetable = leaguetable.to_dict("records")

    # tooltip_values = [{col['id']: {'value': f"**Average ROB:** {tip[col['id']]}",
    #                                'type': 'markdown'} if col['id'] != 'Treatment' else None
    #                        for col in leaguetable_cols} for rn, (_, tip) in enumerate(tips.iterrows())]

    # Initialize an empty list to store tooltips
    # Iterate through the rows of the DataFrame `tips`
    tooltip_values = []
    for rn, (_, tip) in enumerate(tips.iterrows()):
        row_tooltips = {}  # Store tooltip values for the current row

        # Iterate through the columns in `leaguetable_cols`
        for col in leaguetable_cols:
            if (
                col["id"] == "Treatment"
            ):  # Special case: no tooltip for 'Treatment' column
                row_tooltips[col["id"]] = None
            else:
                try:
                    rob_v = tip[col["id"]]  # Try to access the value in the column
                except KeyError:  # Handle missing column gracefully
                    rob_v = None

                # Add a tooltip value for this column
                if rob_v is not None and pd.notna(rob_v):  # If value exists
                    row_tooltips[col["id"]] = {
                        "value": f"**Average ROB:** {rob_v:.1f}",
                        "type": "markdown",
                    }
                else:  # If value is missing or causes an error
                    row_tooltips[col["id"]] = {
                        "value": "**Average ROB:** N/A",
                        "type": "markdown",
                    }

        # Append the tooltips for this row to the list
        tooltip_values.append(row_tooltips)

    if toggle_cinema:
        tooltip_values = []
        # tooltip_values = [{col['id']: {'value': f"**Reason for Downgrading:**{tip[col['id']]}" if not comprs_downgrade.empty and not store_node else f"**Reason for Downgrading:**",
        #                                'type': 'markdown'} if col['id'] != 'Treatment' else None
        #                for col in leaguetable_cols} for rn, (_, tip) in enumerate(comprs_downgrade.iterrows())]

        # pop-up of each rated cell (outcome 1: lower triangle, outcome 2: upper triangle)
        tooltip_values = _downgrading_tooltips(leaguetable, leaguetable_cols, comprs_downgrade, comprs_conf)

    if store_edge or store_node:
        slctd_nods = {n["id"] for n in store_node} if store_node else set()
        slctd_edgs = (
            [e["source"] + e["target"] for e in store_edge] if store_edge else []
        )
        treat1_str = net_data["treat1"].astype(str)
        treat2_str = net_data["treat2"].astype(str)
        net_data = net_data[
            treat1_str.isin(slctd_nods)
            | treat2_str.isin(slctd_nods)
            | (treat1_str + treat2_str).isin(slctd_edgs)
            | (treat2_str + treat1_str).isin(slctd_edgs)
        ]

    league_table = build_league_table(
        leaguetable, leaguetable_cols, league_table_styles, tooltip_values
    )
    # _output =  [league_table] + [legend] + [toggle_cinema]

    return league_table, legend, toggle_cinema

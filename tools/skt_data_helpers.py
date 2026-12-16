"""
SKT (Knowledge Translation) Data Helpers

Functions to derive SKT page data from STORAGE components.
This replaces the hardcoded CSV file loading with dynamic data from the user's project.
"""

from tools.effect_measures import is_ratio

# the measures with absolute risks (risk per 1000 with the comparator and the intervention): binary outcomes, and HR
ABSOLUTE_RISK_MEASURES = ("RR", "OR", "HR", "RD")
import pandas as pd
import numpy as np
from io import StringIO
from tools.utils import get_net_data_json, get_league_table_data_list



# def Generate_kt_standad_data(forest_data_STORAGE, num_outcomes, effect_sizes, cinema_data):
#     if not forest_data_STORAGE:
#         return pd.DataFrame()
    
#     def to_df(item):
#         if isinstance(item, pd.DataFrame):
#             return item.copy()
#         if isinstance(item, str):
#             for orient in ("split", None):
#                 try:
#                     return pd.read_json(StringIO(item), orient=orient) if orient else pd.read_json(item)
#                 except Exception:
#                     pass
#         return None

#     dfs = []

#     for i in range(min(num_outcomes, len(forest_data_STORAGE))):
#         df = to_df(forest_data_STORAGE[i])
#         if df is None or not {"Treatment", "Reference"}.issubset(df.columns):
#             continue
#         effect_s = effect_sizes[i]
#         suf = f"_out{i+1}"
#         col_map = {
#             f"{effect_s}": f"{effect_s}{suf}",
#             "CI_lower": f"CI_lower{suf}",
#             "CI_upper": f"CI_upper{suf}",
#         }

#         keep = ["Treatment", "Reference"] + [c for c in col_map if c in df.columns]
        
#         dfs.append(df[keep].rename(columns=col_map))
    
   

#     if not dfs:
#         return pd.DataFrame()

#     merged = dfs[0]
#     for df in dfs[1:]:
#         merged = merged.merge(df, on=["Treatment", "Reference"], how="outer")

#     # remove duplicate unordered pairs + self comparisons
#     merged["_k"] = merged.apply(
#         lambda r: "::".join(sorted(map(str, [r["Treatment"], r["Reference"]]))),
#         axis=1,
#     )

#     merged = (
#         merged[merged["Treatment"] != merged["Reference"]]
#         .sort_values(["_k"])
#         .drop_duplicates("_k")
#         .drop(columns="_k")
#         .reset_index(drop=True)
#     )

#     # build display labels
#     for i in range(1, int(num_outcomes or 1) + 1):
#         effect_s = effect_sizes[i-1]
#         rr, lo, hi = f"{effect_s}_out{i}", f"CI_lower_out{i}", f"CI_upper_out{i}"
#         lbl = f"{rr}_label"

#         if rr not in merged.columns:
#             continue

#         def fmt(r):
#             try:
#                 if pd.notna(r[rr]) and pd.notna(r.get(lo)) and pd.notna(r.get(hi)):
#                     return f"{float(r[rr]):.2f} \n({float(r[lo]):.2f}, {float(r[hi]):.2f})"
#                 if pd.notna(r[rr]):
#                     return f"{float(r[rr]):.2f}"
#             except Exception:
#                 pass
#             return ""

#         merged[lbl] = merged.apply(fmt, axis=1)

#     return merged

def Generate_kt_standad_data(forest_data_STORAGE, num_outcomes, effect_sizes, cinema_data_STORAGE):
    if not forest_data_STORAGE:
        return pd.DataFrame()

    def to_df(item):
        if isinstance(item, pd.DataFrame):
            return item.copy()
        if isinstance(item, str) and item.strip():
            for orient in ("split", None):
                try:
                    return pd.read_json(StringIO(item), orient=orient) if orient else pd.read_json(item)
                except Exception:
                    pass
        return None

    dfs = []

    cinema_cols = {
        "Certainty": "Confidence rating",
        "within_study": "Within-study bias",
        "reporting": "Reporting bias",
        "indirectness": "Indirectness",
        "imprecision": "Imprecision",
        "heterogeneity": "Heterogeneity",
        "incoherence": "Incoherence",
    }

    for i in range(num_outcomes):
        if i >= len(forest_data_STORAGE):
            continue
        df = to_df(forest_data_STORAGE[i])
        if df is None or not {"Treatment", "Reference"}.issubset(df.columns):
            continue

        effect_s = effect_sizes[i] if i < len(effect_sizes) else f"Effect{i+1}"
        suf = f"_out{i+1}"

        col_map = {
            effect_s: f"{effect_s}{suf}",
            "CI_lower": f"CI_lower{suf}",
            "CI_upper": f"CI_upper{suf}",
        }

        keep = ["Treatment", "Reference"] + [c for c in col_map if c in df.columns]
        out = df[keep].rename(columns=col_map)

        # ---------- CINEMA ----------
        for k in cinema_cols:
            out[f"{k}{suf}"] = ""

        # (no CINeMA report uploaded: None)
        if cinema_data_STORAGE and i < len(cinema_data_STORAGE):
            cdf = to_df(cinema_data_STORAGE[i])
            if cdf is not None and "Comparison" in cdf.columns:
                lookup = {}
                for _, r in cdf.iterrows():
                    try:
                        t, r2 = r["Comparison"].split(":")
                        lookup[(t, r2)] = r
                    except Exception:
                        pass

                def fill(row, key):
                    r = lookup.get((row["Treatment"], row["Reference"]),
                                   lookup.get((row["Reference"], row["Treatment"])))
                    return r.get(cinema_cols[key], "") if r is not None else ""

                for k in cinema_cols:
                    out[f"{k}{suf}"] = out.apply(lambda r: fill(r, k), axis=1)

        dfs.append(out)

    if not dfs:
        return pd.DataFrame()

    merged = dfs[0]
    for df in dfs[1:]:
        merged = merged.merge(df, on=["Treatment", "Reference"], how="outer")

    # remove duplicate unordered pairs + self comparisons
    merged["_k"] = merged.apply(
        lambda r: "::".join(sorted(map(str, [r["Treatment"], r["Reference"]]))),
        axis=1,
    )

    merged = (
        merged[merged["Treatment"] != merged["Reference"]]
        .sort_values("_k")
        .drop_duplicates("_k")
        .drop(columns="_k")
        .reset_index(drop=True)
    )

    # ---------- EFFECT LABELS ----------
    for i in range(1, num_outcomes + 1):
        effect_s = effect_sizes[i - 1] if i - 1 < len(effect_sizes) else f"Effect{i}"
        rr, lo, hi = f"{effect_s}_out{i}", f"CI_lower_out{i}", f"CI_upper_out{i}"
        lbl = f"{rr}_label"

        if rr not in merged.columns:
            continue

        def fmt(r):
            try:
                if pd.notna(r[rr]) and pd.notna(r.get(lo)) and pd.notna(r.get(hi)):
                    return f"{float(r[rr]):.2f} \n({float(r[lo]):.2f}, {float(r[hi]):.2f})"
                if pd.notna(r[rr]):
                    return f"{float(r[rr]):.2f}"
            except Exception:
                pass
            return ""

        merged[lbl] = merged.apply(fmt, axis=1)

    return merged


# ---------- CINeMA domains next to the confidence rating (hidden until "+" in its column title) ----------
CINEMA_DOMAINS = [
    ("within_study", "Within-study\nbias"),
    ("reporting", "Reporting\nbias"),
    ("indirectness", "Indirectness"),
    ("imprecision", "Imprecision"),
    ("heterogeneity", "Heterogeneity"),
    ("incoherence", "Incoherence"),
]
_DOMAIN_STYLE = {"white-space": "normal", "display": "grid", "text-align": "center", "alignItems": "center",
                 "line-height": "1.25", "font-size": "13px"}


def cinema_domain_columns(suffix=""):
    """The six CINeMA domains of a confidence rating (fields <domain><suffix>), hidden at first: the "+" in
    the confidence rating title shows them (HeaderWithIcon in assets/dashAgGridComponentFunctions.js)."""
    # (simple comparisons only: the style rules of dash-ag-grid do not run any JavaScript)
    def any_of(*words):
        return " || ".join(f"params.value == '{w}'" for w in words)
    good = any_of("No concerns", "no concerns", "Low risk", "low risk", "Undetected", "undetected")
    some = any_of("Some concerns", "some concerns", "Suspected", "suspected")
    bad = any_of("Major concerns", "major concerns", "High risk", "high risk")
    cols = []
    for key, header in CINEMA_DOMAINS:
        cols.append({
            "field": f"{key}{suffix}", "headerName": header, "hide": True, "width": 118, "minWidth": 60,
            "resizable": True, "suppressHeaderMenuButton": True, "wrapText": True, "autoHeight": False,
            "headerClass": "kt-domain-header",
            "cellStyle": {"styleConditions": [
                {"condition": good, "style": {"backgroundColor": "#e3f1e6", "color": "#1e6b45", **_DOMAIN_STYLE}},
                {"condition": some, "style": {"backgroundColor": "#fcefd4", "color": "#8a5a00", **_DOMAIN_STYLE}},
                {"condition": bad, "style": {"backgroundColor": "#fbe2dc", "color": "#a3352a", **_DOMAIN_STYLE}},
            ]},
        })
    return cols


def Generate_kt_standad_columnDefs(num_outcomes, outcome_names, effect_sizes):
    """
    Generate column definitions for standard KT data grid.

    Args:
        num_outcomes: Number of outcomes in the project
        outcome_names: List of outcome names (e.g., ["PASI90", "SAE"]) 
    Returns:
        List of column definition dicts for AG Grid.
    """
    style_certainty = {
        "white-space": "pre",
        "display": "grid",
        "text-align": "center",
        "alignItems": "center",
        "border-left": "solid 0.8px",
    }

    cols = []

    # Treatment column
    cols.append(
        {
            "headerName": "Intervention",
            "field": "Treatment",
            "suppressHeaderMenuButton": True,
            "editable": False,
            "resizable": False,
            "valueFormatter": {"function": "ktName(params.value)"},  # full name once uploaded
            "wrapText": True,
            "cellStyle": {"font-weight": "bold", "white-space": "normal", "line-height": "1.3",
                          "display": "flex", "align-items": "center"},
        }
    )

    # Switch column (button)
    cols.append(
        {
            "headerName": "vs",
            "suppressHeaderMenuButton": True,
            "field": "switch",
            "editable": False,
            "resizable": False,
            "headerComponent": "HeaderWithIcon",
            "cellRenderer": "DMC_Button",
            "cellRendererParams": {"icon": "subway:round-arrow-3", "color": "#1f8a8a"},
            "cellStyle": {"background-color": "white", "white-space": "pre"},
        }
    )

    # Comparator column
    cols.append(
        {
            "headerName": "Comparator",
            "field": "Reference",
            "suppressHeaderMenuButton": True,
            "editable": False,
            "resizable": False,
            "valueFormatter": {"function": "ktName(params.value)"},  # full name once uploaded
            "wrapText": True,
            "cellStyle": {"white-space": "normal", "line-height": "1.3", "font-weight": "bold",
                          "border-right": "solid 0.8px", "display": "flex", "align-items": "center"},
        }
    )

    # Add grouped columns per outcome
    for i in range(1, max(1, int(num_outcomes or 1)) + 1):
        effect_s = effect_sizes[i-1]
        header_name = None
        try:
            if outcome_names and len(outcome_names) >= i and outcome_names[i - 1]:
                header_name = outcome_names[i - 1]
        except Exception:
            header_name = None
        if not header_name:
            header_name = f"Outcome {i}"

        # display the formatted label column created by Generate_kt_standad_data
        rr_field = f"{effect_s}_out{i}_label"
        cert_field = f"Certainty_out{i}"

        children = [
            {"field": rr_field, 
             "cellClassRules": {"kt-no-value": "!params.value || String(params.value).trim() === ''"},
             "headerName": f"{effect_s}", 
             "headerComponent": "HeaderWithIcon", "suppressHeaderMenuButton": True},
            {
                "field": cert_field,
                "suppressHeaderMenuButton": True,
                "headerName": "Confidence\nrating",
                "resizable": True,
                "suppressSizeToFit": True,
                "headerComponent": "HeaderWithIcon",
                "tooltipField": cert_field,
                "tooltipComponentParams": {"color": "#d8f0d3", "outcomeIndex": i},
                "tooltipComponent": "CustomTooltip",
                # "+" in the title: show / hide the CINeMA domains of this outcome
                "headerComponentParams": {"domainCols": [f"{k}_out{i}" for k, _ in CINEMA_DOMAINS]},
                "cellStyle": {
                    "styleConditions": [
                        {"condition": "params.value == 'High'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},
                        {"condition": "params.value == 'Low'", "style": {"backgroundColor": "#B85042", **style_certainty}},
                        {"condition": "params.value == 'Very low' || params.value == 'Very Low' || params.value == 'very low'", "style": {"backgroundColor": "#c4473a", "color": "#ffffff", **style_certainty}},  # very low: clearly darker than low
                        {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},
                    ]
                },
            },
        ] + cinema_domain_columns(f"_out{i}")

        cols.append(
            {
                "headerName": header_name,
                "headerClass": "center-aligned-group-header",
                "resizable": False,
                "suppressStickyLabel": True,
                "children": children,
            }
        )

    return cols




def get_skt_cinema_data(cinema_net_data_storage, outcome_idx=0):
    """
    Get CINeMA confidence data from STORAGE.

    Args:
        cinema_net_data_storage: List of JSON strings with CINeMA data
        outcome_idx: Which outcome to use

    Returns:
        DataFrame with columns: Comparison, Confidence rating, Within-study bias, etc.
    """
    if not cinema_net_data_storage or len(cinema_net_data_storage) <= outcome_idx:
        return pd.DataFrame()

    cinema_json = cinema_net_data_storage[outcome_idx]
    if not cinema_json:
        return pd.DataFrame()

    return pd.read_json(StringIO(cinema_json), orient="split")


def get_skt_network_data(net_data_storage):
    """
    Get wide-format network data from STORAGE.

    Args:
        net_data_storage: Dict with "data" key containing JSON string

    Returns:
        DataFrame with study-level data (treat1, treat2, TE1, seTE1, etc.)
    """
    if not net_data_storage:
        return pd.DataFrame()

    json_str = get_net_data_json(net_data_storage)
    if not json_str:
        return pd.DataFrame()

    return pd.read_json(StringIO(json_str), orient="split")




#####################skt advanced data helpers #########################
def Generate_advanced_data(data, p_score, net_dat, effect_size, out_idx, consistency_data, net_split_data, lower, cinema_data):
    n_treatments = len(p_score)

    # Align p-score orientation with the Results page.
    # For harmful outcomes, the displayed ranking should be inverted.
    try:
        direction_col = f"outcome{out_idx + 1}_direction"
        if direction_col in net_dat.columns:
            direction_value = net_dat[direction_col].iloc[1]
            if direction_value != "beneficial" and "pscore" in p_score.columns:
                p_score = p_score.copy()
                p_score["pscore"] = 1 - p_score["pscore"]
    except Exception:
        # Fall back to the raw ranking values if direction metadata is unavailable.
        pass
    
    # Parse cinema_data and build lookup
    cinema_lookup = _build_cinema_lookup(cinema_data)
    net_split_data_lookup = _build_split_lookup(net_split_data)
    
    df = prepare_base_dataframe(data, cinema_lookup, net_split_data_lookup)
    df = add_stat_columns(df, effect_size)
    df = apply_forest_plot_options(df, effect_size, n_treatments, consistency_data, lower)
    df = _round_numbers(df)  # numbers shown in the table (the forest plots above used the full precision)
    range_ref_ab = pd.DataFrame(columns=['treat', 'min_value', 'max_value'])
    if effect_size in ABSOLUTE_RISK_MEASURES:
        # (needs event counts: none in inverse variance data, e.g. hazard ratios -> the column stays empty)
        try:
            range_ref_ab = compute_reference_ranges(net_dat, out_idx)
        except (KeyError, ValueError):
            pass

    row_data_default = build_grouped_rows(df, effect_size)

    row_data_default = merge_reference_data(
        row_data_default, p_score, range_ref_ab
    )
    
    format_treatment_strings(row_data_default, effect_size)
    
    return row_data_default

def _build_cinema_lookup(cinema_data):
    """Build a lookup dict from cinema_data for quick access by comparison pair."""
    lookup = {}
    if not cinema_data:
        return lookup
    
    # Parse cinema_data (could be JSON string or DataFrame)
    if isinstance(cinema_data, str) and cinema_data.strip():
        try:
            cdf = pd.read_json(StringIO(cinema_data), orient="split")
        except Exception:
            try:
                cdf = pd.read_json(cinema_data)
            except Exception:
                return lookup
    elif isinstance(cinema_data, pd.DataFrame):
        cdf = cinema_data
    else:
        return lookup
    
    if "Comparison" not in cdf.columns:
        return lookup
    
    cinema_cols = {
        "Certainty": "Confidence rating",
        "within_study": "Within-study bias",
        "reporting": "Reporting bias",
        "indirectness": "Indirectness",
        "imprecision": "Imprecision",
        "heterogeneity": "Heterogeneity",
        "incoherence": "Incoherence",
    }
    
    for _, r in cdf.iterrows():
        try:
            t1, t2 = r["Comparison"].split(":")
            row_data = {k: r.get(v, "") for k, v in cinema_cols.items()}
            lookup[(t1, t2)] = row_data
            lookup[(t2, t1)] = row_data  # both directions
        except Exception:
            pass
    
    return lookup

def _build_split_lookup(net_split_data):
    """Build a lookup dict from cinema_data for quick access by comparison pair."""
    lookup = {}
    if not net_split_data:
        return lookup
    
    # Parse cinema_data (could be JSON string or DataFrame)
    if isinstance(net_split_data, str) and net_split_data.strip():
        try:
            cdf = pd.read_json(StringIO(net_split_data), orient="split")
        except Exception:
            try:
                cdf = pd.read_json(net_split_data)
            except Exception:
                return lookup
    elif isinstance(net_split_data, pd.DataFrame):
        cdf = net_split_data
    else:
        return lookup
    
    if "comparison" not in cdf.columns:
        return lookup
    
    split_cols = {
        "p-value": "p-value",
    }
    
    for _, r in cdf.iterrows():
        try:
            t1, t2 = r["comparison"].split(":")
            row_data = {k: r.get(v, "") for k, v in split_cols.items()}
            lookup[(t1, t2)] = row_data
            lookup[(t2, t1)] = row_data  # both directions
        except Exception:
            pass
    return lookup


def prepare_base_dataframe(data, cinema_lookup=None, net_split_data_lookup = None):
    df = pd.DataFrame(data)

    default_cols = [
        'Certainty', 'within_study', 'reporting',
        'indirectness', 'imprecision',
        'heterogeneity', 'incoherence'
    ]
    pvalue_cols = [
        'p-value'
    ]
    # Initialize with empty strings
    for col in default_cols:
        df[col] = ''
    for col in pvalue_cols:
        df[col] = ''
    
    # Fill in CINEMA data if available
    if cinema_lookup:
        for idx, row in df.iterrows():
            key = (row.get("Treatment"), row.get("Reference"))
            cinema_info = cinema_lookup.get(key)
            if cinema_info:
                for col in default_cols:
                    df.at[idx, col] = cinema_info.get(col, '')

    if net_split_data_lookup:
        for idx, row in df.iterrows():
            key = (row.get("Treatment"), row.get("Reference"))
            split_info = net_split_data_lookup.get(key)
            if split_info:
                for col in pvalue_cols:
                    df.at[idx, col] = round(split_info.get(col, ''), 2)


    df['Graph'] = ''
    df['risk'] = 'Enter a number'
    df['Scale_lower'] = 'Enter a value for lower'
    df['Scale_upper'] = 'Enter a value for upper'
    df['Comments'] = ''
    df['ab_difference'] = ''
    df['rationality'] = 'Enter a reason'

    return df

def _round_numbers(df, digits=2):
    """Round every number of the table to 2 decimals, also in columns that mix numbers and text
    (pandas' round skips those)."""
    import numbers

    def r(v):
        if isinstance(v, bool) or not isinstance(v, numbers.Real):
            return v
        return round(float(v), digits) if pd.notna(v) else v

    out = df.copy()
    for col in out.columns:
        if col == "Graph":
            continue
        if pd.api.types.is_numeric_dtype(out[col]):
            out[col] = out[col].round(digits)
        elif out[col].dtype == object:
            out[col] = out[col].map(r)
    return out


def add_stat_columns(df, effect_size):
    df['CI_width_hf'] = df['CI_upper'] - df[effect_size]
    df['lower_error'] = df[effect_size] - df['CI_lower']
    df['weight'] = 1 / df['CI_width_hf']
    # not rounded here: the small forest plots are drawn from these values (rounding to 2 decimals made
    # intervals of small effects lopsided on the log scale); the numbers shown are rounded afterwards
    return df

def apply_forest_plot_options(df, effect_size, n_treatments, consistency_data, lower):
    from tools.functions_skt_forestplot import __skt_options_forstplot
    value_effect = ['PI', 'direct', 'indirect']

    return __skt_options_forstplot(
        value_effect,
        df,
        consistency_data,
        lower,
        effect_size,
        n_treatments,
        scale_lower=None,
        scale_upper=None,
        refer_name=None
    )

def compute_reference_ranges(net_dat, outcome_idx):
    ev1 = f"event1{outcome_idx+1}"
    n1  = f"n1{outcome_idx+1}"
    ev2 = f"event2{outcome_idx+1}"
    n2  = f"n2{outcome_idx+1}"

    keep = ['studlab'] if 'studlab' in net_dat.columns else []
    long_df = pd.concat(
        [
            net_dat[keep + ['treat1', ev1, n1]].rename(
                columns={'treat1': 'treat', ev1: 'event', n1: 'n'}
            ),
            net_dat[keep + ['treat2', ev2, n2]].rename(
                columns={'treat2': 'treat', ev2: 'event', n2: 'n'}
            )
        ],
        ignore_index=True
    )
    
    long_df = long_df.dropna(subset=['event', 'n'])
    # an arm of a study with more than two arms appears in several comparisons: count it once
    if keep:
        long_df = long_df.drop_duplicates(subset=['studlab', 'treat'])

    # risk per 1000 of each study arm: lowest, highest and mean (default risk of the effect windows)
    return (
        long_df
        .groupby('treat')
        .apply(lambda g: pd.Series({
            'min_value': (g['event'] / g['n']).min() * 1000,
            'max_value': (g['event'] / g['n']).max() * 1000,
            'mean_value': (g['event'] / g['n']).mean() * 1000,
        }))
        .reset_index()
    )


def comparator_mean_risk(net_dat, outcome_idx, treat):
    """Mean risk per 1000 of an intervention in the dataset (mean over its study arms), or None."""
    try:
        r = compute_reference_ranges(net_dat, outcome_idx)
        v = r.loc[r['treat'] == treat, 'mean_value']
        return None if v.empty or pd.isna(v.iloc[0]) else float(v.iloc[0])
    except (KeyError, ValueError):
        return None

def build_grouped_rows(df, effect_size):
    rows = []
    grouped = df.groupby(['Reference', 'risk', 'Scale_lower', 'Scale_upper'])

    for (ref, risk, lo, hi), group in grouped:
        rows.append({
            'Reference': ref,
            'risk': risk,
            'Scale_lower': lo,
            'Scale_upper': hi,
            'Treatments': group_to_treatments(group, effect_size)
        })

    return pd.DataFrame(rows)

def group_to_treatments(group, effect_size):
    return [
        {
            "Treatment": r["Treatment"],
            effect_size: r[effect_size],
            "direct": r.get("direct"),
            "Graph": r["Graph"],
            "indirect": r.get("indirect"),
            "p-value": r.get("p-value"),
            "Certainty": r["Certainty"],
            "direct_low": r.get("direct_lower"),
            "direct_up": r.get("direct_upper"),
            "indirect_low": r.get("indirect_lower"),
            "indirect_up": r.get("indirect_upper"),
            "CI_lower": r["CI_lower"],
            "CI_upper": r["CI_upper"],
            "pre_lower": r.get("pre_lower"),
            "pre_upper": r.get("pre_upper"),
            "Comments": r["Comments"],
            "ab_difference": r["ab_difference"],
            "within_study": r["within_study"],
            "reporting": r["reporting"],
            "indirectness": r["indirectness"],
            "imprecision": r["imprecision"],
            "heterogeneity": r["heterogeneity"],
            "incoherence": r["incoherence"],
        }
        for _, r in group.iterrows()
    ]

def merge_reference_data(row_df, p_score, range_ref_ab):
    p_score = p_score.round(2)
    row_df = row_df.merge(
        p_score,
        left_on='Reference',
        right_on='treatment',
        how='left'
    )

    row_df = row_df.merge(
        range_ref_ab,
        left_on='Reference',
        right_on='treat',
        how='left'
    )

    row_df['risk_range'] = row_df.apply(
        lambda r: (
            f"from {int(r['min_value'])} to {int(r['max_value'])}"
            if pd.notna(r.get('min_value')) else ''
        ),
        axis=1
    )

    return row_df


def format_treatment_strings(row_df, effect_size):
    for j in range(len(row_df)):
        treatments = row_df.at[j, 'Treatments']

        for i in range(1, len(treatments)):
            t = treatments[i]
            # Main effect
            if not pd.isna(t.get(effect_size)):
                t[effect_size] = (
                    f"{t[effect_size]}\n({t['CI_lower']}, {t['CI_upper']})"
                )
            else:
                t[effect_size] = ""

            # Direct
            if not pd.isna(t.get('direct')):
                t['direct'] = (
                    f"{t['direct']}\n({t['direct_low']}, {t['direct_up']})"
                )
            else:
                t['direct'] = ""

            # Indirect
            if not pd.isna(t.get('indirect')):
                t['indirect'] = (
                    f"{t['indirect']}\n({t['indirect_low']}, {t['indirect_up']})"
                )
            else:
                t['indirect'] = ""



############################################################################

def Generate_advanced_columnDefs(effect_size):
    # Base definition for all columns, in the original order
    masterColumnDefs = [
        {
            "headerName": "Comparator",
            "filter": True,
            "field": "Reference",
            "headerComponent": "HeaderWithIcon",
            # treatment name + "Show comparisons" button opening the nested table
            # (assets/dashAgGridComponentFunctions.js: NestedToggle)
            "cellRenderer": "NestedToggle",
            "valueFormatter": {"function": "ktName(params.value)"},  # full name once uploaded
            "minWidth": 190,  # the "Show comparisons" button sits under the name
            'cellStyle': {'border-left': 'solid 0.8px', 'border-right': 'solid 0.8px'}
        },
        {"headerName": "Ranking\n(P-scores)", "field": "pscore", "editable": False,  # a result, not an input
         'cellStyle': {'border-right': 'solid 0.8px'}},
    ]

    # For the binary measures and HR (absolute risks), add these extra columns in order
    if effect_size in ABSOLUTE_RISK_MEASURES:
        masterColumnDefs.extend([
            {"headerName": "Risk range\nin the data", "field": "risk_range",
             "headerComponent": "HeaderWithIcon", "editable": False,  # computed from the data
             'cellStyle': {'border-right': 'solid 0.8px'}},
            {"headerName": "Risk per 1000", "field": "risk", "editable": True,
             "headerComponent": "HeaderWithIcon",
             'cellStyle': {'color': 'grey', 'border-right': 'solid 0.8px'}},
            {"headerName": "Rationale for the specified risk", "field": "rationality",
             "editable": True, "headerComponent": "HeaderWithIcon",
             'cellStyle': {'color': 'grey', 'border-right': 'solid 0.8px'}}
        ])

    # (the scale of the forest plots is set once for all rows in the Options box: kt_scale_lower/upper)

    return masterColumnDefs

############################################################################
def Generate_advanced_detailColumnDefs(effect_size):
    style_certainty = {
        'white-space': 'pre',
        'display': 'grid',
        'text-align': 'center',
        'align-items': 'center',
        'border-left': 'solid 0.8px'
    }

    style_mixed = {
        'border-left': 'solid 0.8px',
        # 'background-color': 'white',
        'text-align': 'center',
        'white-space': 'pre',
        'display': 'grid',
        'line-height': 'normal',
        'align-items': 'center'
    }

    def mixed_cell_style():
        return {
            "styleConditions": [
                {"condition": "params.value =='RR'", "style": style_mixed},
                {"condition": "params.data.CI_lower < 1 && params.data.CI_upper < 1", "style": {"color": "red", **style_mixed}},
                {"condition": "params.data.CI_lower > 1 && params.data.CI_upper > 1", "style": {"color": "red", **style_mixed}},
                {"condition": "!(params.data.CI_lower < 1 && params.data.CI_upper < 1) && !(params.data.CI_lower > 1 && params.data.CI_upper > 1)", "style": style_mixed}
            ]
        }

    # Columns common to all effect sizes
    detailColumnDefs = [
        {"field": "Treatment", "headerName": "Intervention", "sortable": False, "filter": True, "width": 130,
         "headerComponent": "HeaderWithIcon", "resizable": True,
         "valueFormatter": {"function": "ktName(params.value)"},  # full name once uploaded
         "wrapText": True,
         'cellStyle': {'display': 'grid', "text-align": 'center', 'white-space': 'normal', 'line-height': 'normal', 'align-items': 'center'}},

        {"field": effect_size, "headerName": f"Mixed {effect_size}\n(95% CI)", "width": 180, "resizable": True,
         'cellStyle': mixed_cell_style()},

        {"field": "Graph", "cellRenderer": "DCC_GraphClickData", "headerName": "Forest plot",
         "headerComponent": "HeaderWithIcon", "width": 300, "resizable": True,
         "headerComponentParams": {"infoKey": "Graph", "infoLeft": True},  # "i" in the column title (how to read / drag the plots)
         'cellStyle': {'border-left': 'solid 0.8px', ''
         'border-right': 'solid 0.8px', 
        #  'background-color': 'white'
         }},

        {"field": "direct", "headerName": f"Direct {effect_size}\n(95% CI)", "headerComponent": "HeaderWithIcon",
         "width": 170, "resizable": True,
         'cellStyle': {'color': '#707B7C', 'text-align': 'center', 'display': 'grid', 'white-space': 'pre', 'line-height': 'normal', 'align-items': 'center'}},

        {"field": "indirect", "headerName": f"Indirect {effect_size}\n(95% CI)", "width": 170, "resizable": True,
         'cellStyle': {'color': '#ABB2B9', 'text-align': 'center', 'display': 'grid', 'white-space': 'pre', 'line-height': 'normal', 'align-items': 'center'}},

        {"field": "p-value", "headerName": "p-value\n(Consistency)", "width": 140, "resizable": True,
         'cellStyle': {'text-align': 'center', 'display': 'grid', 'line-height': 'normal', 'white-space': 'pre', 'align-items': 'center'}},

        {"field": "Certainty", "headerName": "Confidence\nrating", "headerComponent": "HeaderWithIcon", "filter": True,
         "width": 110, "resizable": True, "tooltipField": 'Certainty',
         "tooltipComponentParams": {"color": '#d8f0d3'}, "tooltipComponent": "CustomTooltip2",
         # "+" in the title: show / hide the CINeMA domains
         "headerComponentParams": {"domainCols": [k for k, _ in CINEMA_DOMAINS]},
         'cellStyle': {"styleConditions": [
             {"condition": "params.value == 'High'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},
             {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},
             {"condition": "params.value == 'Low'", "style": {"backgroundColor": "#B85042", **style_certainty}},
                        {"condition": "params.value == 'Very low' || params.value == 'Very Low' || params.value == 'very low'", "style": {"backgroundColor": "#c4473a", "color": "#ffffff", **style_certainty}}  # very low: clearly darker than low
         ]}},

        {"field": "Comments", "width": 120, "headerComponent": "HeaderWithIcon", "resizable": True, "editable": True,
         'cellStyle': {'border-left': 'solid 0.5px', 'text-align': 'center', 'display': 'grid', 'border-right': 'solid 0.8px'}},
    ]

    # the CINeMA domains right after the confidence rating (hidden until "+")
    pos = next(i for i, c in enumerate(detailColumnDefs) if c.get("field") == "Certainty") + 1
    detailColumnDefs[pos:pos] = cinema_domain_columns("")

    if effect_size in ABSOLUTE_RISK_MEASURES:
        detailColumnDefs.insert(2, {"field": "ab_difference", "headerName": "Absolute Difference",
                                    "headerComponent": "HeaderWithIcon", "width": 180, "resizable": True,
                                    'cellStyle': {'border-left': 'solid 0.8px', 
                                                #   'background-color': 'white',
                                                  'text-align': 'center', 'white-space': 'pre', 'display': 'grid',
                                                  'line-height': 'normal', 'align-items': 'center'}})

    return detailColumnDefs


import re
import pandas as pd

def _first_number(x):
    if pd.isna(x):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = re.search(r"[-+]?\d*\.?\d+", str(x))
    return float(m.group()) if m else None


def treated_risk(base_risk, eff, measure):
    """Risk with the intervention (a proportion, 0-1) from the risk with the comparator (0-1) and the effect: RR
    multiplies the risk, OR the odds, HR acts on survival (1 - (1 - risk) ** HR), RD is added to the risk. Between 0
    and 1."""
    if base_risk is None or eff is None:
        return None
    p = min(max(float(base_risk), 0.0), 1.0)
    if measure == "RR":
        return min(p * eff, 1.0)
    elif measure == "OR":
        if p >= 1.0:
            return 1.0
        odds_t = p / (1 - p) * eff
        return odds_t / (1 + odds_t)
    elif measure == "HR":
        return 1 - (1 - p) ** eff
    elif measure == "RD":
        return min(max(p + eff, 0.0), 1.0)
    else:
        return None


def risk_per_1000(base_per_1000, eff, measure):
    """treated_risk with risks per 1000 (rounded): the absolute differences of NMA-KIT (effect windows,
    Detailed report, KIT summary) all use this."""
    r = treated_risk(float(base_per_1000) / 1000.0, eff, measure)
    return None if r is None else int(round(r * 1000))
    
def _changed_row(df, change):
    """Position in rowData of the edited row. The grid's rowIndex is the position on screen, which differs
    from rowData once the rows are sorted, filtered or dragged: the row is found by its comparator
    (getRowId: Reference) instead."""
    ref = (change.get("data") or {}).get("Reference")
    if ref is not None and "Reference" in df.columns:
        hits = df.index[df["Reference"] == ref]
        if len(hits):
            return int(hits[0])
    return change.get("rowIndex")


def _change_abs_diff(change, rowData, effect_size):
    df = pd.DataFrame(rowData).reset_index(drop=True)
    row_idx = _changed_row(df, change)
    base_risk = _first_number(change.get("value"))
    if row_idx is None or base_risk is None or not 0 <= base_risk <= 1000:
        return rowData  # not a risk per 1000
    base_risk = int(round(base_risk))

    df.at[row_idx, "risk"] = base_risk
    treatments = pd.DataFrame(df.at[row_idx, "Treatments"])
    
    for i in range(1, len(treatments)):
        eff = _first_number(treatments.at[i, effect_size])
        ci_lo = _first_number(treatments.at[i, "CI_lower"])
        ci_up = _first_number(treatments.at[i, "CI_upper"])

        if eff is None or ci_lo is None or ci_up is None:
            continue

        # (the risk is per 1000: it used to go into the OR formula as it was, which gave wrong values)
        risk_t = risk_per_1000(base_risk, eff, effect_size)
        if risk_t is None:
            continue
        diff = risk_t - base_risk
        sign = "more" if diff > 0 else "less"

        lo = risk_per_1000(base_risk, ci_lo, effect_size) - base_risk
        up = risk_per_1000(base_risk, ci_up, effect_size) - base_risk
        sign_l = "more" if lo > 0 else "less"
        sign_u = "more" if up > 0 else "less"

        treatments.at[i, "ab_difference"] = (
            f"\n{abs(diff)} {sign} per 1000\n"
            f"({abs(lo)} {sign_l} to {abs(up)} {sign_u})"
        )

        for k in ["direct", "indirect"]:
            val = _first_number(treatments.at[i, k])
            lo_k = _first_number(treatments.at[i, f"{k}_low"])
            up_k = _first_number(treatments.at[i, f"{k}_up"])
            treatments.at[i, k] = (
                f"{val}\n({lo_k}, {up_k})" if val is not None else ""
            )


    df.at[row_idx, "Treatments"] = treatments.to_dict("records")
    return df.to_dict("records")

#############################################################################

import plotly.express as px, plotly.graph_objects as go

def update_indirect_direct(row):
    """Estimates of the forest plot of a comparison: the direct and the indirect estimate are both drawn
    whenever they exist, as in the Direct / Indirect columns of the table. (They used to be drawn only when
    both existed: an indirect estimate without direct evidence was not plotted.)"""
    return row


from dash import ctx

def _valid_scale(scale_lower, scale_upper, effect_size):
    """Scale limits from the Options box: numbers, > 0 on a ratio (log) scale, lower < upper."""
    lo, hi = _first_number(scale_lower), _first_number(scale_upper)
    if is_ratio(effect_size):
        lo = lo if lo is not None and lo > 0 else None
        hi = hi if hi is not None and hi > 0 else None
    if lo is not None and hi is not None and lo >= hi:
        return None, None
    return lo, hi


def update_kt_plots_scale(value_effect, value_change, lower, rowData, effect_size,
                          scale_lower=None, scale_upper=None):
    df = pd.DataFrame(rowData)

    triggered = ctx.triggered_id
    opt_lower, opt_upper = _valid_scale(scale_lower, scale_upper, effect_size)

    # --------------------------------------------------
    # 1. an option changed (effects, smallest worthwhile difference, scale) → update ALL rows
    #    even if value_effect == []
    # --------------------------------------------------
    if triggered in ("checklist_effects", "range_lower", "kt_scale_lower", "kt_scale_upper"):
        for i in range(len(df)):
            row = df.iloc[i]

            # scale: one for all rows (Options box)
            row_scale_lower = opt_lower
            row_scale_upper = opt_upper

            df.iloc[i] = __kt_options_forstplot_row(
                value_effect,
                row,
                lower,
                row_scale_lower,
                row_scale_upper,
                effect_size
            )

    # --------------------------------------------------
    # 2. scale cell changed → update ONLY that row
    # --------------------------------------------------
    elif triggered == "quickstart-grid" and value_change and value_change[0]['colId']!= 'risk' and value_change[0]["value"] is not None:
        row_idx = _changed_row(df.reset_index(drop=True), value_change[0])
        if row_idx is None:
            return df.to_dict("records")
        col_id = value_change[0]["colId"]

        row = df.iloc[row_idx]

        row_scale_lower = _first_number(row.get("Scale_lower"))
        row_scale_upper = _first_number(row.get("Scale_upper"))

        # override with edited cell
        if col_id == "Scale_lower":
            row_scale_lower = _first_number(value_change[0]["value"])
        elif col_id == "Scale_upper":
            row_scale_upper = _first_number(value_change[0]["value"])
        

        df.iloc[row_idx] = __kt_options_forstplot_row(
            value_effect,
            row,
            lower,
            row_scale_lower,
            row_scale_upper,
            effect_size
        )

    return df.to_dict("records")


def _gap(a, b):
    """a - b, or None when either is missing (e.g. no direct or no indirect estimate for the comparison)."""
    try:
        return None if a is None or b is None or pd.isna(a) or pd.isna(b) else a - b
    except TypeError:
        return None


def __kt_options_forstplot_row(value_effect, row, lower, scale_lower, scale_upper, effect_size):
    treatments_orig = pd.DataFrame(row["Treatments"])  # keep original
    treatments = treatments_orig.copy()                # work on copy

    # Apply _first_number only to relevant numeric columns
    numeric_cols = [c for c in treatments.columns if c not in ("Graph", "Treatment")]
    for col in numeric_cols:
        treatments[col] = treatments[col].apply(_first_number)

    up_rng_max, low_rng_min = treatments.CI_upper.mean(), treatments.CI_lower.mean()
    up_mix_max, low_mix_min = treatments[effect_size].max(), treatments[effect_size].min()

    # Compute row-specific scale
    if scale_lower is not None and scale_upper is not None:
        range_scale = [np.log10(scale_lower), np.log10(scale_upper)] if is_ratio(effect_size) else [scale_lower, scale_upper]
    elif scale_lower is not None:
        range_scale = [np.log10(scale_lower), np.log10(max(up_rng_max, up_mix_max))] if is_ratio(effect_size) else [scale_lower, max(up_rng_max, up_mix_max)]
    elif scale_upper is not None:
        range_scale = [np.log10(min(low_rng_min, 0.1, low_mix_min)), np.log10(scale_upper)] if is_ratio(effect_size) else [min(low_rng_min, low_mix_min), scale_upper]
    else:
        range_scale = [np.log10(min(low_rng_min, 0.1, low_mix_min)), np.log10(max(up_rng_max, 10, up_mix_max))] if is_ratio(effect_size) else [min(low_rng_min, low_mix_min), max(up_rng_max, up_mix_max)]

    fig_template = go.Figure(go.Scatter(y=[], x=[]))

    tick0 = 10 ** range_scale[0] + 0.1
    tick_end = 10 ** range_scale[1] - 1

    tick_values1 = np.linspace(tick0, 1, num=5).round(2)
    tick_values2 = np.linspace(1, tick_end, num=5).astype(int)
    tick_values = np.concatenate((tick_values1, tick_values2[1:]))
    # Insert 1 at the beginning of the array
    # tick_values = np.insert(tick_values, 0, 1)
    # dtick=(tick_end - tick0) / 9
    fig_template.update_layout(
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
    fig_template.update_xaxes(
        ticks="outside",
        type="log" if is_ratio(effect_size) else "linear",
        showgrid=False,
        # autorange=True,
        showline=True,
        # tickcolor='rgba(0,0,0,0)',
        linecolor="black",
    )

    treatments_orig.at[0, "Graph"] = fig_template
    num_line = len(value_effect) + 1

    for i in range(1, len(treatments)):
        filter_df = treatments.iloc[[i]].apply(update_indirect_direct, axis=1).reset_index(drop=True)
        filter_df["CI_width_hf"] = ""
        filter_df["lower_error"] = ""
        filter_df["name"] = ""

        CI_upper = filter_df['CI_upper'][0]
        CI_lower = filter_df['CI_lower'][0]
        filter_df.at[0, "CI_width_hf"] = _gap(CI_upper, filter_df[f"{effect_size}"][0])
        filter_df.at[0, "lower_error"] = _gap(filter_df[f"{effect_size}"][0], CI_lower)
        filter_df = pd.concat([filter_df] * num_line, ignore_index=True)
    
        for index, value in enumerate(reversed(value_effect)):
            if value == "PI":
                CI_upper = filter_df["pre_upper"][index]
                CI_lower = filter_df["pre_lower"][index]
                filter_df["CI_width_hf"][index] = _gap(CI_upper, filter_df[effect_size][index])
                filter_df["lower_error"][index] = _gap(filter_df[effect_size][index], CI_lower)
                filter_df["name"][index] = "PI"
            else:
                filter_df["Treatment"][index] = value
                filter_df[effect_size][index] = filter_df[value][index]
                # (no estimate of this kind for the comparison: None, the row says so below)
                filter_df["CI_width_hf"][index] = _gap(filter_df[f"{value}_up"][index], filter_df[value][index])
                filter_df["lower_error"][index] = _gap(filter_df[value][index], filter_df[f"{value}_low"][index])
                filter_df["name"][index] = value
          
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
            value = data_point[f"{effect_size}"]
            name = data_point["name"]
            if pd.isna(value):
                # a comparison without direct (or indirect) evidence: a note in place of the estimate
                if name in ("direct", "indirect"):
                    fig.add_trace(go.Scatter(
                        # at the left end of the axis, clear of the line of no effect
                        x=[10 ** range_scale[0] if is_ratio(effect_size) else range_scale[0]],
                        y=[data_point["Treatment"]], mode="text", textposition="middle right", cliponaxis=False,
                        text=[f"no {name} evidence"], textfont=dict(size=10, color="#707B7C"),
                        showlegend=False, hovertemplate=f"no {name} evidence for this comparison<extra></extra>",
                    ))
                continue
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
                type="log" if is_ratio(effect_size) else "linear",
                range=range_scale,
            )

        fig.update_layout(
            barmode="group",
            bargap=0.25,
            xaxis=dict(range=range_scale, type="log" if is_ratio(effect_size) else "linear"),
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
                    x0=f"{1/(1-lower)}" if is_ratio(effect_size) else f"{lower}",
                    y0="0",
                    x1=f"{1-lower}" if is_ratio(effect_size) else f"{-lower}",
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
                x=[1/(1-lower), 1-lower] if is_ratio(effect_size) else [0 - lower, 0 + lower],  # x-coordinate in the middle of the shape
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
            x0=1 if is_ratio(effect_size) else 0,
            x1=1 if is_ratio(effect_size) else 0,
            line=dict(color="green", width=2, dash="dot"),
            layer="below",
        )

        treatments_orig.at[i, "Graph"] = fig

    row["Treatments"] = treatments_orig.to_dict("records")
    return row



def add_absolute_labels(df, net_df, num_outcomes, effect_sizes):
    """KIT summary, "Absolute differences": for each RR / OR outcome a column abs_out<i>_label with the
    difference per 1000 between the intervention and the comparator (95% CI), at the comparator's mean risk
    in the dataset (the risk the effect windows start with)."""
    def phrase(d):
        return "no difference" if d == 0 else f"{abs(d)} {'more' if d > 0 else 'fewer'}"

    for i in range(1, int(num_outcomes or 0) + 1):
        es = effect_sizes[i - 1] if i - 1 < len(effect_sizes) else None
        col, lo_c, hi_c = f"{es}_out{i}", f"CI_lower_out{i}", f"CI_upper_out{i}"
        label = f"abs_out{i}_label"
        if not is_ratio(es) or col not in df.columns:
            continue
        try:
            ranges = compute_reference_ranges(net_df, i - 1)
            means = dict(zip(ranges["treat"], ranges["mean_value"]))
        except (KeyError, ValueError):
            means = {}

        def one(row, swapped=False):
            base = means.get(row["Treatment"] if swapped else row["Reference"])
            eff, lo, hi = row.get(col), row.get(lo_c), row.get(hi_c)
            if swapped:  # the comparison the other way round: the intervention becomes the comparator
                inv = lambda x: 1.0 / float(x) if pd.notna(x) and float(x) != 0 else np.nan
                eff, lo, hi = inv(eff), inv(hi), inv(lo)
            if base is None or pd.isna(base) or pd.isna(eff):
                return ""
            p0 = float(base) / 1000.0

            def risk(e):
                r = treated_risk(p0, float(e), es)
                # a risk cannot be above 1000 per 1000 (a large RR with a high comparator risk)
                return None if r is None else int(round(min(r, 1.0) * 1000))

            b = int(round(p0 * 1000))
            d = risk(eff) - b
            text = f"{phrase(d)} per 1000"
            if pd.notna(lo) and pd.notna(hi):
                text += f"\n({phrase(risk(lo) - b)} to {phrase(risk(hi) - b)})"
            return text

        df[label] = df.apply(one, axis=1)
        # used by the "switch" button of the row (assets/dashAgGridComponentFunctions.js, DMC_Button)
        df[label + "_swap"] = df.apply(lambda r: one(r, swapped=True), axis=1)
    return df


def summary_effect_mode(column_defs, absolute):
    """KIT summary columns for "Relative effects" (as built) or "Absolute differences": the RR / OR cells show
    abs_out<i>_label instead (the cell value stays the relative effect, so clicking a cell still opens the
    effect window)."""
    if not absolute:
        return column_defs
    out = []
    for col in column_defs:
        col = dict(col)
        children = []
        for child in col.get("children") or []:
            child = dict(child)
            m = re.fullmatch(r"(RR|OR|HR)_out(\d+)_label", str(child.get("field", "")))
            if m:
                i = m.group(2)
                child["valueFormatter"] = {"function": f"(params.data && params.data.abs_out{i}_label) || ''"}
                child["headerName"] = "Absolute difference\nper 1000"
            children.append(child)
        if children:
            col["children"] = children
        out.append(col)
    return out


# ---------- the saved NMA-KIT tables: small forest plots without Plotly's full default template ----------
# Every small forest plot of the Detailed report (one per comparison, in the nested rows) carried Plotly's whole
# default template (~7,500 characters: colour scales, 3D / map / polar settings...), so the saved table reached
# several MB of the browser's storage (limit about 5 million characters per site: other saves then failed). Only
# the template settings these plots can use are kept, so they look the same.
_KEEP_TEMPLATE = ("xaxis", "yaxis", "colorway", "font", "hoverlabel", "hovermode", "title", "annotationdefaults",
                  "shapedefaults", "autotypenumbers", "paper_bgcolor", "plot_bgcolor")


def slim_figure(fig):
    """A figure (go.Figure or dict) as a dict with the template's layout settings used here only."""
    if hasattr(fig, "to_plotly_json"):
        fig = fig.to_plotly_json()
    if not isinstance(fig, dict) or not isinstance(fig.get("layout"), dict):
        return fig
    layout = fig["layout"]
    tpl = layout.get("template")
    if not isinstance(tpl, dict) or "data" not in tpl and len(tpl.get("layout") or {}) <= len(_KEEP_TEMPLATE):
        return fig
    small = {k: v for k, v in (tpl.get("layout") or {}).items() if k in _KEEP_TEMPLATE}
    return dict(fig, layout=dict(layout, template={"layout": small}))


def slim_kt_rows(rows):
    """The rows of an NMA-KIT table (and their nested Treatments rows) with slim forest plots."""
    if not isinstance(rows, list):
        return rows
    out = []
    for row in rows:
        if isinstance(row, dict):
            row = dict(row)
            if "Graph" in row:
                row["Graph"] = slim_figure(row["Graph"])
            if isinstance(row.get("Treatments"), list):
                row["Treatments"] = [dict(t, Graph=slim_figure(t["Graph"])) if isinstance(t, dict) and "Graph" in t
                                     else t for t in row["Treatments"]]
        out.append(row)
    return out

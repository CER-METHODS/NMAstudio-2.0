import pandas as pd
from dash import no_update


def __netsplit(edges, outcome_idx, net_split_data, consistency_data):
    # Guard: return no_update if outcome_idx is None or data is missing
    if outcome_idx is None or not net_split_data or not consistency_data:
        return no_update

    df = pd.read_json(net_split_data[outcome_idx], orient="split")
    # the design-by-treatment model of the outcome chosen (it always showed the first outcome)
    k = int(outcome_idx) if int(outcome_idx) < len(consistency_data) and consistency_data[int(outcome_idx)] else 0
    consistency_data = pd.read_json(consistency_data[k], orient="split")

    if df is not None:
        comparisons = df.comparison.str.split(":", expand=True)
        df["Comparison"] = comparisons[0] + " vs " + comparisons[1]
        df = df.loc[:, ~df.columns.str.contains("comparison")]
        df = df.sort_values(by="Comparison").reset_index()
        df = df[["Comparison", "direct", "indirect", "p-value"]].round(decimals=3)
        # df["direct"] = df["direct"].round(2)
        # df["indirect"] = df["indirect"].round(2)

    slctd_comps = []
    for edge in edges or []:
        src, trgt = edge["source"], edge["target"]
        # slctd_comps += [f'{src} vs {trgt}']
        slctd_comps += [f"{src} vs {trgt}", f"{trgt} vs {src}"]

    if edges and df is not None:
        df = df[df.Comparison.isin(slctd_comps)]

    data_cols = [{"name": c, "id": c} for c in df.columns]
    data_output = df.to_dict("records") if df is not None else dict()
    # a comparison without indirect evidence (e.g. a network of two interventions, or not in any loop):
    # say so instead of empty cells
    for row in data_output:
        if row.get("indirect") is None or pd.isna(row.get("indirect")):
            row["indirect"] = "no indirect evidence"
            if row.get("p-value") is None or pd.isna(row.get("p-value")):
                row["p-value"] = "\u2013"
    _out_net_split_table = [data_output, data_cols]

    consistency_data["Q"] = pd.to_numeric(consistency_data["Q"], errors="coerce").round(2)
    consistency_data["p-value"] = pd.to_numeric(consistency_data["p-value"], errors="coerce").round(3)
    data_consistency = consistency_data.to_dict("records")
    consistency_tbl_cols = [{"name": i, "id": i} for i in consistency_data.columns]
    first = data_consistency[0] if data_consistency else {}
    dfq = pd.to_numeric(pd.Series([first.get("df(Q)")]), errors="coerce").iloc[0]
    # no closed loop in the network (e.g. two interventions): R gives df = 0 and a missing value, which
    # arrived as -2147483648
    if pd.isna(dfq) or dfq <= 0 or pd.isna(first.get("p-value")) or (first.get("Q") is not None and first.get("Q") < -1e9):
        first.update({"Q": "\u2013", "df(Q)": 0, "p-value": "n/a (no closed loops)"})
    elif first.get("p-value") == 0.0:
        first["p-value"] = "<0.0001"

    _out_consistency_table = [data_consistency, consistency_tbl_cols]

    return _out_net_split_table + _out_consistency_table

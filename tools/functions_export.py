import pandas as pd
import dash
from assets.COLORS import *


def __generate_xlsx_league(n_clicks, leaguedata, table_format="xlsx"):
    """League table download: coloured Excel file, or plain CSV when table_format == "csv"."""
    # Guard: Check if leaguedata is valid
    if not leaguedata:
        return None

    # Handle case where leaguedata is a list (Div contains DataTable as child)
    if isinstance(leaguedata, list):
        # Find the DataTable in the list
        for item in leaguedata:
            if (
                isinstance(item, dict)
                and "props" in item
                and "data" in item.get("props", {})
            ):
                leaguedata = item
                break
        else:
            return None

    # Handle case where leaguedata is the DataTable component dict
    if not isinstance(leaguedata, dict) or "props" not in leaguedata:
        return None

    if "data" not in leaguedata["props"] or not leaguedata["props"]["data"]:
        return None

    df = pd.DataFrame(leaguedata["props"]["data"])
    style_data_conditional = leaguedata["props"].get("style_data_conditional", [])

    conditional_df = {r: {c: None for c in df.columns} for r in df.columns}
    for d in style_data_conditional:
        col_k = d["if"]["column_id"]
        if "filter_query" in d["if"]:
            row_string = d["if"]["filter_query"].split("=")[-1]
            row_k = row_string[row_string.find("{") + 1 : row_string.find("}")]
            conditional_df[row_k][col_k] = d["backgroundColor"]

    df = df.set_index("Treatment")[df.Treatment]

    if table_format == "csv":
        return dash.dcc.send_data_frame(df.to_csv, filename="League_Table.csv")

    def to_xlsx(bytes_io):
        writer = pd.ExcelWriter(
            bytes_io, engine="xlsxwriter"
        )  # Create a Pandas Excel writer using XlsxWriter as the engine.
        df.to_excel(
            writer, sheet_name="League_Table"
        )  # Convert the dataframe to an XlsxWriter Excel object.
        workbook, worksheet = (
            writer.book,
            writer.sheets["League_Table"],
        )  # Get the xlsxwriter workbook and worksheet objects.
        wrap_format = workbook.add_format({"text_wrap": True, "border": 1})
        wrap_format.set_align("center")
        wrap_format.set_align("vcenter")

        for r, rl in enumerate(df.columns):
            for c, cl in enumerate(df.columns):
                value = df.loc[rl, cl]
                empty = value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == ""
                worksheet.write(
                    r + 1, c + 1, "" if empty else value, wrap_format
                )  # Overwrite both the value and the format of each header cell
                if empty:
                    continue  # empty cells (no estimate): no colour
                worksheet.conditional_format(
                    first_row=r + 1,
                    first_col=c + 1,
                    last_row=r + 1,
                    last_col=c + 1,
                    options={
                        "type": "cell",
                        "format": workbook.add_format(
                            {
                                "bg_color": (
                                    conditional_df[rl][cl]
                                    if conditional_df[rl][cl] != CLR_BCKGRND2
                                    else "white"
                                ),
                                "text_wrap": True,
                            }
                        ),
                        "criteria": ">",
                        "value": -int(1e8),
                    },
                )
        worksheet.set_default_row(30)  # Set the default height of Rows to 20.
        for idx, col in enumerate(df):  # loop through all columns
            series = df[col].astype(str).str.split("\n").str[-1]
            max_len = (
                max(
                    (
                        series.map(len).max(),  # len of largest item
                        len(str(series.name)),  # len of column name/header
                    )
                )
                + 0
            )  # adding a little extra space
            worksheet.set_column(idx + 1, idx + 1, max_len)  # set column width
        writer.close()  # Close the Pandas Excel writer and output the Excel file.

    return dash.dcc.send_bytes(to_xlsx, filename="League_Table.xlsx")

    ######### return dash.dcc.send_data_frame(writer.close(), filename="league_table.xlsx")


# the colours of the rows of the table of direct and indirect evidence by p-value (as on the Results page,
# assets/Tabs/tabconsistency.py): p <= 0.05, 0.05 < p <= 0.10
P_COLOURS = ((0.05, "#fbe2dc"), (0.10, "#fcefd4"))


def _netsplit_xlsx(df):
    """The table of direct and indirect evidence as an Excel file, its rows coloured by p-value as on the Results
    page (a CSV file cannot keep colours)."""
    import io
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
        sheet = "Direct and indirect"
        df.to_excel(writer, sheet_name=sheet)
        book, ws = writer.book, writer.sheets[sheet]
        fills = [(lim, book.add_format({"bg_color": col})) for lim, col in P_COLOURS]
        pcol = list(df.columns).index("p-value") + 1 if "p-value" in df.columns else None
        ws.set_column(0, 0, 22)
        ws.set_column(1, len(df.columns), 14)
        if pcol is not None:
            for r, p in enumerate(pd.to_numeric(df["p-value"], errors="coerce"), start=1):
                if pd.isna(p):
                    continue
                fmt = next((f for lim, f in fills if p <= lim), None)
                if fmt is not None:
                    ws.set_row(r, None, fmt)
                    # (cells already written keep their own format: written again with the row's)
                    ws.write(r, 0, df.index[r - 1], fmt)
                    for c, v in enumerate(df.iloc[r - 1].tolist(), start=1):
                        if pd.isna(v):
                            ws.write_blank(r, c, None, fmt)
                        else:
                            ws.write(r, c, v, fmt)
            ws.write(len(df) + 2, 0, "Rows: p-value ≤ 0.05 (red), 0.05 < p-value ≤ 0.10 (orange)")
    return buf.getvalue()


def __generate_csv_consistency(n_nlicks, outcome_idx, consistencydata_all, table_format="csv", global_data=None,
                               forest_data=None):
    """Full table of direct and indirect evidence download: CSV, or Excel when table_format == "xlsx"."""
    button_trigger = False
    triggered = [tr["prop_id"] for tr in dash.callback_context.triggered]
    if "btn-netsplit-all.n_clicks" in triggered:
        button_trigger = True

    # Check if data exists
    if consistencydata_all is None or len(consistencydata_all) == 0:
        return None
    if (
        outcome_idx >= len(consistencydata_all)
        or consistencydata_all[outcome_idx] is None
    ):
        return None

    df = pd.read_json(consistencydata_all[outcome_idx], orient="split")

    if button_trigger:
        if df is not None:
            # 95% CI of the NMA estimate: from the network meta-analysis results (Treatment vs Reference),
            # the same estimates as the side-splitting "nma" column
            try:
                fd = pd.read_json(forest_data[outcome_idx], orient="split")
                es = fd.columns[1]
                look = {(str(r["Treatment"]), str(r["Reference"])): (r["CI_lower"], r["CI_upper"])
                        for _, r in fd.iterrows()}
                pairs = [tuple(str(c).split(":", 1)) for c in df["comparison"]]
                df["nma_low"] = [look.get(pr, (None, None))[0] for pr in pairs]
                df["nma_up"] = [look.get(pr, (None, None))[1] for pr in pairs]
            except Exception:
                pass
            comparisons = df.comparison.str.split(":", expand=True)
            df["Comparison"] = comparisons[0] + " vs " + comparisons[1]
            df = df.loc[:, ~df.columns.str.contains("comparison")]
            df = df.sort_values(by="Comparison").reset_index()
            # estimates with their 95% confidence intervals (as stored by R: league_rank_new)
            cols = {"k": "Number of studies", "direct": "Direct", "direct_low": "Direct 95% CI lower",
                    "direct_up": "Direct 95% CI upper", "nma": "NMA", "nma_low": "NMA 95% CI lower",
                    "nma_up": "NMA 95% CI upper", "indirect": "Indirect",
                    "indirect_low": "Indirect 95% CI lower", "indirect_up": "Indirect 95% CI upper",
                    "p-value": "p-value"}
            keep = ["Comparison"] + [c for c in cols if c in df.columns]
            df = df[keep].round(decimals=4).rename(columns=cols)
            df = df.set_index("Comparison")
            df = df.loc[
                :, ~df.columns.str.contains("^Unnamed")
            ]  # Remove unnamed columns
            # the side-splitting table only (the design-by-treatment result is not included)
            if table_format == "xlsx":
                return dash.dcc.send_bytes(_netsplit_xlsx(df), filename="direct_indirect_evidence.xlsx")
            return dash.dcc.send_data_frame(df.to_csv, filename="direct_indirect_evidence.csv")

    else:
        return None


def __generate_xlsx_netsplit(n_nlicks, consistencydata):
    df = pd.DataFrame(consistencydata)
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]  # Remove unnamed columns

    def to_xlsx(bytes_io):
        writer = pd.ExcelWriter(
            bytes_io, engine="xlsxwriter"
        )  # Create a Pandas Excel writer using XlsxWriter as the engine.
        df.to_excel(
            writer, sheet_name="Netsplit_Table", index=False
        )  # Convert the dataframe to an XlsxWriter Excel object.
        workbook, worksheet = (
            writer.book,
            writer.sheets["Netsplit_Table"],
        )  # Get the xlsxwriter workbook and worksheet objects.
        wrap_format = workbook.add_format({"text_wrap": True, "border": 1})
        wrap_format.set_align("center")
        wrap_format.set_align("vcenter")

        col_pval = 3
        start_row, end_row = 0, df.shape[0]
        # worksheet.write(r+1, col_pval, df.loc[rl, cl], wrap_format) # Overwrite both the value and the format of each header cell
        worksheet.conditional_format(
            first_row=0,
            first_col=col_pval,
            last_row=end_row,
            last_col=col_pval,
            options={
                "type": "cell",
                "format": workbook.add_format(
                    {"bg_color": "white", "font_color": "blue", "text_wrap": True}
                ),
                "criteria": "between",
                "minimum": 0.10001,
                "maximum": 0.15,
            },
        )
        worksheet.conditional_format(
            first_row=0,
            first_col=col_pval,
            last_row=end_row,
            last_col=col_pval,
            options={
                "type": "cell",
                "format": workbook.add_format(
                    {"bg_color": "white", "font_color": "orange", "text_wrap": True}
                ),
                "criteria": "between",
                "minimum": 0.05001,
                "maximum": 0.10,
            },
        )
        worksheet.conditional_format(
            first_row=0,
            first_col=col_pval,
            last_row=end_row,
            last_col=col_pval,
            options={
                "type": "cell",
                "format": workbook.add_format(
                    {"bg_color": "white", "font_color": "red", "text_wrap": True}
                ),
                "criteria": "<=",
                "value": 0.05,
            },
        )
        worksheet.set_default_row(30)  # Set the default height of Rows to 20.
        for idx, col in enumerate(df):  # loop through all columns
            series = df[col].astype(str).str.split("\n").str[-1]
            max_len = (
                max(
                    (
                        series.map(len).max(),  # len of largest item
                        len(str(series.name)),  # len of column name/header
                    )
                )
                + 0
            )  # adding a little extra space
            worksheet.set_column(idx + 1, idx + 1, max_len)  # set column width
        writer.close()  # Close the Pandas Excel writer and output the Excel file.

    return dash.dcc.send_bytes(to_xlsx, filename="Netsplit_Table.xlsx")
    ###########return dash.dcc.send_data_frame(writer.close(), filename="Netsplit_Table_table.xlsx")


# ---------- NMA-KIT study tables (effect window, "See all studies"): coloured Excel file ----------
_ROB_COLOURS = {  # as in the tables on screen (background, text)
    "low": ("#e3f1e6", "#1e6b45"),
    "moderate": ("#fcefd4", "#8a5a00"),
    "high": ("#fbe2dc", "#a3352a"),
}


def study_table_xlsx(row_data, column_defs, filename, sheet="Studies"):
    """The study table as shown: the visible columns in order (column groups, e.g. one per outcome, as a
    header row above their columns), the risk of bias cells coloured. Returns a dcc.Download value."""
    import re
    leaves, groups = [], []          # leaves: (header, field); groups: (header, first, last) column index
    for col in column_defs or []:
        kids = [c for c in (col.get("children") or []) if not c.get("hide")]
        if kids:
            first = len(leaves)
            leaves += [(c.get("headerName") or c.get("field"), c.get("field")) for c in kids]
            groups.append((col.get("headerName") or "", first, len(leaves) - 1))
        elif not col.get("hide") and col.get("field"):
            leaves.append((col.get("headerName") or col.get("field"), col.get("field")))
    rows = row_data or []
    rob_fields = {f for h, f in leaves if re.search(r"risk of bias", str(h), re.I) or str(f).startswith("rob")}

    def to_xlsx(bytes_io):
        import xlsxwriter
        wb = xlsxwriter.Workbook(bytes_io, {"in_memory": True})
        ws = wb.add_worksheet(sheet)
        base = {"text_wrap": True, "border": 1, "border_color": "#c9d3dc", "align": "center", "valign": "vcenter"}
        head = wb.add_format({**base, "bold": True, "bg_color": "#f4f8f9", "font_color": "#1d2b3a"})
        group = wb.add_format({**base, "bold": True, "bg_color": "#e1f0f0", "font_color": "#1f6f6f"})
        cell = wb.add_format(base)
        rob = {k: wb.add_format({**base, "bg_color": bg, "font_color": fg, "bold": True})
               for k, (bg, fg) in _ROB_COLOURS.items()}
        top = 0
        if groups:
            in_group = set()
            for name, a, b in groups:
                in_group.update(range(a, b + 1))
                if b > a:
                    ws.merge_range(0, a, 0, b, name, group)
                else:
                    ws.write(0, a, name, group)
            for j, (h, _) in enumerate(leaves):
                if j not in in_group:   # columns outside the groups: their name over both header rows
                    ws.merge_range(0, j, 1, j, str(h).replace("\n", " "), head)
            top = 1
        for j, (h, _) in enumerate(leaves):
            if not groups or any(a <= j <= b for _, a, b in groups):
                ws.write(top, j, str(h).replace("\n", " "), head)
        for i, r in enumerate(rows, start=top + 1):
            for j, (_, f) in enumerate(leaves):
                v = r.get(f)
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    v = ""
                fmt = rob.get(str(v).strip().lower(), cell) if f in rob_fields else cell
                ws.write(i, j, v, fmt)
        for j, (h, f) in enumerate(leaves):
            texts = [str(h)] + [str(r.get(f, "")) for r in rows]
            width = max(len(line) for t in texts for line in t.split("\n"))
            ws.set_column(j, j, min(max(width + 2, 8), 40))
        ws.freeze_panes(top + 1, 1)
        wb.close()

    return dash.dcc.send_bytes(to_xlsx, filename=filename)

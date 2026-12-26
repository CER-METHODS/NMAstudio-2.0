"""More than one dataset in the data import (pages/setup.py): the datasets added after the first one ("Add another
dataset"), with their format, study ID and intervention columns and effect modifiers; each outcome then says which
dataset it is in (tools/functions_project_setup.__variable_selection). The data of the analysis are put together
from them by tools/multi_data.py.

The first dataset keeps the components of the import of one dataset (datatable-upload2, radio-format,
dataselectors_1, effect_modifier_checkbox). The others are in extra_ds_RUN: [{"id": 2, 3..., "filename",
"contents", "format", "overall": [study ID, intervention(s)], "mods": [columns]}] (kept while the page is open); extra_ds_struct_RUN changes only
when a dataset is added, replaced or removed (the parts of the page of each dataset are then drawn again).
"""

import dash
from dash import html, dcc, callback, Input, Output, State, ALL, MATCH
from dash.exceptions import PreventUpdate

from assets.modal_values import options_format  # type: ignore

FORMAT_NAMES = {o["value"]: o["label"] for o in options_format}


# ---------- the datasets ----------
def extras(store):
    return [d for d in (store or []) if isinstance(d, dict) and d.get("contents")]


def columns_of(d):
    from tools.utils import parse_contents
    try:
        return list(parse_contents(d["contents"], d["filename"]).columns)
    except Exception:
        return []


def overall_fields(fmt):
    """(labels, guess keys) of the study ID and intervention columns of a dataset added."""
    if fmt == "long":
        return ["Study ID", "Intervention"], ["study ID", "treat"]
    return ["Study ID", "Intervention 1", "Intervention 2"], ["studlab", "treat 1", "treat 2"]


def complete(d):
    """A dataset added with its format, study ID and intervention columns chosen."""
    n = len(overall_fields(d.get("format"))[0])
    return bool(d.get("format")) and len(d.get("overall") or []) >= n and all((d.get("overall") or [])[:n])


def dataset_label(k, filename):
    return f"Dataset {k} ({filename})" if filename else f"Dataset {k}"


def dataset_choices(filename1, store, short=False):
    """The datasets an outcome can be in: [{"label", "value"}] (1 = the first dataset); short: "Dataset 2" only (the
    file name on hover), for narrow drop-downs."""
    files = [(1, filename1)] + [(d["id"], d.get("filename")) for d in extras(store)]
    if short:
        return [{"label": html.Span(f"Dataset {k}", title=f or ""), "value": k} for k, f in files]
    return [{"label": dataset_label(k, f), "value": k} for k, f in files]


def format_of(k, fmt1, store):
    if k in (None, 1):
        return fmt1
    for d in extras(store):
        if d["id"] == k:
            return d.get("format")
    return fmt1


def outcome_formats(fmt1, ds_values, store, n):
    """The format of the dataset of each outcome; the format of the first dataset (not a list) with one dataset."""
    if not extras(store):
        return fmt1
    vals = list(ds_values or [])
    return [format_of(vals[i] if i < len(vals) else 1, fmt1, store) for i in range(int(n or 0))]


# ---------- the parts of the page ----------
def upload_block():
    """Card "Upload your dataset": the datasets added, and "Add another dataset"."""
    return html.Div(
        [
            html.Div(id="extra_ds_list", className="setup-extra-list"),
            dcc.Upload(html.Span("+ Add another dataset", className="setup-upload-link"),
                       id="extra_upload", multiple=False, accept=".csv,text/csv", className="setup-extra-upload"),
            html.Div(id="extra_upload_error"),
        ],
        id="extra_ds_block",
        style={"display": "none"},
    )


def same_file(a, b):
    """The same dataset in two uploads: the same bytes, or the same table (columns and values; e.g. the dataset of a
    project reopened in Setup, written again from the saved data, and the original file)."""
    if not a or not b:
        return False
    import base64
    try:
        if base64.b64decode(a.split(",", 1)[1]) == base64.b64decode(b.split(",", 1)[1]):
            return True
    except (IndexError, ValueError):
        return a == b
    import pandas as pd
    from tools.utils import parse_contents
    try:
        x, y = parse_contents(a, "a.csv"), parse_contents(b, "b.csv")
    except Exception:
        return False
    if list(x.columns) != list(y.columns) or x.shape != y.shape:
        return False
    for c in x.columns:
        nx, ny = pd.to_numeric(x[c], errors="coerce"), pd.to_numeric(y[c], errors="coerce")
        if nx.notna().equals(x[c].notna()) and ny.notna().equals(y[c].notna()):   # (numbers: 1 and 1.0 the same)
            if not ((nx - ny).abs().fillna(0) < 1e-9).all() or not nx.isna().equals(ny.isna()):
                return False
        elif not x[c].astype(str).equals(y[c].astype(str)):
            return False
    return True


def stores():
    # (kept while the page is open, as the first dataset in its upload box: not kept, unseen, after the page is left
    # or reloaded; after "Submit" the datasets are kept with the project, raw_data_STORAGE)
    return [dcc.Store(id="extra_ds_RUN", storage_type="memory"),
            dcc.Store(id="extra_ds_struct_RUN", storage_type="memory")]


def _struct(store):
    return [[d["id"], d.get("filename"), len(d.get("contents") or "")] for d in extras(store)]


@callback(
    Output("extra_ds_block", "style"),
    Output("ds1_label", "children"),
    Input("datatable-upload2", "filename"),
    Input("extra_ds_struct_RUN", "data"),
)
def extra_block_shown(filename, struct):
    if not filename:
        return {"display": "none"}, None
    return {}, (html.B("Dataset 1: ") if struct else None)


@callback(
    Output("extra_ds_RUN", "data"),
    Output("extra_ds_struct_RUN", "data"),
    Output("extra_upload", "contents"),
    Output("extra_upload_error", "children"),
    Input("extra_upload", "contents"),
    Input({"type": "xds_replace", "index": ALL}, "contents"),
    Input({"type": "xds_remove", "index": ALL}, "n_clicks"),
    Input("reset_done_RUN", "data"),
    State("extra_upload", "filename"),
    State({"type": "xds_replace", "index": ALL}, "filename"),
    State({"type": "xds_replace", "index": ALL}, "id"),
    State("extra_ds_RUN", "data"),
    State("datatable-upload2", "contents"),
    # ("Replace dataset 2"... at the end of the import, next to "Replace dataset 1")
    Input({"type": "xds_replace_end", "index": ALL}, "contents"),
    State({"type": "xds_replace_end", "index": ALL}, "filename"),
    State({"type": "xds_replace_end", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def extra_datasets(add, replaced, _remove, _reset, add_name, rep_names, rep_ids, store, contents1=None,
                   replaced_end=None, rep_names_end=None, rep_ids_end=None):
    """A dataset added ("Add another dataset"), replaced (another file, its choices kept) or removed."""
    trig = dash.ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "xds_replace_end":   # (the same as Replace in card 2)
        trig = {"type": "xds_replace", "index": trig["index"]}
        replaced, rep_names, rep_ids = replaced_end, rep_names_end, rep_ids_end
    store = extras(store)
    if trig == "reset_done_RUN":
        return [], [], None, None
    not_csv = lambda name: not str(name or "").lower().endswith(".csv")

    def same_as(new, own=None):
        """The dataset with exactly the same file (the same dataset uploaded twice), else None."""
        if same_file(new, contents1):
            return 1
        return next((d["id"] for d in store if d["id"] != own and same_file(new, d.get("contents"))), None)

    def refused(msg):
        return dash.no_update, dash.no_update, None, html.P(msg, className="setup-upload-error")
    if trig == "extra_upload":
        if not add:
            raise PreventUpdate
        if not_csv(add_name):   # (only CSV files)
            return refused(f"\u201c{add_name}\u201d is not a CSV file.")
        if same_as(add):
            return refused(f"\u201c{add_name}\u201d is already uploaded (dataset {same_as(add)}).")
        new_id = max([1] + [d["id"] for d in store]) + 1
        store.append({"id": new_id, "filename": add_name, "contents": add, "format": None, "overall": [], "mods": []})
    elif isinstance(trig, dict) and trig.get("type") == "xds_replace":
        i = [x["index"] for x in rep_ids].index(trig["index"])
        if not replaced[i]:
            raise PreventUpdate
        if not_csv(rep_names[i]):
            return refused(f"\u201c{rep_names[i]}\u201d is not a CSV file.")
        if same_as(replaced[i], own=trig["index"]):
            return refused(f"\u201c{rep_names[i]}\u201d is already uploaded (dataset {same_as(replaced[i], own=trig['index'])}).")
        for d in store:
            if d["id"] == trig["index"]:
                d.update(contents=replaced[i], filename=rep_names[i])
    elif isinstance(trig, dict) and trig.get("type") == "xds_remove":
        if not dash.ctx.triggered[0].get("value"):
            raise PreventUpdate
        store = [d for d in store if d["id"] != trig["index"]]
    else:
        raise PreventUpdate
    return store, _struct(store), None, None


@callback(
    Output("extra_ds_list", "children"),
    Output("extra_ds_formats", "children"),
    Output("extra_ds_overall", "children"),
    Input("extra_ds_struct_RUN", "data"),
    State("extra_ds_RUN", "data"),
)
def extra_parts(_struct_, store):
    """The parts of the page of each dataset added: its file (Replace / Remove), its format, its columns."""
    ds = extras(store)
    files = [html.Div([
        html.B(f"Dataset {d['id']}:", className="setup-file-label"),
        html.Span(d.get("filename") or "", className="ui-filename setup-file-name", title=d.get("filename") or ""),
        html.Span([
            dcc.Upload(html.Span("Replace", className="setup-upload-link"),
                       id={"type": "xds_replace", "index": d["id"]}, multiple=False, accept=".csv,text/csv",
                       className="setup-extra-action"),
            html.Button("Remove", id={"type": "xds_remove", "index": d["id"]}, n_clicks=0,
                        className="setup-upload-link setup-extra-action"),
        ], className="setup-file-actions"),
    ], className="setup-file-row") for d in ds]
    formats = [html.Div([
        html.P(html.B(dataset_label(d["id"], d.get("filename"))), className="setup-extra-title"),
        dcc.RadioItems(id={"type": "xfmt", "index": d["id"]}, options=options_format, value=d.get("format"),
                       className="ui-choices"),
    ], className="setup-extra-format") for d in ds]
    overall = [html.Div([
        html.P(html.B(dataset_label(d["id"], d.get("filename"))), className="setup-extra-title"),
        html.Div(_overall_fields(d, d.get("format"), d.get("overall")), id={"type": "xovr_wrap", "index": d["id"]}),
    ], className="setup-extra-overall") for d in ds]
    return files, formats, overall


def _overall_fields(d, fmt, values=None):
    """The study ID and intervention columns of a dataset added (guessed from the column names at first)."""
    if not fmt:
        return html.P("Select its format first.", className="setup-extra-hint")
    from tools.functions_project_setup import guess_overall
    cols = columns_of(d)
    labels, keys = overall_fields(fmt)
    values = list(values or [])
    if len(values) != len(labels) or not all(v in cols for v in values if v):
        values = guess_overall(cols, keys)
    return html.Div([
        html.Div([
            html.P([lab, html.Span(" *", className="ui-required", title="Required")], className="ui-field-label"),
            dcc.Dropdown(id={"type": "xovr", "index": f"{d['id']}|{j}"}, value=values[j] if j < len(values) else None,
                         options=[{"label": c, "value": c} for c in cols], searchable=True, clearable=True,
                         placeholder="Select column...", className="ui-dropdown"),
        ], className="ui-field") for j, lab in enumerate(labels)
    ], className="ui-field-grid")


@callback(
    Output({"type": "xovr_wrap", "index": MATCH}, "children"),
    Input({"type": "xfmt", "index": MATCH}, "value"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def extra_overall_fields(fmt, store):
    k = dash.ctx.triggered_id["index"]
    for d in extras(store):
        if d["id"] == k:
            same = d.get("format") == fmt
            return _overall_fields(d, fmt, d.get("overall") if same else None)
    raise PreventUpdate


@callback(
    Output("extra_ds_RUN", "data", allow_duplicate=True),
    Input({"type": "xfmt", "index": ALL}, "value"),
    Input({"type": "xovr", "index": ALL}, "value"),
    Input({"type": "xmod", "index": ALL}, "value"),
    State({"type": "xfmt", "index": ALL}, "id"),
    State({"type": "xovr", "index": ALL}, "id"),
    State({"type": "xmod", "index": ALL}, "id"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def extra_choices(fmts, ovrs, mods, fmt_ids, ovr_ids, mod_ids, store):
    """The choices made for each dataset added, kept with it."""
    store = extras(store)
    by_id = {d["id"]: d for d in store}
    # (components just removed, e.g. a dataset removed: no id)
    fmt_ids, ovr_ids, mod_ids = ([i if isinstance(i, dict) else {"index": None} for i in (ids or [])]
                                 for ids in (fmt_ids, ovr_ids, mod_ids))
    for i, v in zip(fmt_ids, fmts):
        if i["index"] in by_id and by_id[i["index"]].get("format") != v:
            by_id[i["index"]].update(format=v, overall=[])
    overall = {}
    for i, v in zip(ovr_ids, ovrs):
        if "|" not in str(i["index"]):
            continue
        k, j = str(i["index"]).split("|")
        overall.setdefault(int(k), {})[int(j)] = v
    for k, vals in overall.items():
        if k in by_id:
            by_id[k]["overall"] = [vals.get(j) for j in range(max(vals) + 1)]
    for i, v in zip(mod_ids, mods):
        if i["index"] in by_id:
            by_id[i["index"]]["mods"] = list(v or [])
    return store


def modifier_groups(store, used_by_dataset):
    """Card "Select potential effect modifiers": the columns of each dataset added that are not used in the earlier
    steps (used_by_dataset: {dataset: columns used})."""
    out = []
    for d in extras(store):
        used = set(d.get("overall") or []) | set(used_by_dataset.get(d["id"]) or [])
        cols = [c for c in columns_of(d) if c not in used]
        out.append(html.Div([
            html.P(html.B(dataset_label(d["id"], d.get("filename"))), className="setup-extra-title"),
            dcc.Checklist(id={"type": "xmod", "index": d["id"]}, options=[{"label": c, "value": c} for c in cols],
                          value=[c for c in (d.get("mods") or []) if c in cols], className="ui-choices"),
        ], className="setup-extra-mods"))
    return out


# ---------- the optional study-level variables, in any dataset (with more than one dataset) ----------
# Study name, intervention class and publication year: a dataset and its column(s) for each (in the import of one
# dataset they are fields of "Select overall variables"; with more than one, those fields are hidden).
OPTIONAL = [("name", "Study name"), ("class", "Intervention class"), ("year", "Publication year")]


def _ds1_optional(fmt1, overall1):
    """The optional columns chosen (or guessed) in the fields of the first dataset: {kind: [column(s)]}."""
    o = list(overall1 or [])
    get = lambda j: o[j] if j < len(o) else None
    if fmt1 == "long":
        return {"name": [get(1)], "class": [get(3)], "year": [get(4)]}
    return {"name": [get(1)], "class": [get(4), get(5)], "year": [get(6)]}


def _cols_and_format(k, contents1, filename1, fmt1, store):
    if k in (None, 1):
        from tools.utils import parse_contents
        try:
            return list(parse_contents(contents1, filename1).columns), fmt1
        except Exception:
            return [], fmt1
    d = next((d for d in extras(store) if d["id"] == k), None)
    return (columns_of(d), d.get("format")) if d else ([], None)


def _optional_columns(kind, k, cols, fmt, values=None):
    """The column drop-down(s) of one optional variable in dataset k (intervention class of a dataset with two
    interventions per row: two columns)."""
    two = kind == "class" and fmt not in (None, "long")
    values = list(values or [])
    opts = [{"label": c, "value": c} for c in cols]
    labels = ["Intervention 1 class", "Intervention 2 class"] if two else [None]
    return [dcc.Dropdown(id={"type": "xopt_col", "index": f"{kind}|{j}"}, options=opts,
                         value=values[j] if j < len(values) and values[j] in cols else None,
                         placeholder=(lab + ": select column..." if lab else "Select column..."), clearable=True,
                         className="ui-dropdown setup-opt-col")
            for j, lab in enumerate(labels)]


@callback(
    Output("extra_ds_optional", "children"),
    Output("select-overall", "className"),
    Input("extra_ds_struct_RUN", "data"),
    Input("radio-format", "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State({"type": "dataselectors_1", "index": ALL}, "value"),
    State("extra_ds_RUN", "data"),
    State({"type": "xopt_ds", "index": ALL}, "value"),
    State({"type": "xopt_ds", "index": ALL}, "id"),
    State({"type": "xopt_col", "index": ALL}, "value"),
    State({"type": "xopt_col", "index": ALL}, "id"),
    State("import_edit_RUN", "data"),
)
def optional_block(struct, fmt1, contents1, filename1, overall1, store, ds_vals, ds_ids, col_vals, col_ids, preset):
    """The optional variables with more than one dataset (the fields of the first dataset hidden)."""
    if not struct or not extras(store):
        return None, "setup-step"
    chosen_ds = {i["index"]: v for i, v in zip(ds_ids or [], ds_vals or [])}
    chosen_cols = {}
    for i, v in zip(col_ids or [], col_vals or []):
        kind, j = i["index"].split("|")
        chosen_cols.setdefault(kind, {})[int(j)] = v
    saved = (preset or {}).get("optional") if isinstance(preset, dict) else None
    ds1 = _ds1_optional(fmt1, overall1)
    choices = dataset_choices(filename1, store, short=True)
    rows = []
    for kind, label in OPTIONAL:
        if kind in chosen_ds:
            k = chosen_ds[kind]
            vals = [chosen_cols.get(kind, {}).get(j) for j in range(2)]
        elif isinstance(saved, dict) and saved.get(kind):
            k, vals = saved[kind].get("dataset"), saved[kind].get("columns")
        else:
            k, vals = 1, ds1[kind]
        cols, fmt = _cols_and_format(k, contents1, filename1, fmt1, store)
        if not any(vals or []):   # (nothing chosen yet: the columns guessed from their names)
            from tools.functions_project_setup import guess_overall
            vals = guess_overall(cols, {"name": ["study name (optional)"], "year": ["year (optional)"],
                                        "class": ["class (optional)"] if fmt == "long"
                                        else ["class 1 (optional)", "class 2 (optional)"]}[kind])
        rows.append(html.Div([
            html.P(f"{label} (optional)", className="ui-field-label"),
            html.Div([
                dcc.Dropdown(id={"type": "xopt_ds", "index": kind}, options=choices, value=k or 1, clearable=False,
                             placeholder="Dataset...", className="ui-dropdown setup-opt-ds"),
                html.Div(_optional_columns(kind, k, cols, fmt, vals), id={"type": "xopt_cols", "index": kind},
                         className="setup-opt-cols"),
            ], className="setup-opt-row"),
        ], className="ui-field"))
    return (html.Div([html.P(html.B("Optional variables (in any dataset)"), className="setup-extra-title"),
                      html.Div(rows, className="ui-field-grid")], className="setup-extra-optional"),
            "setup-step setup-multi")


@callback(
    Output({"type": "xopt_cols", "index": MATCH}, "children"),
    Input({"type": "xopt_ds", "index": MATCH}, "value"),
    State("datatable-upload2", "contents"),
    State("datatable-upload2", "filename"),
    State("radio-format", "value"),
    State("extra_ds_RUN", "data"),
    prevent_initial_call=True,
)
def optional_columns(k, contents1, filename1, fmt1, store):
    """Another dataset for an optional variable: its columns (guessed from their names)."""
    from tools.functions_project_setup import guess_overall
    kind = dash.ctx.triggered_id["index"]
    if not k:
        return []
    cols, fmt = _cols_and_format(k, contents1, filename1, fmt1, store)
    keys = {"name": ["study name (optional)"], "year": ["year (optional)"],
            "class": ["class (optional)"] if fmt == "long" else ["class 1 (optional)", "class 2 (optional)"]}[kind]
    return _optional_columns(kind, k, cols, fmt, guess_overall(cols, keys))


def optional_info(ds_vals, ds_ids, col_vals, col_ids, contents1, filename1, fmt1, overall1, store):
    """The optional variables chosen, for the data of the analysis (tools/multi_data.py): [{"kind", "dataset",
    "format", "study", "treats", "columns", "data"}]; the study and intervention columns are those of the dataset."""
    from tools.utils import parse_contents
    chosen_cols = {}
    for i, v in zip(col_ids or [], col_vals or []):
        kind, j = i["index"].split("|")
        chosen_cols.setdefault(kind, {})[int(j)] = v
    out, settings = [], {}
    for i, k in zip(ds_ids or [], ds_vals or []):
        kind = i["index"]
        cols = [c for _, c in sorted(chosen_cols.get(kind, {}).items())]
        if not k or not any(cols):
            continue
        if k == 1:
            o = list(overall1 or [])
            fmt, cont, fname = fmt1, contents1, filename1
            study, treats = o[0], ([o[2]] if fmt1 == "long" else [o[2], o[3]])
        else:
            d = next((d for d in extras(store) if d["id"] == k), None)
            if d is None:
                continue
            o = list(d.get("overall") or [])
            fmt, cont, fname = d["format"], d["contents"], d["filename"]
            study, treats = o[0], o[1:]
        try:
            df = parse_contents(cont, fname)
        except Exception:
            continue
        keep = [c for c in dict.fromkeys([study] + treats + [c for c in cols if c]) if c in df.columns]
        out.append({"kind": kind, "dataset": k, "format": fmt, "study": study, "treats": treats, "columns": cols,
                    "data": df[keep].to_json(orient="split")})
        settings[kind] = {"dataset": k, "columns": cols}
    return out, settings


@callback(
    Output("extra_replace_end", "children"),
    Input("extra_ds_struct_RUN", "data"),
)
def extra_replace_end(struct):
    """At the end of the import: "Replace dataset 2"... next to "Replace dataset 1" (the file chooser)."""
    return [dcc.Upload(html.Button(f"Replace dataset {k}", className="ui-button ui-button-secondary setup-data-button"),
                       id={"type": "xds_replace_end", "index": k}, multiple=False, accept=".csv,text/csv")
            for k, *_ in (struct or [])]

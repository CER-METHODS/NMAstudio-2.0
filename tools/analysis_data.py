"""The effect measure of each outcome, chosen on Set up analysis (pages/setup_analysis.py), and the data of the
analysis converted with it.

Data per arm (formats "long" and "contrast" of the import) are converted to comparisons by R (meta::pairwise) with an
effect measure. The import keeps them as prepared (net_data_STORAGE["prepared"], columns named, no "data" yet):
"Run analysis" (Set up analysis) and "Use these results" (Import existing results) convert them with the measures
chosen there (convert), and convert them again when a measure is changed. Effect estimates (format "iv"), the demo
project and projects saved before this have no prepared data: their measure is the one of the data (fixed).
"""

import pandas as pd

from tools.effect_measures import MEASURE_NAMES, BINARY_MEASURES, CONTINUOUS_MEASURES

MEASURES = {"binary": list(BINARY_MEASURES), "continuous": list(CONTINUOUS_MEASURES)}


def convertible(net_data):
    """True when the data were imported per arm with their prepared data kept (the measure can be chosen)."""
    return bool(isinstance(net_data, dict) and net_data.get("prepared")
                and net_data.get("format") in ("long", "contrast", "multi"))


def multi(net_data):
    """True for data imported from several datasets (tools/multi_data.py)."""
    return isinstance(net_data, dict) and net_data.get("format") == "multi"


def converted(net_data):
    """True when the data of the analysis (one row per comparison) are there."""
    return bool(isinstance(net_data, dict) and net_data.get("data"))


def info_df(net_data):
    """The data to read the outcomes from: the converted data, else the prepared data (not converted yet)."""
    from tools.utils import get_net_data_json
    try:
        # (all the outcomes: the prepared data of an import per arm, else the data of all the outcomes kept when some
        # were skipped, else the data of the analysis)
        if convertible(net_data) and not multi(net_data):
            return pd.read_json(net_data["prepared"], orient="split", dtype=False, convert_dates=False)
        if isinstance(net_data, dict) and net_data.get("full_data"):
            return pd.read_json(get_net_data_json({"data": net_data["full_data"]}), orient="split")
        if converted(net_data):
            return pd.read_json(get_net_data_json(net_data), orient="split")
    except (ValueError, TypeError, KeyError):
        pass
    return None


def stored_measure(net_df, k):
    col = f"effect_size{k + 1}"
    return str(net_df[col].dropna().iloc[0]) if col in net_df.columns and net_df[col].notna().any() else ""


def estimates(net_data):
    """True for effect estimates imported as such (inverse variance): their measure is chosen on Set up analysis
    (the import keeps one of the type of each outcome: OR binary, MD continuous, HR time to event)."""
    return isinstance(net_data, dict) and net_data.get("format") == "iv"


def measure_choices(net_data, net_df, k):
    """The measures that can be chosen for outcome k (one when fixed)."""
    sm = stored_measure(net_df, k)
    if convertible(net_data) or estimates(net_data):
        for group in MEASURES.values():
            if sm in group:
                return list(group)
    return [sm] if sm else []


def explicit_measure(settings, net_data, net_df, k):
    """The measure chosen on Set up analysis for outcome k (required), or the only one possible; else None."""
    choices = measure_choices(net_data, net_df, k)
    m = ((settings or {}).get("measures") or {}).get(str(k))
    return m if m in choices else (choices[0] if len(choices) == 1 else None)


def chosen_measures(settings, net_data, net_df, n):
    """The measure of each outcome: the one chosen on Set up analysis when it can be chosen, else the stored one."""
    own = (settings or {}).get("measures") or {}
    out = []
    for k in range(n):
        choices = measure_choices(net_data, net_df, k)
        m = own.get(str(k))
        out.append(m if m in choices else stored_measure(net_df, k))
    return out


def reconvert(net_data, measures):
    """net_data with the data converted from the prepared data: when not converted yet, or when a measure differs
    from the one of the converted data (else net_data itself). measures: the measure of each outcome."""
    if not convertible(net_data):
        return net_data
    n = int(net_data.get("n_outcomes") or len(measures))
    if converted(net_data):
        from tools.utils import get_net_data_json
        net_df = pd.read_json(get_net_data_json(net_data), orient="split")
        if all(stored_measure(net_df, k) == m for k, m in enumerate(measures[:n])):
            return net_data
    from tools.functions_modal_SUBMIT_data import convert_prepared
    if multi(net_data):   # several datasets: each converted with its format, then put together
        from tools.multi_data import combine
        data = combine(net_data, list(measures[:n]), convert_prepared)
        new = dict(net_data)
        new["data"] = data.to_json(orient="split")
        return new
    # (no type guessing: the columns as imported, e.g. study IDs "001" stay text)
    prepared = pd.read_json(net_data["prepared"], orient="split", dtype=False, convert_dates=False)
    for k, m in enumerate(measures[:n]):
        if m:
            prepared[f"effect_size{k + 1}"] = m
    data = convert_prepared(prepared, net_data["format"], n)
    new = dict(net_data)
    new["data"] = data.to_json(orient="split")
    new["prepared"] = prepared.to_json(orient="split")
    return new


def nonpositive_means(net_data, k):
    """For a ratio of means (ROM): the number of arms of outcome k with a mean of zero or less (and the number with a
    mean), from the prepared data; ROM needs positive means (meta::pairwise leaves the others out). (0, 0) when not
    known."""
    if not convertible(net_data):
        return 0, 0
    fmt, src = net_data.get("format"), net_data.get("prepared")
    if multi(net_data):   # (the dataset of the outcome, where it is outcome j)
        from tools.multi_data import part_of
        part, j = part_of(net_data, k)
        if part is None or part.get("format") not in ("long", "contrast"):
            return 0, 0
        fmt, src, k = part["format"], part["prepared"], j
    try:
        prepared = pd.read_json(src, orient="split", dtype=False, convert_dates=False)
    except (ValueError, KeyError):
        return 0, 0
    cols = ([f"y{k + 1}"] if fmt == "long" else [f"y1{k + 1}", f"y2{k + 1}"])
    vals = pd.concat([pd.to_numeric(prepared[c], errors="coerce") for c in cols if c in prepared.columns]
                     or [pd.Series(dtype=float)]).dropna()
    return int((vals <= 0).sum()), int(len(vals))


# ---------- outcomes skipped on Set up analysis: the analysis is run on the other outcomes only ----------
# The data of the analysis ("data") then hold the outcomes analysed, numbered 1, 2, ... in their order; the data of all
# the outcomes are kept ("full_data", and "prepared" for data per arm) with their names ("all_names") and the outcomes
# analysed ("analysed": their positions among all the outcomes), so Set up analysis always shows every outcome.

def _outcome_columns(k):
    """The columns of outcome k (1-based) in the data of the analysis."""
    return ([f"{p}{k}" for p in ("TE", "seTE", "event1", "event2", "n1", "n2", "effect_size")]
            + [f"outcome{k}_direction", f"rob_o{k}", f"indir_o{k}"])


def all_names(net_data, names):
    """The names of all the outcomes (also the skipped ones)."""
    nd = net_data if isinstance(net_data, dict) else {}
    return list(nd.get("all_names") or names or [])


def analysed(net_data, n_all):
    """Positions (among all the outcomes) of the outcomes analysed by the last run."""
    nd = net_data if isinstance(net_data, dict) else {}
    a = nd.get("analysed")
    return [int(x) for x in a] if isinstance(a, list) and a else list(range(int(n_all)))


def subset_outcomes(df, keep, n_all):
    """The data with the outcomes `keep` only (positions among all the outcomes, 0-based), numbered 1, 2, ..."""
    rename, drop = {}, []
    for k in range(1, int(n_all) + 1):
        old_cols = [c for c in _outcome_columns(k) if c in df.columns]
        if (k - 1) in keep:
            j = keep.index(k - 1) + 1
            rename.update({old: new for old, new in zip(_outcome_columns(k), _outcome_columns(j)) if old in df.columns})
        else:
            drop += old_cols
    out = df.drop(columns=drop).rename(columns=rename)
    if "rob" in out.columns and "rob_o1" in out.columns:   # ("rob": the risk of bias of the first outcome)
        out["rob"] = out["rob_o1"]
    return out


def build_analysis_data(net_data, measures_all, keep):
    """net_data for the analysis: all the outcomes converted to their measures (data per arm), then the outcomes
    `keep` only. measures_all: the measure of each outcome (all of them)."""
    nd = dict(net_data)
    full_json = nd.get("full_data") or nd.get("data")
    if convertible(nd):
        base = reconvert(dict(nd, data=full_json) if full_json else {k: v for k, v in nd.items() if k != "data"},
                         measures_all)
        full_json = base["data"]
        nd["prepared"] = base["prepared"]
    from tools.utils import get_net_data_json
    df = pd.read_json(get_net_data_json({"data": full_json}), orient="split")
    n_all = len(measures_all)
    if estimates(nd):   # effect estimates: the measure chosen for each outcome (the estimates are used as given)
        for k, m in enumerate(measures_all):
            if m and f"effect_size{k + 1}" in df.columns:
                df[f"effect_size{k + 1}"] = m
        full_json = df.to_json(orient="split")
    data = df if list(keep) == list(range(n_all)) else subset_outcomes(df, list(keep), n_all)
    nd.update(data=data.to_json(orient="split"), full_data=full_json, analysed=list(keep))
    return nd


def remap_outcomes(cinema_eval, reports, filenames, prev, new):
    """The CINeMA evaluation and the uploaded CINeMA reports (by outcome position) moved from the outcomes analysed
    before (prev: positions among all the outcomes) to the new ones; those of an outcome no longer analysed are put
    aside (cinema_eval["_skipped"]) and come back if it is analysed again. Caches keyed by outcome ("sl|0|...") are
    dropped (computed again)."""
    ev = dict(cinema_eval or {})
    stash = {str(k): dict(v) for k, v in (ev.pop("_skipped", None) or {}).items()}
    reports, filenames = list(reports or []), list(filenames or [])

    def old_pos(orig):
        return prev.index(orig) if orig in prev else None

    out = {}
    for key, val in ev.items():
        if isinstance(val, dict) and val and all(str(x).isdigit() for x in val):
            for orig in prev:                     # put aside: the outcomes no longer analysed
                if orig not in new and str(old_pos(orig)) in val:
                    stash.setdefault(str(orig), {}).setdefault("eval", {})[key] = val[str(old_pos(orig))]
            moved = {}
            for j, orig in enumerate(new):
                if old_pos(orig) is not None and str(old_pos(orig)) in val:
                    moved[str(j)] = val[str(old_pos(orig))]
                elif key in (stash.get(str(orig), {}).get("eval") or {}):
                    moved[str(j)] = stash[str(orig)]["eval"][key]
            out[key] = moved
        elif isinstance(val, dict) and any("|" in str(x) for x in val):
            continue                              # (caches by outcome: computed again)
        else:
            out[key] = val
    new_reports, new_files = [], []
    for orig in prev:
        if orig not in new and old_pos(orig) < len(reports):
            stash.setdefault(str(orig), {})["report"] = reports[old_pos(orig)]
            stash[str(orig)]["filename"] = filenames[old_pos(orig)] if old_pos(orig) < len(filenames) else None
    for orig in new:
        p = old_pos(orig)
        if p is not None:
            new_reports.append(reports[p] if p < len(reports) else None)
            new_files.append(filenames[p] if p < len(filenames) else None)
        else:
            new_reports.append(stash.get(str(orig), {}).get("report"))
            new_files.append(stash.get(str(orig), {}).get("filename"))
    for orig in new:                              # (back in the analysis: no longer aside)
        stash.pop(str(orig), None)
    if stash:
        out["_skipped"] = stash
    return out, new_reports, new_files

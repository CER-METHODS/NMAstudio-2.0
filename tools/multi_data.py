"""Data imported from several datasets (pages/setup.py): the outcomes of each dataset converted with its own format,
then put together in the data of the analysis (one row per comparison of each study: studlab, treat1, treat2, the
columns of each outcome), and the effect modifiers taken from the dataset they were chosen in.

net_data_STORAGE of such an import (format "multi"):
    "parts":  [{"dataset": d, "format": f, "prepared": json, "outcomes": [k, ...]}, ...]: the data of each dataset
              with outcomes (prepared as by the import of one dataset, its outcomes numbered 1, 2, ... in it), and the
              positions of its outcomes among all the outcomes (0-based);
    "mods":   [{"dataset": d, "format": f, "study": col, "treats": [col(s)], "columns": {col: name}, "data": json}]:
              the effect modifiers of each dataset (name: the column in the data of the analysis);
    "prepared": the parts and modifiers as one text (so that code keyed on the prepared data still works);
    "data":   the data of the analysis, from combine().
The comparisons of the datasets are matched by study ID and the two interventions; a comparison given in the other
order (B vs A) is turned around (the sign of its effects, and its arms, swapped).
"""

import json

import numpy as np
import pandas as pd

KEY = ("studlab", "treat1", "treat2")


def outcome_columns(k):
    """The columns of outcome k (1-based) in the data of the analysis (as tools/analysis_data._outcome_columns)."""
    return ([f"{p}{k}" for p in ("TE", "seTE", "event1", "event2", "n1", "n2", "effect_size")]
            + [f"outcome{k}_direction", f"rob_o{k}", f"indir_o{k}"])


# the columns of one comparison that belong to each of its two arms (swapped when the comparison is turned around)
_ARM_PAIRS = [("treat1", "treat2"), ("treat_class1", "treat_class2"), ("treat.orig1", "treat.orig2")]


def _renumber(df, outcomes):
    """The outcome columns of a converted part (numbered 1, 2, ... in its dataset) numbered as among all outcomes."""
    rename = {}
    for j, k in enumerate(outcomes, start=1):
        rename.update({a: b for a, b in zip(outcome_columns(j), outcome_columns(k + 1)) if a in df.columns})
    return df.rename(columns=rename)


def _key_text(df):
    return df["studlab"].astype(str) + "\x1f" + df["treat1"].astype(str) + "\x1f" + df["treat2"].astype(str)


def _turn(df, rows, outcome_ks):
    """The comparisons `rows` turned around (B vs A): interventions and their arms swapped, effects negated."""
    df = df.copy()
    pairs = list(_ARM_PAIRS)
    for k in outcome_ks:
        pairs += [(f"event1{k}", f"event2{k}"), (f"n1{k}", f"n2{k}")]
        if f"TE{k}" in df.columns:
            df.loc[rows, f"TE{k}"] = -pd.to_numeric(df.loc[rows, f"TE{k}"], errors="coerce")
    for a, b in pairs:
        if a in df.columns and b in df.columns:
            va, vb = df.loc[rows, a].copy(), df.loc[rows, b].copy()
            df.loc[rows, a], df.loc[rows, b] = vb.values, va.values
    return df


def merge_outcomes(frames):
    """The converted parts put together: frames = [(converted data, outcome positions)], the first one the base.
    A comparison of a later part matched (same study and interventions, in either order) gets its outcome columns in
    the row of the base; one not matched is added as a new row (with its study-level columns)."""
    base = None
    for df, outcomes in frames:
        if df is None or df.empty:
            continue
        df = _renumber(df.reset_index(drop=True), outcomes)
        ks = [k + 1 for k in outcomes]
        if base is None:
            base = df
            continue
        cols_k = [c for k in ks for c in outcome_columns(k) if c in df.columns]
        for c in KEY:   # (the same type as in the base, e.g. study IDs as text)
            if c in base.columns and base[c].dtype == object and df[c].dtype != object:
                df[c] = df[c].astype(str)
        # the comparisons given in the other order in the base: turned around
        base_keys = set(_key_text(base))
        rev = (df["studlab"].astype(str) + "\x1f" + df["treat2"].astype(str) + "\x1f" + df["treat1"].astype(str))
        turn = rev.isin(base_keys) & ~_key_text(df).isin(base_keys)
        if turn.any():
            df = _turn(df, turn, ks)
        df["_key"] = _key_text(df)
        base["_key"] = _key_text(base)
        hit = df["_key"].isin(set(base["_key"]))
        # matched: the outcome columns of the part in the rows of the base
        if hit.any():
            add = df.loc[hit, ["_key"] + cols_k].drop_duplicates("_key").set_index("_key")
            for c in cols_k:
                base[c] = base["_key"].map(add[c]) if c not in base.columns else \
                    base[c].where(base[c].notna(), base["_key"].map(add[c]))
        # not matched: new rows (the columns the base has, and the outcome columns)
        new = df.loc[~hit]
        if not new.empty:
            keep = [c for c in new.columns if c in base.columns or c in cols_k]
            base = pd.concat([base, new[keep]], ignore_index=True, sort=False)
        base = base.drop(columns=["_key"])
    return base


def modifier_values(net_df, mod):
    """The values of the effect modifiers of one dataset for each row (comparison) of the data of the analysis:
    {name: values}. Data per comparison (wide / inverse variance): the row of the same study and interventions (in
    either order); data per arm (long): the arm of the first intervention, as with one dataset."""
    try:
        raw = pd.read_json(mod["data"], orient="split", dtype=False, convert_dates=False)
    except (ValueError, KeyError, TypeError):
        return {}
    study, treats = mod.get("study"), list(mod.get("treats") or [])
    s = net_df["studlab"].astype(str)
    out = {}
    for col, name in (mod.get("columns") or {}).items():
        if col not in raw.columns or study not in raw.columns:
            continue
        if mod.get("format") == "long" and treats:
            arm = dict(zip(raw[study].astype(str) + "\x1f" + raw[treats[0]].astype(str), raw[col]))
            out[name] = (s + "\x1f" + net_df["treat1"].astype(str)).map(arm)
        elif len(treats) >= 2:
            r = raw[study].astype(str)
            fwd = dict(zip(r + "\x1f" + raw[treats[0]].astype(str) + "\x1f" + raw[treats[1]].astype(str), raw[col]))
            bwd = dict(zip(r + "\x1f" + raw[treats[1]].astype(str) + "\x1f" + raw[treats[0]].astype(str), raw[col]))
            k = s + "\x1f" + net_df["treat1"].astype(str) + "\x1f" + net_df["treat2"].astype(str)
            v = k.map(fwd)
            out[name] = v.where(v.notna(), k.map(bwd))
    return out


def apply_info(df, info):
    """An optional study-level variable from the dataset chosen for it: the study name ("study_name") or the year
    ("year") of each study, or the class of each intervention ("treat_class1", "treat_class2")."""
    try:
        raw = pd.read_json(info["data"], orient="split", dtype=False, convert_dates=False)
    except (ValueError, KeyError, TypeError):
        return df
    cols = [c for c in info.get("columns") or [] if c and c in raw.columns]
    study, treats = info.get("study"), [t for t in info.get("treats") or [] if t in raw.columns]
    if not cols:
        return df
    df = df.copy()
    if info["kind"] in ("name", "year") and study in raw.columns:
        values = raw[[study, cols[0]]].dropna().drop_duplicates(study)
        m = dict(zip(values[study].astype(str), values[cols[0]]))
        df["study_name" if info["kind"] == "name" else "year"] = df["studlab"].astype(str).map(m)
    elif info["kind"] == "class" and treats:
        pairs = list(zip(treats, cols)) if len(treats) > 1 and len(cols) > 1 else [(treats[0], cols[0])]
        m = {}
        for t, c in pairs:
            for tv, cv in zip(raw[t].astype(str), raw[c]):
                if pd.notna(cv) and tv not in m:
                    m[tv] = cv
        df["treat_class1"] = df["treat1"].astype(str).map(m)
        df["treat_class2"] = df["treat2"].astype(str).map(m)
    return df


def combine(net_data, measures, convert):
    """The data of the analysis of an import from several datasets: each part converted with the measures of its
    outcomes (convert(prepared, format, number of outcomes) -> data), put together, with the effect modifiers."""
    frames = []
    for part in net_data.get("parts") or []:
        prepared = pd.read_json(part["prepared"], orient="split", dtype=False, convert_dates=False)
        outs = list(part.get("outcomes") or [])
        for j, k in enumerate(outs, start=1):
            m = measures[k] if k < len(measures) else None
            if m:
                prepared[f"effect_size{j}"] = m
        frames.append((convert(prepared, part["format"], len(outs)), outs))
    df = merge_outcomes(frames)
    if df is None:
        return None
    for mod in net_data.get("mods") or []:
        for name, values in modifier_values(df, mod).items():
            df[name] = values.values
    for info in net_data.get("info") or []:
        df = apply_info(df, info)
    if "rob" not in df.columns or df["rob"].isna().all():
        robs = [c for c in (f"rob_o{k + 1}" for k in range(len(measures))) if c in df.columns]
        df["rob"] = df[robs[0]] if robs else np.nan
    return df


def part_of(net_data, k):
    """(part, position of outcome k in its dataset, 0-based) of an import from several datasets; (None, None)."""
    for part in (net_data or {}).get("parts") or []:
        outs = list(part.get("outcomes") or [])
        if k in outs:
            return part, outs.index(k)
    return None, None


def stamp(parts, mods, info=None):
    """One text of the parts, modifiers and optional variables (net_data["prepared"] of an import from several
    datasets)."""
    return json.dumps({"parts": parts, "mods": mods, "info": info or []}, sort_keys=True)


def raw_json_for_outcome(raw_data, net_data, outcome_idx):
    """The uploaded data the outcome (position among the outcomes analysed) is in: with more than one dataset, the
    dataset of the outcome; else the dataset uploaded (raw_data["data"])."""
    if not isinstance(raw_data, dict):
        return None
    ds = raw_data.get("outcome_datasets")
    if not ds or not raw_data.get("extra"):
        return raw_data.get("data")
    analysed = (net_data or {}).get("analysed") if isinstance(net_data, dict) else None
    i = int(outcome_idx or 0)
    orig = analysed[i] if isinstance(analysed, list) and i < len(analysed) else i
    k = ds[orig] if orig < len(ds) else 1
    if k in (None, 1):
        return raw_data.get("data")
    for e in raw_data["extra"]:
        if e.get("id") == k:
            return e.get("data")
    return raw_data.get("data")

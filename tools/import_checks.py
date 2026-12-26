"""Checks of the uploaded dataset before "Submit and setup analysis" (pages/setup.py), and the corrections made in
NMAstudio (one-click renames, the data editor).

The file is read as text (every value as written in it), so that a correction changes only the cells corrected and
the file is written back (a CSV, UTF-8, comma-separated) into the uploaded contents: every later step reads it as
before (tools/utils.parse_contents).

Checks:
- names of interventions, and study IDs, that are possibly the same (differing only in capitals, spaces, underscores,
  hyphens or dots, e.g. "PBO" / "pbo", "ACCEPT_2010" / "ACCEPT 2010"): the analysis would take them as different;
- long format: studies with only one arm (no comparison: left out of the analysis), often a study ID mistyped.
"""

import base64
import io
import re
from collections import Counter

import pandas as pd

_ENCODINGS = ("utf-8", "unicode-escape", "ISO-8859-1")
_DELIMITERS = (",", ";", "\t")


def read_text(contents, filename):
    """The uploaded CSV with every value as text (as written in the file; empty cells ""), with the encoding and
    delimiter found as in tools/utils.parse_contents; None when it cannot be read (or is not a CSV)."""
    if not contents or not filename or "csv" not in str(filename).lower():
        return None
    try:
        decoded = base64.b64decode(contents.split(",", 1)[1])
    except (IndexError, ValueError):
        return None
    for enc in _ENCODINGS:
        for sep in _DELIMITERS:
            try:
                df = pd.read_csv(io.StringIO(decoded.decode(enc, errors="ignore")), sep=sep, dtype=str,
                                 keep_default_na=False, na_filter=False)
            except Exception:
                continue
            if len(df.columns) > 1:
                return df
    return None


def to_contents(df):
    """The text table as uploaded contents (a data URL of a UTF-8 CSV)."""
    csv = df.to_csv(index=False)
    return "data:text/csv;base64," + base64.b64encode(csv.encode("utf-8")).decode("ascii")


def _key(value):
    """The name compared: without capitals, spaces, underscores, hyphens and dots."""
    return re.sub(r"[\s_\-.]+", "", str(value)).lower()


def near_groups(values, ignored=()):
    """Names possibly the same: [[(name, number of rows), ...] most rows first], for each group of two or more
    different names with the same key (ignored: keys the user marked as different)."""
    counts = Counter(v for v in values if str(v).strip() != "")
    groups = {}
    for name, n in counts.items():
        groups.setdefault(_key(name), []).append((name, n))
    return [sorted(g, key=lambda x: (-x[1], x[0])) for k, g in sorted(groups.items())
            if len(g) > 1 and k not in set(ignored or ())]


def columns_of(fmt, overall):
    """(study ID column, [intervention columns]) chosen in "Select overall variables" (order of the card: long: study
    ID, study name, intervention...; wide / inverse variance: study ID, study name, intervention 1, 2...)."""
    overall = list(overall or [])
    study = overall[0] if overall else None
    treats = [overall[2]] if fmt == "long" and len(overall) > 2 else list(overall[2:4])
    return study, [c for c in treats if c]


def check(df, fmt, overall, ignored=()):
    """The checks of the dataset: {"treat": groups, "study": groups, "single": [studies with one arm]}."""
    study, treats = columns_of(fmt, overall)
    out = {"treat": [], "study": [], "single": []}
    if df is None:
        return out
    treats = [c for c in treats if c in df.columns]
    if treats:
        out["treat"] = near_groups([v for c in treats for v in df[c]], ignored)
    if study and study in df.columns:
        # (the number of rows of each: arms in long format, comparisons otherwise)
        out["study"] = near_groups(list(df[study]), ignored)
        if fmt == "long":   # (a study with one arm: no comparison)
            arms = df[study][df[study].str.strip() != ""].value_counts()
            out["single"] = sorted(arms[arms == 1].index.tolist(), key=str)
    return out


def rename(df, columns, old, new):
    """The table with the values `old` (a list) of the columns replaced by `new`; (table, number of cells changed)."""
    df = df.copy()
    n = 0
    for c in columns:
        if c in df.columns:
            hit = df[c].isin(list(old))
            n += int(hit.sum())
            df.loc[hit, c] = new
    return df, n


def changed_cells(before, after):
    """The number of cells that differ between two text tables of the same shape (else None)."""
    if before is None or after is None or before.shape != after.shape or list(before.columns) != list(after.columns):
        return None
    return int((before.values != after.values).sum())

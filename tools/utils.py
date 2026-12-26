import os, shutil, pickle, base64, io
import string
import random
from pandas.api.types import is_numeric_dtype
import pandas as pd
from dash.exceptions import PreventUpdate

# Monkey patch for pandas 2.0+ compatibility with rpy2
# rpy2's pandas2ri uses iteritems() which was removed in pandas 2.0
if not hasattr(pd.DataFrame, "iteritems"):
    pd.DataFrame.iteritems = pd.DataFrame.items
if not hasattr(pd.Series, "iteritems"):
    pd.Series.iteritems = pd.Series.items

# from tools.PATHS import __SESSIONS_FOLDER, YESTERDAY
from assets.effect_sizes import *

# ---------R2Py Resources --------------------------------------------------------------------------------------------#
import rpy2
from rpy2.robjects import (
    pandas2ri,
)  # Define the R script and loads the instance in Python

# pandas2ri.activate()
import rpy2.robjects as ro
import rpy2.rinterface_lib as rlib
from rpy2.robjects.conversion import localconverter
# import plotly.express as px

import rpy2.robjects.packages as rpackages
from rpy2.robjects.vectors import StrVector


# utils = rpackages.importr('base')

# # import R's utility package
# utils = rpackages.importr('utils')

# # select a mirror for R packages
# utils.chooseCRANmirror(ind=1) # select the first mirror in the list

# # R package names
# packnames = ("dplyr","tidyverse", "metafor","netmeta")

# # R vector of strings
# from rpy2.robjects.vectors import StrVector

# # Selectively install what needs to be install.
# # We are fancy, just because we can.
# names_to_install = [x for x in packnames if not rpackages.isinstalled(x)]
# if len(names_to_install) > 0:
#     utils.install_packages(StrVector(names_to_install))


r = ro.r
r["source"]("R_Codes/all_R_functions.R")  # Loading the function we have defined in R.

# R is not thread-safe and Dash runs callbacks in parallel threads: every call into R goes through this lock (two at
# once crashed R, e.g. the CINeMA contributions, which take a while, and another computation started meanwhile)
import threading


class _RLockQueue:
    """R_LOCK: a reentrant lock (used as "with R_LOCK:") that serves the users first come, first served.

    An analysis ("Run analysis") is a chain of requests (the steps of the analysis window), each with several R calls.
    With a plain lock every waiting request had the same chance after each R call, so the analyses of many users at
    once advanced together and all finished at the end. Here:
    - every user (cookie nma_cid, tools/r_queue.py) has a place in the queue: the time of their first request. Their
      next requests keep it while they are active (a request within KEEP seconds of the last, and at most MAX_KEEP
      seconds after they first got R), so the steps of their analysis go before the users who came later;
    - after a user's request, R is kept for them for RESERVE seconds (only when others are waiting): the time for the
      browser to send the next step;
    - requests without a user (none at start-up) take their place when they come.
    When a request has to wait for another user, it says so, with the number of users ahead (tools/r_queue.py: the
    analysis window shows it)."""

    KEEP = 30
    MAX_KEEP = 600
    RESERVE = 1.0

    def __init__(self):
        import itertools
        self._cond = threading.Condition(threading.Lock())
        self._owner = None      # the thread with R
        self._depth = 0         # (reentrant: its nested "with R_LOCK:")
        self._holder = None     # the user of that thread
        self._waiting = []      # [place, order of arrival, thread, user] of the waiting requests
        self._order = itertools.count()
        self._places = {}       # user: {"place": time, "last": time, "started": time they first got R, or None}
        self._reserved = None   # (user, until): R kept for the next step of that user

    def _place(self, cid, now):
        if cid is None:
            return now
        p = self._places.get(cid)
        active = cid == self._holder or any(w[3] == cid for w in self._waiting)
        if p and (active or now - p["last"] <= self.KEEP) and (
                p["started"] is None or now - p["started"] <= self.MAX_KEEP):
            p["last"] = now
            return p["place"]
        self._places[cid] = {"place": now, "last": now, "started": None}
        return now

    def _ahead(self, entry):
        """The number of other users before this request (the one with R included)."""
        cid = entry[3]
        users = {w[3] if w[3] is not None else ("-", w[1]) for w in self._waiting if w < entry and w[3] != cid}
        if self._owner is not None and self._holder != cid:
            users.add(self._holder if self._holder is not None else "-")
        if self._reserved is not None and self._reserved[0] != cid:   # (between two steps of that user)
            users.add(self._reserved[0])
        return len(users)

    def __enter__(self):
        from tools import r_queue
        import time
        me = threading.get_ident()
        cid = r_queue.client_id()
        with self._cond:
            if self._owner == me:
                self._depth += 1
                return self
            entry = [self._place(cid, time.time()), next(self._order), me, cid]
            self._waiting.append(entry)
            path, got = None, False
            try:
                while True:
                    now = time.time()
                    res = self._reserved
                    held = res is not None and res[0] != cid and now < res[1]
                    if self._owner is None and not held and min(self._waiting) is entry:
                        break
                    # (waiting for other users only: not while only this user's own requests are before this one,
                    # e.g. the next step of the same analysis just after the previous one ended)
                    ahead = self._ahead(entry) if cid else 0
                    if ahead > 0:
                        if path is None:
                            path = r_queue.mark(cid)
                        if path:
                            r_queue.update(path, ahead)
                    elif path:
                        r_queue.unmark(path)
                        path = None
                    self._cond.wait(timeout=(res[1] - now) if held else None)
                got = True
            finally:
                self._waiting.remove(entry)
                if path:
                    r_queue.unmark(path)
                if not got:
                    self._cond.notify_all()
            self._owner, self._depth, self._holder, self._reserved = me, 1, cid, None
            if cid in self._places and self._places[cid]["started"] is None:
                self._places[cid]["started"] = time.time()
        return self

    def __exit__(self, *exc):
        import time
        with self._cond:
            self._depth -= 1
            if self._depth == 0:
                now, cid = time.time(), self._holder
                if cid in self._places:
                    self._places[cid]["last"] = now
                # R kept for this user's next step, when others are waiting for it
                if cid is not None and any(w[3] != cid for w in self._waiting):
                    self._reserved = (cid, now + self.RESERVE)
                self._owner = self._holder = None
                for k in [k for k, p in self._places.items() if now - p["last"] > self.KEEP and k != cid and
                          not any(w[3] == k for w in self._waiting)]:
                    del self._places[k]
                self._cond.notify_all()
        return False


R_LOCK = _RLockQueue()


def _r_locked(fn):
    """The whole call (conversion to R, R, conversion back) under R_LOCK."""
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with R_LOCK:
            return fn(*args, **kwargs)
    return wrapper
run_NetMeta_r = ro.globalenv["run_NetMeta_new"]  # Get run_NetMeta from R
league_table_r = ro.globalenv["league_rank_new"]  # Get league_table from R
league_table_r_both = ro.globalenv["league_both"]  # Get league_table_both from R
pairwise_forest_r = ro.globalenv["pairwise_forest_new"]  # Get pairwise_forest from R
funnel_plot_r = ro.globalenv["funnel_funct_new"]  # Get pairwise_forest from R
run_pairwise_data_long_r = ro.globalenv[
    "get_pairwise_data_long_new"
]  # Get pairwise data from long format from R
run_pairwise_data_contrast_r = ro.globalenv[
    "get_pairwise_data_contrast_new"
]  # Get pairwise data from contrast format from R


## read R console for printing errors
def my_consoleread(promp: str) -> str:
    custom_prompt = f"R is asking this: {promp}"
    return input(custom_prompt)


def print_console_error():
    rlib.callbacks.consoleread = my_consoleread


def _process_rob_column(df):
    """Risk of bias as numbers (l/m/h, low/medium/high or 1/2/3 -> 1/2/3): the general "rob" column and the
    risk of bias of each outcome (rob_o1, rob_o2, ...). "rob" is created (empty) if missing."""
    import re as _re
    if "rob" not in df.columns:
        df["rob"] = np.nan
    for col in [c for c in df.columns if c == "rob" or _re.fullmatch(r"rob_o\d+", str(c))]:
        values = (
            df[col].astype("string").str.lower().str.strip()
            .replace({"low": "l", "medium": "m", "some concerns": "m", "high": "h"})
            .replace({"l": 1, "m": 2, "h": 3})
        )
        # numeric type avoids encoding issues with rpy2
        df[col] = pd.to_numeric(values, errors="coerce")
    return df


def rob_column(df, outcome_idx):
    """Name of the risk-of-bias column of an outcome (0-based): its own (rob_o<k>) when given in Setup,
    otherwise the general "rob" column (older projects)."""
    name = f"rob_o{int(outcome_idx or 0) + 1}"
    if name in df.columns and df[name].notna().any():
        return name
    return "rob"


def study_names(df):
    """Study ID -> study name, when a study name column was chosen in Setup (empty dict otherwise)."""
    if "study_name" not in df.columns or "studlab" not in df.columns:
        return {}
    sub = df[["studlab", "study_name"]].dropna().drop_duplicates("studlab")
    return {str(a): str(b) for a, b in zip(sub["studlab"], sub["study_name"]) if str(b).strip()}


def modifier_name(var, names=None):
    """The name shown for an effect modifier: the user's own name (typed in the effect modifier cards of
    NMA-KIT, kt_modifier_names), else the variable name."""
    own = names.get(var) if isinstance(names, dict) else None
    return own or str(var)


def validate_link(value):
    """
    Validate and sanitize a link (Setup: protocol; NMA-KIT: publication).
    Accepts: http/https URLs, DOI formats (doi:10.xxx or 10.xxx/yyy)
    Returns (sanitized_url, is_valid, error_message)
    """
    import re
    from urllib.parse import urlparse
    if not value:
        return None, False, "URL cannot be empty"

    # Strip whitespace
    url = value.strip()

    # Basic length check
    if len(url) < 5:
        return None, False, "URL/DOI is too short"
    if len(url) > 2000:
        return None, False, "URL/DOI is too long"

    # Check for DOI format (doi:10.xxxx/yyyy or just 10.xxxx/yyyy)
    # DOI pattern: 10.prefix/suffix where prefix is 4+ digits
    doi_pattern = r"^(doi:)?(10\.\d{4,}(?:\.\d+)*/\S+)$"
    doi_match = re.match(doi_pattern, url, re.IGNORECASE)
    if doi_match:
        # Convert DOI to https://doi.org/ URL
        doi_id = doi_match.group(2)
        url = f"https://doi.org/{doi_id}"
        return url, True, None

    # Parse URL
    try:
        parsed = urlparse(url)

        # If no scheme, auto-prefix https://
        if not parsed.scheme:
            url = "https://" + url
            parsed = urlparse(url)
        # If scheme exists but is not http/https, reject
        elif parsed.scheme not in ("http", "https"):
            return None, False, "URL must use http or https (or DOI format)"

        # Check netloc (domain)
        if not parsed.netloc:
            return None, False, "Invalid URL format"

        # Basic domain validation
        domain_pattern = r"^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?)*\.[a-zA-Z]{2,}(:\d+)?$"
        if not re.match(domain_pattern, parsed.netloc):
            return None, False, "Invalid domain in URL"

        return url, True, None

    except Exception:
        return None, False, "Invalid URL format"


@_r_locked
def apply_r_func(func, df):
    """Apply R function with proper conversion context for threading."""
    df = _process_rob_column(df)

    # Convert DataFrame to R object
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))

    # Call R function (outside converter context to avoid recursion issues)
    with R_LOCK:
        func_r_res = func(dat=df_r)
    r_result = pandas2ri.rpy2py(func_r_res)

    if isinstance(r_result, ro.vectors.ListVector):
        # Convert list elements with proper converter context
        with localconverter(ro.default_converter + pandas2ri.converter):
            leaguetable, pscores, consist, netsplit, netsplit_all = (
                ro.conversion.rpy2py(rf) for rf in r_result
            )
        return leaguetable, pscores, consist, netsplit, netsplit_all
    else:
        # r_result should be a pandas DataFrame after conversion
        if hasattr(r_result, "reset_index"):
            return r_result.reset_index(drop=True)
        else:
            return r_result


@_r_locked
def r_options(opts):
    """The options of the analysis (tools/analysis_options.py) as an R named list (None: the defaults)."""
    if not opts:
        return ro.NULL
    return ro.ListVector({k: ro.StrVector([str(v)]) for k, v in opts.items() if v not in (None, "")})


@_r_locked   # (the conversions too: two users' conversions at once broke rpy2, "Conversion 'rpy2py' not defined")
def apply_r_func_new(func, df, i, opts=None):
    """Apply R function with outcome index and proper conversion context. opts: the options of the analysis for the
    outcome (Set up analysis; tools/analysis_options.options_for), passed to R when given."""
    df = _process_rob_column(df)

    # Convert DataFrame to R object
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))

    # Call R function (outside converter context to avoid recursion issues)
    with R_LOCK:
        func_r_res = func(dat=df_r, i=i, opts=r_options(opts)) if opts else func(dat=df_r, i=i)
    r_result = pandas2ri.rpy2py(func_r_res)

    if isinstance(r_result, ro.vectors.ListVector):
        # Convert list elements with proper converter context
        with localconverter(ro.default_converter + pandas2ri.converter):
            leaguetable, pscores, consist, netsplit, netsplit_all = (
                ro.conversion.rpy2py(rf) for rf in r_result
            )
        return leaguetable, pscores, consist, netsplit, netsplit_all
    else:
        # r_result should be a pandas DataFrame after conversion
        if hasattr(r_result, "reset_index"):
            return r_result.reset_index(drop=True)
        else:
            return r_result


@_r_locked
def apply_r_func_new_lt(func, df, i, j, opts=None, opts2=None):
    """Apply R function for league table with proper conversion context (opts, opts2: the options of the two
    outcomes)."""
    df = _process_rob_column(df)

    # Convert DataFrame to R object
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))

    # Call R function (outside converter context to avoid recursion issues)
    with R_LOCK:
        func_r_res = func(dat=df_r, i=i, j=j, opts=r_options(opts), opts2=r_options(opts2))
    r_result = pandas2ri.rpy2py(func_r_res)

    if isinstance(r_result, ro.vectors.ListVector):
        # Convert list elements with proper converter context
        with localconverter(ro.default_converter + pandas2ri.converter):
            leaguetable = [ro.conversion.rpy2py(rf) for rf in r_result]
        # If it's a list of DataFrames, ensure they're properly converted
        if len(leaguetable) > 0 and isinstance(leaguetable[0], pd.DataFrame):
            # For league table with 2 outcomes, return the combined table (usually the last one)
            return leaguetable[-1]
        return leaguetable
    else:
        # r_result should be a pandas DataFrame after conversion
        if hasattr(r_result, "reset_index"):
            return r_result.reset_index(drop=True)
        else:
            return r_result


# def apply_r_func_two_outcomes(func, df):
#     df['rob'] = df['rob'].astype("string")
#     df['rob'] = (df['rob'].str.lower()
#                  .str.strip()
#                  .replace({'low': 'l', 'medium': 'm', 'high': 'h'})
#                  .replace({'l': 1, 'm': 2, 'h': 3}))
#     with localconverter(ro.default_converter + pandas2ri.converter):
#         df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
#     func_r_res = func(dat=df_r, outcome2=True)
#     r_result = pandas2ri.rpy2py(func_r_res)

#     if isinstance(r_result, ro.vectors.ListVector):
#         with localconverter(ro.default_converter + pandas2ri.converter):
#             leaguetable, pscores, consist, netsplit, netsplit2, netsplit_all, netsplit_all2 = (ro.conversion.rpy2py(rf) for rf in r_result)
#         return leaguetable, pscores, consist, netsplit, netsplit2, netsplit_all, netsplit_all2
#     else:
#         df_result = r_result.reset_index(drop=True)  # Convert back to a pandas.DataFrame.
#         return df_result


@_r_locked
def apply_r_func_two_outcomes(func, df, num_outcomes):
    """
    Apply R function with proper conversion context for threading.
    Ensures pandas2ri conversion works in Dash callback threads.
    """
    df = _process_rob_column(df)

    # Use localconverter for thread-safe conversion
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
        with R_LOCK:
            func_r_res = func(dat=df_r, num_outcome=num_outcomes)
        r_result = ro.conversion.rpy2py(func_r_res)

        if isinstance(r_result, ro.vectors.ListVector):
            # Convert all list elements while still in context
            leaguetable = ro.conversion.rpy2py(r_result[0])
            pscores = ro.conversion.rpy2py(r_result[1])
            consist = ro.conversion.rpy2py(r_result[2])
            netsplit = ro.conversion.rpy2py(r_result[3])
            netsplit2 = ro.conversion.rpy2py(r_result[4])
            netsplit_all = ro.conversion.rpy2py(r_result[5])
            netsplit_all2 = ro.conversion.rpy2py(r_result[6])
            return (
                leaguetable,
                pscores,
                consist,
                netsplit,
                netsplit2,
                netsplit_all,
                netsplit_all2,
            )
        else:
            # r_result should be a pandas DataFrame after conversion
            if hasattr(r_result, "reset_index"):
                return r_result.reset_index(drop=True)
            else:
                return r_result


# ----------------------------------------------------------------------------------
## -------------------------------------------------------------------------------- ##

# def generate_ssl_perm_and_key(cert_name, key_name):
# os.system(f"""openssl req -newkey rsa:4096 \
# -x509 \
# -sha256 \
# -days 3650 \
# -nodes \
# -out {cert_name} \
# -keyout {key_name} \
# -subj '/C=FR/ST=Paris/L=Paris/O=Security/OU=CRESS/CN=www.nmastudioapp.com'""")
# return cert_name, key_name

# def write_session_pickle(dct, path):
#     with open(path, 'wb') as f:
#         pickle.dump(dct, f, protocol=pickle.HIGHEST_PROTOCOL)
# def read_session_pickle(path):
#     return pickle.load(open(path, 'rb'))


def id_generator(chars=string.ascii_uppercase + string.digits):
    return "".join(random.choice(chars) for _ in range(len(chars)))


## --------------------------------MISC-------------------------------------------- ##
def set_slider_marks(y_min, y_max, years):
    """Marks of the publication year slider (Results, Data): a dot for every year with studies (the
    handle snaps to these years); labels for the first and last year and for each decade in between
    (only when not too close to the ends). Styles: .results-slider in assets/results.css."""
    if years is None:
        return None
    ys = sorted({int(x) for x in np.unique(years) if pd.notna(x)})
    if not ys:
        return None
    lo, hi = int(y_min), int(y_max)
    span = max(hi - lo, 1)
    step = 10 if span > 25 else 5 if span > 10 else 1
    marks = {y: {"label": "", "style": {}} for y in ys}
    for y in (lo, hi):
        marks[y] = {"label": str(y), "style": {}}
    for d in range((lo // step + 1) * step, hi, step):
        # a labelled tick for each decade, kept away from the end labels
        if abs(d - lo) >= span * 0.07 and abs(hi - d) >= span * 0.07:
            marks.setdefault(d, {"label": "", "style": {}})["label"] = str(d)
    return marks


## ----------------------------  NETWORK FUNCTION --------------------------------- ##
CMAP = [
    "bisque",
    "gold",
    "lightblue",  # one word: valid as a CSS colour and as a cytoscape class name
    "tomato",
    "orange",
    "olivedrab",
    "darkslategray",
    "orchid",
    "brown",
    "navy",
    "palegreen",
]
# CMAP = px.colors.qualitative.Light24


def get_network(df):
    num_classes = None
    df = df.dropna(subset=["TE", "seTE"])
    if "treat1_class" and "treat2_class" in df.columns:
        df_treat = pd.concat(
            [df.treat1.dropna(), df.treat2.dropna()], ignore_index=True
        )
        df_class = pd.concat(
            [df.treat1_class.dropna(), df.treat2_class.dropna()], ignore_index=True
        )
        long_df_class = pd.concat([df_treat, df_class], axis=1).reset_index(drop=True)
        long_df_class = long_df_class.rename(
            {long_df_class.columns[0]: "treat", long_df_class.columns[1]: "class"},
            axis="columns",
        )
        if not is_numeric_dtype(long_df_class.columns[1]):
            long_df_class["class_codes"] = (
                long_df_class["class"].astype("category").cat.codes
            )
            long_df_class = long_df_class.rename(
                {
                    long_df_class.columns[0]: "treat",
                    long_df_class.columns[1]: "class_names",
                    long_df_class.columns[2]: "class",
                },
                axis="columns",
            )
        all_nodes_class = (
            long_df_class.drop_duplicates()
            .sort_values(by="treat")
            .reset_index(drop=True)
        )
        num_classes = (
            all_nodes_class["class"].max() + 1
        )  # because all_nodes_class was shifted by minus 1
    sorted_edges = np.sort(df[["treat1", "treat2"]], axis=1)  ## removes directionality
    df.loc[:, ["treat1", "treat2"]] = sorted_edges
    edges = df.groupby(["treat1", "treat2"]).TE.count().reset_index()
    df_n1g = df.rename(columns={"treat1": "treat", "n1": "n"}).groupby(["treat"])
    df_n2g = df.rename(columns={"treat2": "treat", "n2": "n"}).groupby(["treat"])
    df_n1, df_n2 = df_n1g.n.sum(), df_n2g.n.sum()
    all_nodes_sized = df_n1.add(df_n2, fill_value=0)
    df_n1, df_n2 = df_n1g.rob.value_counts(), df_n2g.rob.value_counts()
    all_nodes_robs = (
        df_n1.add(df_n2, fill_value=0).rename(("count")).unstack("rob", fill_value=0)
    )
    all_nodes_sized = pd.concat([all_nodes_sized, all_nodes_robs], axis=1).reset_index()

    if "treat1_class" and "treat2_class" in df.columns:
        all_nodes_sized = pd.concat(
            [all_nodes_sized, all_nodes_class["class"]], axis=1
        ).reset_index(drop=True)

    if isinstance(all_nodes_sized.columns[2], str):
        for c in {"1", "2", "3"}.difference(all_nodes_sized):
            all_nodes_sized[c] = 0
    elif all_nodes_sized.columns[2] in {1, 2, 3}:
        for c in {1, 2, 3}.difference(all_nodes_sized):
            all_nodes_sized[c] = 0
    elif all_nodes_sized.columns[2] in {1.0, 2.0, 3.0}:
        for c in {1.0, 2.0, 3.0}.difference(all_nodes_sized):
            all_nodes_sized[c] = 0

    all_nodes_robs.drop(
        columns=[
            col
            for col in all_nodes_robs
            if col not in [1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
        ],
        inplace=True,
    )
    all_nodes_sized.drop(
        columns=[
            col
            for col in all_nodes_sized
            if col not in ["treat", "n", "class", 1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
        ],
        inplace=True,
    )
    # all_nodes_sized['n_2'] = all_nodes_sized['n']
    min_size = min(all_nodes_sized["n"])
    max_size = max(all_nodes_sized["n"])

    # Calculate the range of 'size'
    size_range = max_size - min_size

    # Normalize the values in 'size' to the range of 10 to 60
    normalized_size = [(s - min_size) / size_range for s in all_nodes_sized.n]
    number = [int(n * 60) + 20 for n in normalized_size]
    all_nodes_sized["n_2"] = number

    cy_edges = [
        {
            "data": {
                "id": f"{source}-{target}",
                "source": source,
                "target": target,
                "weight": weight * 1
                if (len(edges) < 100 and len(edges) > 13)
                else weight * 0.75
                if len(edges) < 13
                else weight * 0.7,
                "weight_lab": weight,
            }
        }
        for source, target, weight in edges.values
    ]
    # max_trsfrmd_size_nodes = np.sqrt(all_nodes_sized.iloc[:,1].max()) / 70
    # node_size = float(node_size) if node_size is not None else 0

    if "treat1_class" and "treat2_class" in df.columns:
        cy_nodes = [
            {
                "data": {
                    "id": target,
                    "label": target,
                    "n_class": num_classes,
                    #   'size': np.power(size,1/4)*8 / (max_trsfrmd_size_nodes-node_size),
                    "size": n2,
                    "pie1": r1 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    "pie2": r2 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    "pie3": r3 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                },
                "classes": f"{CMAP[cls]}",
            }
            for target, size, r1, r2, r3, cls, n2 in all_nodes_sized.values
        ]
    else:
        cy_nodes = [
            {
                "data": {
                    "id": target,
                    "label": target,
                    "classes": "genesis",
                    "size": n2,
                    #   'size': np.power(size,1/4)*8 /( max_trsfrmd_size_nodes-node_size),
                    "pie1": r1 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    "pie2": r2 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    "pie3": r3 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                },
            }
            for target, size, r1, r2, r3, n2 in all_nodes_sized.values
        ]

    return cy_edges + cy_nodes


def get_network_new(df, i, opts=None):
    """The network graph of outcome i: the comparisons with an estimate. opts (the options of the analysis run,
    tools/analysis_options.options_for): also the comparisons that analysis uses (the studies without events
    included), and the treatments and comparisons it does not use (not the network chosen, the studies without events
    left out) marked not_analysed (shown greyed; the results show a message when they are selected)."""
    num_classes = None
    has, marks = graph_rows(df, i, opts)
    df = df[has].copy()
    if df.empty:   # (e.g. the year bar of Results: no study of this outcome published up to that year)
        return []
    df["rob"] = df[rob_column(df, i)]  # the risk of bias of this outcome
    # print(df.columns)
    treat1_class = "treat_class1"
    treat2_class = "treat_class2"

    if treat1_class and treat2_class in df.columns:
        df_treat = pd.concat(
            [df.treat1.dropna(), df.treat2.dropna()], ignore_index=True
        )
        df_class = pd.concat(
            [df.treat_class1.dropna(), df.treat_class2.dropna()], ignore_index=True
        )
        long_df_class = pd.concat([df_treat, df_class], axis=1).reset_index(drop=True)
        long_df_class = long_df_class.rename(
            {long_df_class.columns[0]: "treat", long_df_class.columns[1]: "class"},
            axis="columns",
        )
        if not is_numeric_dtype(long_df_class.columns[1]):
            long_df_class["class_codes"] = (
                long_df_class["class"].astype("category").cat.codes
            )
            long_df_class = long_df_class.rename(
                {
                    long_df_class.columns[0]: "treat",
                    long_df_class.columns[1]: "class_names",
                    long_df_class.columns[2]: "class",
                },
                axis="columns",
            )
        all_nodes_class = (
            long_df_class.drop_duplicates()
            .sort_values(by="treat")
            .reset_index(drop=True)
        )
        num_classes = all_nodes_class["class"].max() + 1
    sorted_edges = np.sort(df[["treat1", "treat2"]], axis=1)  ## removes directionality
    df.loc[:, ["treat1", "treat2"]] = sorted_edges
    edges = df.groupby(["treat1", "treat2"]).size().reset_index(name=f"TE{i + 1}")   # (the number of studies)
    df_n1g = df.rename(columns={"treat1": "treat", f"n1{i + 1}": "n"}).groupby(
        ["treat"]
    )
    df_n2g = df.rename(columns={"treat2": "treat", f"n2{i + 1}": "n"}).groupby(
        ["treat"]
    )
    df_n1, df_n2 = df_n1g.n.sum(), df_n2g.n.sum()
    all_nodes_sized = df_n1.add(df_n2, fill_value=0)

    # Handle rob column - only process if it exists and has non-NaN values
    if "rob" in df.columns and not df["rob"].isna().all():
        df_n1, df_n2 = df_n1g.rob.value_counts(), df_n2g.rob.value_counts()
        all_nodes_robs = (
            df_n1.add(df_n2, fill_value=0)
            .rename(("count"))
            .unstack("rob", fill_value=0)
        )
        all_nodes_sized = pd.concat(
            [all_nodes_sized, all_nodes_robs], axis=1
        ).reset_index()
    else:
        all_nodes_sized = all_nodes_sized.reset_index()

    if treat1_class and treat2_class in df.columns:
        all_nodes_sized = pd.concat(
            [all_nodes_sized, all_nodes_class["class"]], axis=1
        ).reset_index(drop=True)

    # Only process rob columns if rob data exists
    has_rob_data = "rob" in df.columns and not df["rob"].isna().all()

    if has_rob_data and len(all_nodes_sized.columns) > 2:
        if isinstance(all_nodes_sized.columns[2], str):
            for c in {"1", "2", "3"}.difference(all_nodes_sized):
                all_nodes_sized[c] = 0
        elif all_nodes_sized.columns[2] in {1, 2, 3}:
            for c in {1, 2, 3}.difference(all_nodes_sized):
                all_nodes_sized[c] = 0
        elif all_nodes_sized.columns[2] in {1.0, 2.0, 3.0}:
            for c in {1.0, 2.0, 3.0}.difference(all_nodes_sized):
                all_nodes_sized[c] = 0

        # all_nodes_robs was only created if has_rob_data is True
        all_nodes_robs.drop(
            columns=[
                col
                for col in all_nodes_robs
                if col not in [1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
            ],
            inplace=True,
        )

    all_nodes_sized.drop(
        columns=[
            col
            for col in all_nodes_sized
            if col not in ["treat", "n", "class", 1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
        ],
        inplace=True,
    )
    # all_nodes_sized['n_2'] = all_nodes_sized['n']
    min_size = min(all_nodes_sized["n"])
    max_size = max(all_nodes_sized["n"])

    # Calculate the range of 'size'
    size_range = max_size - min_size

    # Normalize the values in 'size' to the range of 10 to 60
    if size_range == 0:
        # Assign a default normalized size if all values are identical
        normalized_size = [
            1.0 for _ in all_nodes_sized.n
        ]  # or any other constant value
    else:
        # Perform normalization
        normalized_size = [(s - min_size) / size_range for s in all_nodes_sized.n]

    number = [int(n * 60) + 20 for n in normalized_size]
    all_nodes_sized["n_2"] = number

    cy_edges = [
        {
            "data": {
                "id": f"{source}-{target}",
                "source": source,
                "target": target,
                "weight": weight * 1
                if (len(edges) < 100 and len(edges) > 13)
                else weight * 0.75
                if len(edges) < 13
                else weight * 0.7,
                "weight_lab": weight,
            }
        }
        for source, target, weight in edges.values
    ]
    # max_trsfrmd_size_nodes = np.sqrt(all_nodes_sized.iloc[:,1].max()) / 70
    # node_size = float(node_size) if node_size is not None else 0

    # Create cy_nodes with or without rob data
    has_rob_data = "rob" in df.columns and not df["rob"].isna().all()

    if treat1_class and treat2_class in df.columns:
        if has_rob_data:
            cy_nodes = [
                {
                    "data": {
                        "id": target,
                        "label": target,
                        "n_class": num_classes,
                        "size": n2,
                        "pie1": r1 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                        "pie2": r2 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                        "pie3": r3 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    },
                    "classes": f"{CMAP[cls]}",
                }
                for target, size, r1, r2, r3, cls, n2 in all_nodes_sized.values
            ]
        else:
            cy_nodes = [
                {
                    "data": {
                        "id": target,
                        "label": target,
                        "n_class": num_classes,
                        "size": n2,
                    },
                    "classes": f"{CMAP[cls]}",
                }
                for target, size, cls, n2 in all_nodes_sized.values
            ]
        # class name per node (same row order as the colours above), used for the class legend
        name_col = "class_names" if "class_names" in all_nodes_class.columns else "class"
        class_names = list(all_nodes_class[name_col])
        for idx, node in enumerate(cy_nodes):
            if idx < len(class_names):
                node["data"]["class_name"] = str(class_names[idx])
    else:
        if has_rob_data:
            cy_nodes = [
                {
                    "data": {
                        "id": target,
                        "label": target,
                        "classes": "genesis",
                        "size": n2,
                        "pie1": r1 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                        "pie2": r2 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                        "pie3": r3 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
                    },
                }
                for target, size, r1, r2, r3, n2 in all_nodes_sized.values
            ]
        else:
            cy_nodes = [
                {
                    "data": {
                        "id": target,
                        "label": target,
                        "classes": "genesis",
                        "size": n2,
                    },
                }
                for target, size, n2 in all_nodes_sized.values
            ]

    mark_not_analysed(cy_edges, cy_nodes, marks)
    return cy_edges + cy_nodes


def graph_options(settings, net_df, k):
    """The options of the analysis run for outcome k (Set up analysis), for the network graphs (Results, NMA-KIT):
    the network it used; None before an analysis was run."""
    if not (settings or {}).get("used"):
        return None
    try:
        from tools.analysis_options import options_for
        return options_for(settings, net_df, k)
    except Exception:
        return None


_ANALYSED_DATA = {}


def analysed_data(df, net_data):
    """CINeMA: the data with the estimates (TE, seTE) of each outcome as the analysis run used them (the network
    chosen, the zero-event choices: net_data["analysis_opts"], kept by "Run analysis"; R cinema_te), so that its
    random-effects inverse variance model uses the network analysed; unchanged without these options."""
    all_opts = (net_data or {}).get("analysis_opts") if isinstance(net_data, dict) else None
    todo = {int(k): o for k, o in (all_opts or {}).items()
            if isinstance(o, dict) and (o.get("subnet") or o.get("zero_studies") or o.get("zero_incr"))}
    todo = {k: o for k, o in todo.items() if f"TE{k + 1}" in df.columns}
    if not todo:
        return df
    import hashlib
    import json
    import numpy as np
    key = hashlib.md5((df.to_json(orient="split") + json.dumps(todo, sort_keys=True, default=str)).encode()).hexdigest()
    if key in _ANALYSED_DATA:
        return _ANALYSED_DATA[key].copy()
    out = df.copy()
    try:
        with R_LOCK:
            d = _process_rob_column(df.copy())
            with localconverter(ro.default_converter + pandas2ri.converter):
                df_r = ro.conversion.py2rpy(d.reset_index(drop=True))
            for k, opts in todo.items():
                res = ro.globalenv["cinema_te"](dat=df_r, i=int(k), opts=r_options(opts))
                out[f"TE{k + 1}"] = np.array(res.rx2("TE"), dtype=float)
                out[f"seTE{k + 1}"] = np.array(res.rx2("seTE"), dtype=float)
    except Exception as e:
        print(f"[analysed_data] {type(e).__name__}: {e}")
        return df
    if len(_ANALYSED_DATA) > 20:
        _ANALYSED_DATA.clear()
    _ANALYSED_DATA[key] = out
    return out.copy()


def graph_rows(df, i, opts=None):
    """The rows of the network graph of outcome i: those with an estimate and (opts: the options of the analysis run)
    those the analysis uses (the studies without events included); and the treatments and comparisons the analysis
    uses (None without opts), for mark_not_analysed."""
    has = df[f"TE{i + 1}"].notna() & df[f"seTE{i + 1}"].notna()
    if not opts:
        return has, None
    try:
        used = analysed_edges(df, i, opts)
    except Exception:
        return has, None   # (nothing marked)
    keep = pd.Series([(str(s), str(a), str(b)) in used for s, a, b in zip(df["studlab"], df["treat1"], df["treat2"])],
                     index=df.index)
    a = df[keep]
    marks = (set(a["treat1"].astype(str)) | set(a["treat2"].astype(str)),
             {tuple(sorted((str(x), str(y)))) for x, y in zip(a["treat1"], a["treat2"])})
    return has | keep, marks


def mark_not_analysed(cy_edges, cy_nodes, marks):
    """The treatments and comparisons of a network graph that the analysis does not use (graph_rows) marked
    not_analysed: shown greyed (assets/cytoscape_styleesheeet.py); the results show a message when selected."""
    if not marks:
        return
    trts, pairs = marks
    for el in cy_edges:
        if tuple(sorted((str(el["data"]["source"]), str(el["data"]["target"])))) not in pairs:
            el["data"]["not_analysed"] = True
    for el in cy_nodes:
        if str(el["data"]["id"]) not in trts:
            el["data"]["not_analysed"] = True


def not_analysed_message(selected, outcome_name=None):
    """The message for a treatment or comparison of the network graph that the analysis did not use (get_network_new,
    not_analysed), selected on the graph; None otherwise."""
    if not selected or not isinstance(selected, list) or not all(d.get("not_analysed") for d in selected):
        return None   # (several selected, some analysed: the results of those)
    d = selected[0]
    what = (f"{d.get('source')} vs {d.get('target')}" if "source" in d else str(d.get("label") or d.get("id")))
    of = f" of {outcome_name}" if outcome_name else ""
    return (f"{what} was not analysed{of}: it is in a part of the network that is not connected to the network "
            "analysed. To analyse it, choose its network on Set up analysis (or change the choices of Zero event "
            "studies or the model, when they separate it) and run the analysis again.")


## ---------------------------  Parse DATA  -------------------------------- ##


def parse_contents(contents, filename):
    content_type, content_string = contents.split(",")
    decoded = base64.b64decode(content_string)
    missing_values = ["n/a", "na", "--", ".", "missing", "NA", "NAN", "None", "", " "]
    if "csv" in filename:  # Assume that the user uploaded a CSV file
        # Try different encodings and delimiters
        encodings = ["utf-8", "unicode-escape", "ISO-8859-1"]
        delimiters = [",", ";", "\t"]  # comma, semicolon, tab

        for encoding in encodings:
            for delimiter in delimiters:
                try:
                    df = pd.read_csv(
                        io.StringIO(decoded.decode(encoding, errors="ignore")),
                        na_values=missing_values,
                        sep=delimiter,
                    )
                    # Check if parsing was successful (more than 1 column usually means correct delimiter)
                    if len(df.columns) > 1:
                        return df
                except Exception:
                    continue

        # Fallback: try with default settings
        try:
            df = pd.read_csv(
                io.StringIO(decoded.decode("utf-8", errors="ignore")),
                na_values=missing_values,
            )
            return df
        except Exception as e:
            raise ValueError(f"Could not parse CSV file: {str(e)}")

    elif "xls" in filename:  # TODO: add xls options: so far this is not working
        return pd.read_excel(io.BytesIO(decoded))


## ----------------------  Reshape pd data from long to wide  --------------------------- ##

# def adjust_data(data, value_format, value_outcome2):
#     data['rob'] = data['rob'].astype("string")
#     data['rob'] = (data['rob'].str.lower()
#                       .str.strip()
#                       .replace({'low': 'l', 'medium': 'm', 'high': 'h'})
#                       .replace({'l': 1, 'm': 2, 'h': 3}))

#     if value_format=='long':
#         if is_numeric_dtype(data['treat']):
#             data['treat'] = data['treat'].astype(str) + '_'
#         try:
#             for c in data.columns:
#                 if data[c].dtype == object:
#                     data[c].fillna('__NONE__', inplace=True)
#         except:
#             pass
#         if value_outcome2:
#             data = apply_r_func_two_outcomes(func=run_pairwise_data_long_r, df=data)
#         else:

#             data = apply_r_func(func=run_pairwise_data_long_r, df=data)
#         data[data=='__NONE__'] = np.nan
#     if value_format=='contrast':
#         for c in data.columns:
#             if data[c].dtype == object:
#                 data[c].fillna('__NONE__', inplace=True)
#         if value_outcome2:
#             data = apply_r_func_two_outcomes(func=run_pairwise_data_contrast_r, df=data)
#         else:
#             data = apply_r_func(func=run_pairwise_data_contrast_r, df=data)
#         data[data=='__NONE__'] = np.nan

#     if value_format == 'iv':
#         data = data
#         if value_outcome2:
#             data = data
#     return data


def adjust_data(data, value_format, number_outcomes):
    data = _process_rob_column(data)

    if value_format == "long":
        if is_numeric_dtype(data["treat"]):
            data["treat"] = data["treat"].astype(str) + "_"
        try:
            for c in data.columns:
                if data[c].dtype == object:
                    data[c].fillna("__NONE__", inplace=True)
        except:
            pass

        data = apply_r_func_two_outcomes(
            func=run_pairwise_data_long_r, df=data, num_outcomes=number_outcomes
        )

        data[data == "__NONE__"] = np.nan
    if value_format == "contrast":
        for c in data.columns:
            if data[c].dtype == object:
                data[c].fillna("__NONE__", inplace=True)

        data = apply_r_func_two_outcomes(
            func=run_pairwise_data_contrast_r, df=data, num_outcomes=number_outcomes
        )

        data[data == "__NONE__"] = np.nan

    if value_format == "iv":
        data = data
    return data


## ----------------------  FUNCTIONS for Running data analysis in R  --------------------------- ##


def __few(items, k=4):
    """'A, B, C and 2 more'."""
    items = [str(x) for x in items]
    return ", ".join(items[:k]) + (f" and {len(items) - k} more" if len(items) > k else "")


def data_checks(df, num_outcomes, outcome_names=None, subnets=None):
    """Checks of the analysed data (one row per comparison: studlab, treat1, treat2, TE{k}, seTE{k}), for each
    outcome. Returns (warnings, notes): warnings point to data that the analysis leaves out or cannot use; notes
    are for information only (e.g. studies that do not report an outcome). subnets: {outcome index (0-based): the
    treatments of the network chosen on Set up analysis, "A|B"} (a network not connected: a note, not a warning)."""
    warnings, notes = [], []
    n = int(num_outcomes or 0)
    names = list(outcome_names or [])
    for k in range(1, n + 1):
        name = names[k - 1] if k - 1 < len(names) and names[k - 1] else f"Outcome {k}"
        te, se = f"TE{k}", f"seTE{k}"
        if te not in df.columns or se not in df.columns:
            continue
        d = df[["studlab", "treat1", "treat2", te, se]].copy()
        d[te] = pd.to_numeric(d[te], errors="coerce")
        d[se] = pd.to_numeric(d[se], errors="coerce")
        has = d[te].notna() & d[se].notna()
        # binary outcomes with the events and participants of each arm: a comparison without an estimate (zero events)
        # is reported; its handling is chosen on Set up analysis (Zero event studies), which also checks the network
        arm_cols = [f"{c}{k}" for c in ("event1", "n1", "event2", "n2")]
        arm_ok = (df[arm_cols].apply(pd.to_numeric, errors="coerce").notna().all(axis=1)
                  if all(c in df.columns for c in arm_cols) else pd.Series(False, index=d.index))
        # studies that do not report the outcome (normal: information only)
        reported = has | arm_ok
        missing = sorted(set(d.loc[~reported, "studlab"]) - set(d.loc[reported, "studlab"]))
        if missing:
            notes.append(f"{name}: {len(missing)} {'study does' if len(missing) == 1 else 'studies do'} not report "
                         f"this outcome and {'is' if len(missing) == 1 else 'are'} not part of its analysis.")
        # standard errors that cannot be used: 0, negative or infinite (e.g. no events in either arm)
        bad_se = d[has & ~arm_ok & ~((d[se] > 0) & np.isfinite(d[se]) & np.isfinite(d[te]))]
        if not bad_se.empty:
            warnings.append(f"{name}: {len(bad_se)} {'comparison has' if len(bad_se) == 1 else 'comparisons have'} a "
                            f"standard error of 0, negative or infinite (e.g. no events in either arm) and "
                            f"{'is' if len(bad_se) == 1 else 'are'} left out: "
                            f"{__few(bad_se['studlab'] + ' (' + bad_se['treat1'].astype(str) + ' vs ' + bad_se['treat2'].astype(str) + ')')}.")
        ok = d[(has & (d[se] > 0) & np.isfinite(d[se]) & np.isfinite(d[te])) | arm_ok]
        # a treatment compared with itself
        same = ok[ok["treat1"].astype(str).str.strip() == ok["treat2"].astype(str).str.strip()]
        if not same.empty:
            warnings.append(f"{name}: {len(same)} {'comparison compares' if len(same) == 1 else 'comparisons compare'} "
                            f"an intervention with itself: {__few(same['studlab'] + ' (' + same['treat1'].astype(str) + ')')}.")
        # the same comparison twice in a study
        key = ok.apply(lambda r: (r["studlab"], tuple(sorted((str(r["treat1"]), str(r["treat2"]))))), axis=1)
        dup = sorted({s for (s, _), c in key.value_counts().items() if c > 1}) if len(key) else []
        if dup:
            warnings.append(f"{name}: the same comparison appears more than once in "
                            f"{'study' if len(dup) == 1 else 'studies'} {__few(dup)}.")
        # multi-arm studies without all their comparisons (left out of the analysis by NMAstudio's R code)
        pairs = ok.drop(same.index)
        rows = pairs.groupby("studlab").size()
        incomplete = []
        for s, m in rows.items():
            arms = len(set(pairs.loc[pairs["studlab"] == s, "treat1"]) | set(pairs.loc[pairs["studlab"] == s, "treat2"]))
            if m != arms * (arms - 1) // 2:
                incomplete.append(s)
        if incomplete:
            warnings.append(f"{name}: {len(incomplete)} multi-arm {'study does' if len(incomplete) == 1 else 'studies do'} "
                            f"not have all {'its' if len(incomplete) == 1 else 'their'} comparisons and "
                            f"{'is' if len(incomplete) == 1 else 'are'} left out: {__few(incomplete)}.")
        # a network in more than one piece: the interventions of different pieces cannot be compared
        parent = {}

        def root(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for t1, t2 in zip(ok["treat1"].astype(str), ok["treat2"].astype(str)):
            parent[root(t1)] = root(t2)
        groups = {}
        for t in list(parent):
            groups.setdefault(root(t), set()).add(t)
        parts = sorted(groups.values(), key=len, reverse=True)
        sub = (subnets or {}).get(k - 1)
        if len(parts) > 1 and sub:
            notes.append(f"{name}: the network is not connected ({len(parts)} separate parts); only the network of "
                         f"{', '.join(sub.split('|'))} is analysed (chosen on Set up analysis).")
        elif len(parts) > 1:
            small = [sorted(p) for p in parts[1:]]
            warnings.append(f"{name}: the network is not connected ({len(parts)} separate parts). Interventions "
                            f"not linked to the main network: {__few([t for p in small for t in p], 6)}.")
    return warnings, notes


## run netmeta for nma forest plots
def run_network_meta_analysis(df, i, opts=None):
    data_forest = apply_r_func_new(func=run_NetMeta_r, df=df, i=i, opts=opts)
    return data_forest


## run metagen for pairwise forest plots
def run_pairwise_MA(df, i, opts=None):
    forest_MA = apply_r_func_new(func=pairwise_forest_r, df=df, i=i, opts=opts)   # (opts: zero events)
    return forest_MA


## run netmeta for league table, consistency tables and ranking plots
# def generate_league_table(df, outcome2=False):

#     if outcome2: leaguetable, pscores, consist, netsplit, netsplit2, netsplit_all, netsplit_all2  = apply_r_func_two_outcomes(func=league_table_r, df=df)
#     else:        leaguetable, pscores, consist, netsplit, netsplit_all = apply_r_func(func=league_table_r, df=df)

#     replace_and_strip = lambda x: x.replace(' (', '\n(').strip()

#     leaguetable = leaguetable.fillna('')

#     leaguetable = pd.DataFrame([[replace_and_strip(col) for col in list(row)] for idx, row in leaguetable.iterrows()],
#                                columns=leaguetable.columns,
#                                index=leaguetable.index)

#     leaguetable.columns = leaguetable.index = leaguetable.values.diagonal()


#     if outcome2:
#         return leaguetable, pscores, consist, netsplit, netsplit2, netsplit_all, netsplit_all2
#     else:
#         return leaguetable, pscores, consist, netsplit, netsplit_all
def generate_league_table(df, i, opts=None):
    leaguetable, pscores, consist, netsplit, netsplit_all = apply_r_func_new(
        func=league_table_r, df=df, i=i, opts=opts
    )

    replace_and_strip = lambda x: x.replace(" (", "\n(").strip()

    leaguetable = leaguetable.fillna("")

    leaguetable = pd.DataFrame(
        [
            [replace_and_strip(col) for col in list(row)]
            for idx, row in leaguetable.iterrows()
        ],
        columns=leaguetable.columns,
        index=leaguetable.index,
    )

    leaguetable.columns = leaguetable.index = leaguetable.values.diagonal()

    return leaguetable, pscores, consist, netsplit, netsplit_all


def generate_league_table_both(df, i, j, opts=None, opts2=None):
    leaguetable = apply_r_func_new_lt(func=league_table_r_both, df=df, i=i, j=j, opts=opts, opts2=opts2)
    replace_and_strip = lambda x: x.replace(" (", "\n(").strip()

    leaguetable = leaguetable.fillna("")

    leaguetable = pd.DataFrame(
        [
            [replace_and_strip(col) for col in list(row)]
            for idx, row in leaguetable.iterrows()
        ],
        columns=leaguetable.columns,
        index=leaguetable.index,
    )

    leaguetable.columns = leaguetable.index = leaguetable.values.diagonal()

    return leaguetable


## run netmeta for funnel plots
def generate_funnel_data(df, i, opts=None):
    funnel = apply_r_func_new(func=funnel_plot_r, df=df, i=i, opts=opts)
    return funnel


# def create_sessions_folders():
# for dir in [__TEMP_LOGS_AND_GLOBALS, __SESSIONS_FOLDER, __TEMP_LOGS_AND_GLOBALS]:
# if not os.path.exists(dir):
# os.makedirs(dir)
# # os.makedirs(__TEMP_LOGS_AND_GLOBALS, exist_ok=True)


# def clean_sessions_folders():
# """Deletes all folders in __temp_logs_and_globals (__TEMP_LOGS_AND_GLOBALS)
# created more than 2 days ago."""
# del_folders = [p for p in os.listdir(__TEMP_LOGS_AND_GLOBALS)
# if p[0]!='.' and p<YESTERDAY]
# for dir in del_folders:
# shutil.rmtree(f'{__TEMP_LOGS_AND_GLOBALS}/{dir}', ignore_errors=True)


class NoAnalysisYet(PreventUpdate, KeyError):
    """net_data_STORAGE without "data": a dataset imported on Setup but not analysed yet. The callbacks of Results,
    CINeMA and NMA-KIT then leave their outputs as they are (PreventUpdate; their pages show the "no results yet"
    note); a KeyError for the code that catches one."""


def get_net_data_json(net_data_storage):
    """
    Extract the JSON string from net_data_STORAGE dict.

    REQUIRED FORMAT (as per STORAGE_SCHEMA):
    {
        "data": "<json_string>",       # Required: DataFrame.to_json(orient="split")
        "elements_out1": [...],         # Optional: Network elements for outcome 1
        "elements_out2": [...],         # Optional: Network elements for outcome 2
        "n_classes": <int>              # Optional: Number of RoB classes
    }

    Args:
        net_data_storage: Dict from net_data_STORAGE (must be dict with "data" key)

    Returns:
        str: The JSON string to be parsed with pd.read_json()

    Raises:
        TypeError: If net_data_storage is not a dict
        KeyError: If "data" key is missing from dict
        ValueError: If data is empty or invalid
    """
    if not isinstance(net_data_storage, dict):
        raise TypeError(
            f"net_data_STORAGE must be a dict, got {type(net_data_storage).__name__}. "
            f"Expected format: {{'data': json_string, ...}}"
        )

    if "data" not in net_data_storage:
        raise NoAnalysisYet(
            f"net_data_STORAGE dict missing required 'data' key. "
            f"Found keys: {list(net_data_storage.keys())}"
        )

    json_data = net_data_storage["data"]

    if not json_data:
        raise ValueError(
            "net_data_STORAGE['data'] is empty or None. Cannot proceed with analysis."
        )

    return json_data


def get_raw_data_json(raw_data_storage):
    """
    Extract the JSON string from raw_data_STORAGE dict.

    REQUIRED FORMAT (as per STORAGE_SCHEMA):
    {
        "data": "<json_string>"  # Required: DataFrame.to_json(orient="split")
    }

    Args:
        raw_data_storage: Dict from raw_data_STORAGE (must be dict with "data" key)

    Returns:
        str: The JSON string to be parsed with pd.read_json()

    Raises:
        TypeError: If raw_data_storage is not a dict
        KeyError: If "data" key is missing from dict
        ValueError: If data is empty or invalid
    """
    if not isinstance(raw_data_storage, dict):
        raise TypeError(
            f"raw_data_STORAGE must be a dict, got {type(raw_data_storage).__name__}. "
            f"Expected format: {{'data': json_string}}"
        )

    if "data" not in raw_data_storage:
        raise KeyError(
            f"raw_data_STORAGE dict missing required 'data' key. "
            f"Found keys: {list(raw_data_storage.keys())}"
        )

    json_data = raw_data_storage["data"]

    if not json_data:
        raise ValueError(
            "raw_data_STORAGE['data'] is empty or None. Cannot proceed with analysis."
        )

    return json_data


def get_outcome_key(outcome_idx, key_prefix="outcome"):
    """
    Convert outcome index (0, 1, ...) to outcome key ("outcome1", "outcome2", ...).

    Args:
        outcome_idx: Integer index (0 = first outcome, 1 = second outcome)
        key_prefix: Prefix for key (default "outcome", can be "league" for league tables)

    Returns:
        str: Outcome key like "outcome1", "outcome2", "league1", "league2"
    """
    return f"{key_prefix}{outcome_idx + 1}"


def get_multi_outcome_json(storage_dict, outcome_idx, key_prefix="outcome"):
    """
    Extract JSON string from multi-outcome storage dict using outcome index.

    Used for: forest_data_STORAGE, ranking_data_STORAGE, consistency_data_STORAGE,
              net_split_data_STORAGE, net_split_ALL_data_STORAGE, funnel_data_STORAGE

    Args:
        storage_dict: Dict with keys like {"outcome1": json_str, "outcome2": json_str}
        outcome_idx: Integer index (0 = outcome1, 1 = outcome2)
        key_prefix: Prefix for keys (default "outcome")

    Returns:
        str: JSON string for the specified outcome

    Raises:
        TypeError: If storage_dict is not a dict
        KeyError: If outcome key doesn't exist
    """
    if not isinstance(storage_dict, dict):
        raise TypeError(
            f"Multi-outcome storage must be a dict, got {type(storage_dict).__name__}"
        )

    outcome_key = get_outcome_key(outcome_idx, key_prefix)

    if outcome_key not in storage_dict:
        raise KeyError(
            f"Outcome key '{outcome_key}' not found in storage. "
            f"Available keys: {list(storage_dict.keys())}"
        )

    return storage_dict[outcome_key]


def get_league_table_json(league_table_storage, outcome_idx):
    """
    Extract JSON string from league_table_data_STORAGE.

    Special case: uses "league1", "league2", "leagueBoth" keys

    Args:
        league_table_storage: Dict with keys like {"league1": json_str, "league2": json_str, "leagueBoth": json_str}
        outcome_idx: Integer index (0 = league1, 1 = league2)

    Returns:
        str: JSON string for the specified league table
    """
    return get_multi_outcome_json(
        league_table_storage, outcome_idx, key_prefix="league"
    )


def get_league_table_data_list(league_table_storage):
    """
    Extract the data list from league_table_data_STORAGE (individual outcome league tables only).

    Handles both new dict format and legacy list format for backward compatibility.

    New format: {"data": [...], "compared_outcomes": {"indices": [...], "names": [...], "league_table": json_str}}
    Legacy format: [json_str1, json_str2, ..., json_str_both] (both is at index -1)

    Args:
        league_table_storage: league_table_data_STORAGE value (dict or list)

    Returns:
        list: List of JSON strings for individual outcome league tables (excludes "both" in legacy format)
    """
    if league_table_storage is None:
        return []
    if isinstance(league_table_storage, dict):
        return league_table_storage.get("data", [])
    if isinstance(league_table_storage, list):
        # Legacy format - return all except last item (which is "both")
        # But only if there are more than 1 items
        if len(league_table_storage) > 1:
            return league_table_storage[:-1]
        return league_table_storage
    return []


def get_league_table_outcomes(league_table_storage):
    """
    Extract the compared outcomes metadata from league_table_data_STORAGE.

    Args:
        league_table_storage: league_table_data_STORAGE value (dict)

    Returns:
        dict: {"indices": [...], "names": [...], "league_table": json_str} or empty dict if not available
    """
    if league_table_storage is None or not isinstance(league_table_storage, dict):
        return {"indices": [], "names": [], "league_table": None}
    return league_table_storage.get(
        "compared_outcomes", {"indices": [], "names": [], "league_table": None}
    )


def get_league_table_both(league_table_storage):
    """
    Extract the "both outcomes" combined league table from league_table_data_STORAGE.

    Handles both new dict format and legacy list format for backward compatibility.

    New format: {"data": [...], "compared_outcomes": {"indices": [...], "names": [...], "league_table": json_str}}
    Legacy format: [json_str1, json_str2, ..., json_str_both] (both is at index -1)

    Args:
        league_table_storage: league_table_data_STORAGE value (dict or list)

    Returns:
        str: JSON string for the "both outcomes" league table, or None if not available
    """
    if league_table_storage is None:
        return None
    if isinstance(league_table_storage, dict):
        compared = league_table_storage.get("compared_outcomes", {})
        return compared.get("league_table")
    if isinstance(league_table_storage, list) and len(league_table_storage) > 0:
        # Legacy format - "both" is at index -1
        return league_table_storage[-1]
    return None


def count_participants(net_data, outcome_idx):
    """Number of participants for one outcome, used by the Results and NMA-KIT pages so they agree.

    = sum of the sample size variable chosen in setup for this outcome: n1{k} / n2{k} are the arm 1 /
    arm 2 sizes of outcome k (k = outcome_idx + 1). Each arm of each study is counted once (multi-arm
    studies appear in several comparison rows). All studies with a sample size are included, also
    those without an effect estimate for this outcome. Returns None when there are no sample sizes.
    """
    import pandas as pd

    k = int(outcome_idx or 0) + 1
    n1_col, n2_col = f"n1{k}", f"n2{k}"
    if n1_col not in net_data.columns or n2_col not in net_data.columns:
        return None
    arms = pd.concat(
        [
            net_data[["studlab", "treat1", n1_col]].set_axis(["studlab", "treat", "n"], axis=1),
            net_data[["studlab", "treat2", n2_col]].set_axis(["studlab", "treat", "n"], axis=1),
        ]
    )
    arms["n"] = pd.to_numeric(arms["n"], errors="coerce")
    arm_sizes = arms.dropna(subset=["n"]).groupby(["studlab", "treat"])["n"].max()
    if not len(arm_sizes):
        return None
    return int(round(arm_sizes.sum()))


def fit_header_widths(column_defs, char_px=8.8, extra_px=66, _top=True):
    """NMA-KIT tables: every column starts at least as wide as its column name (names are not cut),
    and users can still drag columns narrower or wider (small minimum width, all columns resizable).
    The last column fills the remaining width of the table. Editable columns are also marked, so their
    cells look editable. Works on nested column groups ("children"); multi-line names ("...\\n...") use
    their longest line. extra_px covers the cell padding and the header icons."""
    out = []
    for col in column_defs or []:
        col = dict(col)
        if col.get("children"):
            col["children"] = fit_header_widths(col["children"], char_px, extra_px, _top=False)
        name = str(col.get("headerName") or col.get("field") or "")
        longest = max((len(line) for line in name.split("\n")), default=0)
        needed = int(round(longest * char_px + extra_px))
        if col.get("editable") is True:
            # editable cells look like fields (pencil, frame): .kt-editable-* in assets/kt.css
            col["cellClass"] = (str(col.get("cellClass") or "") + " kt-editable-cell").strip()
            col["headerClass"] = (str(col.get("headerClass") or "") + " kt-editable-header").strip()
            needed += 18  # room for the pencil in the header
        if not col.get("children"):
            # starting width: the name fits (and any width / minimum width set for the column)
            col["width"] = max(int(col.get("width") or 0), int(col.get("minWidth") or 0), needed)
            col["minWidth"] = 60          # can be dragged narrower
            col["flex"] = 0               # fixed starting width (no automatic stretching)
            col["resizable"] = True
        out.append(col)
    if _top:
        # the last column fills the rest of the table width
        def last_leaf(cols):
            if not cols:
                return None
            c = cols[-1]
            return last_leaf(c["children"]) if c.get("children") else c
        leaf = last_leaf(out)
        if leaf is not None:
            leaf["flex"] = 1
            leaf["minWidth"] = leaf.get("width", 60)
    return out


@_r_locked
def analysed_edges(df, i, opts=None):
    """The comparisons (studlab, treat1, treat2) of outcome i that the analysis with the options opts uses (R
    analysed_edges in R_Codes/all_R_functions.R): for the network graph."""
    df = _process_rob_column(df).copy()
    for c in ("studlab", "treat1", "treat2"):   # (as text: the same keys as get_network_new's)
        df[c] = df[c].astype(str)
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
        res = ro.conversion.rpy2py(ro.globalenv["analysed_edges"](dat=df_r, i=int(i), opts=r_options(opts)))
    return {(str(a), str(b), str(c)) for a, b, c in zip(res["studlab"], res["treat1"], res["treat2"])}


@_r_locked
def zero_check(df, i, opts=None):
    """Set up analysis, before "Run analysis": the treatments of outcome i left out of the network with the options
    opts and the separate networks it makes, {"dropped": [...], "components": [{"treatments": [...], "studies": n}]}
    (R zero_check in R_Codes/all_R_functions.R)."""
    import json as _json
    df = _process_rob_column(df)
    with localconverter(ro.default_converter + pandas2ri.converter):
        df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
    res = ro.globalenv["zero_check"](dat=df_r, i=int(i), opts=r_options(opts))
    return _json.loads(str(res[0]))

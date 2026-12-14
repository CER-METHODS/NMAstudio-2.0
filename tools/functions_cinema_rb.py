"""CINeMA evaluation in NMAstudio: reporting bias, following ROB-MEN (risk of bias due to missing evidence in network
meta-analysis; Chiocchia et al., BMC Med 2021, doi:10.1186/s12916-021-02166-3; web application: Chiocchia, Holloway,
Salanti, BMC Med Res Methodol 2023, doi:10.1186/s12874-023-02038-9).

Step 1, pairwise comparisons table: every pair of interventions of the outcome's network, in groups
  A observed for this outcome, B observed for other outcomes only, C unobserved;
  the within-study assessment (selective outcome reporting, groups A and B: two guiding questions) and the
  across-study assessment (publication bias, all groups) give the overall judgement of the pair:
  "no" (no bias detected) or "fav:<treatment>" (suspected bias favouring it).
Step 2, ROB-MEN table: every network estimate, with
  the contribution (%) of direct comparisons with suspected bias favouring each of its two treatments (contribution
  matrix, attribution by the name of the favoured treatment, as in the ROB-MEN app), the bias of the indirect
  comparison for estimates from indirect evidence only, small-study effects from a network meta-regression on the
  study variance (frequentist here, R cinema_smallstudy; Bayesian in the ROB-MEN app), and the overall level by the
  ROB-MEN rule (guidance paper, Table 2; the app's ProposeOverallRob).
Proposals (contribution and small-study effects) can be changed by the user, as can the overall level.
"""

import math

import pandas as pd

from tools.functions_cinema_eval import (contrib_fingerprint, _disk_read, _disk_write, _finite)

RB_LEVELS = {1: "Low risk", 2: "Some concerns", 3: "High risk"}
DEFAULT_RB_THRESHOLD = 15.0   # percentage points, as in the examples of the ROB-MEN papers
GROUPS = {"A": "Group A: observed for this outcome", "B": "Group B: observed for other outcomes",
          "C": "Group C: unobserved"}
_MEMO = {}


def pkey(a, b):
    """The key of a pair of interventions (the order of the two names does not matter)."""
    return ":".join(sorted((str(a), str(b))))


def rkey(comparison):
    """pkey of an "A:B" comparison from R (R sorts names differently from Python)."""
    a, b = str(comparison).split(":", 1)
    return pkey(a, b)


# ---------------------------------------------------------------------------------------------------------------
# R results (kept in memory and on disk, like the contributions)
# ---------------------------------------------------------------------------------------------------------------
def _r_cached(prefix, rfunc, net_df, out_idx, **kwargs):
    import rpy2.robjects as ro
    from rpy2.robjects import pandas2ri
    from rpy2.robjects.conversion import localconverter
    from tools.utils import _process_rob_column, R_LOCK
    fp = prefix + contrib_fingerprint(net_df, out_idx, prefix)
    with R_LOCK:
        if fp in _MEMO:
            return _MEMO[fp].copy()
        cached = _disk_read(fp)
        if cached is not None:
            _MEMO[fp] = cached
            return cached.copy()
        df = _process_rob_column(net_df.copy())
        with localconverter(ro.default_converter + pandas2ri.converter):
            df_r = ro.conversion.py2rpy(df.reset_index(drop=True))
        res = ro.globalenv[rfunc](dat=df_r, i=int(out_idx), **kwargs)
        with localconverter(ro.default_converter + pandas2ri.converter):
            out = pd.DataFrame(ro.conversion.rpy2py(res)).reset_index(drop=True)
        if len(_MEMO) > 40:
            _MEMO.clear()
        _MEMO[fp] = out
        _disk_write(fp, out)
    return out.copy()


def _nmr_prefix(model, ref):
    if model == "common" and ref:
        import hashlib
        return "nmr-v2-common-" + hashlib.md5(str(ref).encode()).hexdigest()[:8] + "-"
    return "nmr-v2-"


def smallstudy_estimates(net_df, out_idx, model="unrelated", ref=None):
    """Network meta-regression estimates at the smallest observed variance: comparison, nmr_te, nmr_lo, nmr_hi.
    model "unrelated": a slope for each treatment (ROB-MEN's recommended choice); "common": one slope for every
    active intervention against the inactive reference `ref`."""
    if model == "common" and ref:
        return _r_cached(_nmr_prefix(model, ref), "cinema_smallstudy", net_df, out_idx, model="common",
                         ref=str(ref))
    # (v3: a treatment in a single study gets the slope of its comparator, R cinema_smallstudy)
    return _r_cached("nmr-v3-", "cinema_smallstudy", net_df, out_idx)


def funnel_tests(net_df, out_idx):
    """Egger's test for comparisons with at least 10 studies: comparison, k, p_egger, bias."""
    return _r_cached("egger-v1-", "cinema_funnel_tests", net_df, out_idx)


def cache_keys(net_df, out_idx):
    """The cache keys of the reporting-bias results of an outcome (forgotten by "Reset data"): also the common-slope
    regressions, for any intervention as the reference."""
    keys = ["nmr-v2-" + contrib_fingerprint(net_df, out_idx, "nmr-v2-"),
            "egger-v1-" + contrib_fingerprint(net_df, out_idx, "egger-v1-")]
    trts = set(net_df["treat1"].astype(str)) | set(net_df["treat2"].astype(str))
    for t in trts:
        pre = _nmr_prefix("common", t)
        keys.append(pre + contrib_fingerprint(net_df, out_idx, pre))
    return keys


def common_reference(setup, treatments, chosen=None):
    """The inactive common reference of a common-slope meta-regression, or None when it does not apply:
    - general assumption "the active intervention" with exactly one inactive intervention of the network: that one;
    - general assumption "no publication bias suspected": the inactive comparator chosen for the meta-regression
      (`chosen`; small-study effects are still checked, and active vs inactive gives the direction)."""
    st = setup or {}
    trts = set(map(str, treatments))
    if st.get("suspect") == "yes" and st.get("favour") == "active":
        inactive = [str(t) for t in (st.get("inactive") or []) if str(t) in trts]
        return inactive[0] if len(inactive) == 1 else None
    if st.get("suspect") == "no" and chosen and str(chosen) in trts:
        return str(chosen)
    return None


def common_model_offered(setup):
    """Whether the common-slope model can be offered (the reference may still have to be chosen)."""
    st = setup or {}
    return (st.get("suspect") == "yes" and st.get("favour") == "active") or st.get("suspect") == "no"


def forget(fps):
    for fp in fps:
        _MEMO.pop(fp, None)


# ---------------------------------------------------------------------------------------------------------------
# Step 1: pairwise comparisons table
# ---------------------------------------------------------------------------------------------------------------
def _n_cols(net_df):
    """Outcome numbers k with sample sizes n1k / n2k."""
    ks = []
    for c in net_df.columns:
        s = str(c)
        if s.startswith("TE") and s[2:].isdigit():
            k = int(s[2:])
            if f"n1{k}" in net_df.columns and f"n2{k}" in net_df.columns:
                ks.append(k)
    return ks


def _valid(net_df, k):
    te = pd.to_numeric(net_df.get(f"TE{k}"), errors="coerce")
    se = pd.to_numeric(net_df.get(f"seTE{k}"), errors="coerce")
    return te.notna() & se.notna() & (se > 0)


def raw_extra_pairs(raw_df, settings, net_df):
    """Studies of the uploaded dataset that are not in the analysed data (e.g. reporting none of the outcomes):
    [(study, treatment, treatment)] of their pairs. Needs the choices of the import (format, study and treatment
    columns); [] without them."""
    if raw_df is None or not isinstance(settings, dict):
        return []
    fmt, overall = settings.get("format"), list(settings.get("overall") or [])
    known = set(net_df["studlab"].astype(str))
    if "studlab.orig" in net_df.columns:
        known |= set(net_df["studlab.orig"].astype(str))
    out = []
    try:
        if fmt == "long" and len(overall) >= 3 and overall[0] in raw_df and overall[2] in raw_df:
            for s, g in raw_df.groupby(raw_df[overall[0]].astype(str)):
                if s in known:
                    continue
                arms = sorted(set(g[overall[2]].dropna().astype(str)))
                out += [(s, a, b) for i, a in enumerate(arms) for b in arms[i + 1:]]
        elif fmt in ("contrast", "iv") and len(overall) >= 4 and all(c in raw_df for c in (overall[0], overall[2],
                                                                                              overall[3])):
            for _, r in raw_df.iterrows():
                s = str(r[overall[0]])
                if s not in known and pd.notna(r[overall[2]]) and pd.notna(r[overall[3]]):
                    out.append((s, str(r[overall[2]]), str(r[overall[3]])))
    except (KeyError, TypeError, ValueError):
        return []
    return out


def pairwise_rows(net_df, out_idx, treatments, extra=()):
    """One row per pair of the outcome's interventions: key, t1, t2 (sorted), group A/B/C, studies and participants
    reporting this outcome, and identified in the review (any outcome; studies of `extra` count as identified)."""
    k = int(out_idx) + 1
    d = net_df.copy()
    d["_key"] = [pkey(a, b) for a, b in zip(d["treat1"].astype(str), d["treat2"].astype(str))]
    rep = d[_valid(d, k)]
    ks = _n_cols(d)

    def n_of(rows, kk):
        if kk not in ks:
            return None
        n = pd.to_numeric(rows[f"n1{kk}"], errors="coerce").fillna(0) + pd.to_numeric(rows[f"n2{kk}"],
                                                                                    errors="coerce").fillna(0)
        return n

    n_rep = n_of(rep, k)
    any_n = None
    if ks:
        any_n = pd.concat([n_of(d, kk) for kk in ks], axis=1).max(axis=1)
    extra_by = {}
    for s, a, b in extra or ():
        extra_by.setdefault(pkey(a, b), set()).add(s)
    trts = sorted(set(map(str, treatments)))
    out = []
    for i, a in enumerate(trts):
        for b in trts[i + 1:]:
            key = pkey(a, b)
            r = rep[rep["_key"] == key]
            al = d[d["_key"] == key]
            studies_rep = r["studlab"].astype(str).nunique()
            studies_id = len(set(al["studlab"].astype(str)) | extra_by.get(key, set()))
            # studies of the pair that do not report this outcome (name, participants of the pair if known)
            reporting = set(r["studlab"].astype(str))
            missing = []
            for st_, g in al[~al["studlab"].astype(str).isin(reporting)].groupby(al["studlab"].astype(str)):
                n = int(any_n[g.index].sum()) if any_n is not None and any_n[g.index].sum() > 0 else None
                missing.append([st_, n])
            missing += [[st_, None] for st_ in sorted(extra_by.get(key, set()) - reporting - {m[0] for m in missing})]
            row = {"key": key, "t1": a, "t2": b, "missing": missing,
                   "group": "A" if studies_rep else ("B" if studies_id else "C"),
                   "n_rep": int(studies_rep), "n_id": int(studies_id),
                   "p_rep": int(n_rep[r.index].sum()) if n_rep is not None and studies_rep else None,
                   "p_id": int(any_n[al.index].sum()) if any_n is not None and len(al) else None}
            out.append(row)
    return out


def within_judgement(group, q1, q2, fav):
    """Within-study assessment from the two guiding questions (ROB-MEN, Table 4): "no", "fav:<treatment>", None
    (not answered) or "na" (group C)."""
    if group == "C":
        return "na"
    if q1 == "No" or (q1 == "Yes" and q2 == "No"):
        return "no"
    if q1 == "Yes" and q2 == "Yes":
        return f"fav:{fav}" if fav else None
    return None


def overall_pairwise(group, within, across):
    """Overall judgement of a pair (the app's proposeOverallJudgement): suspected bias in the within-study assessment
    wins; otherwise the across-study assessment (the only one for group C)."""
    if group != "C" and isinstance(within, str) and within.startswith("fav:"):
        return within
    return across if across in ("no",) or (isinstance(across, str) and across.startswith("fav:")) else None


def judgement_label(j):
    if j == "no":
        return "No bias detected"
    if isinstance(j, str) and j.startswith("fav:"):
        return f"Suspected bias favouring {j[4:]}"
    if j == "na":
        return "NA"
    return ""


def label_judgement(text):
    """The stored value of a label (inverse of judgement_label)."""
    if text == "No bias detected":
        return "no"
    if isinstance(text, str) and text.startswith("Suspected bias favouring "):
        return "fav:" + text[len("Suspected bias favouring "):]
    return None


# ---------------------------------------------------------------------------------------------------------------
# Step 2: ROB-MEN table
# ---------------------------------------------------------------------------------------------------------------
def direct_contributions(contrib):
    """{estimate key: {direct key: % contribution}} from the study contributions (with their direct comparison)."""
    if contrib is None or "direct" not in contrib.columns:
        return {}
    g = contrib.groupby(["comparison", "direct"], sort=False)["contribution"].sum().reset_index()
    out = {}
    for comp, sub in g.groupby("comparison", sort=False):
        tot = float(sub["contribution"].sum()) or 1.0
        out[rkey(comp)] = {rkey(dk): 100.0 * float(v) / tot for dk, v in zip(sub["direct"], sub["contribution"])}
    return out


def bias_contribution(est_key, contrib_row, pw_overall):
    """(c1, c2, total) % contribution of direct comparisons with suspected bias favouring the first / second
    treatment of the estimate, and with suspected bias favouring any treatment (ROB-MEN app: getBiasContribution,
    by the name of the favoured treatment; a bias favouring a third treatment counts in the total only)."""
    a, b = est_key.split(":", 1)
    c1 = c2 = tot = 0.0
    for dk, pct in (contrib_row or {}).items():
        j = pw_overall.get(dk)
        if isinstance(j, str) and j.startswith("fav:"):
            tot += pct
            if j[4:] == a:
                c1 += pct
            elif j[4:] == b:
                c2 += pct
    return c1, c2, tot


def propose_contribution(c1, c2, tot, a, b, threshold):
    """"none" (no substantial contribution from bias), "balanced", or "fav:<treatment>": favouring the treatment
    whose biased contribution is at least `threshold` percentage points larger; balanced when the contributions
    favouring the two treatments add up to at least `threshold` but neither is that much larger (biases favouring a
    third treatment are not counted here, as in ROB-MEN's columns)."""
    thr = float(threshold if threshold is not None else DEFAULT_RB_THRESHOLD)
    if abs(c1 - c2) >= thr and max(c1, c2) > 0:
        return f"fav:{a}" if c1 > c2 else f"fav:{b}"
    if c1 + c2 >= thr:
        return "balanced"
    return "none"


def propose_smallstudy(nma, nmr, a, b, beneficial, ratio):
    """"none" or "fav:<treatment>" from the network estimate (te, lo, hi) and the network meta-regression estimate
    at the smallest variance: small-study effects when the network estimate lies outside the 95% interval of the
    meta-regression estimate (which includes intervals that do not overlap; ROB-MEN looks at the overlap of the
    intervals and whether an estimate lies outside the other interval: the meta-regression estimate outside the
    network interval alone is not used, as it is often only an imprecise extrapolation); favoured treatment: the one
    the unadjusted estimate favours more. None when an estimate is missing."""
    if not (nma and nmr and _finite(*nma) and _finite(*nmr)):
        return None
    te, lo, hi = map(float, nma)
    rt, rl, rh = map(float, nmr)
    if rl <= te <= rh:
        return "none"
    shift = (math.log(te) - math.log(rt)) if ratio else (te - rt)
    if shift == 0:
        return "none"
    # A vs B: larger values favour A for a beneficial outcome, B for a harmful one
    favours_a = (shift > 0) == bool(beneficial)
    return f"fav:{a}" if favours_a else f"fav:{b}"


def overall_robmen(contr, sse, indirect_only, ind):
    """ROB-MEN overall level (1 low, 2 some concerns, 3 high; None when the contribution is not judged), as the app's
    ProposeOverallRob and Table 2 of the guidance paper."""
    if contr is None:
        return None
    if contr in ("none", "balanced"):
        return 1 if (sse == "none" or (indirect_only and ind == "no")) else 2
    if isinstance(contr, str) and contr.startswith("fav:"):
        x = contr[4:]
        return 3 if (sse == f"fav:{x}" or (indirect_only and ind == f"fav:{x}")) else 2
    return 2


def contribution_label(v):
    if v == "none":
        return "No substantial contribution from bias"
    if v == "balanced":
        return "Substantial contribution from bias balanced"
    if isinstance(v, str) and v.startswith("fav:"):
        return f"Substantial contribution from bias favouring {v[4:]}"
    return ""


def smallstudy_label(v):
    if v == "none":
        return "No evidence of small-study effects"
    if isinstance(v, str) and v.startswith("fav:"):
        return f"Evidence of small-study effects favouring {v[4:]}"
    return ""


def label_value(text):
    """Stored value of a contribution / small-study label (inverse of the two functions above)."""
    if not isinstance(text, str):
        return None
    if text.startswith("No "):
        return "none"
    if text.endswith("balanced"):
        return "balanced"
    if " favouring " in text:
        return "fav:" + text.split(" favouring ", 1)[1]
    return None


# ---------------------------------------------------------------------------------------------------------------
# help for the users: answers that follow from the data or from one general assumption
# ---------------------------------------------------------------------------------------------------------------
FAVOUR_RULES = {"newer": "the newer intervention", "active": "the active intervention (over an inactive one)",
                "sponsor": "the sponsored intervention (by an order)", "pairwise": "decided pair by pair"}


def auto_within(group, n_rep, n_id):
    """Within-study answer that follows from the data: no study of the pair misses the outcome (ROB-MEN: no bias
    detected when the numbers of studies are equal). None otherwise."""
    if group in ("A", "B") and n_id and n_rep == n_id:
        return "no"
    return None


def setup_across(setup, t1, t2):
    """Across-study judgement of a pair from the general assumption of the set-up (None: no assumption for it).
    setup: {"suspect": "no"|"yes", "favour": key of FAVOUR_RULES, "order": [oldest ... newest],
            "inactive": [...], "sponsor": [...], "unpub": [interventions with unpublished data obtained]}"""
    st = setup or {}
    if st.get("suspect") == "no":
        return "no"
    if st.get("suspect") != "yes":
        return None
    rule = st.get("favour")
    fav = None
    if rule in ("newer", "sponsor"):
        # the later intervention of the order: the newer one, or the sponsored one (sponsorship belongs to the
        # comparison, not to the intervention: an order expresses it for each pair)
        order = [str(x) for x in (st.get("order") or [])]
        if t1 in order and t2 in order:
            fav = t1 if order.index(t1) > order.index(t2) else t2
    elif rule == "active":
        inactive = set(map(str, st.get("inactive") or []))
        if (t1 in inactive) != (t2 in inactive):
            fav = t2 if t1 in inactive else t1
        elif inactive:
            return "no"     # two active (or two inactive) interventions: no direction assumed
    else:
        return None
    if fav is None:
        return None
    if fav in set(map(str, st.get("unpub") or [])):
        return "no"         # unpublished data obtained for the favoured intervention (ROB-MEN's example)
    return f"fav:{fav}"


def explain_level(level, rule_level, contr, sse, indirect_only, ind, c1, c2, a, b, overridden):
    """One sentence on why an estimate has its ROB-MEN level."""
    names = {1: "Low risk", 2: "Some concerns", 3: "High risk"}
    if level is None:
        return ""

    def contr_txt():
        if contr == "none":
            return "no substantial contribution from evidence with suspected bias"
        if contr == "balanced":
            return f"biased contributions balanced ({c1:.0f}% favour {a}, {c2:.0f}% favour {b})"
        if isinstance(contr, str) and contr.startswith("fav:"):
            x = contr[4:]
            pct = c1 if x == a else c2
            return f"{pct:.0f}% of the evidence comes from comparisons with suspected bias favouring {x}"
        return "contribution not evaluated"

    def sse_txt():
        if sse == "none":
            return "no small-study effects"
        if isinstance(sse, str) and sse.startswith("fav:"):
            return f"small-study effects favour {sse[4:]}"
        return "small-study effects not evaluated"

    def ind_txt():
        if ind == "no":
            return "no suspected bias in the indirect comparison"
        if isinstance(ind, str) and ind.startswith("fav:"):
            return f"the indirect comparison is suspected of bias favouring {ind[4:]}"
        return "the indirect comparison is not judged yet"

    parts = [contr_txt(), sse_txt()] + ([ind_txt()] if indirect_only else [])
    text = f"{names[level]}: " + "; ".join(parts) + "."
    if overridden and rule_level and rule_level != level:
        text += f" (Set by hand; the rule gives {names[rule_level]}.)"
    return text

"""CINeMA evaluation in NMAstudio: the report. The judgements of the six domains for every comparison, and the
confidence rating (High / Moderate / Low / Very low) by a rule the user chooses, which can be changed by hand.

The CINeMA software proposes no rating (every comparison starts at High and is set by hand); the CINeMA paper
(Nikolakopoulou et al., PLoS Med 2020;17:e1003082) suggests starting at high and dropping 1 level for each domain with
some concerns and 2 for each domain with major concerns, considering related domains jointly ("avoiding downgrading the
overall level of confidence more than once for related concerns"). The rules below follow that guidance.
The table has the columns of the CINeMA software's report (also read by NMAstudio's league tables and NMA-KIT).
"""

import json

DOMAIN_NAMES = ["Within-study bias", "Reporting bias", "Indirectness", "Imprecision", "Heterogeneity", "Incoherence"]
LEVEL_LABELS = {1: "No concerns", 2: "Some concerns", 3: "Major concerns"}
RB_LABELS = {1: "Low risk", 2: "Some concerns", 3: "High risk"}
RATINGS = ["High", "Moderate", "Low", "Very low"]
NOT_RATED = "Not rated"   # (a domain not judged yet: no confidence rating, unless set by hand)
RATING_RULES = {
    "paper": "−1 level for each domain with some concerns, −2 for each with major concerns",
    "joint": "−1 / −2 for each domain, with imprecision, heterogeneity and incoherence counted once (the worst of "
             "the three)",
    "worst": "By the worst domain only (some concerns −1, major concerns −2)",
    "manual": "All start at High; set the ratings by hand (as in the CINeMA software)",
}
DEFAULT_RATING_RULE = "joint"


def all_judged(levels):
    """Every domain judged: needed for a confidence rating."""
    return all(levels.get(d) is not None for d in DOMAIN_NAMES)


def rating_by_rule(levels, rule):
    """Index in RATINGS (0 High ... 3 Very low) from the levels of the domains ({domain: 1|2|3}; a domain not judged
    (None): no rating, see all_judged)."""
    drop = {2: 1, 3: 2}
    vals = {d: levels.get(d) for d in DOMAIN_NAMES}
    if rule == "manual":
        return 0
    if rule == "worst":
        worst = max([v for v in vals.values() if v] or [1])
        return min(3, drop.get(worst, 0))
    if rule == "joint":
        related = max([vals[d] for d in ("Imprecision", "Heterogeneity", "Incoherence") if vals[d]] or [1])
        total = sum(drop.get(vals[d], 0) for d in ("Within-study bias", "Reporting bias", "Indirectness"))
        return min(3, total + drop.get(related, 0))
    return min(3, sum(drop.get(v, 0) for v in vals.values() if v))   # "paper"


def reasons(levels):
    """Domains with some or major concerns (the reasons for downgrading that CINeMA allows)."""
    return [d for d in DOMAIN_NAMES if (levels.get(d) or 0) >= 2]


def domain_label(domain, level):
    if not level:
        return "Not judged"
    return (RB_LABELS if domain == "Reporting bias" else LEVEL_LABELS)[int(level)]


def build_report(net_df, k, store, raw_data=None, settings=None, uploaded=None):
    """Rows of the report: one per comparison (every pair of the outcome's network) with the levels of the six
    domains from the evaluation saved in the store, and the information needed for the rating."""
    from tools.functions_cinema_eval import (effective_estimates, study_contributions, study_levels, rob_split,
                                             judge, range_of_equivalence, JUDGES, RATIO_MEASURES, DEFAULT_THRESHOLDS,
                                             uploaded_note)
    store = store or {}
    ks = str(int(k))
    est, used = effective_estimates(net_df, k, uploaded)
    sm = str(est["sm"].dropna().iloc[0]) if "sm" in est.columns and est["sm"].notna().any() else ""
    nul = 1.0 if sm in RATIO_MEASURES else 0.0
    levels = {str(c): {} for c in est["comparison"].astype(str)}
    notes = []

    def state(d):
        st = (store.get(d) or {}).get(ks) or {}
        thr = dict(DEFAULT_THRESHOLDS, **(st.get("thresholds") or {}))
        return st.get("rule"), dict(st.get("overrides") or {}), thr

    # within-study bias and indirectness: the contributions split by the study-level judgements, and the rule chosen
    method = store.get("method") or "shortestpath"
    contrib = study_contributions(net_df, k, method)
    for d, name in (("sl", "Within-study bias"), ("ind", "Indirectness")):
        rule, own, thr = state(d)
        robs = study_levels(net_df, k, d)
        rows = {r["comparison"]: r for r in rob_split(contrib, robs)} if robs else {}
        n = 0
        for c in levels:
            lvl = int(own[c]) if own.get(c) else (judge(rows[c], rule, thr) if c in rows else None)
            levels[c][name] = lvl
            n += lvl is None
        if n:
            why = ("no judgements of the studies in the data" if not robs else
                   "choose a rule in its box" if not rule else "")
            notes.append(f"{name}: {n} comparison{'s' if n != 1 else ''} not judged" + (f" ({why})" if why else ""))

    # imprecision, heterogeneity, incoherence: CINeMA's rules with the range of equivalence
    roe = range_of_equivalence((store.get("swd") or {}).get(ks), sm)
    from tools.functions_cinema_eval import with_noloop
    noloop = (((store.get("inc") or {}).get(ks) or {}).get("noloop"))
    by = {str(r["comparison"]): r for r in with_noloop(est.to_dict("records"), noloop)}
    for mode, name in (("imp", "Imprecision"), ("het", "Heterogeneity"), ("inc", "Incoherence")):
        own = dict(((store.get(mode) or {}).get(ks) or {}).get("overrides") or {})
        n = 0
        for c in levels:
            lvl = int(own[c]) if own.get(c) else JUDGES[mode](by[c], roe, nul)
            levels[c][name] = lvl
            n += lvl is None
        if n:
            if mode == "inc" and any(by[c].get("split_wait") is True for c in levels):
                notes.append("Incoherence: not judged yet, SIDDE is still running for this outcome (the split of "
                             "direct and indirect evidence)")
                continue
            notes.append(f"{name}: {n} comparison{'s' if n != 1 else ''} not judged"
                         + (" (set the smallest worthwhile difference)" if roe is None else ""))

    # reporting bias: the ROB-MEN table
    try:
        from tools.cinema_rb_ui import pairwise_table, robmen_table
        from tools.functions_cinema_rb import rkey
        pw_rows, _ = pairwise_table(net_df, k, store, raw_data, settings)
        rb = {r["key"]: r["_level"] for r in robmen_table(net_df, k, store, pw_rows, uploaded)}
        open_pairs = sum(1 for r in pw_rows if r["_overall"] is None)
        for c in levels:
            levels[c]["Reporting bias"] = rb.get(rkey(c))
        if open_pairs:
            notes.append(f"Reporting bias: {open_pairs} pair{'s' if open_pairs != 1 else ''} not judged yet in the "
                         "pairwise comparisons table (counted as without suspected bias)")
    except Exception as e:
        print(f"[CINeMA] report, reporting bias: {e}")
        for c in levels:
            levels[c]["Reporting bias"] = None
        notes.append("Reporting bias: not available")

    if used:
        notes.append(uploaded_note(used, bool(uploaded and uploaded.get("own"))))
    rows = []
    for c, lv in levels.items():
        r = by[c]
        n_st = r.get("k")
        try:
            n_st = int(n_st) if n_st == n_st and n_st is not None else 0
        except (TypeError, ValueError):
            n_st = 0
        rows.append({"comparison": c, "studies": n_st, "levels": lv})
    return rows, notes


def report_table(rows, rule, overrides):
    """The report in the CINeMA software's format (list of dicts), with the rating by the rule unless set by hand;
    a comparison with a domain not judged has no rating (NOT_RATED), unless set by hand."""
    out = []
    for r in rows:
        lv = r["levels"]
        by_rule = RATINGS[rating_by_rule(lv, rule)] if all_judged(lv) else NOT_RATED
        own = (overrides or {}).get(r["comparison"])
        rating = own if own in RATINGS else by_rule
        row = {"Comparison": r["comparison"], "Number of studies": r["studies"]}
        for d in DOMAIN_NAMES:
            row[d] = domain_label(d, lv.get(d))
        row["Confidence rating"] = rating
        row["Reason(s) for downgrading"] = json.dumps(reasons(lv)) if rating in RATINGS[1:] else "[]"
        row["_by_rule"] = by_rule
        row["_edited"] = bool(own in RATINGS)
        out.append(row)
    return out

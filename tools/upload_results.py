"""Results of a network meta-analysis run outside NMAstudio (Setup -> "Import existing results", pages/import_results.py).

The study data are imported as usual (Setup); instead of running the analysis, the user uploads for each outcome
(pages/import_results.py):

1. relative effects and consistency (required, CSV): one row per pair of interventions
   treat1, treat2, nma, nma_lci, nma_uci, [direct, direct_lci, direct_uci], [indirect, indirect_lci,
   indirect_uci], [p_consistency], [pi_lci, pi_uci]   (estimates of treat1 vs treat2, natural scale)
2. ranking (optional, CSV): intervention, score (0-1, higher = better); P-score or SUCRA is chosen on the page
   (the rankograms can be computed by NMAstudio from the study data)
3. heterogeneity and global inconsistency (optional, typed): tau2, Q, df, p

The page adds the outcome to every table (column "outcome"); the tables are checked against the study data and
turned into the same stored results the analysis of NMAstudio makes, so the Results and NMA-KIT pages work
unchanged. results_source_STORAGE records what was uploaded and what NMAstudio computed.
"""

import base64
import io

import numpy as np
import pandas as pd

EFFECT_COLS = ["outcome", "treat1", "treat2", "nma", "nma_lci", "nma_uci"]
OPTIONAL_EFFECT_COLS = ["direct", "direct_lci", "direct_uci", "indirect", "indirect_lci", "indirect_uci",
                        "p_consistency", "pi_lci", "pi_uci"]
RANKING_COLS = ["outcome", "intervention", "score"]
from tools.effect_measures import RATIO_MEASURES as RATIO   # (OR, RR, HR, ROM)

# the variables asked for each file: (variable, label, required, other usual column names)
EFFECT_VARS = [
    ("treat1", "Intervention 1", True, ["t1", "treatment1", "trt1", "intervention1", "int1", "treat_1", "treatment_a", "treat_a", "trt_a", "intervention_a", "experimental"]),
    ("treat2", "Intervention 2", True, ["t2", "treatment2", "trt2", "intervention2", "int2", "comparator", "treat_2", "treatment_b", "treat_b", "trt_b", "intervention_b", "control"]),
    ("nma", "NMA estimate", True, ["network", "te", "estimate", "effect", "est", "nma_est", "te_nma", "network_estimate", "rr", "or", "hr", "md", "smd", "rd"]),
    ("nma_lci", "NMA lower CI", True, ["lci", "lower", "ci_lower", "lb", "nma_lower", "lower_ci", "nma_lb", "lowci", "low", "lcl", "ci_low", "lower_95"]),
    ("nma_uci", "NMA upper CI", True, ["uci", "upper", "ci_upper", "ub", "nma_upper", "upper_ci", "nma_ub", "upci", "high", "ucl", "ci_high", "upper_95"]),
    ("direct", "Direct estimate", False, ["dir", "direct_est", "te_direct"]),
    ("direct_lci", "Direct lower CI", False, ["direct_lower", "direct_lb", "dir_lci", "direct_low"]),
    ("direct_uci", "Direct upper CI", False, ["direct_upper", "direct_ub", "dir_uci", "direct_up"]),
    ("indirect", "Indirect estimate", False, ["indir", "indirect_est", "te_indirect"]),
    ("indirect_lci", "Indirect lower CI", False, ["indirect_lower", "indirect_lb", "indir_lci", "indirect_low"]),
    ("indirect_uci", "Indirect upper CI", False, ["indirect_upper", "indirect_ub", "indir_uci", "indirect_up"]),
    ("p_consistency", "Direct vs indirect p-value", False, ["p", "pval", "p_value", "p_value_", "p_val", "p_netsplit", "p_inconsistency",
                                                          "p_split", "p_nodesplit"]),
    ("pi_lci", "Prediction interval lower", False, ["pi_lower", "pred_lower", "lower_pi", "pi_lb"]),
    ("pi_uci", "Prediction interval upper", False, ["pi_upper", "pred_upper", "upper_pi", "pi_ub"]),
]
RANKING_VARS = [
    ("intervention", "Intervention", True, ["treatment", "treat", "trt", "intervention_name"]),
    ("score", "Score (P-score or SUCRA)", True, ["pscore", "p_score", "sucra", "p-score"]),
]
VARS = {"effects": EFFECT_VARS, "ranking": RANKING_VARS}


def _key(c):
    return str(c).strip().lower().replace(" ", "_").replace("-", "_").replace(".", "_")


def guess_mapping(columns, kind):
    """{variable: column of the file} from the names of the columns (None when no column fits)."""
    keys = {_key(c): c for c in columns}
    out = {}
    for var, _, _, other in VARS[kind]:
        out[var] = next((keys[k] for k in [var] + [_key(o) for o in other] if k in keys), None)
    return out


def apply_mapping(df, kind, mapping):
    """The file's columns renamed to the variables (columns not chosen are dropped); (table, missing required
    variables)."""
    mapping = {v: c for v, c in (mapping or {}).items() if c is not None and c in df.columns}
    missing = [label for var, label, req, _ in VARS[kind] if req and var not in mapping]
    return df[list(mapping.values())].set_axis(list(mapping.keys()), axis=1), missing


# ---------------------------------------------------------------- reading ----
def read_table(contents, name):
    """One uploaded CSV file (one outcome, one kind) -> (table, None) or (None, problem)."""
    try:
        raw = base64.b64decode(contents.split(",", 1)[1])
        if str(name).lower().endswith((".xlsx", ".xls")):
            try:
                df = pd.read_excel(io.BytesIO(raw))
            except ImportError:
                return None, "Excel files cannot be read on this server; please upload a CSV file."
        else:
            text = raw.decode("utf-8-sig")
            sep = ";" if text.count(";") > text.count(",") else ","
            df = pd.read_csv(io.StringIO(text), sep=sep)
        df.columns = [str(c).strip() for c in df.columns]
        return df, None
    except Exception as e:  # unreadable file
        return None, f"could not be read ({type(e).__name__})."


# ---------------------------------------------------------------- checking ----
def study_treatments(net_df, k):
    """Interventions with data for outcome k (0-based) in the imported study data."""
    te = f"TE{k + 1}"
    d = net_df[net_df[te].notna()] if te in net_df.columns else net_df
    return set(d["treat1"].astype(str)) | set(d["treat2"].astype(str))


def canonical_outcomes(tables, outcome_names):
    """The outcome column of every table written as in the project (the names are matched ignoring case and
    surrounding spaces)."""
    lookup = {str(n).strip().casefold(): str(n) for n in (outcome_names or [])}
    out = {}
    for kind, df in tables.items():
        if "outcome" in df.columns:
            df = df.copy()
            df["outcome"] = [lookup.get(str(v).strip().casefold(), str(v).strip()) for v in df["outcome"]]
            for c in ("treat1", "treat2", "intervention"):
                if c in df.columns:
                    df[c] = df[c].astype(str).str.strip()
        out[kind] = df
    return out


def validate(tables, net_df, outcome_names):
    """(errors, warnings, missing_p) - errors stop the upload; missing_p: outcomes without consistency p-values."""
    errors, warnings, missing_p = [], [], []
    tables = canonical_outcomes(tables, outcome_names)
    eff = tables.get("effects")
    if eff is None:
        return ["The relative effects file is missing (required)."], warnings, missing_p
    absent = [c for c in EFFECT_COLS if c not in eff.columns]
    if absent:
        return [f"Relative effects: missing column(s) {', '.join(absent)}."], warnings, missing_p
    names = [str(n) for n in (outcome_names or [])]
    eff = eff.copy()
    eff["outcome"] = eff["outcome"].astype(str).str.strip()
    unknown = sorted(set(eff["outcome"]) - set(names))
    if unknown:
        errors.append(f"Relative effects: outcome(s) not in your project: {', '.join(unknown)} "
                      f"(the outcomes are: {', '.join(names)}).")
    for k, name in enumerate(names):
        e = eff[eff["outcome"] == name]
        if e.empty:
            errors.append(f"{name}: no relative effects uploaded.")
            continue
        treats = study_treatments(net_df, k)
        up = set(e["treat1"].astype(str).str.strip()) | set(e["treat2"].astype(str).str.strip())
        # the interventions must be the same in the study data and in the results (both directions)
        extra = sorted(up - treats)
        if extra:
            errors.append(f"{name}: intervention(s) in the results but not in the study data: {', '.join(extra)}.")
        absent_t = sorted(treats - up)
        if absent_t:  # e.g. studies left out by the analysis (no events in both arms): allowed, said
            warnings.append(f"{name}: intervention(s) in the study data but not in the results: "
                            f"{', '.join(absent_t)} (they are not shown in the results).")
        pairs = {frozenset((str(a).strip(), str(b).strip())) for a, b in zip(e["treat1"], e["treat2"])}
        ts = sorted(up & treats)
        missing = [f"{x} vs {y}" for i, x in enumerate(ts) for y in ts[i + 1:] if frozenset((x, y)) not in pairs]
        if missing:
            errors.append(f"{name}: {len(missing)} pair(s) of interventions missing, e.g. {', '.join(missing[:3])} "
                          "(every pair of the interventions in the results is needed).")
        bad_ci = e[(pd.to_numeric(e["nma_lci"], errors="coerce") > pd.to_numeric(e["nma"], errors="coerce"))
                   | (pd.to_numeric(e["nma_uci"], errors="coerce") < pd.to_numeric(e["nma"], errors="coerce"))]
        if len(bad_ci):
            errors.append(f"{name}: {len(bad_ci)} row(s) with a confidence interval that does not contain the "
                          "network estimate.")
        if e[["nma", "nma_lci", "nma_uci"]].apply(pd.to_numeric, errors="coerce").isna().any().any():
            errors.append(f"{name}: network estimates and their CI must be numbers for every pair.")
        # direct estimates for pairs without studies
        if "direct" in e.columns:
            with_studies = _pairs_with_studies(net_df, k)
            d = e[pd.to_numeric(e["direct"], errors="coerce").notna()]
            orphan = [f"{a} vs {b}" for a, b in zip(d["treat1"], d["treat2"])
                      if frozenset((str(a).strip(), str(b).strip())) not in with_studies]
            if orphan:
                warnings.append(f"{name}: direct estimates given for pairs without studies in the data "
                                f"({', '.join(orphan[:4])}{', …' if len(orphan) > 4 else ''}).")
        if "p_consistency" not in e.columns or pd.to_numeric(e["p_consistency"], errors="coerce").isna().all():
            missing_p.append(name)
    rk = tables.get("ranking")
    if rk is not None:
        absent = [c for c in RANKING_COLS if c not in rk.columns]
        if absent:
            errors.append(f"Ranking: missing column(s) {', '.join(absent)}.")
        else:
            rk = rk.copy()
            rk["outcome"] = rk["outcome"].astype(str).str.strip() if "outcome" in rk.columns else ""
            unknown_r = sorted(set(rk["outcome"]) - set(names))
            if unknown_r:
                errors.append(f"Ranking: outcome(s) not in your project: {', '.join(unknown_r)}.")
            for k, name in enumerate(names):
                r = rk[rk["outcome"] == name]
                if r.empty:
                    continue  # no ranking for this outcome: allowed
                treats = study_treatments(net_df, k)
                got = set(r["intervention"].astype(str).str.strip())
                extra = sorted(got - treats)
                if extra:
                    errors.append(f"Ranking, {name}: intervention(s) not in the study data: {', '.join(extra)}.")
                eff_t = set(eff.loc[eff["outcome"] == name, "treat1"].astype(str).str.strip()) | set(
                    eff.loc[eff["outcome"] == name, "treat2"].astype(str).str.strip())
                no_score = sorted((eff_t & treats) - got)
                if no_score:
                    errors.append(f"Ranking, {name}: intervention(s) of the results without a score: "
                                  f"{', '.join(no_score)}.")
                sc = pd.to_numeric(r["score"], errors="coerce")
                if ((sc < 0) | (sc > 1)).any() or sc.isna().any():
                    errors.append(f"Ranking, {name}: every score must be a number between 0 and 1.")
                if r["intervention"].astype(str).str.strip().duplicated().any():
                    errors.append(f"Ranking, {name}: an intervention appears more than once.")
    return errors, warnings, missing_p


def _pairs_with_studies(net_df, k):
    te = f"TE{k + 1}"
    d = net_df[net_df[te].notna()] if te in net_df.columns else net_df
    return {frozenset((str(a), str(b))) for a, b in zip(d["treat1"], d["treat2"])}


def _studies_per_pair(net_df, k):
    te = f"TE{k + 1}"
    d = net_df[net_df[te].notna()] if te in net_df.columns else net_df
    out = {}
    for (a, b), g in d.groupby(["treat1", "treat2"]):
        key = frozenset((str(a), str(b)))
        out[key] = out.get(key, 0) + g["studlab"].nunique()
    return out


# ---------------------------------------------------------------- building ----
def _num(v):
    v = pd.to_numeric(v, errors="coerce")
    return float(v) if pd.notna(v) else np.nan


def _pair_table(e, es):
    """{(a, b): estimates of a vs b} for both directions of every uploaded pair."""
    ratio = es in RATIO
    inv = (lambda v: 1.0 / v if pd.notna(v) and v != 0 else np.nan) if ratio else (lambda v: -v)
    P = {}
    for _, r in e.iterrows():
        a, b = str(r["treat1"]).strip(), str(r["treat2"]).strip()
        g = lambda c: _num(r[c]) if c in r.index else np.nan
        row = {"nma": g("nma"), "lci": g("nma_lci"), "uci": g("nma_uci"),
               "direct": g("direct"), "d_lci": g("direct_lci"), "d_uci": g("direct_uci"),
               "indirect": g("indirect"), "i_lci": g("indirect_lci"), "i_uci": g("indirect_uci"),
               "p": g("p_consistency"), "pi_lci": g("pi_lci"), "pi_uci": g("pi_uci")}
        P[(a, b)] = row
        P[(b, a)] = {"nma": inv(row["nma"]), "lci": inv(row["uci"]), "uci": inv(row["lci"]),
                     "direct": inv(row["direct"]), "d_lci": inv(row["d_uci"]), "d_uci": inv(row["d_lci"]),
                     "indirect": inv(row["indirect"]), "i_lci": inv(row["i_uci"]), "i_uci": inv(row["i_lci"]),
                     "p": row["p"], "pi_lci": inv(row["pi_uci"]), "pi_uci": inv(row["pi_lci"])}
    return P


def _fmt(v, lo, hi):
    if pd.isna(v):
        return ""
    return f"{v:.2f}\n({lo:.2f}, {hi:.2f})" if pd.notna(lo) and pd.notna(hi) else f"{v:.2f}"


def league_two_outcomes(P1, P2, treats, name1, name2):
    """League table of two outcomes: outcome 1 below the diagonal (column vs row), outcome 2 above (row vs
    column), network estimates."""
    lt = pd.DataFrame("", index=treats, columns=treats)
    for i, r in enumerate(treats):
        for j, c in enumerate(treats):
            if i == j:
                lt.loc[r, c] = r
            elif i > j:
                x = P1.get((c, r))
                lt.loc[r, c] = _fmt(x["nma"], x["lci"], x["uci"]) if x else ""
            else:
                x = P2.get((r, c))
                lt.loc[r, c] = _fmt(x["nma"], x["lci"], x["uci"]) if x else ""
    return lt


def build_results(tables, net_df, outcome_names, effect_sizes, directions, computed=None, league_pair=None,
                  score_types=None):
    """The stored results (as the analysis of NMAstudio makes them) from the uploaded tables.

    computed: optional results of NMAstudio for the parts the user asked it to compute, per outcome index:
    {"consistency": {k: (consistency_df, netsplit_all_df)}}.
    Returns (stores, source) - stores: {store id: value}; source: what was uploaded / computed.
    """
    computed = computed or {}
    tables = canonical_outcomes(tables, outcome_names)
    eff = tables["effects"].copy()
    eff["outcome"] = eff["outcome"].astype(str).str.strip()
    rk = tables.get("ranking")
    net = tables.get("network")
    names = [str(n) for n in outcome_names]
    forest, league, ranking, consistency, netsplit, netsplit_all, pair_tables, treat_lists = ([] for _ in range(8))
    source = {"results": "uploaded", "ranking": {}, "consistency": {}}

    for k, name in enumerate(names):
        es = str(effect_sizes[k]) if k < len(effect_sizes) else "RR"
        e = eff[eff["outcome"] == name]
        P = _pair_table(e, es)
        treats = sorted({a for a, _ in P})
        nrow = net[net["outcome"].astype(str).str.strip() == name].iloc[0] if (
            net is not None and "outcome" in net.columns and (net["outcome"].astype(str).str.strip() == name).any()) else None
        tau2 = _num(nrow.get("tau2")) if nrow is not None else np.nan

        # consistency computed by NMAstudio (p-values not uploaded, the user asked for them)
        comp = (computed.get("consistency") or {}).get(k)
        if comp is not None:
            _, ns_all = comp
            for _, r in ns_all.iterrows():
                a, b = str(r["comparison"]).split(":", 1)
                for x, y in ((a, b), (b, a)):
                    if (x, y) in P:
                        P[(x, y)]["p"] = _num(r["p-value"])
                        # direct / indirect estimates from NMAstudio where none were uploaded
                        if pd.isna(P[(x, y)]["direct"]) and pd.notna(_num(r["direct"])):
                            sgn = (x, y) == (a, b)
                            vals = (_num(r["direct"]), _num(r["direct_low"]), _num(r["direct_up"]))
                            ivals = (_num(r["indirect"]), _num(r["indirect_low"]), _num(r["indirect_up"]))
                            if not sgn:
                                inv = (lambda v: 1.0 / v) if es in RATIO else (lambda v: -v)
                                vals = (inv(vals[0]), inv(vals[2]), inv(vals[1]))
                                ivals = (inv(ivals[0]), inv(ivals[2]), inv(ivals[1]))
                            P[(x, y)].update(direct=vals[0], d_lci=vals[1], d_uci=vals[2],
                                             indirect=ivals[0], i_lci=ivals[1], i_uci=ivals[2])

        # forest data: every intervention against every reference (both directions)
        rows = []
        for (t, r), x in P.items():
            rows.append({"Treatment": t, es: x["nma"], "CI_lower": x["lci"], "CI_upper": x["uci"],
                         "pre_lower": x["pi_lci"], "pre_upper": x["pi_uci"], "WEIGHT": 1.0, "tau2": tau2,
                         "direct": x["direct"], "direct_lower": x["d_lci"], "direct_upper": x["d_uci"],
                         "indirect": x["indirect"], "indirect_lower": x["i_lci"], "indirect_upper": x["i_uci"],
                         "Reference": r})
        fd = pd.DataFrame(rows).sort_values(["Reference", "Treatment"]).reset_index(drop=True)
        forest.append(fd.to_json(orient="split"))

        # league table: network estimates below the diagonal (column vs row), direct ones above (row vs column)
        lt = pd.DataFrame("", index=treats, columns=treats)
        for i, rr in enumerate(treats):
            for j, cc in enumerate(treats):
                if i == j:
                    lt.loc[rr, cc] = rr
                elif i > j:
                    x = P[(cc, rr)]
                    lt.loc[rr, cc] = _fmt(x["nma"], x["lci"], x["uci"])
                else:
                    x = P[(rr, cc)]
                    lt.loc[rr, cc] = _fmt(x["direct"], x["d_lci"], x["d_uci"]) or "."
        league.append(lt.to_json(orient="split"))

        # ranking (scores with the outcome's direction applied; the app reverses harmful outcomes itself)
        r_k = rk[rk["outcome"].astype(str).str.strip() == name] if rk is not None and "outcome" in rk.columns else None
        if r_k is not None and len(r_k):
            sc = pd.to_numeric(r_k["score"], errors="coerce")
            harmful = str(directions[k] if k < len(directions) else "beneficial") != "beneficial"
            stored = (1 - sc) if harmful else sc
            ranking.append(pd.DataFrame({"treatment": r_k["intervention"].astype(str).str.strip().values,
                                         "pscore": stored.round(4).values}).to_json(orient="split"))
            # P-score or SUCRA (chosen on the page for each outcome)
            source["ranking"][str(k)] = str((score_types or [])[k]) if k < len(score_types or []) and (
                score_types or [])[k] else "P-score"
        else:
            ranking.append(pd.DataFrame({"treatment": treats, "pscore": [np.nan] * len(treats)}).to_json(orient="split"))

        # global inconsistency test: uploaded, computed by NMAstudio, or not available
        if comp is not None:
            cons = comp[0].copy()
            source["consistency"][str(k)] = "nmastudio"
        elif nrow is not None and pd.notna(_num(nrow.get("p"))):
            cons = pd.DataFrame([{"Q": _num(nrow.get("q")), "df(Q)": _num(nrow.get("df")),
                                  "p-value": _num(nrow.get("p"))}])
            source["consistency"][str(k)] = "uploaded"
        else:
            cons = pd.DataFrame([{"Q": np.nan, "df(Q)": np.nan, "p-value": np.nan}])
            source["consistency"][str(k)] = "uploaded" if any(pd.notna(x["p"]) for x in P.values()) else "none"
        consistency.append(cons.to_json(orient="split"))

        # side-splitting: every comparison once (alphabetical "A:B") and the ones with a p-value as text
        kstud = _studies_per_pair(net_df, k)
        all_rows, cons_rows = [], []
        for i, a in enumerate(treats):
            for b in treats[i + 1:]:
                x = P[(a, b)]
                all_rows.append({"comparison": f"{a}:{b}", "k": kstud.get(frozenset((a, b)), 0),
                                 "direct": x["direct"], "direct_low": x["d_lci"], "direct_up": x["d_uci"],
                                 "nma": x["nma"], "indirect": x["indirect"], "indirect_low": x["i_lci"],
                                 "indirect_up": x["i_uci"], "p-value": x["p"]})
                if pd.notna(x["p"]):
                    txt = lambda v, lo, hi: f"{round(v, 2)} ({round(lo, 2)}, {round(hi, 2)})" if pd.notna(v) else ""
                    cons_rows.append({"comparison": f"{a}:{b}", "direct": txt(x["direct"], x["d_lci"], x["d_uci"]),
                                      "indirect": txt(x["indirect"], x["i_lci"], x["i_uci"]), "p-value": x["p"]})
        netsplit_all.append(pd.DataFrame(all_rows).to_json(orient="split"))
        netsplit.append(pd.DataFrame(cons_rows, columns=["comparison", "direct", "indirect", "p-value"]).to_json(orient="split"))
        pair_tables.append(P)
        treat_lists.append(treats)

    # league table for two outcomes (the pair chosen in Setup, or the first two)
    a, b = (league_pair if league_pair and len(league_pair) == 2 else [0, 1])
    compared = {"indices": [a], "names": [names[a]] if names else [], "league_table": pd.DataFrame().to_json(orient="split")}
    if len(names) >= 2 and a != b:
        treats = sorted(set(treat_lists[a]) | set(treat_lists[b]))
        lt2 = league_two_outcomes(pair_tables[a], pair_tables[b], treats, names[a], names[b])
        compared = {"indices": [a, b], "names": [names[a], names[b]], "league_table": lt2.to_json(orient="split")}

    stores = {
        "forest_data_STORAGE": forest,
        "league_table_data_STORAGE": {"data": league, "compared_outcomes": compared},
        "ranking_data_STORAGE": ranking,
        "consistency_data_STORAGE": consistency,
        "net_split_data_STORAGE": netsplit,
        "net_split_ALL_data_STORAGE": netsplit_all,
    }
    return stores, source


def league_both_from_forest(forest_list, a, b):
    """League table of two outcomes from the stored forest data (uploaded results: no R)."""
    def pairs(js):
        df = pd.read_json(io.StringIO(js), orient="split")
        es = df.columns[1]
        return {(str(t), str(r)): {"nma": v, "lci": lo, "uci": hi}
                for t, r, v, lo, hi in zip(df["Treatment"], df["Reference"], df[es], df["CI_lower"], df["CI_upper"])}
    P1, P2 = pairs(forest_list[a]), pairs(forest_list[b])
    treats = sorted({t for t, _ in P1} | {t for t, _ in P2})
    return league_two_outcomes(P1, P2, treats, "", "")



def direct_as_pairwise(forest_list):
    """The uploaded direct estimates in the form of the pairwise meta-analyses (treat1, treat2, TE_diamond on the
    natural scale, as the pairwise results), per outcome: the centre of the standard funnel plots."""
    out = []
    for js in forest_list or []:
        try:
            df = pd.read_json(io.StringIO(js), orient="split")
            es = df.columns[1]
            d = pd.to_numeric(df["direct"], errors="coerce")
            te = d.where(d > 0) if es in RATIO else d
            out.append(pd.DataFrame({"treat1": df["Treatment"], "treat2": df["Reference"], "TE_diamond": te})
                       .dropna().to_json(orient="split"))
        except (KeyError, ValueError, TypeError, IndexError):
            out.append(pd.DataFrame(columns=["treat1", "treat2", "TE_diamond"]).to_json(orient="split"))
    return out

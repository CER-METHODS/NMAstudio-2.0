"""Options of the frequentist analysis (R package netmeta), chosen on Set up analysis (pages/setup_analysis.py) for
each outcome and kept in analysis_settings_STORAGE["frequentist"]:

    {"rank": "P-score" | "SUCRA",                               (all outcomes)
     "outcomes": {"<outcome index>": {"model": ..., "effects": ..., "method_tau": ..., "random_ci": ..., "split": ...}}}

Settings saved by earlier versions (one choice for all outcomes: "effects", "method_tau", ... at the top level, "model"
as one model or one per type of data) are the starting values of every outcome.

Which choices an outcome allows depends on its data:

- model: inverse variance (netmeta) for every outcome; for binary outcomes with the events and participants of each arm
  measured as odds ratios also Mantel-Haenszel, the non-central hypergeometric model and penalised likelihood
  (netmetabin, method "MH", "NCH", "LRP": odds ratios only in netmeta).
- effects: common or random; Mantel-Haenszel and the non-central hypergeometric model are common-effect models.
- heterogeneity estimator (DL, ML, REML) and confidence intervals of the random effects (normal or t distribution):
  inverse variance with random effects only (penalised likelihood: multiplicative overdispersion, not tau^2).
- inconsistency (split of direct and indirect evidence): back-calculation (SIDE) or SIDDE; Mantel-Haenszel and the non-central hypergeometric model
  allow SIDDE only; penalised likelihood back-calculation only.
- zero events (binary outcomes): studies without events in any arm excluded or included (inverse variance with odds
  or risk ratios: netmeta's allstudies; penalised likelihood: kept or left out of its data; Mantel-Haenszel / NCH:
  always excluded), and the continuity correction of studies with zero events (no correction,
  0.5 or another value, added to every arm of the study: netmeta's incr, method.incr "only0"; Mantel-Haenszel / NCH:
  cc.pooled). Penalised likelihood uses neither; for risk differences studies without events are included whenever
  a correction is used.
- ranking: P-score or SUCRA (by simulation).
"""

import json

MODELS = {
    "Inverse": "Inverse variance",
    "MH": "Mantel–Haenszel",
    "NCH": "Non-central hypergeometric",
    "LRP": "Penalised likelihood",
}
EFFECTS = {"random": "Random effects", "common": "Common effect"}
TAU_METHODS = {
    "REML": "Restricted maximum likelihood (REML)",
    "DL": "DerSimonian–Laird (DL)",
    "ML": "Maximum likelihood (ML)",
}
RANDOM_CI = {"classic": "Normal distribution", "t-dist": "t distribution"}
SPLIT_METHODS = {"Back-calculation": "Back-calculation (SIDE, separate indirect from direct evidence)",
                 "SIDDE": "SIDDE (separate indirect from direct design evidence)"}
ZERO_STUDIES = {"exclude": "Exclude", "include": "Include"}
ZERO_INCR = {"0": "No correction", "0.5": "0.5", "other": "Other"}   # ("other": the value in "zero_incr_value")
RANK_METHODS = {"P-score": "P-score", "SUCRA": "SUCRA", "none": "No ranking results"}   # none: no ranking estimated

# the models of each type of data: binary, continuous, time to event
DATA_TYPES = {"binary": "binary outcomes", "continuous": "continuous outcomes", "tte": "time-to-event outcomes"}
MODELS_BY_TYPE = {"binary": list(MODELS), "continuous": ["Inverse"], "tte": ["Inverse"]}

# the options of each outcome, and their choices
OUTCOME_KEYS = ("model", "effects", "method_tau", "random_ci", "split", "zero_studies", "zero_incr")
CHOICES = {"model": MODELS, "effects": EFFECTS, "method_tau": TAU_METHODS, "random_ci": RANDOM_CI,
           "split": SPLIT_METHODS, "zero_studies": ZERO_STUDIES, "zero_incr": ZERO_INCR}
DEFAULTS = {
    "model": "Inverse",
    "effects": "random",
    "method_tau": "REML",
    "random_ci": "classic",
    "split": "Back-calculation",
    "zero_studies": "exclude",   # (netmeta's defaults: allstudies FALSE, incr 0.5)
    "zero_incr": "0.5",
    "rank": "P-score",
}

from tools.effect_measures import BINARY_MEASURES   # (OR, RR, RD)
COMMON_ONLY_MODELS = ("MH", "NCH")


def rank_method(settings):
    own = (settings or {}).get("frequentist") or {}
    return own.get("rank") if own.get("rank") in RANK_METHODS else DEFAULTS["rank"]


def outcome_options(settings, k, info=None):
    """The options chosen for outcome k (analysis_settings_STORAGE), completed with the starting values (settings of
    an earlier version, else the defaults). info: the outcome (outcome_info), for a model saved per type of data."""
    own = (settings or {}).get("frequentist") or {}
    out = dict(DEFAULTS)
    # settings of an earlier version: one choice for all outcomes
    for key in ("effects", "method_tau", "random_ci", "split"):
        if own.get(key) in CHOICES[key]:
            out[key] = own[key]
    model = own.get("model")
    if isinstance(model, dict):   # one model per type of data
        model = model.get((info or {}).get("type", "binary"))
    if model in MODELS:
        out["model"] = model
    # the choices of this outcome
    mine = ((own.get("outcomes") or {}).get(str(int(k))) or {})
    for key in OUTCOME_KEYS:
        if mine.get(key) in CHOICES[key]:
            out[key] = mine[key]
    out["zero_incr_value"] = incr_value(mine.get("zero_incr_value"))
    # the network analysed when the zero-event choices split it (Set up analysis): its treatments, "A|B|C"
    out["subnet"] = mine.get("subnet") if isinstance(mine.get("subnet"), str) and mine.get("subnet") else None
    out["rank"] = rank_method(settings)
    return out


def incr_value(v):
    """A continuity correction typed in ("Other"): a number above 0 (comma or point), as text; else None."""
    try:
        x = float(str(v).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None
    return f"{x:g}" if 0 < x < 1e6 else None


def data_type(sm):
    """The type of data of an effect measure: binary, continuous or time to event (tte)."""
    return "binary" if sm in BINARY_MEASURES else "tte" if sm == "HR" else "continuous"


def outcome_info(net_df, k, name=None, sm=None, arms=None):
    """What the data of outcome k allow: its effect measure and whether the events and participants of each arm are
    there (needed by the binary models of netmetabin). sm: the measure chosen on Set up analysis (the data are
    converted to it when the analysis is run), else the one of the data."""
    def col(c):
        return c in net_df.columns and net_df[c].notna().any()

    sm_col = f"effect_size{k + 1}"
    sm = sm or (str(net_df[sm_col].dropna().iloc[0]) if col(sm_col) else "")
    binary = sm in BINARY_MEASURES
    # (arms: given for data not converted yet; then for binary outcomes only)
    arms = (bool(arms) and binary) if arms is not None else all(col(f"{c}{k + 1}")
                                                                 for c in ("event1", "n1", "event2", "n2"))
    models = ["Inverse"]
    # the binary models of netmetabin: odds ratios only (netmetabin sets sm to "OR" for every method but "Inverse")
    if binary and arms and sm == "OR":
        models += ["MH", "LRP", "NCH"]
    return {"k": k, "name": name or f"Outcome {k + 1}", "sm": sm, "binary": binary, "arms": arms,
            "type": data_type(sm), "models": [m for m in MODELS if m in models]}


def resolve(options, info):
    """The options as they apply to the outcome (choices its data or model do not allow replaced), and the notes on
    what was replaced."""
    o = dict(options)
    notes = []
    if o["model"] not in info["models"]:
        notes.append(f"{MODELS[o['model']]} is not available for {info['name']} (it needs odds ratios with the "
                     "events and participants of each arm): inverse variance is used")
        o["model"] = "Inverse"
    if o["model"] in COMMON_ONLY_MODELS:
        o["effects"] = "common"
        o["split"] = "SIDDE"
    if o["model"] == "LRP" and o.get("split") == "SIDDE":
        o["split"] = "Back-calculation"   # (SIDDE does not work with penalised likelihood)
    if o["model"] != "Inverse" or o["effects"] != "random":
        o["method_tau"] = None
        o["random_ci"] = None
    # zero events: binary outcomes only; studies without events: inverse variance with odds / risk ratios (for risk
    # differences they are included whenever a correction is used); no correction with penalised likelihood
    if not info["binary"]:
        o["zero_studies"] = o["zero_incr"] = None
    else:
        if o["model"] in COMMON_ONLY_MODELS or (o["model"] == "Inverse" and info["sm"] == "RD"):
            o["zero_studies"] = None   # (Mantel-Haenszel / NCH: always excluded; penalised likelihood: the choice)
        if o["model"] == "LRP":
            o["zero_incr"] = None
        # inverse variance: an arm without events has no estimate without a correction (OR / RR: netmeta leaves the
        # study out; RD: no variance, netmeta fails): 0.5 (also for projects saved with "No correction")
        if o["model"] == "Inverse" and o.get("zero_incr") == "0":
            o["zero_incr"] = DEFAULTS["zero_incr"]
    return o, notes


def used_settings(settings):
    """The options of the last analysis run (kept as settings["used"] by "Run analysis", so the Results page keeps
    using them when the options are changed but the analysis is not run again); else the options chosen."""
    return (settings or {}).get("used") or settings or {}


def options_for(settings, net_df, k):
    """The options of outcome k for R (nma_fit in R_Codes/all_R_functions.R): the choices of Set up analysis resolved
    for its data; None values (not used) left out."""
    info = outcome_info(net_df, k)
    o, _ = resolve(outcome_options(used_settings(settings), k, info), info)
    # (the continuity correction as a number for R: "Other" its value, else 0.5)
    if o.get("zero_incr") == "other":
        o["zero_incr"] = o.get("zero_incr_value") or DEFAULTS["zero_incr"]
    o.pop("zero_incr_value", None)
    return {key: v for key, v in o.items() if v}


def options_key(settings, k):
    """A short key of the options used for outcome k (for caches of results made in R)."""
    return json.dumps((used_settings(settings) or {}).get("frequentist") or {}, sort_keys=True) + f"|{k}"


def score_name(settings, source, k):
    """The ranking score of outcome k: for uploaded results the type given for them (Import existing results), else
    the ranking measure of the last analysis run (P-score or SUCRA)."""
    if isinstance(source, dict) and source.get("results") == "uploaded":
        s = str((source.get("ranking") or {}).get(str(int(k))) or "")
        return s if s in ("P-score", "SUCRA") else "P-score"
    m = rank_method(used_settings(settings))
    return m if m != "none" else "P-score"   # (no ranking: nothing shown, the labels do not matter)


def ranking_skipped(settings, source=None):
    """True when the last analysis run in NMAstudio estimated no ranking (Set up analysis: "No ranking results")."""
    if isinstance(source, dict) and source.get("results") == "uploaded":
        return False
    return rank_method(used_settings(settings)) == "none"


def score_label(settings, source, indices):
    """The name of the scores shown together (outcomes `indices`): "P-score", "SUCRA", or "Ranking score" when they
    differ between the outcomes."""
    names = {score_name(settings, source, k) for k in indices} or {"P-score"}
    return names.pop() if len(names) == 1 else "Ranking score"


def relabel_scores(fig, label):
    """The figure with "P-score(s)" in its texts (axis and colour-bar titles, hover texts, notes) renamed to `label`
    (figures are made with P-score labels)."""
    if label == "P-score" or fig is None:
        return fig
    import plotly.graph_objects as go
    plural = "SUCRA values" if label == "SUCRA" else "ranking scores"
    text = fig.to_json() if hasattr(fig, "to_json") else json.dumps(fig)
    text = text.replace("P-scores", plural).replace("P-score", label)
    return go.Figure(json.loads(text))

"""Set up analysis in R code (pages/setup_analysis.py, "In R code"): the choices of the frequentist analysis written as
netmeta calls, edited by the user and read back into analysis_settings_STORAGE (the same settings as the cards).

The code is never run: R's parse() reads it (no evaluation) and only these statements are accepted, one per line or
over several lines:

    pw_1    <- pairwise(<data arguments>, sm = "OR", incr = 0.5, allstudies = FALSE)
    nma_1   <- netmeta(pw_1, common = FALSE, random = TRUE, method.tau = "REML", method.random.ci = "classic")
    nma_1   <- netmetabin(pw_1, method = "MH", cc.pooled = FALSE)
    split_1 <- netsplit(nma_1, method = "SIDDE")
    time_limit_1 <- 15            (minutes, SIDDE)
    network_1 <- c("A", "B")      (the network analysed when the network is split)
    skip_1  <- TRUE               (the outcome is not analysed)
    ranking <- "P-score"          (all outcomes: "P-score", "SUCRA" or "none")

Argument values must be plain values (text, numbers, TRUE / FALSE); the data arguments (treat, event, n, ... data =)
are written by NMAstudio and not read. Anything else is reported with its line, and nothing is changed until the
code has no error.
"""

import json
import re

from tools.analysis_options import (MODELS, TAU_METHODS, RANDOM_CI, SPLIT_METHODS, RANK_METHODS, DEFAULTS,
                                    COMMON_ONLY_MODELS, outcome_options, resolve, incr_value)

MAX_CODE = 50000   # characters

# the arguments of each function that NMAstudio reads (the others: the data, written by NMAstudio, not read)
DATA_ARGS = {"", "data", "treat", "event", "n", "studlab", "mean", "sd", "TE", "seTE", "treat1", "treat2", "time"}
OPTION_ARGS = {
    "pairwise": {"sm", "incr", "allstudies"},
    "netmeta": {"sm", "common", "random", "method.tau", "method.random.ci"},
    "netmetabin": {"method", "common", "random", "cc.pooled", "incr"},
    "netsplit": {"method"},
}
TARGET = re.compile(r"^(pw|nma|split|time_limit|network|skip)_(\d+)$")


# ---------- the choices written as R ----------
def _q(v):
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _num(v):
    try:
        x = float(str(v))
    except (TypeError, ValueError):
        return "0.5"
    return f"{x:g}"


def _incr_of(o):
    """The continuity correction of options o as a number (text)."""
    inc = o.get("zero_incr")
    if inc == "other":
        return _num(o.get("zero_incr_value") or DEFAULTS["zero_incr"])
    return _num(inc)


def generate(settings, net_data, df, names, measures, infos, only=None):
    """The R code of the current choices. measures: the measure of each outcome; infos: outcome_info of each. only: the
    index of one outcome (its code only, without the ranking and the skip lines, which have their own cards)."""
    from tools.analysis_data import convertible
    from tools.sidde_jobs import LIMITS, DEFAULT_LIMIT
    skip = set((settings or {}).get("skip") or [])
    limits = (settings or {}).get("sidde_limit") or {}
    arm_data = convertible(net_data)
    lines = [
        ("# The analysis of this outcome, written as netmeta calls. Change the arguments shown and click “Apply”."
         if only is not None else
         "# The analysis of each outcome, written as netmeta calls. Change the arguments shown and click “Apply”."),
        "# Only these functions and arguments are used, with plain values",
        "# (text, numbers, TRUE / FALSE). The data arguments (treat, event, n, ..., data =) are set by NMAstudio.",
        "#   pairwise():   sm, incr (continuity correction), allstudies (studies without events in any arm)",
        "#   netmeta():    common, random (one of them TRUE), method.tau (\"REML\", \"DL\", \"ML\"),",
        "#                 method.random.ci (\"classic\", \"t-dist\")",
        "#   netmetabin(): method (\"MH\", \"NCH\", \"LRP\"), common / random (LRP), cc.pooled and incr (MH, NCH)",
        "#   netsplit():   method (\"Back-calculation\", \"SIDDE\");  time_limit_k: minutes for SIDDE "
        f"({', '.join(str(x) for x in LIMITS)})",
        ("#   network_k <- c(...): the network analysed when the network is split" if only is not None else
         "#   network_k <- c(...): the network analysed when the network is split;  skip_k <- TRUE: not analysed"),
        "# Arguments left out take the values of NMAstudio's default analysis (inverse variance, random effects, REML, ...);",
        "# an outcome with the options of the default analysis is analysed as \u201cdefault analysis\u201d.",
        "",
    ]
    for k, info in enumerate(infos):
        if only is not None and k != only:
            continue
        n = k + 1
        o, _ = resolve(outcome_options(settings, k, info), info)
        sm = measures[k] or info.get("sm") or ""
        binary = bool(info.get("binary"))
        name = info.get("name") or f"Outcome {n}"
        lines.append(f"# ---------- Outcome {n}: {name} ({info.get('type', '')}) ----------")
        if k in skip and only is None:
            lines.append(f"skip_{n} <- TRUE   # not analysed (delete this line to analyse it)")
        m = o.get("model", "Inverse")
        # the data, and the measure
        if arm_data and binary:
            pw = [f'sm = {_q(sm)}']
            if m in ("Inverse", "LRP") and o.get("zero_studies"):
                pw.append(f"allstudies = {'TRUE' if o['zero_studies'] == 'include' else 'FALSE'}")
            if m == "Inverse" and o.get("zero_incr") is not None:
                pw.append(f"incr = {_incr_of(o)}")
            lines.append(f"pw_{n} <- pairwise(treat, event, n, studlab, data = outcome_{n}, {', '.join(pw)})")
            first = f"pw_{n}"
        elif arm_data and info.get("type") == "continuous":
            lines.append(f"pw_{n} <- pairwise(treat, n, mean, sd, studlab, data = outcome_{n}, sm = {_q(sm)})")
            first = f"pw_{n}"
        else:
            first = f"TE, seTE, treat1, treat2, studlab, data = outcome_{n}, sm = {_q(sm)}"
        # the model
        random = o.get("effects", "random") == "random"
        if m == "Inverse":
            a = [first, f"common = {'FALSE' if random else 'TRUE'}", f"random = {'TRUE' if random else 'FALSE'}"]
            if random:
                a += [f"method.tau = {_q(o.get('method_tau') or DEFAULTS['method_tau'])}",
                      f"method.random.ci = {_q(o.get('random_ci') or DEFAULTS['random_ci'])}"]
            lines.append(f"nma_{n} <- netmeta({', '.join(a)})")
        else:
            a = [first, f"method = {_q(m)}"]
            if m == "LRP":
                a += [f"common = {'FALSE' if random else 'TRUE'}", f"random = {'TRUE' if random else 'FALSE'}"]
            else:
                no_corr = _incr_of(o) in ("0",)
                a += [f"cc.pooled = {'FALSE' if no_corr else 'TRUE'}"] + ([] if no_corr else [f"incr = {_incr_of(o)}"])
            lines.append(f"nma_{n} <- netmetabin({', '.join(a)})")
        split = o.get("split") or DEFAULTS["split"]
        lines.append(f"split_{n} <- netsplit(nma_{n}, method = {_q(split)})")
        if split == "SIDDE":
            v = limits.get(str(k))
            lines.append(f"time_limit_{n} <- {v if v in LIMITS else DEFAULT_LIMIT}   # minutes")
        if o.get("subnet"):
            lines.append(f"network_{n} <- c({', '.join(_q(t) for t in str(o['subnet']).split('|'))})")
        lines.append("")
    if only is None:
        rank = ((settings or {}).get("frequentist") or {}).get("rank")
        lines += ["# ---------- ranking (all outcomes): \"P-score\", \"SUCRA\" or \"none\" ----------",
                  f"ranking <- {_q(rank if rank in RANK_METHODS else DEFAULTS['rank'])}", ""]
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------- reading the code (R parse, not run) ----------
_PARSER = r"""
function(code) {
  ex <- tryCatch(parse(text = code, keep.source = TRUE), error = function(e) e)
  if (inherits(ex, "error")) return(jsonlite::toJSON(list(error = conditionMessage(ex)), auto_unbox = TRUE))
  sr <- attr(ex, "srcref")
  val <- function(v) {
    if (is.null(v)) return(list(kind = "null"))
    if (is.name(v)) return(list(kind = "name", value = as.character(v)))
    if (is.atomic(v) && length(v) == 1) {
      if (is.character(v)) return(list(kind = "str", value = v))
      if (is.logical(v)) return(list(kind = "lgl", value = v))
      if (is.numeric(v)) return(list(kind = "num", value = as.numeric(v)))
    }
    if (is.call(v) && identical(v[[1]], as.name("-")) && length(v) == 2 && is.numeric(v[[2]]))
      return(list(kind = "num", value = -as.numeric(v[[2]])))
    if (is.call(v) && (identical(v[[1]], as.name("c")) || identical(v[[1]], as.name("list")))) {
      a <- as.list(v)[-1]
      nms <- names(a); if (is.null(nms)) nms <- rep("", length(a))
      return(list(kind = "vec", items = lapply(seq_along(a), function(j) c(list(name = nms[j]), val(a[[j]])))))
    }
    list(kind = "other", text = paste(deparse(v), collapse = " "))
  }
  out <- lapply(seq_along(ex), function(k) {
    e <- ex[[k]]; line <- sr[[k]][1]
    if (is.call(e) && as.character(e[[1]])[1] %in% c("<-", "=") && length(e) == 3 && is.name(e[[2]])) {
      rhs <- e[[3]]
      if (is.call(rhs) && is.name(rhs[[1]]) && !(as.character(rhs[[1]]) %in% c("c", "-", "list"))) {
        a <- as.list(rhs)[-1]
        nms <- names(a); if (is.null(nms)) nms <- rep("", length(a))
        return(list(line = line, target = as.character(e[[2]]), kind = "call", fun = as.character(rhs[[1]]),
                    args = lapply(seq_along(a), function(j) c(list(name = nms[j]), val(a[[j]])))))
      }
      return(c(list(line = line, target = as.character(e[[2]])), val(rhs)))
    }
    list(line = line, kind = "statement", text = paste(deparse(e), collapse = " "))
  })
  jsonlite::toJSON(out, auto_unbox = TRUE, null = "null", digits = NA)
}
"""


def parse_r(code):
    """The statements of the code (R parse(): read, not run), or {"error": message}."""
    import rpy2.robjects as ro
    from tools.utils import R_LOCK
    with R_LOCK:
        res = str(ro.r(_PARSER)(ro.StrVector([code]))[0])
    return json.loads(res)


def _lgl(a):
    """A logical value (TRUE / FALSE, also T / F), else None."""
    if a.get("kind") == "lgl":
        return bool(a["value"])
    if a.get("kind") == "name" and a.get("value") in ("T", "F"):
        return a["value"] == "T"
    return None


def read(code, settings, names, measure_choices, infos, n_outcomes, only=None):
    """The settings of the code: (changes {key: value} for analysis_settings_STORAGE, errors, notes); no changes when
    there is an error. measure_choices: the measures each outcome allows; infos(k, measure): outcome_info. only: the
    index of the one outcome the code is for (its statements only; the other outcomes and the ranking unchanged)."""
    from tools.sidde_jobs import LIMITS, DEFAULT_LIMIT
    errors, notes = [], []
    if len(code or "") > MAX_CODE:
        return None, [f"The code is too long (more than {MAX_CODE} characters)."], []
    parsed = parse_r(code or "")
    if isinstance(parsed, dict) and parsed.get("error"):
        msg = re.sub(r"^<text>:", "line ", str(parsed["error"]).strip().splitlines()[0])
        return None, [f"R syntax error, {msg}"], []
    stmts = parsed if isinstance(parsed, list) else []

    found = {k: {} for k in range(n_outcomes)}   # outcome -> {kind: statement}
    rank = None
    for s in stmts:
        line = s.get("line")
        where = f"Line {line}"
        tgt = s.get("target")
        if s.get("kind") == "statement" or not tgt:
            errors.append(f"{where}: only assignments are read (name <- function(...) or name <- value): "
                          f"{s.get('text', '')[:80]}")
            continue
        if tgt == "ranking" and only is not None:
            errors.append(f"{where}: the ranking is chosen in its card (Ranking, all outcomes), not here.")
            continue
        if tgt == "ranking":
            if s.get("kind") != "str" or s.get("value") not in RANK_METHODS:
                errors.append(f"{where}: ranking must be one of {', '.join(_q(x) for x in RANK_METHODS)}.")
            else:
                rank = s["value"]
            continue
        m = TARGET.match(tgt)
        if not m:
            errors.append(f"{where}: unknown name {tgt} (use pw_k, nma_k, split_k, time_limit_k, network_k, skip_k "
                          "or ranking, k the number of the outcome).")
            continue
        kind, k = m.group(1), int(m.group(2)) - 1
        if only is not None and k != only:
            errors.append(f"{where}: {tgt}: this editor is for outcome {only + 1} only (use _{only + 1}).")
            continue
        if only is not None and kind == "skip":
            errors.append(f"{where}: to skip the outcome, use “Skip this outcome” above.")
            continue
        if not 0 <= k < n_outcomes:
            errors.append(f"{where}: there is no outcome {k + 1} (the data have {n_outcomes}).")
            continue
        if kind in found[k]:
            errors.append(f"{where}: {tgt} is given twice.")
            continue
        found[k][kind] = s

    changes_out = {}
    own_all = {}
    measures, modes, limits, skip = {}, {}, {}, []
    for k in range(n_outcomes):
        if only is not None and k != only:
            continue
        n = k + 1
        f = found[k]
        name = names[k] if k < len(names) and names[k] else f"Outcome {n}"
        if "skip" in f:
            s = f["skip"]
            v = _lgl(s)
            if v is None:
                errors.append(f"Line {s['line']}: skip_{n} must be TRUE or FALSE.")
            elif v:
                skip.append(k)
                old = (((settings or {}).get("frequentist") or {}).get("outcomes") or {}).get(str(k))
                if isinstance(old, dict):
                    own_all[str(k)] = old   # (its options kept for when it is analysed again)
                continue
        if "nma" not in f:
            errors.append(f"Outcome {n} ({name}): no nma_{n} <- netmeta(...) or netmetabin(...) (or skip_{n} <- TRUE "
                          "to leave it out).")
            continue
        args = {}

        def take(stmt, fun_expected):
            if stmt.get("kind") != "call" or stmt.get("fun") not in fun_expected:
                errors.append(f"Line {stmt['line']}: {stmt.get('target')} must be "
                              + " or ".join(f"{x}(...)" for x in fun_expected) + ".")
                return None
            fun = stmt["fun"]
            got = {}
            for a in stmt.get("args") or []:
                an = a.get("name") or ""
                if an in DATA_ARGS:
                    continue
                if an not in OPTION_ARGS[fun]:
                    errors.append(f"Line {stmt['line']}: {fun}(): the argument {an} is not used by NMAstudio "
                                  f"(arguments read: {', '.join(sorted(OPTION_ARGS[fun]))}).")
                    continue
                if a.get("kind") not in ("str", "num", "lgl", "name"):
                    errors.append(f"Line {stmt['line']}: {fun}(): {an} must be a plain value "
                                  f"({a.get('text', a.get('kind'))[:40]}).")
                    continue
                got[an] = a
            return fun, got

        sm = None
        if "pw" in f:
            r = take(f["pw"], ("pairwise",))
            if r:
                for key, a in r[1].items():
                    args[("pairwise", key)] = (a, f["pw"]["line"])
        r = take(f["nma"], ("netmeta", "netmetabin"))
        if not r:
            continue
        fun = r[0]
        for key, a in r[1].items():
            args[(fun, key)] = (a, f["nma"]["line"])
        if "split" in f:
            r2 = take(f["split"], ("netsplit",))
            if r2:
                for key, a in r2[1].items():
                    args[("netsplit", key)] = (a, f["split"]["line"])

        def get(fn, key, kind):
            if (fn, key) not in args:
                return None
            a, line = args[(fn, key)]
            if kind == "lgl":
                v = _lgl(a)
                if v is None:
                    errors.append(f"Line {line}: {fn}(): {key} must be TRUE or FALSE.")
                return v
            if kind == "str" and a.get("kind") != "str":
                errors.append(f"Line {line}: {fn}(): {key} must be text in quotes.")
                return None
            if kind == "num" and a.get("kind") != "num":
                errors.append(f"Line {line}: {fn}(): {key} must be a number.")
                return None
            return a.get("value")

        # the measure
        sm = get("pairwise", "sm", "str") or get(fun, "sm", "str")
        choices = measure_choices(k)
        if sm is None:
            sm = choices[0] if len(choices) == 1 else None
            if sm is None:
                errors.append(f"Outcome {n} ({name}): give the effect measure, sm = one of "
                              f"{', '.join(_q(x) for x in choices)}.")
                continue
        elif sm not in choices:
            errors.append(f"Outcome {n} ({name}): sm = {_q(sm)} is not possible for its data (possible: "
                          f"{', '.join(_q(x) for x in choices) or 'none'}).")
            continue
        info = infos(k, sm)
        own = {}
        # the model, the effects
        if fun == "netmeta":
            own["model"] = "Inverse"
        else:
            meth = get("netmetabin", "method", "str")
            if meth not in MODELS or meth is None:
                errors.append(f"Line {f['nma']['line']}: netmetabin(): method must be one of "
                              f"{', '.join(_q(x) for x in MODELS if x != 'Inverse')}.")
                continue
            own["model"] = meth
        common, random = get(fun, "common", "lgl"), get(fun, "random", "lgl")
        if own["model"] in COMMON_ONLY_MODELS:
            if random:
                errors.append(f"Outcome {n} ({name}): {MODELS[own['model']]} is a common-effect model "
                              "(random = TRUE is not possible).")
            own["effects"] = "common"
        elif common and random:
            errors.append(f"Line {f['nma']['line']}: {fun}(): choose common = TRUE or random = TRUE (NMAstudio "
                          "reports one of them), not both.")
        elif common is False and random is False:
            errors.append(f"Line {f['nma']['line']}: {fun}(): common and random cannot both be FALSE.")
        else:
            own["effects"] = "common" if (common or random is False) else "random"
        tau = get(fun, "method.tau", "str")
        if tau is not None:
            if tau not in TAU_METHODS:
                errors.append(f"Line {f['nma']['line']}: method.tau must be one of "
                              f"{', '.join(_q(x) for x in TAU_METHODS)}.")
            own["method_tau"] = tau
        ci = get(fun, "method.random.ci", "str")
        if ci is not None:
            if ci not in RANDOM_CI:
                errors.append(f"Line {f['nma']['line']}: method.random.ci must be one of "
                              f"{', '.join(_q(x) for x in RANDOM_CI)}.")
            own["random_ci"] = ci
        # zero events: studies without events (allstudies), the continuity correction (incr / cc.pooled)
        if info.get("binary"):
            alls = get("pairwise", "allstudies", "lgl")
            if alls is not None:
                own["zero_studies"] = "include" if alls else "exclude"
            if own["model"] in COMMON_ONLY_MODELS:
                cc = get("netmetabin", "cc.pooled", "lgl")
                inc = get("netmetabin", "incr", "num")
                if cc is False:
                    own["zero_incr"] = "0"
                elif cc or inc is not None:
                    own.update(_incr_choice(inc if inc is not None else 0.5, n, name, errors))
            else:
                inc = get("pairwise", "incr", "num")
                if inc is not None:
                    own.update(_incr_choice(inc, n, name, errors))
        # the split of direct and indirect evidence
        sp = get("netsplit", "method", "str")
        if sp is not None:
            if sp not in SPLIT_METHODS:
                errors.append(f"Line {f['split']['line']}: netsplit(): method must be one of "
                              f"{', '.join(_q(x) for x in SPLIT_METHODS)}.")
            own["split"] = sp
        if "time_limit" in f:
            s = f["time_limit"]
            if s.get("kind") != "num" or s.get("value") not in LIMITS:
                errors.append(f"Line {s['line']}: time_limit_{n} must be one of {', '.join(str(x) for x in LIMITS)} "
                              "(minutes).")
            else:
                limits[str(k)] = int(s["value"])
        if "network" in f:
            s = f["network"]
            items = s.get("items") if s.get("kind") == "vec" else ([s] if s.get("kind") == "str" else None)
            if s.get("kind") == "null":
                pass
            elif not items or any(x.get("kind") != "str" for x in items):
                errors.append(f"Line {s['line']}: network_{n} must be c(\"A\", \"B\", ...): the treatments of the "
                              "network to analyse.")
            else:
                own["subnet"] = "|".join(sorted(str(x["value"]) for x in items))
        # what the data and the model allow (the rules of the cards)
        if own["model"] not in (info.get("models") or ["Inverse"]):
            errors.append(f"Outcome {n} ({name}): {MODELS[own['model']]} (netmetabin) needs odds ratios, sm = \"OR\", "
                          "with the events and participants of each arm.")
            continue
        start = dict(DEFAULTS, **own)
        start["zero_incr_value"] = own.get("zero_incr_value")
        resolved, why = resolve(start, info)
        for key, label in (("model", "model"), ("effects", "common / random"), ("split", "netsplit() method")):
            if key in own and resolved.get(key) != own[key]:
                errors.append(f"Outcome {n} ({name}): {label} {_q(own[key])} is not possible here"
                              + (f" ({'; '.join(why)})" if why else "") + ".")
        for key, label in (("method_tau", "method.tau"), ("random_ci", "method.random.ci"),
                           ("zero_studies", "allstudies"), ("zero_incr", "incr / cc.pooled")):
            if key in own and resolved.get(key) is None:
                notes.append(f"Outcome {n} ({name}): {label} is not used with these choices.")
        if own.get("zero_incr") == "0" and resolved.get("zero_incr") not in (None, "0"):
            notes.append(f"Outcome {n} ({name}): no correction is not possible for {sm} with inverse variance: 0.5 "
                         "is used.")
        own_all[str(k)] = own
        measures[str(k)] = sm
        # every outcome (not only one): the default analysis when the options are its options (also with arguments
        # left out: their defaults)
        default, _ = resolve(dict(DEFAULTS, zero_incr_value=None), info)
        same = (all(resolved.get(key) == default.get(key) for key in default if key != "rank")
                and not own.get("subnet"))
        modes[str(k)] = "default" if (same and only is None) else "custom"
    if errors:
        return None, errors, notes
    if only is None and len(skip) == n_outcomes:
        return None, ["Every outcome is skipped: include at least one."], notes
    freq = dict((settings or {}).get("frequentist") or {})
    if only is not None:   # (this outcome only: the others as they are)
        outs = dict(freq.get("outcomes") or {})
        outs.update(own_all)
        freq["outcomes"] = outs
        changes_out.update(frequentist=freq, measures=dict(((settings or {}).get("measures") or {}), **measures),
                           mode=dict(((settings or {}).get("mode") or {}), **modes),
                           sidde_limit=dict({kk: v for kk, v in (((settings or {}).get("sidde_limit") or {}).items())
                                             if kk != str(only)}, **limits))
        return changes_out, [], notes
    freq["outcomes"] = own_all
    if rank is not None:
        freq["rank"] = rank
    elif freq.get("rank") not in RANK_METHODS:
        freq["rank"] = DEFAULTS["rank"]
    changes_out.update(frequentist=freq, measures=dict(((settings or {}).get("measures") or {}), **measures),
                       mode=dict(((settings or {}).get("mode") or {}), **modes), skip=sorted(skip),
                       sidde_limit=limits)
    return changes_out, [], notes


def _incr_choice(v, n, name, errors):
    """The continuity correction as the choices of the cards: "0", "0.5" or "other" with its value."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        errors.append(f"Outcome {n} ({name}): incr must be a number.")
        return {}
    if x < 0:
        errors.append(f"Outcome {n} ({name}): incr cannot be negative.")
        return {}
    if x == 0:
        return {"zero_incr": "0"}
    if x == 0.5:
        return {"zero_incr": "0.5"}
    val = incr_value(x)
    if val is None:
        errors.append(f"Outcome {n} ({name}): incr must be above 0.")
        return {}
    return {"zero_incr": "other", "zero_incr_value": val}

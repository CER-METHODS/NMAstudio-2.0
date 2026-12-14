"""Data import in R code (pages/setup.py, "Directly through the R code"): the choices of the import written as R, edited
by the user and read back into the choices of the import (the same as the cards; "import settings": format, overall
columns, outcomes and their columns, effect modifiers, the outcomes of the main league table), then imported as with
"Submit and setup analysis" (data_trans).

The code is read with R's parse() (tools/r_editor.parse_r), not run. The variables of each outcome are given with the
arguments of netmeta's pairwise():

    pw_1 <- pairwise(treat = treat, event = rPASI90, n = nPASI90, studlab = unique_id, data = dat)        long, binary
    pw_1 <- pairwise(treat = treat, n = n, mean = y, sd = sd, studlab = id, data = dat)                    long, continuous
    pw_1 <- pairwise(treat = list(t1, t2), event = list(r1, r2), n = list(n1, n2), studlab = id, data = dat)  wide
    pw_1 <- pairwise(treat = list(t1, t2), TE = te, seTE = se, studlab = id, data = dat)          effect estimates
    outcome_1 <- list(name = "PASI90", direction = "beneficial", type = "binary", rob = bias, indirectness = ind)
    study_info <- list(name = name, year = year, class = treat_class)      (wide / estimates: class = list(c1, c2))
    effect_modifiers <- c(age, male)
    league_outcomes <- c("PASI90", "SAE")
"""

import re

from tools.r_editor import parse_r, MAX_CODE

TYPES = ("binary", "continuous", "time-to-event")
DIRECTIONS = ("beneficial", "harmful")
DEFAULT_EFFECT = {"binary": "OR", "continuous": "MD", "time-to-event": "HR"}
PW_TARGET = re.compile(r"^pw_(\d+)$")
OUT_TARGET = re.compile(r"^outcome_(\d+)$")

# the overall columns of each format, in the order of the import settings ("overall")
OVERALL = {
    "long": ("studlab", "name", "treat", "class", "year"),
    "contrast": ("studlab", "name", "treat1", "treat2", "class1", "class2", "year"),
    "iv": ("studlab", "name", "treat1", "treat2", "class1", "class2", "year"),
}


def _col(c):
    """A column written in R: a plain name, or in backticks when it is not one."""
    c = str(c)
    return c if re.fullmatch(r"[A-Za-z.][A-Za-z0-9._]*", c) and not re.fullmatch(r"\.\d.*", c) else f"`{c}`"


def _pair(a, b):
    return f"list({_col(a)}, {_col(b)})"


def _q(v):
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------- the choices written as R ----------
def template_settings(columns, fmt=None, n=None):
    """The choices of a fresh import, guessed from the column names (as the cards): the overall columns and the
    outcomes (n: the number chosen, else one; fmt: the format chosen, else guessed)."""
    from tools.functions_project_setup import guess_overall, guess_outcome_variables
    cols = list(columns)
    if fmt not in OVERALL:
        pair = guess_overall(cols, ["treat 1", "treat 2"])
        fmt = "contrast" if all(pair) else "long"
        if fmt == "contrast" and guess_outcome_variables(cols, "iv", "binary", "", True)[0]:
            fmt = "iv"
    try:
        n = max(1, int(n or 1))
    except (TypeError, ValueError):
        n = 1
    fields = (["study ID", "study name (optional)", "treat", "class (optional)", "year (optional)"] if fmt == "long"
              else ["studlab", "study name (optional)", "treat 1", "treat 2", "class 1 (optional)",
                    "class 2 (optional)", "year (optional)"])
    overall = guess_overall(cols, fields)
    variables = guess_outcome_variables(cols, fmt, "binary", "", n == 1)
    return {"format": fmt, "overall": overall, "n": n, "types": ["binary"] * n, "names": [""] * n,
            "direction": [None] * n, "variables": [variables] * n, "rob": [None] * n, "indirect": [None] * n,
            "league": [], "modifiers": [], "skip": False}


def generate(settings, columns):
    """The R code of the import choices settings (the format of the import settings), for a file with these
    columns."""
    s = settings or {}
    fmt = s.get("format") or "long"
    n = int(s.get("n") or 0)
    over = dict(zip(OVERALL.get(fmt, OVERALL["long"]), list(s.get("overall") or []) + [None] * 7))
    lst = lambda key, i: (list(s.get(key) or []) + [None] * (i + 1))[i]
    shown_cols = ", ".join(str(c) for c in columns)
    how = {
        "long": ["#   treat = treat, event = r, n = n (binary outcomes) or n = n, mean = y, sd = sd (continuous)"],
        "contrast": ["#   treat = list(treat1, treat2), event = list(r1, r2), n = list(n1, n2) (binary outcomes)",
                     "#   or n, mean and sd as lists of two (continuous)"],
        "iv": ["#   treat = list(treat1, treat2), TE = te, seTE = se, n = list(n1, n2) (optional)",
               "#   (give the type of the outcome in outcome_k)"],
    }[fmt if fmt in OVERALL else "long"]
    lines = [
        "# The data import, written as R. Change it and click \u201cSubmit\u201d.",
        f"# The columns of your file: {shown_cols}",
        "# One pairwise() call per outcome gives its variables, with the arguments of netmeta:",
        *how,
        "#   studlab: the study ID, the column that identifies each study (the same value in all the rows of a study,",
        "#   the same column for every outcome); data = dat: your file.",
        "# outcome_k: its name, direction (\"beneficial\" or \"harmful\")"
        + (", type (\"binary\", \"continuous\" or \"time-to-event\")" if fmt == "iv" else "")
        + " and, optionally, the columns",
        "#   with the risk of bias (rob) and the indirectness of the studies for this outcome (NA: none), e.g.",
        "#   outcome_1 <- list(name = \"PASI90\", direction = \"beneficial\", rob = bias, indirectness = indirectness)",
        "",
    ]
    # the optional study and intervention columns
    # (every item shown, NA when there is no column: where to write it)
    info = [f"name = {_col(over['name']) if over.get('name') else 'NA'}",
            f"year = {_col(over['year']) if over.get('year') else 'NA'}"]
    if fmt == "long":
        info.append(f"class = {_col(over['class']) if over.get('class') else 'NA'}")
    else:
        info.append(f"class = {_pair(over['class1'], over['class2'])}" if over.get("class1") and over.get("class2")
                    else "class = NA")
    class_eg = "class = treat_class" if fmt == "long" else "class = list(class1, class2)"
    lines += ["# optional (NA: none): the column of the study name shown in the plots and tables instead of the study",
              "# ID (e.g. \"Smith 2010\"), of the publication year and of the class of the interventions, e.g.",
              f"#   study_info <- list(name = author, year = year, {class_eg})",
              f"study_info <- list({', '.join(info)})", ""]
    treat = (_col(over["treat"]) if fmt == "long" and over.get("treat") else
             _pair(over["treat1"], over["treat2"]) if over.get("treat1") and over.get("treat2") else "treat")
    stud = _col(over["studlab"]) if over.get("studlab") else "studlab"
    for i in range(max(n, 1)):
        k = i + 1
        t = lst("types", i) or "binary"
        v = list(lst("variables", i) or []) + [None] * 6
        c = lambda x: _col(x) if x else "NA"
        if fmt == "long":
            vars_ = (f"n = {c(v[2])}, mean = {c(v[0])}, sd = {c(v[1])}" if t == "continuous"
                     else f"event = {c(v[0])}, n = {c(v[1])}")
        elif fmt == "contrast":
            if t == "continuous":
                vars_ = (f"n = list({c(v[4])}, {c(v[5])}), mean = list({c(v[0])}, {c(v[2])}), "
                         f"sd = list({c(v[1])}, {c(v[3])})")
            else:
                vars_ = f"event = list({c(v[0])}, {c(v[2])}), n = list({c(v[1])}, {c(v[3])})"
        else:
            vars_ = f"TE = {c(v[0])}, seTE = {c(v[1])}" + (f", n = list({c(v[2])}, {c(v[3])})" if v[2] and v[3]
                                                            else "")
        name = lst("names", i) or ""
        lines.append(f"# ---------- outcome {k} ----------")
        lines.append(f"pw_{k} <- pairwise(treat = {treat}, {vars_}, studlab = {stud}, data = dat)")
        parts = [f"name = {_q(name)}", f"direction = {_q(lst('direction', i)) if lst('direction', i) else 'NA'}"]
        if fmt == "iv":
            parts.append(f"type = {_q(t)}")
        parts.append(f"rob = {_col(lst('rob', i)) if lst('rob', i) else 'NA'}")
        parts.append(f"indirectness = {_col(lst('indirect', i)) if lst('indirect', i) else 'NA'}")
        lines += [f"outcome_{k} <- list({', '.join(parts)})", ""]
    mods = list(s.get("modifiers") or [])
    # (the columns not used above: those that can be effect modifiers)
    used = {c for c in over.values() if c}
    used |= {c for i in range(max(n, 1)) for c in (lst("variables", i) or []) if c}
    used |= {c for key in ("rob", "indirect") for c in (s.get(key) or []) if c}
    free = [c for c in columns if c not in used]
    lines += ["# the potential effect modifiers (NULL: none), e.g.",
              "#   effect_modifiers <- c(age, sex)",
              f"# the columns not used above: {', '.join(str(c) for c in free) or '(none)'}",
              f"effect_modifiers <- {'c(' + ', '.join(_col(m) for m in mods) + ')' if mods else 'NULL'}"]
    if n >= 3:
        names = [lst("names", i) or f"outcome {i + 1}" for i in range(n)]
        lg = (s.get("league") or [[]])[0] if s.get("league") else []
        pick = [names[j] for j in lg if isinstance(j, int) and j < n] if lg else []
        lines += ["", "# the two outcomes of the main league table (NULL: the first two)",
                  f"league_outcomes <- {'c(' + ', '.join(_q(x) for x in pick) + ')' if len(pick) == 2 else 'NULL'}"]
    return "\n".join(lines) + "\n"


# ---------- reading the code ----------
def _value(a):
    """A column written in the code (a name, or text in quotes), or None (NA, NULL)."""
    if a is None:
        return None
    if a.get("kind") in ("name", "str"):
        v = a.get("value")
        return None if v in ("NA",) else v
    return None


FORMAT_NAMES = {"long": "long (a row per arm: treat = one column)",
                "contrast": "wide (a row per comparison: treat = list(treat1, treat2), with arm data)",
                "iv": "inverse-variance (treat = list(treat1, treat2), TE = and seTE =)"}


def read(code, columns, filename=None, fmt_chosen=None, n_chosen=None):
    """(import settings, errors, notes) of the code; no settings when there is an error. fmt_chosen, n_chosen: the
    format and the number of outcomes chosen in their cards (the code must follow them)."""
    errors, notes = [], []
    cols = set(str(c) for c in columns)
    if len(code or "") > MAX_CODE:
        return None, [f"The code is too long (more than {MAX_CODE} characters)."], []
    parsed = parse_r(code or "")
    if isinstance(parsed, dict) and parsed.get("error"):
        msg = re.sub(r"^<text>:", "line ", str(parsed["error"]).strip().splitlines()[0])
        return None, [f"R syntax error, {msg}"], []
    pws, outs, info, mods, league = {}, {}, None, None, None
    for st in parsed if isinstance(parsed, list) else []:
        where, tgt = f"Line {st.get('line')}", st.get("target")
        if st.get("kind") == "statement" or not tgt:
            errors.append(f"{where}: only assignments are read (name <- ...): {st.get('text', '')[:80]}")
            continue
        m = PW_TARGET.match(tgt) or OUT_TARGET.match(tgt)
        if PW_TARGET.match(tgt):
            k = int(m.group(1))
            if st.get("kind") != "call" or st.get("fun") != "pairwise":
                errors.append(f"{where}: {tgt} must be pairwise(...).")
            elif k in pws:
                errors.append(f"{where}: {tgt} is given twice.")
            else:
                pws[k] = st
        elif OUT_TARGET.match(tgt):
            k = int(m.group(1))
            if st.get("kind") != "vec":
                errors.append(f"{where}: {tgt} must be list(name = ..., direction = ..., ...).")
            elif k in outs:
                errors.append(f"{where}: {tgt} is given twice.")
            else:
                outs[k] = st
        elif tgt == "study_info":
            info = st
        elif tgt == "effect_modifiers":
            mods = st
        elif tgt == "league_outcomes":
            league = st
        else:
            errors.append(f"{where}: unknown name {tgt} (use pw_k, outcome_k, study_info, effect_modifiers or "
                          "league_outcomes; k the number of the outcome).")
    if not pws:
        errors.append("No outcome: give one pw_1 <- pairwise(...) for each outcome.")
        return None, errors, notes
    n = max(pws)
    try:
        n_chosen = int(n_chosen) if n_chosen else None
    except (TypeError, ValueError):
        n_chosen = None
    if n_chosen and n != n_chosen:
        errors.append(f"The number of outcomes chosen above is {n_chosen}: give pw_1 ... pw_{n_chosen} (and outcome_1 "
                      f"... outcome_{n_chosen}); the code has {n}.")
    missing = [k for k in range(1, n + 1) if k not in pws]
    if missing:
        errors.append(f"pw_{missing[0]} is missing: the outcomes are numbered 1, 2, ... without gaps.")
    for k in outs:
        if k not in pws:
            errors.append(f"Line {outs[k]['line']}: outcome_{k} has no pw_{k}.")

    def column(a, line, what):
        if a is not None and a.get("kind") in ("lgl", "null") and a.get("value") is None:
            return None   # (NA / NULL: not given)
        v = _value(a)
        if a is not None and a.get("kind") not in ("name", "str"):
            errors.append(f"Line {line}: {what} must be a column of the file.")
            return None
        if v is not None and v not in cols:
            errors.append(f"Line {line}: {v} ({what}) is not a column of the file.")
            return None
        return v

    def pair(a, line, what):
        """list(col1, col2) (wide format, effect estimates)."""
        if a is None:
            return None
        if a.get("kind") != "vec" or len(a.get("items") or []) != 2:
            errors.append(f"Line {line}: {what} must be list(column 1, column 2).")
            return None
        return [column(x, line, what) for x in a["items"]]

    fmt, studlab, treat = None, None, None
    types, names, directions, variables, robs, indirs = [], [], [], [], [], []
    for k in range(1, n + 1):
        st = pws.get(k)
        if st is None:
            continue
        line = st["line"]
        args = {}
        for a in st.get("args") or []:
            nm = a.get("name") or ""
            if nm == "data":
                continue
            if nm not in ("treat", "event", "n", "mean", "sd", "TE", "seTE", "studlab"):
                errors.append(f"Line {line}: pairwise(): the argument {nm or '(without a name)'} is not used "
                              "(arguments: treat, event, n, mean, sd, TE, seTE, studlab, data).")
                continue
            args[nm] = a
        t_arg = args.get("treat")
        if t_arg is None:
            errors.append(f"Line {line}: pairwise(): give treat = the intervention column(s).")
            continue
        this_fmt = ("long" if t_arg.get("kind") != "vec" else "iv" if "TE" in args or "seTE" in args else "contrast")
        if fmt_chosen in OVERALL and this_fmt != fmt_chosen:
            errors.append(f"Line {line}: the format chosen above is {FORMAT_NAMES[fmt_chosen]}.")
            continue
        if fmt is None:
            fmt = this_fmt
        elif this_fmt != fmt:
            errors.append(f"Line {line}: every outcome needs the same format (here "
                          f"{'one row per arm' if this_fmt == 'long' else 'two treat columns'}, outcome 1 "
                          f"{'one row per arm' if fmt == 'long' else 'two treat columns'}).")
            continue
        tr = [column(t_arg, line, "treat")] if fmt == "long" else pair(t_arg, line, "treat")
        if treat is None:
            treat = tr
        elif tr != treat:
            errors.append(f"Line {line}: treat must be the same column(s) for every outcome.")
        sl = column(args.get("studlab"), line, "studlab")
        if args.get("studlab") is None:
            errors.append(f"Line {line}: pairwise(): give studlab = the study ID column.")
        if studlab is None:
            studlab = sl
        elif sl and sl != studlab:
            errors.append(f"Line {line}: studlab must be the same column for every outcome.")
        o = outs.get(k)
        oi = {it.get("name"): it for it in ((o or {}).get("items") or [])}
        # the type: from the variables (arm data), given for effect estimates
        if fmt == "iv":
            tv = (oi.get("type") or {}).get("value")
            if tv not in TYPES:
                errors.append(f"Outcome {k}: give its type in outcome_{k}: type = \"binary\", \"continuous\" or "
                              "\"time-to-event\" (effect estimates).")
                tv = "binary"
            t = tv
        else:
            t = "continuous" if ("mean" in args or "sd" in args) else "binary"
            if (oi.get("type") or {}).get("value") not in (None, t):
                notes.append(f"Outcome {k}: type {(oi.get('type') or {}).get('value')} not used: its variables make "
                             f"it {t}.")
            if t == "binary" and ("event" not in args or "n" not in args):
                errors.append(f"Line {line}: a binary outcome needs event = and n =; a continuous one n =, mean = "
                              "and sd =.")
                continue
            if t == "continuous" and not all(x in args for x in ("n", "mean", "sd")):
                errors.append(f"Line {line}: a continuous outcome needs n =, mean = and sd =.")
                continue
        # the variables, in the order of the cards
        if fmt == "long":
            v = ([column(args["mean"], line, "mean"), column(args["sd"], line, "sd"), column(args["n"], line, "n")]
                 if t == "continuous" else [column(args["event"], line, "event"), column(args["n"], line, "n")])
        elif fmt == "contrast":
            if t == "continuous":
                mn, sd, nn = (pair(args[x], line, x) for x in ("mean", "sd", "n"))
                v = ([mn[0], sd[0], mn[1], sd[1], nn[0], nn[1]] if mn and sd and nn else [None] * 6)
            else:
                ev, nn = pair(args["event"], line, "event"), pair(args["n"], line, "n")
                v = [ev[0], nn[0], ev[1], nn[1]] if ev and nn else [None] * 4
        else:
            if "TE" not in args or "seTE" not in args:
                errors.append(f"Line {line}: effect estimates need TE = and seTE =.")
                continue
            nn = pair(args["n"], line, "n") if "n" in args else [None, None]
            v = [column(args["TE"], line, "TE"), column(args["seTE"], line, "seTE")] + list(nn or [None, None])
        required = v[:2] if fmt == "iv" else v
        if any(x is None for x in required):
            errors.append(f"Line {line}: every variable of outcome {k} needs a column of the file.")
        used = [x for x in v if x]
        if len(used) != len(set(used)):
            errors.append(f"Line {line}: each variable of outcome {k} needs its own column (a column is used twice).")
        # the outcome: name, direction, risk of bias, indirectness
        if o is None:
            errors.append(f"Outcome {k}: give outcome_{k} <- list(name = ..., direction = \"beneficial\" or "
                          "\"harmful\").")
            continue
        for nm in oi:
            if nm not in ("name", "direction", "type", "rob", "indirectness"):
                errors.append(f"Line {o['line']}: outcome_{k}: {nm or 'a value without a name'} is not used (name, "
                              "direction, type, rob, indirectness).")
        name = (oi.get("name") or {}).get("value")
        d = (oi.get("direction") or {}).get("value")
        if d not in DIRECTIONS:
            errors.append(f"Line {o['line']}: outcome_{k}: direction must be \"beneficial\" or \"harmful\".")
        types.append(t)
        names.append(str(name).strip() if isinstance(name, str) else "")
        if not names[-1]:
            notes.append(f"Outcome {k} has no name: it will be called \u201coutcome {k}\u201d (give it with "
                         f"name = \"...\" in outcome_{k}).")
        directions.append(d)
        variables.append(v)
        robs.append(column(oi.get("rob"), o["line"], "rob") if oi.get("rob") else None)
        indirs.append(column(oi.get("indirectness"), o["line"], "indirectness") if oi.get("indirectness") else None)
    # the optional study and intervention columns
    over = {"studlab": studlab}
    if fmt == "long":
        over["treat"] = (treat or [None])[0]
    elif treat:
        over["treat1"], over["treat2"] = treat
    if info is not None:
        ii = {it.get("name"): it for it in (info.get("items") or [])} if info.get("kind") == "vec" else {}
        if info.get("kind") not in ("vec", "null"):
            errors.append(f"Line {info['line']}: study_info must be list(name = ..., year = ..., class = ...).")
        for nm, it in ii.items():
            if nm == "name":
                over["name"] = column(it, info["line"], "name")
            elif nm == "year":
                over["year"] = column(it, info["line"], "year")
            elif nm == "class":
                if it.get("kind") in ("lgl", "null") and it.get("value") is None:
                    pass   # (NA / NULL: none)
                elif fmt == "long":
                    over["class"] = column(it, info["line"], "class")
                else:
                    cp = pair(it, info["line"], "class")
                    if cp:
                        over["class1"], over["class2"] = cp
            else:
                errors.append(f"Line {info['line']}: study_info: {nm or 'a value without a name'} is not used "
                              "(name, year, class).")
    # effect modifiers (not a column used above)
    modifiers, skip = [], True
    if mods is not None and mods.get("kind") != "null":
        items = mods.get("items") if mods.get("kind") == "vec" else [mods]
        taken = {c for c in over.values() if c} | {c for v in variables for c in v if c} | {c for c in robs + indirs if c}
        for it in items or []:
            c = column(it, mods["line"], "effect modifier")
            if c and c in taken:
                errors.append(f"Line {mods['line']}: {c} is used above: it cannot also be an effect modifier.")
            elif c:
                modifiers.append(c)
        skip = not modifiers
    # the two outcomes of the main league table (3 or more outcomes)
    lg = []
    if league is not None and league.get("kind") != "null" and n >= 3:
        items = league.get("items") if league.get("kind") == "vec" else [league]
        picks = []
        for it in items or []:
            val = it.get("value")
            idx = (names.index(val) if isinstance(val, str) and val in names else
                   int(val) - 1 if it.get("kind") == "num" and 1 <= int(val) <= n else None)
            if idx is None:
                errors.append(f"Line {league['line']}: {val} is not one of the outcomes (their names or numbers).")
            else:
                picks.append(idx)
        if len(picks) != 2 or len(set(picks)) != 2:
            errors.append(f"Line {league['line']}: league_outcomes needs two different outcomes.")
        else:
            lg = [picks]
    elif n == 2:
        lg = [[0, 1]]
    if errors:
        return None, errors, notes
    fields = OVERALL[fmt]
    settings = {
        "filename": filename, "format": fmt, "overall": [over.get(f) for f in fields], "n": n, "types": types,
        "names": names, "effect": [DEFAULT_EFFECT[t] for t in types], "direction": directions,
        "variables": variables, "rob": robs, "indirect": indirs, "league": lg, "modifiers": modifiers,
        "skip": skip,
    }
    return settings, [], notes


def card_settings(fmt, overall, n, types, names, directions, variables, robs, indirs, modifiers, skip, league):
    """The import settings of the choices made in the cards (to start the code from them)."""
    from_flat = []
    k = 0
    for t in types or []:
        m = (3 if t == "continuous" else 2) if fmt == "long" else (6 if t == "continuous" else 4) if fmt == "contrast" \
            else 4
        from_flat.append(list((variables or [])[k:k + m]))
        k += m
    try:
        n = int(n) if n else 0
    except (TypeError, ValueError):
        n = 0
    return {"format": fmt, "overall": list(overall or []), "n": n, "types": list(types or []),
            "names": list(names or []), "direction": list(directions or []), "variables": from_flat,
            "rob": list(robs or []), "indirect": list(indirs or []), "league": list(league or []),
            "modifiers": list(modifiers or []), "skip": bool(skip)}

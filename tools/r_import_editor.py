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


# ---------- more than one dataset (tools/multi_import_ui.py, tools/multi_data.py) ----------
# With datasets added, each dataset k is dat<k> (data = dat1, dat2, ... in pairwise()) and has its own block:
#     dataset_2 <- list(studlab = study, treat = list(treat1, treat2))      its study ID and intervention column(s)
#     study_info_2 <- list(name = NA, year = NA, class = NA)                 the optional columns taken from it
#     effect_modifiers_2 <- c(mean_bmi)                                      its effect modifiers
# The format of each dataset is the one chosen in "Select the format of your dataset".
OPT_KINDS = ("name", "year", "class")


def _treat_code(fmt, treats):
    treats = [t for t in (treats or []) if t]
    if fmt == "long":
        return _col(treats[0]) if treats else "treat"
    return _pair(treats[0], treats[1]) if len(treats) >= 2 else "list(treat1, treat2)"


def generate_multi(settings, datasets):
    """The R code of an import from more than one dataset. datasets: [{"id", "filename", "columns", "format",
    "studlab", "treats"}] (the first one: id 1); settings: the import settings with "datasets" (the dataset of each
    outcome), "optional" ({kind: {"dataset", "columns"}}) and the effect modifiers of each dataset ("mods_by")."""
    s = settings or {}
    n = int(s.get("n") or 0)
    lst = lambda key, i: (list(s.get(key) or []) + [None] * (i + 1))[i]
    ds_of = [(list(s.get("datasets") or []) + [1] * max(n, 1))[i] or 1 for i in range(max(n, 1))]
    by_id = {d["id"]: d for d in datasets}
    optional = s.get("optional") or {}
    mods_by = s.get("mods_by") or {}
    names_fmt = {"long": "long", "contrast": "wide", "iv": "inverse-variance"}
    lines = [
        "# The data import, written as R. Change it and click “Submit”.",
        "# Your datasets: " + "; ".join(f"dat{d['id']} = {d.get('filename')} ({names_fmt.get(d.get('format'), 'format not chosen yet')})"
                                        for d in datasets),
        "# For each dataset k: dataset_k gives its study ID (studlab) and intervention column(s) (treat: one column in",
        "#   long format, list(treat1, treat2) otherwise); study_info_k the optional columns taken from it (NA: none;",
        "#   each of name, year and class from one dataset only); effect_modifiers_k its effect modifiers (NULL: none).",
        "# One pairwise() call per outcome, with data = the dataset of the outcome (dat1, dat2, ...) and the arguments of",
        "#   netmeta (event, n, mean, sd for arm data; TE, seTE for effect estimates); outcome_k: its name, direction",
        "#   (\"beneficial\" or \"harmful\"), type (effect estimates), and optionally rob and indirectness.",
        "",
    ]
    used_by = {d["id"]: {c for c in [d.get("studlab")] + list(d.get("treats") or []) if c} for d in datasets}
    for i in range(max(n, 1)):
        used_by.setdefault(ds_of[i], set()).update(c for c in (lst("variables", i) or []) if c)
        used_by[ds_of[i]].update(c for c in (lst("rob", i), lst("indirect", i)) if c)
    for kind, o in optional.items():
        if isinstance(o, dict):
            used_by.setdefault(o.get("dataset") or 1, set()).update(c for c in o.get("columns") or [] if c)
    for d in datasets:
        k, fmt = d["id"], d.get("format")
        lines.append(f"# ---------- dataset {k}: {d.get('filename')} ({names_fmt.get(fmt, 'choose its format above')}) ----------")
        lines.append(f"# its columns: {', '.join(str(c) for c in d.get('columns') or [])}")
        lines.append(f"dataset_{k} <- list(studlab = {_col(d['studlab']) if d.get('studlab') else 'studlab'}, "
                     f"treat = {_treat_code(fmt, d.get('treats'))})")
        info = []
        for kind in OPT_KINDS:
            o = optional.get(kind) if isinstance(optional.get(kind), dict) else {}
            cols = [c for c in (o.get("columns") or []) if c] if (o.get("dataset") or 1) == k else []
            if not cols:
                info.append(f"{kind} = NA")
            elif kind == "class" and fmt != "long" and len(cols) >= 2:
                info.append(f"class = {_pair(cols[0], cols[1])}")
            else:
                info.append(f"{kind} = {_col(cols[0])}")
        lines.append(f"study_info_{k} <- list({', '.join(info)})")
        mods = list(mods_by.get(k) or mods_by.get(str(k)) or [])
        free = [c for c in d.get("columns") or [] if c not in used_by.get(k, set()) and c not in mods]
        lines.append(f"# the columns not used: {', '.join(str(c) for c in free) or '(none)'}")
        lines.append(f"effect_modifiers_{k} <- {'c(' + ', '.join(_col(m) for m in mods) + ')' if mods else 'NULL'}")
        lines.append("")
    for i in range(max(n, 1)):
        k = i + 1
        d = by_id.get(ds_of[i]) or datasets[0]
        fmt = d.get("format") or "long"
        t = lst("types", i) or "binary"
        v = list(lst("variables", i) or []) + [None] * 6
        c = lambda x: _col(x) if x else "NA"
        if fmt == "long":
            vars_ = (f"n = {c(v[2])}, mean = {c(v[0])}, sd = {c(v[1])}" if t == "continuous"
                     else f"event = {c(v[0])}, n = {c(v[1])}")
        elif fmt == "contrast":
            vars_ = (f"n = list({c(v[4])}, {c(v[5])}), mean = list({c(v[0])}, {c(v[2])}), sd = list({c(v[1])}, {c(v[3])})"
                     if t == "continuous" else f"event = list({c(v[0])}, {c(v[2])}), n = list({c(v[1])}, {c(v[3])})")
        else:
            vars_ = f"TE = {c(v[0])}, seTE = {c(v[1])}" + (f", n = list({c(v[2])}, {c(v[3])})" if v[2] and v[3] else "")
        lines.append(f"# ---------- outcome {k} ----------")
        lines.append(f"pw_{k} <- pairwise(treat = {_treat_code(fmt, d.get('treats'))}, {vars_}, "
                     f"studlab = {_col(d['studlab']) if d.get('studlab') else 'studlab'}, data = dat{d['id']})")
        parts = [f"name = {_q(lst('names', i) or '')}",
                 f"direction = {_q(lst('direction', i)) if lst('direction', i) else 'NA'}"]
        if fmt == "iv":
            parts.append(f"type = {_q(t)}")
        parts.append(f"rob = {_col(lst('rob', i)) if lst('rob', i) else 'NA'}")
        parts.append(f"indirectness = {_col(lst('indirect', i)) if lst('indirect', i) else 'NA'}")
        lines += [f"outcome_{k} <- list({', '.join(parts)})", ""]
    return "\n".join(lines)


DS_TARGET = re.compile(r"^(dataset|study_info|effect_modifiers)_(\d+)$")


def read_multi(code, datasets, n_chosen=None):
    """(import settings, errors, notes) of the code of an import from more than one dataset. datasets: [{"id",
    "filename", "columns", "format"}] (the first one: id 1). The settings are those of one dataset for the first one
    (format, overall: its study ID and interventions; outcomes...), with "datasets" (the dataset of each outcome),
    "extra" ([{"id", "format", "overall", "mods"}]: the datasets added), "optional" and "modifiers" (dataset 1)."""
    errors, notes = [], []
    by_id = {d["id"]: d for d in datasets}
    if len(code or "") > MAX_CODE:
        return None, [f"The code is too long (more than {MAX_CODE} characters)."], []
    parsed = parse_r(code or "")
    if isinstance(parsed, dict) and parsed.get("error"):
        msg = re.sub(r"^<text>:", "line ", str(parsed["error"]).strip().splitlines()[0])
        return None, [f"R syntax error, {msg}"], []
    pws, outs, blocks = {}, {}, {}
    for st in parsed if isinstance(parsed, list) else []:
        where, tgt = f"Line {st.get('line')}", st.get("target")
        if st.get("kind") == "statement" or not tgt:
            errors.append(f"{where}: only assignments are read (name <- ...): {st.get('text', '')[:80]}")
            continue
        if PW_TARGET.match(tgt):
            k = int(PW_TARGET.match(tgt).group(1))
            if st.get("kind") != "call" or st.get("fun") != "pairwise":
                errors.append(f"{where}: {tgt} must be pairwise(...).")
            else:
                pws[k] = st
        elif OUT_TARGET.match(tgt):
            outs[int(OUT_TARGET.match(tgt).group(1))] = st
        elif DS_TARGET.match(tgt):
            m = DS_TARGET.match(tgt)
            k = int(m.group(2))
            if k not in by_id:
                errors.append(f"{where}: {tgt}: there is no dataset {k} (datasets: "
                              f"{', '.join(str(i) for i in by_id)}).")
            else:
                blocks[(m.group(1), k)] = st
        elif tgt == "league_outcomes":
            continue   # (no longer chosen: the first two outcomes)
        else:
            errors.append(f"{where}: unknown name {tgt} (use pw_k, outcome_k, dataset_k, study_info_k or "
                          "effect_modifiers_k).")
    if not pws:
        return None, errors + ["No outcome: give one pw_1 <- pairwise(...) for each outcome."], notes
    n = max(pws)
    try:
        n_chosen = int(n_chosen) if n_chosen else None
    except (TypeError, ValueError):
        n_chosen = None
    if n_chosen and n != n_chosen:
        errors.append(f"The number of outcomes chosen above is {n_chosen}: give pw_1 ... pw_{n_chosen}; the code has {n}.")
    missing = [k for k in range(1, n + 1) if k not in pws]
    if missing:
        errors.append(f"pw_{missing[0]} is missing: the outcomes are numbered 1, 2, ... without gaps.")

    def column(a, line, what, k):
        if a is None or (a.get("kind") in ("lgl", "null") and a.get("value") is None):
            return None
        v = _value(a)
        if a.get("kind") not in ("name", "str"):
            errors.append(f"Line {line}: {what} must be a column of dataset {k}.")
            return None
        if v is not None and v not in set(map(str, by_id[k].get("columns") or [])):
            errors.append(f"Line {line}: {v} ({what}) is not a column of dataset {k} ({by_id[k].get('filename')}).")
            return None
        return v

    def cols(a, line, what, k):
        """A column, or list(column 1, column 2)."""
        if a is not None and a.get("kind") == "vec":
            return [column(x, line, what, k) for x in a.get("items") or []]
        return [column(a, line, what, k)]

    # each dataset: its study ID and intervention columns, optional columns and effect modifiers
    ds_cols, optional, mods_by = {}, {}, {}
    for d in datasets:
        k, fmt = d["id"], d.get("format")
        if not fmt:
            errors.append(f"Dataset {k}: choose its format above (“Select the format of your dataset”).")
            continue
        st = blocks.get(("dataset", k))
        if st is None or st.get("kind") != "vec":
            errors.append(f"Dataset {k}: give dataset_{k} <- list(studlab = ..., treat = ...).")
            continue
        it = {x.get("name"): x for x in st.get("items") or []}
        studlab = column(it.get("studlab"), st["line"], "studlab", k)
        treats = cols(it.get("treat"), st["line"], "treat", k)
        if not studlab or not all(treats) or len(treats) != (1 if fmt == "long" else 2):
            errors.append(f"Line {st['line']}: dataset_{k} needs studlab = the study ID column and treat = "
                          + ("one intervention column (long format)." if fmt == "long"
                             else "list(intervention 1, intervention 2)."))
        ds_cols[k] = (studlab, treats)
        info = blocks.get(("study_info", k))
        if info is not None and info.get("kind") == "vec":
            for x in info.get("items") or []:
                kind = x.get("name")
                if kind not in OPT_KINDS:
                    errors.append(f"Line {info['line']}: study_info_{k}: {kind} is not used (name, year, class).")
                    continue
                c = [v for v in cols(x, info["line"], kind, k) if v]
                if not c:
                    continue
                if kind in optional:
                    errors.append(f"Line {info['line']}: {kind} is given in two datasets (dataset "
                                  f"{optional[kind]['dataset']} and {k}): keep one.")
                    continue
                optional[kind] = {"dataset": k, "columns": c}
        em = blocks.get(("effect_modifiers", k))
        if em is not None and em.get("kind") != "null":
            items = em.get("items") if em.get("kind") == "vec" else [em]
            mods_by[k] = [c for c in (column(x, em["line"], "effect modifier", k) for x in items or []) if c]
    # the outcomes
    types, names, directions, variables, robs, indirs, ds_of = [], [], [], [], [], [], []
    for k in range(1, n + 1):
        st = pws.get(k)
        if st is None:
            continue
        line = st["line"]
        args = {a.get("name") or "": a for a in st.get("args") or []}
        dv = (args.get("data") or {}).get("value")
        m = re.fullmatch(r"dat(\d*)", str(dv or ""))
        ds = int(m.group(1) or 1) if m else None
        if ds not in by_id:
            errors.append(f"Line {line}: pw_{k}: data = the dataset of the outcome (dat1, dat2, ...).")
            continue
        fmt = by_id[ds].get("format")
        if ds not in ds_cols:
            continue
        studlab, treats = ds_cols[ds]
        tr = cols(args.get("treat"), line, "treat", ds)
        if tr != treats or column(args.get("studlab"), line, "studlab", ds) != studlab:
            errors.append(f"Line {line}: pw_{k}: treat and studlab must be those of dataset_{ds}.")
        o = outs.get(k)
        oi = {it.get("name"): it for it in ((o or {}).get("items") or [])}
        if fmt == "iv":
            t = (oi.get("type") or {}).get("value")
            if t not in TYPES:
                errors.append(f"Outcome {k}: give its type in outcome_{k} (effect estimates).")
                t = "binary"
        else:
            t = "continuous" if ("mean" in args or "sd" in args) else "binary"
        c1 = lambda nm: column(args.get(nm), line, nm, ds)
        p2 = lambda nm: (cols(args.get(nm), line, nm, ds) + [None, None])[:2]
        if fmt == "long":
            v = [c1("mean"), c1("sd"), c1("n")] if t == "continuous" else [c1("event"), c1("n")]
        elif fmt == "contrast":
            if t == "continuous":
                mn, sd, nn = p2("mean"), p2("sd"), p2("n")
                v = [mn[0], sd[0], mn[1], sd[1], nn[0], nn[1]]
            else:
                ev, nn = p2("event"), p2("n")
                v = [ev[0], nn[0], ev[1], nn[1]]
        else:
            v = [c1("TE"), c1("seTE")] + (p2("n") if "n" in args else [None, None])
        if any(x is None for x in (v[:2] if fmt == "iv" else v)):
            errors.append(f"Line {line}: every variable of outcome {k} needs a column of dataset {ds}.")
        if o is None:
            errors.append(f"Outcome {k}: give outcome_{k} <- list(name = ..., direction = ...).")
            continue
        d = (oi.get("direction") or {}).get("value")
        if d not in DIRECTIONS:
            errors.append(f"Line {o['line']}: outcome_{k}: direction must be \"beneficial\" or \"harmful\".")
        nm = (oi.get("name") or {}).get("value")
        types.append(t)
        names.append(str(nm).strip() if isinstance(nm, str) else "")
        directions.append(d)
        variables.append(v)
        robs.append(column(oi.get("rob"), o["line"], "rob", ds))
        indirs.append(column(oi.get("indirectness"), o["line"], "indirectness", ds))
        ds_of.append(ds)
    if errors:
        return None, errors, notes
    d1 = by_id[1]
    s1, t1 = ds_cols.get(1, (None, [None, None]))
    fmt1 = d1.get("format")
    overall = ([s1, None, t1[0], None, None] if fmt1 == "long" else [s1, None, t1[0], t1[1], None, None, None])
    extra = [{"id": d["id"], "format": d.get("format"), "overall": [ds_cols[d["id"]][0]] + list(ds_cols[d["id"]][1]),
              "mods": mods_by.get(d["id"], [])} for d in datasets if d["id"] != 1]
    all_mods = mods_by.get(1, []) + [m for e in extra for m in e["mods"]]
    settings = {
        "filename": d1.get("filename"), "format": fmt1, "overall": overall, "n": n, "types": types, "names": names,
        "effect": [DEFAULT_EFFECT[t] for t in types], "direction": directions, "variables": variables, "rob": robs,
        "indirect": indirs, "league": [[0, 1]] if n >= 2 else [], "modifiers": mods_by.get(1, []),
        "skip": not all_mods, "datasets": ds_of, "extra": extra, "optional": optional,
    }
    return settings, [], notes

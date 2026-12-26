"""The data editor in R code (Setup, "Edit the data", R code): changes of a dataset written as R statements, read with
R's parse() (not run: no R code of a user is run on the server) and applied by NMAstudio to its copy of the dataset
(the text table of tools/import_checks.py). The changes made in the table are written as the same statements, so that
every change of the data is shown as R code.

The dataset is dat (one dataset) or dat1, dat2, ... (more than one). The statements read:

    dat$treat[dat$treat == "pbo"] <- "PBO"            the cells of a column where a condition holds
    dat$seTE[12] <- 0.31                              a cell by its row number (as R: the first row is 1)
    dat$se[dat$study == "A" & dat$treat2 == "B"] <- 0.31
    dat <- dat[dat$study != "X", ]                    the rows where a condition holds (the others deleted)
    dat <- subset(dat, study != "X")                  the same
    names(dat)[names(dat) == "old"] <- "new"          a column renamed
    dat$logn <- log(dat$n)                            a column (new or replaced) from a formula

Conditions: == != < > <= >= & | ! %in% c(...) is.na(); formulas: + - * / ^, log exp sqrt abs round(x, digits).
"""

import json
import math
import re

import numpy as np
import pandas as pd

from tools.r_editor import MAX_CODE

_AST = r"""
function(code) {
  ex <- tryCatch(parse(text = code, keep.source = TRUE), error = function(e) e)
  if (inherits(ex, "error")) return(jsonlite::toJSON(list(error = conditionMessage(ex)), auto_unbox = TRUE))
  sr <- attr(ex, "srcref")
  node <- function(v) {
    if (is.null(v)) return(list(t = "null"))
    if (missing(v) || identical(v, quote(expr = ))) return(list(t = "empty"))
    if (is.name(v)) { s <- as.character(v); if (s == "") return(list(t = "empty")); return(list(t = "name", v = s)) }
    if (is.atomic(v) && length(v) == 1) {
      if (is.character(v)) return(list(t = "str", v = v))
      if (is.logical(v)) return(list(t = "lgl", v = v))
      if (is.numeric(v)) return(list(t = "num", v = as.numeric(v)))
    }
    if (is.call(v)) {
      a <- as.list(v)[-1]
      nms <- names(a); if (is.null(nms)) nms <- rep("", length(a))
      return(list(t = "call", f = paste(deparse(v[[1]]), collapse = ""),
                  a = lapply(seq_along(a), function(j) c(list(n = nms[j]), node(a[[j]])))))
    }
    list(t = "other", v = paste(deparse(v), collapse = " "))
  }
  out <- lapply(seq_along(ex), function(k) list(line = sr[[k]][1], node = node(ex[[k]]),
                                                text = paste(deparse(ex[[k]]), collapse = " ")))
  jsonlite::toJSON(out, auto_unbox = TRUE, null = "null", digits = NA)
}
"""


def parse_ast(code):
    """The statements of the code as trees (R parse(): read, not run), or {"error": message}."""
    import rpy2.robjects as ro
    from tools.utils import R_LOCK
    with R_LOCK:
        res = str(ro.r(_AST)(ro.StrVector([code]))[0])
    return json.loads(res)


class Refused(Exception):
    pass


def _fmt(x):
    """A value written in the text table: numbers without a needless ".0", NA as an empty cell."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return ""
    if isinstance(x, (bool, np.bool_)):
        return "TRUE" if x else "FALSE"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return str(int(x)) if float(x).is_integer() and abs(x) < 1e15 else repr(float(round(x, 12)))
    return str(x)


def _num(series):
    return pd.to_numeric(series.replace("", np.nan), errors="coerce")


class Interpreter:
    """Applies the statements to the text tables of the datasets ({name: table}, e.g. {"dat": df} or {"dat1": df1,
    "dat2": df2}); counts what changed."""

    def __init__(self, tables):
        self.t = {k: v.copy() for k, v in tables.items()}
        self.changed = {k: 0 for k in tables}
        self.log = []

    # ---- values ----
    def _table(self, node):
        if node.get("t") != "name" or node.get("v") not in self.t:
            raise Refused(f"the dataset must be one of {', '.join(self.t)}")
        return node["v"]

    def _column_ref(self, node):
        """dat$col -> (table, column)."""
        if node.get("t") == "call" and node.get("f") == "$" and len(node["a"]) == 2:
            tb = self._table(node["a"][0])
            col = node["a"][1]
            name = col.get("v") if col.get("t") in ("name", "str") else None
            if name is None:
                raise Refused("a column is written dat$column")
            return tb, name
        raise Refused("only columns of the dataset can be used (dat$column)")

    def value(self, node, tb=None):
        """A value: a column (as text or numbers), a number, a text, or a formula; tb: the dataset of subset()."""
        t = node.get("t")
        if t == "num":
            return float(node["v"])
        if t == "str":
            return node["v"]
        if t == "lgl":
            return node["v"]
        if t == "name":
            if node["v"] in ("NA", "NA_character_", "NA_real_"):
                return np.nan
            if tb is not None and node["v"] in self.t[tb].columns:   # (subset(dat, col == ...))
                return self.t[tb][node["v"]]
            raise Refused(f"{node['v']}: unknown name (columns are written dat$column)")
        if t == "call":
            f, a = node["f"], node["a"]
            if f == "$":
                tbl, col = self._column_ref(node)
                if col not in self.t[tbl].columns:
                    raise Refused(f"{col} is not a column of {tbl}")
                return self.t[tbl][col]
            if f == "(":
                return self.value(a[0], tb)
            if f == "c":
                return [self.value(x, tb) for x in a]
            if f in ("as.numeric", "as.double", "as.integer"):   # (the cells are read as numbers in formulas anyway)
                return self._as_num(self.value(a[0], tb))
            if f == "as.character":
                v = self.value(a[0], tb)
                return v.astype(str) if isinstance(v, pd.Series) else _fmt(v)
            if f == "-" and len(a) == 1:
                return -self._as_num(self.value(a[0], tb))
            if f in ("+", "-", "*", "/", "^"):
                x, y = self._as_num(self.value(a[0], tb)), self._as_num(self.value(a[1], tb))
                return {"+": lambda: x + y, "-": lambda: x - y, "*": lambda: x * y, "/": lambda: x / y,
                        "^": lambda: x ** y}[f]()
            if f in ("log", "exp", "sqrt", "abs"):
                x = self._as_num(self.value(a[0], tb))
                fn = {"log": np.log, "exp": np.exp, "sqrt": np.sqrt, "abs": np.abs}[f]
                return fn(x)
            if f == "round":
                x = self._as_num(self.value(a[0], tb))
                d = int(self.value(a[1], tb)) if len(a) > 1 else 0
                return np.round(x, d)
            if f in ("==", "!=", "<", ">", "<=", ">=", "&", "|", "!", "%in%", "is.na"):
                return self.condition(node, tb)
        raise Refused(f"{node.get('f') or node.get('v') or t} is not one of the operations that can be used")

    def _as_num(self, v):
        if isinstance(v, pd.Series):
            return _num(v)
        if isinstance(v, str):
            raise Refused(f"\"{v}\" is not a number")
        return v

    def condition(self, node, tb=None):
        """A condition (True / False for each row)."""
        if node.get("t") != "call":
            raise Refused("a condition compares a column, e.g. dat$study == \"A\"")
        f, a = node["f"], node["a"]
        if f == "(":
            return self.condition(a[0], tb)
        if f == "!":
            return ~self.condition(a[0], tb)
        if f in ("&", "&&"):
            return self.condition(a[0], tb) & self.condition(a[1], tb)
        if f in ("|", "||"):
            return self.condition(a[0], tb) | self.condition(a[1], tb)
        if f == "is.na":
            v = self.value(a[0], tb)
            if not isinstance(v, pd.Series):
                raise Refused("is.na() is used on a column")
            return v.isna() | (v.astype(str).str.strip() == "")
        if f == "%in%":
            v, items = self.value(a[0], tb), self.value(a[1], tb)
            items = items if isinstance(items, list) else [items]
            return v.astype(str).isin([_fmt(x) if not isinstance(x, str) else x for x in items])
        if f in ("==", "!=", "<", ">", "<=", ">="):
            x, y = self.value(a[0], tb), self.value(a[1], tb)
            if not isinstance(x, pd.Series) and isinstance(y, pd.Series):
                x, y = y, x
                f = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(f, f)
            if not isinstance(x, pd.Series):
                raise Refused("a condition compares a column, e.g. dat$study == \"A\"")
            if f in ("==", "!=") and isinstance(y, str):
                r = x.astype(str) == y
            else:
                xs, ys = _num(x) if x.dtype == object else x, (self._as_num(y) if not isinstance(y, str) else None)
                if ys is None:
                    raise Refused(f"\"{y}\" cannot be compared with < or >")
                r = {"==": xs == ys, "!=": xs != ys, "<": xs < ys, ">": xs > ys, "<=": xs <= ys, ">=": xs >= ys}[f]
                r = r.fillna(False) if isinstance(r, pd.Series) else r
            return ~r if f == "!=" and isinstance(y, str) else r
        raise Refused(f"{f} is not one of the conditions that can be used")

    # ---- statements ----
    def run(self, st):
        node = st["node"]
        if node.get("t") != "call" or node.get("f") not in ("<-", "="):
            raise Refused("only changes are read (name <- ...)")
        lhs, rhs = node["a"][0], node["a"][1]
        # dat <- dat[cond, ]  /  dat <- subset(dat, cond): rows kept
        if lhs.get("t") == "name":
            tb = self._table(lhs)
            if rhs.get("t") == "call" and rhs.get("f") == "[" and len(rhs["a"]) >= 2 \
                    and rhs["a"][0].get("v") == tb and rhs["a"][-1].get("t") == "empty":
                keep = self.condition(rhs["a"][1])
            elif rhs.get("t") == "call" and rhs.get("f") == "subset" and len(rhs["a"]) == 2 \
                    and rhs["a"][0].get("v") == tb:
                keep = self.condition(rhs["a"][1], tb)
            else:
                raise Refused(f"{tb} <- ... keeps rows: {tb} <- {tb}[condition, ] or subset({tb}, condition)")
            keep = keep.fillna(False) if isinstance(keep, pd.Series) else keep
            n = int((~keep).sum())
            self.t[tb] = self.t[tb][keep.values].reset_index(drop=True)
            self.changed[tb] += n
            return f"{n} row{'s' if n != 1 else ''} deleted from {tb}"
        # names(dat)[names(dat) == "old"] <- "new": a column renamed
        if lhs.get("t") == "call" and lhs.get("f") == "[" and lhs["a"][0].get("t") == "call" \
                and lhs["a"][0].get("f") == "names":
            tb = self._table(lhs["a"][0]["a"][0])
            cond = lhs["a"][1]
            if not (cond.get("t") == "call" and cond.get("f") == "==" and cond["a"][1].get("t") == "str"):
                raise Refused('a column is renamed with names(dat)[names(dat) == "old"] <- "new"')
            old, new = cond["a"][1]["v"], self.value(rhs)
            if old not in self.t[tb].columns:
                raise Refused(f"{old} is not a column of {tb}")
            if not isinstance(new, str) or not new.strip():
                raise Refused("the new name of the column is a text, e.g. \"rPASI90\"")
            self.t[tb] = self.t[tb].rename(columns={old: new})
            self.changed[tb] += 1
            return f"column {old} of {tb} renamed {new}"
        # dat$col[...] <- value: cells
        if lhs.get("t") == "call" and lhs.get("f") == "[" and len(lhs["a"]) == 2:
            tb, col = self._column_ref(lhs["a"][0])
            if col not in self.t[tb].columns:
                raise Refused(f"{col} is not a column of {tb}")
            which = lhs["a"][1]
            if which.get("t") == "num":
                i = int(which["v"])
                if not 1 <= i <= len(self.t[tb]):
                    raise Refused(f"{tb} has rows 1 to {len(self.t[tb])}")
                rows = pd.Series(False, index=self.t[tb].index)
                rows.iloc[i - 1] = True
            else:
                rows = self.condition(which)
            v = self.value(rhs)
            if isinstance(v, (list, pd.Series)):
                raise Refused("the new value of the cells is one number or one text")
            new = _fmt(v)
            hit = rows.fillna(False).values & (self.t[tb][col].astype(str).values != new)
            n = int(hit.sum())
            self.t[tb].loc[hit, col] = new
            self.changed[tb] += n
            return f"{n} cell{'s' if n != 1 else ''} of {tb}${col} changed"
        # dat$col <- formula: a column
        if lhs.get("t") == "call" and lhs.get("f") == "$":
            tb, col = self._column_ref(lhs)
            v = self.value(rhs)
            if isinstance(v, list):
                raise Refused("a column is given by a formula of the columns, e.g. log(dat$n)")
            values = v.map(_fmt) if isinstance(v, pd.Series) else pd.Series([_fmt(v)] * len(self.t[tb]))
            existed = col in self.t[tb].columns
            self.t[tb][col] = values.values
            self.changed[tb] += len(values)
            return f"column {col} of {tb} {'replaced' if existed else 'added'}"
        raise Refused("this change cannot be read (see the examples in the comments above)")


def apply_code(code, tables):
    """(new tables, messages, errors): the statements applied one after the other; nothing is applied when a
    statement cannot be read (errors: "Line k: ...")."""
    if len(code or "") > MAX_CODE:
        return tables, [], [f"The code is too long (more than {MAX_CODE} characters)."]
    parsed = parse_ast(code or "")
    if isinstance(parsed, dict) and parsed.get("error"):
        msg = re.sub(r"^<text>:", "line ", str(parsed["error"]).strip().splitlines()[0])
        return tables, [], [f"R syntax error, {msg}"]
    it = Interpreter(tables)
    done, errors = [], []
    for st in parsed if isinstance(parsed, list) else []:
        try:
            done.append(f"Line {st['line']}: {it.run(st)}")
        except Refused as e:
            errors.append(f"Line {st['line']}: {e} ({st.get('text', '')[:80]})")
        except Exception as e:   # (a value that cannot be used, e.g. text in a formula)
            errors.append(f"Line {st['line']}: this change could not be made ({type(e).__name__}: {e})")
    if errors:
        return tables, [], errors
    return it.t, done, []


# ---------- the changes of the table written as R ----------
def _q(v):
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _col(name, c):
    return f"{name}${c}" if re.fullmatch(r"[A-Za-z.][A-Za-z0-9._]*", str(c)) else f"{name}$`{c}`"


def _lit(v):
    try:
        float(v)
        return str(v) if str(v).strip() else "NA"
    except (TypeError, ValueError):
        return _q(v) if str(v) != "" else "NA"


def table_edits_as_r(name, before, after):
    """The cells changed in the table, as R statements (by row number)."""
    lines = []
    if before is None or after is None or before.shape != after.shape:
        return lines
    for j, c in enumerate(before.columns):
        diff = np.where(before.iloc[:, j].values != after.iloc[:, j].values)[0]
        for i in diff:
            lines.append(f"{_col(name, c)}[{i + 1}] <- {_lit(after.iloc[i, j])}")
    return lines


def rename_as_r(name, column, old_values, new):
    """A one-click correction (the names possibly the same) as R statements."""
    return [f"{_col(name, column)}[{_col(name, column)} %in% c({', '.join(_q(o) for o in old_values)})] <- {_q(new)}"
            if len(old_values) > 1 else f"{_col(name, column)}[{_col(name, column)} == {_q(old_values[0])}] <- {_q(new)}"]


def template(names, log):
    """The text of the R editor: the changes made so far (as comments), and examples."""
    d = names[0]
    lines = ["# Changes of the data, written as R. Click “Apply the code”.",
             f"# The dataset{'s' if len(names) > 1 else ''}: {', '.join(names)}. Examples:",
             f"#   {d}$treat[{d}$treat == \"pbo\"] <- \"PBO\"                 cells where a condition holds",
             f"#   {d}$seTE[12] <- 0.31                                   one cell, by its row number",
             f"#   {d} <- {d}[{d}$study != \"Smith 2010\", ]               rows deleted (the others kept)",
             f"#   names({d})[names({d}) == \"r\"] <- \"rPASI90\"             a column renamed",
             f"#   {d}$logn <- log({d}$n)                                 a column from a formula",
             "# Conditions: == != < > <= >= & | ! %in% c(...) is.na();  formulas: + - * / ^ log exp sqrt abs round",
             ""]
    if log:
        lines += ["# ---------- the changes made so far ----------"] + [f"# {x}" for x in log] + [""]
    return "\n".join(lines) + "\n"

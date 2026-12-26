from dash import html
from dash import dcc
import dash_bootstrap_components as dbc


alert_outcome_type = dcc.ConfirmDialog(id='data-type-danger',
                                    message='Choose a correct outcome type')


alert_data_type = dcc.ConfirmDialog(id='data-missing-n-danger',
                                    message='sample size for each outcome missing')


import re

from dash import callback, Input, Output, State


# ---------- the errors of the analysis in R: a window with what failed, what it means, and R's message ----------
def explain_r_error(message):
    """What an error of R means and what to check, for the errors that can be recognised (else a general hint)."""
    m = str(message or "")
    if not m.strip():
        return None
    out = []

    def studies(label):
        x = re.search(label + r"[^:]*:\s*((?:'[^']*'(?:,\s*)?)+)", m)
        return re.findall(r"'([^']*)'", x.group(1)) if x else []

    if "After removing comparisons with missing treatment effects" in m:
        named = re.findall(r"'([^']*)'", m)
        out.append(html.P([html.B("Comparisons without an effect or standard error were left out. "),
                           "netmeta leaves out the comparisons whose effect or standard error is missing, or whose "
                           "standard error is zero; without them, some multi-arm studies are incomplete or the network "
                           "falls apart. Check these cells in your data (a standard error must be a positive number)."]))
        if named:
            out.append(html.P([html.B("Studies concerned: "), ", ".join(dict.fromkeys(named))]))
    elif "Treatments must be different" in m:
        out.append(html.P([html.B("A comparison of an intervention with itself. "),
                           "In at least one row, intervention 1 and intervention 2 are the same (wide or "
                           "inverse-variance data), or one study has two arms with the same intervention name. Check the "
                           "intervention columns of your data, and names that differ only in spelling."]))
    elif "wrong number of comparisons" in m:
        named = re.findall(r"[Ss]tud(?:y|ies)[^']*'([^']*)'", m) + re.findall(r"'([^']*)'", m)
        out.append(html.P([html.B("Multi-arm studies with missing or repeated comparisons. "),
                           "With one row per comparison (wide or inverse-variance data), a study needs a row for each "
                           "pair of its arms, once: two arms 1 row, three arms 3 rows, four arms 6 rows. A comparison is "
                           "missing or given twice in these studies."]))
        if named:
            out.append(html.P([html.B("Studies concerned: "), ", ".join(dict.fromkeys(named))]))
    elif re.search(r"there is no package called", m):
        pkg = re.search(r"there is no package called\W+([A-Za-z0-9.]+)", m)
        out.append(html.P([html.B("An R package is missing on the server. "),
                           f"The R package {pkg.group(1) if pkg else ''} needed for this analysis is not installed. "
                           "This is not a problem of your data: please tell the administrator of NMAstudio. Meanwhile, "
                           "another model can be chosen in Set up analysis."]))
        return out   # (nothing to correct in the data)
    elif "Type of outcome unclear" in m:
        out.append(html.P([html.B("The variables of an outcome are incomplete. "),
                           "A binary outcome needs the events and the participants of each arm, a continuous one the "
                           "mean, standard deviation and participants: check the columns chosen for the outcome."]))
    elif "Study label must be unique for single treatment arm" in m:
        out.append(html.P([html.B("Studies with a single arm. "),
                           "In long format each study needs a row for each of its arms, with the same study ID. Check "
                           "the study IDs: a study ID typed differently on one row makes a study with one arm."]))
    elif "Problems in multi-arm studies" in m:
        inc, neg = studies("inconsistent treatment estimates"), studies("negative treatment arm variance")
        out.append(html.P([html.B("Multi-arm studies with estimates that do not agree. "),
                           "In a study with three or more arms, the effects of its comparisons must agree with each "
                           "other (A vs B and B vs C give A vs C), and so must their standard errors, as when they "
                           "come from one analysis of the study. With effect estimates (inverse-variance data), check "
                           "that all the comparisons of each of these studies are given, written in the same direction, "
                           "and taken from the same analysis."]))
        if inc:
            out.append(html.P([html.B("Effects that do not agree: "), ", ".join(inc)]))
        if neg:
            out.append(html.P([html.B("Standard errors that do not agree: "), ", ".join(neg)]))
    elif re.search(r"not connected|disconnected|sub-?networks?", m, re.I):
        out.append(html.P([html.B("The network of this outcome falls apart in the analysis. "),
                           "Set up analysis lets you choose which part of a network that is not connected to analyse; "
                           "here the network fell apart only in R, e.g. after comparisons without an effect or a "
                           "standard error were left out. Open Set up analysis to choose the part of the network for "
                           "this outcome, or check the data of the comparisons that link the parts."]))
    elif re.search(r"missing|NA values|non-numeric|not numeric", m, re.I):
        out.append(html.P([html.B("Missing or non-numeric values. "),
                           "Check the columns of the outcome: numbers only, and empty cells (or NA) where a value is "
                           "missing."]))
    out.append(html.P("You can correct the data in Setup: \u201cUpdate data import\u201d, then \u201cEdit the data\u201d "
                      "or replace a file.", className="r-error-next"))
    return out


def _r_error_modal(modal_id, text_id, title, what):
    return dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle([html.Span("!", className="r-error-icon"), title])),
            dbc.ModalBody([
                html.P(what, className="r-error-lead"),
                html.Div(id=f"{text_id}-hint", className="r-error-hint"),
                html.Details([html.Summary("The message from R"),
                              html.Pre(id=text_id, className="r-error-pre")], open=True, className="r-error-details",
                             id=f"{text_id}-details"),
            ]),
            dbc.ModalFooter(html.Div(id=f"{text_id}-actions", className="r-error-actions")),
        ],
        id=modal_id,
        size="lg",
        is_open=False,
        modal_class_name="nma-modal r-error-modal",
    )


def error_kind(message):
    """What the error is about: "package" (the server), "network" (not connected), "data" (the data of the studies,
    with the studies named in the message), or None (not recognised)."""
    m = str(message or "")
    if re.search(r"there is no package called", m):
        return "package", []
    if re.search(r"not connected|disconnected|separate sub-?networks?", m, re.I) and \
            "After removing comparisons" not in m:
        return "network", []
    if re.search(r"multi-arm|Treatments must be different|wrong number of comparisons|After removing comparisons|"
                 r"Type of outcome unclear|single treatment arm|missing|NA values|non-numeric|not numeric", m, re.I):
        return "data", list(dict.fromkeys(re.findall(r"'([^']*)'", m)))
    return None, []


def error_actions(message, raw_data=None):
    """The buttons of the window, for what the error is about (links: the page opened from the start). raw_data: the
    data imported (raw_data_STORAGE), for "Replace dataset k" (one button per dataset)."""
    from urllib.parse import quote
    kind, studies = error_kind(message)
    button = lambda text, href, main=False, title=None: html.A(
        text, href=href, title=title, className="ui-button " + ("ui-button-accent" if main else "ui-button-secondary")
        + " r-error-action")
    change = button("Update data import", "/setup?edit=1", main=kind is None,
                    title="Replace a file, choose other columns, or correct the data")
    analysis = button("Set up analysis", "/setup-analysis", title="Choose other options of the analysis")
    if kind == "data":
        find = f"&find={quote(studies[0])}" if studies else ""
        # another file: the Replace of each dataset (Setup, "Update data import": the row of the file shown)
        extra = (raw_data or {}).get("extra") if isinstance(raw_data, dict) else None
        files = [1] + [e.get("id") for e in extra or [] if isinstance(e, dict) and e.get("id")]
        names = {e.get("id"): e.get("filename") for e in extra or [] if isinstance(e, dict)}
        replace = [button("Replace the dataset" if len(files) == 1 else f"Replace dataset {k}",
                          f"/setup?edit=1&replace={k}",
                          title="Upload a corrected file" + (f" instead of {names[k]}" if names.get(k) else ""))
                   for k in files]
        return [button("Edit the data", f"/setup?edit=1&editor=1{find}", main=True,
                       title="Open your data in the data editor" + (f", at {studies[0]}" if studies else ""))] \
            + replace + [change]
    if kind == "network":
        return [change, button("Set up analysis", "/setup-analysis", main=True,
                               title="Analyse one part of the network (the network chosen for the outcome)")]
    if kind == "package":
        return [button("Set up analysis", "/setup-analysis", main=True, title="Choose another model")]
    return [change, analysis]


def _hint(text_id):
    @callback(Output(f"{text_id}-hint", "children"), Output(f"{text_id}-details", "open"),
              Output(f"{text_id}-actions", "children"), Input(text_id, "children"), State("raw_data_STORAGE", "data"))
    def r_error_hint(message, raw_data=None):
        """The explanation; R's message open only when the error is not recognised (only the general hint). An error
        not recognised is written to the log of the server (to add an explanation for it later)."""
        hint = explain_r_error(message)
        known = any(getattr(c, "className", None) != "r-error-next" for c in (hint or []))   # (not only the hint)
        if message and not known:
            print(f"[R error without an explanation] {text_id}: {' '.join(str(message).split())[:500]}", flush=True)
        return hint, not known, error_actions(message, raw_data) if message else None


dataupload_error = _r_error_modal("Alert-data", "dataupload-error", "The network meta-analysis could not be run",
                                  "NMAstudio could not estimate the network meta-analysis or draw the network.")
R_errors_data = _r_error_modal("R-alert-data", "Rconsole-error-data", "The data could not be converted",
                               "NMAstudio could not prepare your data for the analysis: check the format and the "
                               "columns chosen.")
R_errors_nma = _r_error_modal("R-alert-nma", "Rconsole-error-nma", "The network meta-analysis could not be run",
                              "R stopped the network meta-analysis because of a problem in the data.")
R_errors_pair = _r_error_modal("R-alert-pair", "Rconsole-error-pw", "The pairwise meta-analyses could not be run",
                               "R stopped the pairwise meta-analyses because of a problem in the data.")
R_errors_league = _r_error_modal("R-alert-league", "Rconsole-error-league", "The league table could not be made",
                                 "R stopped while making the league table.")
R_errors_funnel = _r_error_modal("R-alert-funnel", "Rconsole-error-funnel", "The funnel plot could not be made",
                                 "R stopped while preparing the comparison-adjusted funnel plot.")
for _id in ("dataupload-error", "Rconsole-error-data", "Rconsole-error-nma", "Rconsole-error-pw",
            "Rconsole-error-league", "Rconsole-error-funnel"):
    _hint(_id)

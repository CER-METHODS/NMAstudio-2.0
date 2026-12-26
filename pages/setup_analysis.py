"""Set up the analysis (/setup-analysis): opened by "Submit and setup analysis" at the end of the import
(pages/setup.py). 1. a frequentist analysis (R package netmeta) or a Bayesian one (R package gemtc, being built); then
the steps of each outcome, one outcome at a time as on the import page (Previous / Next): effect measure (the data per
arm are converted to it when the analysis runs: tools/analysis_data.py), synthesis model, random effects model,
inconsistency; then the ranking (all outcomes). The choices are kept in analysis_settings_STORAGE
(tools/analysis_options.py). "Run analysis" opens the analysis window (modal_data_checks in app.py), whose steps and
"Go to the results" are in pages/setup.py.
(Results of an analysis run outside NMAstudio: "Import existing results", pages/import_results.py.)"""

import dash
import json
from dash import html, dcc, Input, Output, State, callback, ALL, clientside_callback
from dash.exceptions import PreventUpdate
from dash import no_update

from dash import MATCH, ctx, Patch



def _set(settings, **keys):
    """A change of some keys of analysis_settings_STORAGE, as a Patch: several callbacks save their own keys of it
    (mode, options, measures, ...), and a whole object returned from a State read a moment earlier overwrote what
    another one had just saved (on slower computers / connections: e.g. the default analysis of an outcome lost)."""
    p = Patch()   # (also on nothing stored yet: Dash then makes the object)
    for k, v in keys.items():
        p[k] = v
    return p
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial
from tools.analysis_options import (MODELS, EFFECTS, TAU_METHODS, RANDOM_CI, SPLIT_METHODS, RANK_METHODS, DEFAULTS,
                                    MODELS_BY_TYPE, OUTCOME_KEYS, CHOICES, outcome_options, rank_method, outcome_info,
                                    resolve, ZERO_STUDIES, ZERO_INCR, incr_value)

dash.register_page(__name__, path="/setup-analysis", name="Set up analysis")


def _choice_label(icon, title, package, text):
    """A card of the choice of framework (same style as the choices of the CINeMA page: assets/cinema.css)."""
    return html.Span(
        [
            html.Span(icon, className="cinema-choice-icon"),
            html.Span(
                [
                    html.Span([title, html.Span(["R package ", html.Em(package)], className="analysis-package")],
                              className="cinema-choice-title"),
                    html.Span(text, className="cinema-choice-text"),
                ],
                className="cinema-choice-body",
            ),
        ],
        className="cinema-choice-label",
    )


def _framework_options(locked=False):
    """The two frameworks (cards); locked: shown but not selectable (the framework is chosen with the first outcome,
    for all outcomes)."""
    return [
        {"label": _choice_label(
            "F", "Frequentist", "netmeta",
            "Estimation through weighted least squares using a graph-theoretical approach for network "
            "meta-analysis. This approach is faster."),
         "value": "frequentist", "disabled": locked},
        {"label": _choice_label(
            "B", "Bayesian", "gemtc",
            "Estimation through Markov chain Monte Carlo sampling in JAGS using a hierarchical model for "
            "network meta-analysis. This approach is slower and requires further knowledge about "
            "prior distributions, convergence checking, etc."),
         "value": "bayesian", "disabled": locked},
    ]


def _card(title, body, card_id=None):
    """Step card, as on the import page (pages/setup.py): the number in the badge is filled in by CSS (counter in
    assets/setup.css), counting only the steps shown."""
    return html.Div(
        [html.Div([html.Span(className="ui-badge setup-step-number"), html.P(title, className="ui-card-title")],
                  className="ui-card-header"),
         *body],
        className="ui-card", **({"id": card_id} if card_id else {}),
    )


def _note(*children):
    """Side note of a step (as on the import page)."""
    return html.Div([html.Span("i", className="ui-note-icon"), html.Div(list(children), className="analysis-note-text")],
                    className="ui-note")


def _step(card, note, step_id=None):
    return html.Div([card, note], className="setup-step setup-step-details", **({"id": step_id} if step_id else {}))


def _connector(cid=None):
    return html.Div(html.Span(), className="setup-connector", style={"display": "flex", "justifyContent": "center"},
                    **({"id": cid} if cid else {}))


def _option(key, label, choices, k, value):
    """One option of outcome k: its name, the choices (pills, as on the import page) and a note on what the data or
    the model allow (outcome_view)."""
    return html.Div(
        [html.P(label, className="ui-subtitle"),
         dcc.RadioItems(id={"type": "aopt", "key": key, "index": k},
                        options=[{"label": lbl, "value": v} for v, lbl in choices.items()],
                        value=value, className="ui-choices"),
         html.Div(id={"type": "aopt_note", "key": key, "index": k}, className="analysis-option-note")],
        id={"type": "aopt_row", "key": key, "index": k},
        className="analysis-option",
    )


def _help(*keys_and_texts):
    """The side note of an options step: for each option an explanation and its note from the data (dynamic)."""
    out = []
    for _key, paragraphs in keys_and_texts:
        out.extend(html.P(par, className="analysis-help") for par in paragraphs)
    return out


# the side notes of the options, from the help pages of netmeta (netmeta, netmetabin, netsplit, netrank)
# the publications cited in the side notes (DOIs checked on PubMed)
REFS = {
    "Rücker 2012": "10.1002/jrsm.1058",
    "Efthimiou et al. 2019": "10.1002/sim.8158",
    "Stijnen et al. 2010": "10.1002/sim.4040",
    "Evrenoglou et al. 2022": "10.1002/sim.9562",
    "König et al. 2013": "10.1002/sim.6001",
    "Rücker and Schwarzer 2015": "10.1186/s12874-015-0060-8",
    "Salanti et al. 2011": "10.1016/j.jclinepi.2010.03.016",
}


def _ref(name):
    """A citation linked to the publication (opens in a new tab)."""
    return html.A(name, href=f"https://doi.org/{REFS[name]}", target="_blank", rel="noopener noreferrer",
                  className="analysis-ref")


HELP = {
    "model": [
        [html.B("Inverse variance"), ": can be used for any type of data (", _ref("Rücker 2012"),
         "), not recommended for networks with rare events."],
        [html.B("Binary outcomes"), ": the Mantel–Haenszel model (", _ref("Efthimiou et al. 2019"),
         ") and the non-central hypergeometric model with the Breslow approximation (", _ref("Stijnen et al. 2010"),
         "), both common-effect only; and logistic regression with penalised likelihood (",
         _ref("Evrenoglou et al. 2022"), "), common or random effects but only available for odds ratios. These "
         "models are more appropriate for networks with rare events."],
    ],
    "effects": [],
    "method_tau": [
        ["The estimator of the between-study variance τ²: DerSimonian–Laird (a method of moments), restricted "
         "maximum likelihood or maximum likelihood."],
    ],
    "random_ci": [
        ["Confidence intervals and tests of the random-effects estimates: quantiles of the standard normal "
         "distribution or of the t distribution."],
    ],
    "split": [
        [html.B("Back-calculation"), " (separate indirect from direct evidence, SIDE) derives the indirect estimate "
         "from the direct evidence proportion (", _ref("König et al. 2013"), "). ", html.B("SIDDE"),
         " (separate indirect from direct design evidence; ", _ref("Efthimiou et al. 2019"), ") fits the model "
         "again without each design (takes a lot of time); it is the only method for the Mantel–Haenszel and non-central hypergeometric "
         "models."],
    ],
    "zero": [
        [html.B("Inverse variance"), ": can include studies with zero events only with a continuity correction. "
         "This model is not recommended in the presence of rare events."],
        [html.B("Mantel–Haenszel"), " and the ", html.B("non-central hypergeometric model"), ": no continuity "
         "correction is recommended for studies with zero events in one arm. Studies with zero events in all arms "
         "should be excluded."],
        [html.B("Penalised likelihood"), ": this model can include all studies with zero events in any number of "
         "arms. No continuity correction is recommended."],
    ],
    "rank": [
        [html.B("P-score"), " (", _ref("Rücker and Schwarzer 2015"), "): the mean extent of certainty that a "
         "treatment is better than its competitors (obtained analytically). ",
         html.B("SUCRA"), " (surface under the cumulative ranking curve; ", _ref("Salanti et al. 2011"),
         "): equivalent to P-score (computed using resampling)."],
    ],
}

# what each binary model implies (shown under the model when chosen)
MODEL_FACTS = {
    "MH": "common effect only, split of direct and indirect evidence by SIDDE only",
    "NCH": "common effect only, split of direct and indirect evidence by SIDDE only",
    "LRP": "common effect, or heterogeneity as a multiplicative overdispersion term (not τ²; no prediction "
           "intervals)",
}

FRAMEWORKS = ("frequentist", "bayesian")
DEFAULT_FRAMEWORK = "frequentist"



layout = html.Div(
    [
        # "Go to the results" in the analysis window navigates with this (finalize_analysis, pages/setup.py)
        dcc.Location(id="analysis_page_location", refresh=True),
        dcc.Store(id="analysis_outcome_idx", data=0),   # the outcome shown (Previous / Next)
        html.Div(
            [
                html.Div(
                    [
                        html.Span("Analysis", className="ui-eyebrow"),
                        html.H2("Setup your analysis", className="ui-heading"),
                        html.P("Each step offers the choices your data allow.", className="ui-intro"),
                        # (the choices are kept in the project as they are made: analysis_settings_STORAGE)
                        html.P("Your choices are saved as you make them: you can leave this page and come back. "
                               "The analysis runs when you click \u201cRun analysis\u201d.",
                               className="ui-intro analysis-saved-note"),
                    ],
                    className="ui-hero-text",
                ),
                # the tutorial video of this page (tools/tutorial_videos.py)
                html.Div(tutorial_button("analysis", "analysis"), className="ui-hero-actions"),
            ],
            className="ui-hero ui-hero-compact",
        ),
        tutorial_modal("analysis", "analysis"),
        # "Setup new analysis" (Results, Data import: /setup-analysis?new=1): the options of the last analysis are there
        html.Div(
            _note("New analysis: the options of your last analysis are filled in below. Change the effect measure or "
                  "the analysis of any outcome, skip outcomes or include them again, or choose another ranking, then "
                  "click \u201cRun analysis\u201d."),
            id="analysis_new_note", className="setup-hidden-message", style={"display": "none"}),
        # the outcomes and what their data allow (as the info message of the import page)
        html.Div(id="analysis_outcomes", className="setup-hidden-message analysis-outcomes"),
        # ---------- 1. the framework: frequentist (netmeta) or Bayesian (gemtc): two cards with their description,
        # across the whole width (no side note) ----------
        html.Div(
            _card("Analysis framework", [
                dcc.RadioItems(
                    id="analysis_framework",
                    options=_framework_options(),
                    value=None,   # (none chosen until the user chooses; the one chosen before: analysis_framework_load)
                    className="cinema-choices analysis-choices",
                    inputClassName="cinema-choice-input",
                    labelClassName="cinema-choice",
                ),
                # (outcome 2, 3...: the framework is shown but cannot be changed, framework_locked)
                html.Div(id="analysis_framework_lock", className="analysis-option-note"),
                # Bayesian: not available yet (the steps below hidden: analysis_reveal_view)
                html.Div(
                    _note(html.B("Coming soon: "), "the Bayesian network meta-analysis with the R package gemtc "
                          "(model, priors, MCMC settings and convergence checks) is being built. For now, choose the "
                          "frequentist analysis."),
                    id="analysis_bayes_note", className="analysis-bayes-note", style={"display": "none"}),
            ]),
            className="setup-step setup-step-details analysis-step-wide",
            id="analysis_step_fw", n_clicks=0,   # (a click in the card reveals the steps of the outcomes)
        ),
        _connector("analysis_conn_fw"),
        # ---------- how the analysis is specified: step by step (the cards) or in R code (tools/r_editor.py) ----------
        html.Div([
            html.Div(
                _card("How to specify the analysis", [
                    dcc.RadioItems(id="analysis_input_mode",
                                   options=[{"label": html.Span("Step by step for each outcome",
                                                                className="analysis-mode-title"), "value": "cards"},
                                            {"label": html.Span([
                                                html.Span("Directly through the R code", className="analysis-mode-title"),
                                                html.Span("(not recommended for non experienced R users)",
                                                          className="analysis-mode-sub")]), "value": "r"}],
                                   value="cards", className="ui-choices analysis-mode-choices"),
                    html.Div("Both allow the same analysis options, but for users with experience in R the second option "
                             "is faster.", className="analysis-option-note"),
                ]),
                className="setup-step setup-step-details analysis-step-wide"),
            _connector(),
            # the editor (R code): every outcome
            html.Div(
                _card("The analysis in R code", [
                    # (the code coloured, with line numbers, behind the text box: assets/r_editor.js)
                    html.Div([
                        html.Div(className="analysis-r-gutter", **{"aria-hidden": "true"}),
                        html.Pre(className="analysis-r-hl", **{"aria-hidden": "true"}),
                        dcc.Textarea(id="analysis_r_code", value="", spellCheck=False, className="analysis-r-code"),
                    ], className="analysis-r-editor import-r-editor"),
                    html.Div([
                        html.Button("Apply", id="analysis_r_apply", n_clicks=0, className="ui-button ui-button-accent"),
                        html.Button("Reset to the default analysis", id="analysis_r_reset", n_clicks=0,
                                    className="ui-button-secondary"),
                    ], className="analysis-r-buttons"),
                    html.Div(id="analysis_r_msg", className="analysis-r-msg"),
                    dcc.Store(id="analysis_r_base"),      # (the code applied, and the code of its choices)
                ]),
                id="analysis_r_step", className="setup-step setup-step-details analysis-step-wide",
                style={"display": "none"}),
        ], id="analysis_mode_block", style={"display": "none"}),
        # the cards appear one after the other, as on the import page (analysis_reveal_update / analysis_reveal_view)
        dcc.Store(id="analysis_reveal"),
        dcc.Store(id="analysis_r_applied"),   # (R code applied: the cards drawn again with its choices)
        html.Div([
        # ---------- the steps of each outcome, one outcome at a time (as the outcomes of the import page) ----------
        html.Div(
            [
                html.Button("\u2190 Previous", id="analysis_outcome_prev", n_clicks=0, className="ui-button-secondary"),
                html.Span(id="analysis_outcome_label", className="setup-pager-label analysis-pager-label"),
                html.Button("Next \u2192", id="analysis_outcome_next", n_clicks=0, className="ui-button"),
                # "Skip this outcome": one per outcome, the one of the outcome shown (outcome_panels_render)
                html.Div(id="analysis_skip_slot", className="analysis-skip-slot"),
            ],
            id="analysis_pager",
            className="analysis-pager",
        ),
        _connector("analysis_conn_pager"),
        html.Div(id="analysis_outcome_panels"),
        # the same Previous / Next after the steps of the outcome (no scrolling back up to change outcome)
        html.Div(
            [
                html.Button("\u2190 Previous", id="analysis_outcome_prev2", n_clicks=0, className="ui-button-secondary"),
                html.Span(id="analysis_outcome_label2", className="setup-pager-label analysis-pager-label"),
                html.Button("Next \u2192", id="analysis_outcome_next2", n_clicks=0, className="ui-button"),
                # the options of the outcome shown back to the defaults (options_reset)
                html.Button("Restore default analysis for this outcome", id="analysis_opt_reset", n_clicks=0,
                            className="ui-button-secondary analysis-reset-outcome"),
            ],
            id="analysis_pager2",
            className="analysis-pager",
        ),
        _connector("analysis_conn_pager2"),
        # ---------- ranking (all outcomes; frequentist) ----------
        html.Div(
            [
                _step(_card("Ranking (all outcomes)", [html.Div([
                    html.P("Ranking measure", className="ui-subtitle"),
                    dcc.RadioItems(id="analysis_opt_rank",
                                   options=[{"label": lbl, "value": v} for v, lbl in RANK_METHODS.items()],
                                   value=None, className="ui-choices"),   # (nothing preselected: rank_load)
                    # (until every outcome is specified: analysis_ready)
                    html.Div(id="analysis_rank_note", className="analysis-option-note")],
                    className="analysis-option")]),
                      _note(*_help(("rank", HELP["rank"])))),
                _connector(),
            ],
            id="analysis_frequentist_step", n_clicks=0,   # (a click in the card reveals "Run the analysis")
        ),
        ], id="analysis_cards_wrap"),   # (hidden when the analysis is specified in R code)
        # ---------- running the analysis ----------
        html.Div(
            _card("Run the analysis", [
                html.Div(id="analysis_data_status"),
                # the treatments the zero-event choices leave out, and a network split by them (network_check)
                dcc.Loading(html.Div(id="analysis_network_check"), type="dot", color="#1f8a8a"),
                dcc.Store(id="analysis_check_STORE"),
                html.Div(id="analysis_framework_note"),   # (the Bayesian analysis: not available yet)
                html.Div([
                    html.Button("Run analysis", id="run_default_analysis", n_clicks=0,
                                className="ui-button ui-button-accent setup-run-button"),
                ], className="analysis-run-row"),
            ]),
            className="setup-step setup-step-details analysis-step-wide analysis-step-run",
            id="analysis_step_run",
        ),
    ],
    className="nma-modern setup-page analysis-page",
)

def framework_of(settings):
    """The framework chosen (analysis_settings_STORAGE), else the default (frequentist)."""
    fw = (settings or {}).get("framework")
    return fw if fw in FRAMEWORKS else DEFAULT_FRAMEWORK


@callback(
    Output("analysis_framework", "value"),
    Input("analysis_page_location", "pathname"),
    State("analysis_settings_STORAGE", "data"),
)
def analysis_framework_load(_path, settings):
    """The choice made before (kept with the project); none when not chosen yet."""
    fw = (settings or {}).get("framework")
    return fw if fw in FRAMEWORKS else None


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input("analysis_framework", "value"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def analysis_framework_save(framework, settings):
    if framework not in FRAMEWORKS or (settings or {}).get("framework") == framework:
        raise PreventUpdate
    return _set(settings, framework=framework)


def _data_fingerprint(net_data):
    """A short key of the imported data (the outcomes seen are kept for these data only)."""
    import hashlib
    nd = net_data if isinstance(net_data, dict) else {}
    return hashlib.md5(str(nd.get("prepared") or nd.get("full_data") or nd.get("data") or "").encode("utf-8")
                       ).hexdigest()[:12]


def _seen(settings, net_data):
    """The outcomes whose analysis was specified (their steps shown), for these data."""
    seen = (settings or {}).get("seen_outcomes") or {}
    return set(seen.get("outcomes") or []) if seen.get("data") == _data_fingerprint(net_data) else set()


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input("analysis_reveal", "data"),
    Input({"type": "aopt_mode", "index": ALL}, "value"),
    State({"type": "aopt_mode", "index": ALL}, "id"),
    State("analysis_framework", "value"),
    State("analysis_settings_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def outcome_seen(reveal, mode_values, mode_ids, framework, settings, net_data):
    """The outcomes whose steps were all done are counted as specified (analysis_settings_STORAGE["seen_outcomes"],
    for these data): their steps are shown at once when the page is opened again."""
    if not net_data or not isinstance(reveal, dict):
        raise PreventUpdate
    if not reveal.get("fw"):
        raise PreventUpdate
    seen = _seen(settings, net_data)
    modes = {str(i["index"]): v for i, v in zip(mode_ids or [], mode_values or []) if v}
    shown = {int(k) for k in (reveal.get("o") or {})}
    done = {k for k in shown if _complete(reveal, k, set(), framework, modes)}
    new = (seen - shown) | done
    if new == seen:
        raise PreventUpdate
    return _set(settings, seen_outcomes={"data": _data_fingerprint(net_data), "outcomes": sorted(new)})


@callback(
    Output("run_default_analysis", "disabled"),
    Output("analysis_data_status", "children"),
    Output("analysis_framework_note", "children"),
    Output("analysis_opt_rank", "options"),
    Output("analysis_rank_note", "children"),
    Input("analysis_page_location", "pathname"),
    Input("analysis_framework", "value"),
    Input("analysis_settings_STORAGE", "data"),
    Input({"type": "aopt_panel", "index": ALL}, "id"),
    Input("analysis_reveal", "data"),
    Input({"type": "aopt_mode", "index": ALL}, "value"),
    Input({"type": "aopt_skip", "index": ALL}, "value"),
    State({"type": "aopt_mode", "index": ALL}, "id"),
    State({"type": "aopt_skip", "index": ALL}, "id"),
    Input("analysis_check_STORE", "data"),   # (a network split by the zero-event choices, none chosen)
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    Input("analysis_r_code", "value"),     # (R code: changes not applied yet)
    Input("analysis_r_base", "data"),
    Input("analysis_input_mode", "value"),
)
def analysis_ready(_path, framework, settings, panel_ids, reveal, mode_values, skip_values, mode_ids, skip_ids,
                   check, net_data, names, r_code=None, r_base=None, input_mode=None):
    from tools.analysis_data import all_names
    names = all_names(net_data, names)
    """The analysis needs an imported dataset (Setup, "Submit and setup analysis") and the analysis of every outcome
    specified (each outcome's steps shown, Previous / Next) before the ranking can be chosen and the analysis run; the
    Bayesian analysis is not available yet."""
    note = (html.Span("The Bayesian analysis with gemtc is being built: its options (model, priors, MCMC settings) "
                      "will be set here. For now, choose the frequentist analysis.", className="analysis-missing")
            if framework == "bayesian" else None)
    rank_opts = lambda off: [{"label": lbl, "value": v, "disabled": off} for v, lbl in RANK_METHODS.items()]
    if not net_data:
        return (True, html.Span(["No imported dataset yet. Go to ", html.A("Setup", href="/setup"),
                                 " and import your dataset first."], className="analysis-missing"), note,
                rank_opts(True), None)
    n = len(panel_ids or [])
    skip = ({int(i["index"]) for i, v in zip(skip_ids or [], skip_values or []) if "skip" in (v or [])}
            if skip_ids else set((settings or {}).get("skip") or []))
    if input_mode == "r" and framework != "bayesian" and (r_code or "") != ((r_base or {}).get("code") or ""):
        return (True, html.Span("Apply the R code first (\u201cApply\u201d, under the code).",
                                className="analysis-missing"), note, rank_opts(True), None)
    if n and all(k in skip for k in range(n)):
        return (True, html.Span("Every outcome is skipped: include at least one to run the analysis.",
                                className="analysis-missing"), note, rank_opts(True), None)
    # (as the cards shown: analysis_reveal_view; the page opened again: the outcomes specified before)
    modes = {str(i["index"]): v for i, v in zip(mode_ids or [], mode_values or []) if v}
    if isinstance(reveal, dict) and reveal.get("o"):
        todo = [k for k in range(n) if not (reveal.get("fw") and _complete(reveal, k, skip, framework, modes))]
    else:
        todo = [k for k in range(n) if k not in skip and k not in _seen(settings, net_data)]
    if todo:
        left = ", ".join(_name(names, k) for k in todo)
        msg = (f"Specify the analysis of every outcome first: {len(todo)} outcome{'s' if len(todo) > 1 else ''} "
               f"still to specify ({left}; use Next).")
        return (True, html.Span(msg, className="analysis-missing"), note, rank_opts(True),
                "Chosen once the analysis of every outcome is specified.")
    blocked = [int(k) for k in ((check or {}).get("blocked") or []) if int(k) < n and int(k) not in skip]
    if blocked and framework != "bayesian":
        left = ", ".join(_name(names, k) for k in blocked)
        return (True, html.Span(f"Choose the network to analyse for {left} (above).", className="analysis-missing"),
                note, rank_opts(False), None)
    return framework == "bayesian", None, note, rank_opts(False), None


# ---------- the steps of each outcome ----------

def _net(net_data):
    """The data to read the outcomes from (converted, or prepared when not converted yet)."""
    from tools.analysis_data import info_df
    return info_df(net_data)


def _n_outcomes(df, names):
    return len(names or []) or sum(1 for c in df.columns if str(c).startswith("effect_size"))


def _name(names, k):
    return names[k] if names and k < len(names) and names[k] else f"Outcome {k + 1}"


def _info(net_data, df, names, k, measure=None):
    """Outcome k and what its data allow, with the measure chosen for it."""
    from tools.analysis_data import convertible
    return outcome_info(df, k, _name(names, k), measure, True if convertible(net_data) else None)


def _outcome_infos(net_data, names, measures=None):
    """All the outcomes (with the measures chosen: one per outcome)."""
    df = _net(net_data) if net_data else None
    if df is None:
        return []
    measures = list(measures or [])
    return [_info(net_data, df, names, k, measures[k] if k < len(measures) else None)
            for k in range(_n_outcomes(df, names))]


def _measure_step(net_data, df, names, k, chosen):
    """Effect measure of outcome k (required): the measures its data allow (data per arm: converted to it; effect
    estimates: the measure of the estimates); chosen: the measure chosen (or the only one possible), else None."""
    from tools.analysis_data import measure_choices, MEASURE_NAMES, convertible, estimates
    choices = measure_choices(net_data, df, k)
    fixed_note = None if len(choices) > 1 or convertible(net_data) or estimates(net_data) else (
        "The measure of the stored data (demo project, or a project saved with an earlier version: import the data "
        "again to choose it).")
    return html.Div(
        _card(["Effect measure", html.Span(" *", className="ui-required", title="Required")], [
            dcc.RadioItems(id={"type": "analysis_measure", "index": k},
                           options=[{"label": MEASURE_NAMES.get(m, m), "value": m, "disabled": len(choices) < 2}
                                    for m in choices],
                           value=chosen, className="ui-choices"),
            html.Div(fixed_note, id={"type": "analysis_measure_note", "index": k}, className="analysis-option-note"),
            html.P([html.Span("*", className="ui-required"), " required"], className="setup-required-legend"),
        ]),
        className="setup-step setup-step-details analysis-step-wide analysis-step-run",
    )


N_STEPS = 6   # the steps of an outcome: effect measure, analysis options (default / specify), synthesis model,
#               zero event studies (binary outcomes; hidden for the others), random effects model, inconsistency
DONE = N_STEPS + 1   # (analysis_reveal "o": the number of steps shown; DONE: the last one done too)


MODES = {"default": "Use default analysis", "custom": "Specify analysis"}


def _mode_step(k, mode):
    """Analysis options of outcome k (frequentist): the default analysis (the outcome specified, the page moved to the
    outcome bar below) or the options specified in the cards that follow."""
    return html.Div(
        _card("Analysis options", [
            dcc.RadioItems(id={"type": "aopt_mode", "index": k},
                           options=[{"label": lbl, "value": v} for v, lbl in MODES.items()],
                           value=mode if mode in MODES else None, className="ui-choices"),
            html.Div("Default analysis: inverse variance model, random effects (REML estimator for heterogeneity), "
                     "normal-distribution confidence intervals, back-calculation (SIDE) to split direct and indirect evidence; "
                     "binary outcomes: a continuity correction of 0.5 for studies with zero events, studies without "
                     "events in any arm excluded.",
                     className="analysis-default-hint"),
        ]),
        className="setup-step setup-step-details analysis-step-wide analysis-step-run",
    )


def _applied_note(notes=None):
    """The R code of the outcome applied (with the notes of the reading, if any)."""
    return html.Div([html.Span("i", className="ui-note-icon"),
                     html.Div([html.B("Applied: "), "the analysis of this outcome is the one written in the code.",
                               html.Ul([html.Li(x) for x in notes]) if notes else None], className="sidde-text")],
                    className="ui-note")


def _reveal_block(k, step, children):
    """A step of outcome k (with the line to the next): shown once the step before it is done (a click in it)."""
    return html.Div(children, id={"type": "astep", "index": k, "step": step}, n_clicks=0, style={"display": "none"})


def _skip_choice(k, skipped):
    """"Skip this outcome" of outcome k (in the top outcome bar, shown with its outcome)."""
    return html.Div(
        [
            dcc.Checklist(id={"type": "aopt_skip", "index": k},
                          options=[{"label": "Skip this outcome (it will not be analysed)", "value": "skip"}],
                          value=["skip"] if skipped else [], className="ui-choices ui-choices-skip"),
        ],
        id={"type": "aopt_skiprow", "index": k}, className="analysis-outcome-actions",
        style={} if k == 0 else {"display": "none"})


def _only_model(info):
    """The model when the data allow only one (inverse variance): selected also with "Specify your analysis"."""
    return info["models"][0] if len(info["models"]) == 1 else None


def _specify_values(settings, k, info):
    """The choices of outcome k while its analysis is being specified (nothing preselected): those made, the model when
    the data allow only one."""
    mine = ((((settings or {}).get("frequentist") or {}).get("outcomes") or {}).get(str(int(k))) or {})
    out = {key: mine.get(key) if mine.get(key) in CHOICES[key] else None for key in OUTCOME_KEYS}
    out["model"] = out["model"] or _only_model(info)
    return out


def _limit_option(settings, k):
    """SIDDE: the minutes after which the user is asked whether to wait longer (tools/sidde_jobs.py); shown with SIDDE
    only (limit_shown)."""
    from tools.sidde_jobs import LIMITS, DEFAULT_LIMIT, HARD_LIMIT
    v = ((settings or {}).get("sidde_limit") or {}).get(str(k))
    return html.Div(
        [html.P("Time limit", className="ui-subtitle"),
         dcc.RadioItems(id={"type": "aopt_limit", "index": k},
                        options=[{"label": f"{m} minutes", "value": m} for m in LIMITS],
                        value=v if v in LIMITS else DEFAULT_LIMIT, className="ui-choices"),
         html.Div("SIDDE runs in the background: the other results are shown at once, and the split of direct and "
                  "indirect evidence when SIDDE has finished. If it is still running after this time, you are asked whether to wait longer "
                  f"(up to {HARD_LIMIT} minutes), use back-calculation (SIDE) or not split direct and indirect evidence.",
                  className="analysis-option-note")],
        id={"type": "aopt_limit_row", "index": k}, className="analysis-option", style={"display": "none"})


def _zero_step(k, o, info):
    """Zero event studies (binary outcomes; for the others the step is there but hidden, without choices, so that
    it is done at once): studies without events in any arm, and the continuity correction ("Other": a value)."""
    other = o.get("zero_incr_value") or ""
    return html.Div(
        [_step(_card("Zero event studies", [
            _option("zero_studies", "Studies without events in any arm", ZERO_STUDIES, k, o.get("zero_studies")),
            html.Div(
                [html.P("Continuity correction for studies with zero events in one arm", className="ui-subtitle"),
                 dcc.RadioItems(id={"type": "aopt", "key": "zero_incr", "index": k},
                                options=[{"label": lbl, "value": v} for v, lbl in ZERO_INCR.items()],
                                value=o.get("zero_incr"), className="ui-choices"),
                 html.Div([dcc.Input(id={"type": "aopt_incr", "index": k}, type="text", inputMode="decimal",
                                     value=other, placeholder="e.g. 0.1", debounce=True,
                                     className="analysis-incr-input"),
                           html.Span(id={"type": "aopt_incr_msg", "index": k}, className="analysis-option-note")],
                          id={"type": "aopt_incr_row", "index": k}, className="analysis-incr-row",
                          style={} if o.get("zero_incr") == "other" else {"display": "none"}),
                 html.Div(id={"type": "aopt_note", "key": "zero_incr", "index": k}, className="analysis-option-note")],
                id={"type": "aopt_row", "key": "zero_incr", "index": k}, className="analysis-option"),
        ]), _note(*_help(("zero", HELP["zero"])))),
         _connector()],
        style={} if info["binary"] else {"display": "none"})


def _outcome_panel(net_data, df, names, settings, k, measure):
    """The steps of outcome k: effect measure (both frameworks), then synthesis model, random effects model and
    inconsistency (frequentist)."""
    from tools.analysis_data import explicit_measure
    info = _info(net_data, df, names, k, measure)
    explicit = explicit_measure(settings, net_data, df, k)
    o = outcome_options(settings, k, info)
    # "Specify your analysis" not finished: only the choices made
    if (((settings or {}).get("mode") or {}).get(str(k)) == "custom" and k not in _seen(settings, net_data)):
        o = dict(o, **_specify_values(settings, k, info))
    models = {m: MODELS[m] for m in MODELS_BY_TYPE[info["type"]]}
    model_help = HELP["model"] if info["type"] == "binary" else HELP["model"][:1]
    skipped = k in set((settings or {}).get("skip") or [])
    return html.Div(
        [
            # skip this outcome: not analysed (its steps hidden; outcome_skip)
            html.Div(
                [html.Div("This outcome is skipped: it will not be analysed, and Results, CINeMA and NMA-KIT will show the "
                          "other outcomes only. Untick to include it again.",
                          id={"type": "aopt_skipnote", "index": k}, className="analysis-option-note",
                          style={} if skipped else {"display": "none"})],
                className="analysis-skip-row"),
            html.Div([
            _reveal_block(k, 0, [_measure_step(net_data, df, names, k, explicit), _connector()]),
            html.Div(
                [
                    _reveal_block(k, 1, [_mode_step(k, ((settings or {}).get("mode") or {}).get(str(k))),
                                         _connector()]),
                    _reveal_block(k, 2, [
                        _step(_card("Synthesis model", [_option("model", "Model", models, k, o["model"]),
                                                        _option("effects", "Modeling assumption", EFFECTS, k,
                                                                o["effects"])]),
                              _note(*_help(("model", model_help)))),
                        _connector()]),
                    _reveal_block(k, 3, [_zero_step(k, o, info)]),
                    _reveal_block(k, 4, [
                        _step(_card("Random effects model",
                                    [_option("method_tau", "Heterogeneity estimator", TAU_METHODS, k,
                                             o["method_tau"]),
                                     _option("random_ci", "Confidence intervals", RANDOM_CI, k, o["random_ci"])]),
                              _note(*_help(("method_tau", HELP["method_tau"]), ("random_ci", HELP["random_ci"])))),
                        _connector()]),
                    _reveal_block(k, 5, [
                        _step(_card("Inconsistency", [_option("split", "Method to split direct and indirect evidence", SPLIT_METHODS, k,
                                                              o["split"]),
                                                      _limit_option(settings, k)]),
                              _note(*_help(("split", HELP["split"])))),
                        _connector()]),
                ],
                id={"type": "aopt_freq", "index": k},
            ),
            ], id={"type": "aopt_steps", "index": k}, style={"display": "none"} if skipped else {}),
        ],
        id={"type": "aopt_panel", "index": k},
        style={"display": "block" if k == 0 else "none"},
    )


@callback(
    Output("analysis_outcome_panels", "children"),
    Output("analysis_reveal", "data"),
    Output("analysis_outcome_idx", "data"),
    Output("analysis_skip_slot", "children"),
    Input("analysis_page_location", "pathname"),
    Input("analysis_r_applied", "data"),   # (the R code applied: the cards with its choices)
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    State("analysis_page_location", "search"),
    State("analysis_outcome_idx", "data"),
)
def outcome_panels_render(_path, _applied, net_data, names, settings, search=None, idx=None):
    """One panel of steps per outcome (all the outcomes, also those skipped), the first one shown; the pager only
    with several outcomes."""
    from tools.analysis_data import chosen_measures, all_names
    names = all_names(net_data, names)
    df = _net(net_data) if net_data else None
    if df is None:
        return html.P("Import a dataset first (Setup).", className="analysis-missing"), None, 0, None
    n = _n_outcomes(df, names)
    measures = chosen_measures(settings, net_data, df, n)
    panels = [_outcome_panel(net_data, df, names, settings, k, measures[k]) for k in range(n)]
    # what is shown at first: everything for the outcomes already specified (or skipped), else the framework only
    seen = _seen(settings, net_data)
    skip = set((settings or {}).get("skip") or [])
    modes = (settings or {}).get("mode") or {}
    # "Setup new analysis" (?new=1, after an analysis of these data): the choices of that analysis count as specified,
    # also when the key of the data (seen_outcomes) no longer matches (outcome_seen then stores it again)
    if "new=1" in (search or "") and (settings or {}).get("used") and ctx.triggered_id != "analysis_r_applied":
        seen |= {k for k in range(n) if modes.get(str(k)) in MODES or k in skip}
    bayes = (settings or {}).get("framework") == "bayesian"
    from tools.analysis_data import explicit_measure
    measured = {k for k in range(n) if explicit_measure(settings, net_data, df, k)}
    done = {k for k in seen & measured if bayes or modes.get(str(k)) in MODES} | skip
    # (the framework already chosen, e.g. a new import of the data after the analysis was set up: the steps of the
    # outcomes open at once, as after choosing it)
    fw_chosen = (settings or {}).get("framework") in FRAMEWORKS
    reveal = {"fw": bool(seen) or fw_chosen, "rank": bool(seen),
              "o": {str(k): (DONE if k in done else 0 if k not in measured and k not in seen
                             else 1 if k not in measured else 3 if modes.get(str(k)) == "custom"
                             else 2 if k in seen else 0) for k in range(n)}}
    if reveal["fw"] and reveal["o"].get("0", 0) < 1:
        reveal["o"]["0"] = 1
    skip = set((settings or {}).get("skip") or [])
    shown = int(idx or 0) if ctx.triggered_id == "analysis_r_applied" and int(idx or 0) < n else 0
    if shown:   # (the outcome whose R code was applied stays shown)
        panels[0].style, panels[shown].style = {"display": "none"}, {"display": "block"}
    return panels, reveal, shown, [_skip_choice(k, k in skip) for k in range(n)]


@callback(
    Output("analysis_outcome_idx", "data", allow_duplicate=True),
    Output({"type": "aopt_panel", "index": ALL}, "style"),
    Output("analysis_outcome_label", "children"),
    Output("analysis_outcome_prev", "disabled"),
    Output("analysis_outcome_next", "disabled"),
    Output("analysis_outcome_label2", "children"),
    Output("analysis_outcome_prev2", "disabled"),
    Output("analysis_outcome_next2", "disabled"),
    Output({"type": "aopt_skiprow", "index": ALL}, "style"),
    Input("analysis_outcome_prev", "n_clicks"),
    Input("analysis_outcome_next", "n_clicks"),
    Input("analysis_outcome_prev2", "n_clicks"),
    Input("analysis_outcome_next2", "n_clicks"),
    Input("analysis_outcome_panels", "children"),
    State("analysis_outcome_idx", "data"),
    State({"type": "aopt_panel", "index": ALL}, "id"),
    State("outcome_names_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
)
def outcome_pager(_prev, _next, _prev2, _next2, _panels, idx, ids, names, net_data=None):
    """Previous / Next: the panel of one outcome at a time (as the outcomes of the import page)."""
    from tools.analysis_data import all_names
    names = all_names(net_data, names)
    n = len(ids or [])
    if not n:
        raise PreventUpdate
    idx = int(idx or 0)
    if ctx.triggered_id in ("analysis_outcome_prev", "analysis_outcome_prev2"):
        idx -= 1
    elif ctx.triggered_id in ("analysis_outcome_next", "analysis_outcome_next2"):
        idx += 1
    elif ctx.triggered_id == "analysis_outcome_panels":
        idx = int(idx or 0)   # (drawn: the outcome set with them, outcome_panels_render; 0 when the page is opened)
    idx = max(0, min(n - 1, idx))
    from tools.functions_project_setup import outcome_panel_label
    label = outcome_panel_label(_name(names, idx), idx, n)
    return (idx, [{"display": "block" if i == idx else "none"} for i in range(n)],
            label, idx == 0, idx == n - 1, label, idx == 0, idx == n - 1,
            [{} if i == idx else {"display": "none"} for i in range(n)])


# Previous / Next (top or bottom): the page scrolls to the top of the outcome's steps (the pager above its effect
# measure)
clientside_callback(
    """
    function(p1, n1, p2, n2) {
        if (!(p1 || n1 || p2 || n2)) { return window.dash_clientside.no_update; }
        setTimeout(function () {
            var el = document.getElementById('analysis_pager');
            if (el) { el.scrollIntoView({behavior: 'smooth', block: 'start'}); }
        }, 60);
        return window.dash_clientside.no_update;
    }
    """,
    Output("analysis_pager", "title"),
    Input("analysis_outcome_prev", "n_clicks"),
    Input("analysis_outcome_next", "n_clicks"),
    Input("analysis_outcome_prev2", "n_clicks"),
    Input("analysis_outcome_next2", "n_clicks"),
    prevent_initial_call=True,
)


# "Use default analysis": the page moves to the outcome bar below the steps (Next outcome), once it is shown
clientside_callback(
    """
    function(values) {
        var trig = (window.dash_clientside.callback_context.triggered || [])[0];
        if (!trig || trig.value !== 'default') { return window.dash_clientside.no_update; }
        var tries = 0;
        var go = function () {
            var el = document.getElementById('analysis_pager2');
            if (el && el.offsetParent) { el.scrollIntoView({behavior: 'smooth', block: 'center'}); }
            else if (tries++ < 40) { setTimeout(go, 100); }
        };
        setTimeout(go, 150);
        return window.dash_clientside.no_update;
    }
    """,
    Output("analysis_pager2", "title"),
    Input({"type": "aopt_mode", "index": ALL}, "value"),
    prevent_initial_call=True,
)


@callback(
    Output("analysis_new_note", "style"),
    Input("analysis_page_location", "search"),
)
def new_analysis_note(search):
    """The note of "Setup new analysis" (the page opened with ?new=1)."""
    return {} if "new=1" in (search or "") else {"display": "none"}


@callback(
    Output("analysis_framework", "options"),
    Output("analysis_framework_lock", "children"),
    Input("analysis_outcome_idx", "data"),
    State("analysis_framework", "value"),
)
def framework_locked(idx, framework):
    """The framework applies to all outcomes: it can be changed only with the first outcome shown."""
    locked = int(idx or 0) > 0
    name = "Bayesian" if framework == "bayesian" else "Frequentist"
    return (_framework_options(locked),
            f"The framework chosen ({name}) applies to all outcomes: go back to the first outcome to change it."
            if locked else None)


@callback(
    Output({"type": "aopt_steps", "index": MATCH}, "style"),
    Output({"type": "aopt_skipnote", "index": MATCH}, "style"),
    Input({"type": "aopt_skip", "index": MATCH}, "value"),
)
def outcome_skip(value):
    """A skipped outcome: its steps hidden, a note instead."""
    skipped = "skip" in (value or [])
    return ({"display": "none"}, {}) if skipped else ({}, {"display": "none"})


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input({"type": "aopt_skip", "index": ALL}, "value"),
    State({"type": "aopt_skip", "index": ALL}, "id"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def skip_save(values, ids, settings):
    """The outcomes skipped (analysis_settings_STORAGE["skip"]: their positions among all the outcomes)."""
    skip = sorted(int(i["index"]) for i, v in zip(ids or [], values or []) if "skip" in (v or []))
    if sorted((settings or {}).get("skip") or []) == skip:
        raise PreventUpdate
    return _set(settings, skip=skip)


@callback(
    [Output({"type": "aopt", "key": key, "index": MATCH}, "value", allow_duplicate=True) for key in OUTCOME_KEYS],
    Output({"type": "aopt_skip", "index": MATCH}, "value", allow_duplicate=True),
    Input({"type": "aopt_mode", "index": MATCH}, "value"),
    State({"type": "analysis_measure", "index": MATCH}, "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def use_default_analysis(mode, measure, net_data, names, settings=None):
    """"Use default analysis": the default options for the outcome (inverse variance, random effects, REML, normal
    intervals, back-calculation), not skipped; the outcome is counted as specified (analysis_reveal_update).
    "Specify your analysis": nothing preselected in the cards that follow (but the model when the data allow only
    one); each card is done once its choices are made."""
    if mode == "default":
        return [DEFAULTS[key] for key in OUTCOME_KEYS] + [[]]
    if mode != "custom":
        raise PreventUpdate
    from tools.analysis_data import all_names
    first = ctx.outputs_list[0]
    k = (first[0] if isinstance(first, list) else first)["id"]["index"]
    if (((settings or {}).get("mode") or {}).get(str(k))) == "custom":
        # (already "Specify analysis": the cards drawn again, e.g. after the R code was applied; its choices kept)
        raise PreventUpdate
    df = _net(net_data)
    if df is None:
        raise PreventUpdate
    model = _only_model(_info(net_data, df, all_names(net_data, names), k, measure))
    return [model if key == "model" else None for key in OUTCOME_KEYS] + [no_update]


def _why_not(o, key):
    """Why the heterogeneity estimator / the intervals are not used by the options o of an outcome."""
    if o["model"] in ("MH", "NCH"):
        return f"{MODELS[o['model']]} fits a common-effect model"
    if o["model"] == "LRP":
        return ("penalised likelihood models heterogeneity as a multiplicative overdispersion term, not as τ²"
                if key == "method_tau" else "penalised likelihood gives its own intervals")
    return ("τ² is estimated only for random effects" if key == "method_tau" else
            "the choice concerns the intervals of random-effects estimates")


@callback(
    [Output({"type": "aopt", "key": key, "index": MATCH}, "options") for key in OUTCOME_KEYS],
    [Output({"type": "aopt_note", "key": key, "index": MATCH}, "children") for key in OUTCOME_KEYS],
    [Output({"type": "aopt_row", "key": key, "index": MATCH}, "className") for key in OUTCOME_KEYS],
    [Input({"type": "aopt", "key": key, "index": MATCH}, "value") for key in OUTCOME_KEYS],
    Input({"type": "analysis_measure", "index": MATCH}, "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
)
def outcome_view(*args):
    """What the data and the model of the outcome allow: the choices that do not apply are disabled (models the data do
    not allow; random effects with a common-effect model; the heterogeneity estimator and the intervals when the model
    or the assumption do not use them; back-calculation with Mantel-Haenszel / NCH), with a note why."""
    *values, measure, net_data, names = args
    from tools.analysis_data import all_names
    names = all_names(net_data, names)
    first = ctx.outputs_list[0]
    k = (first[0] if isinstance(first, list) else first)["id"]["index"]
    df = _net(net_data)
    if df is None:
        raise PreventUpdate
    info = _info(net_data, df, names, k, measure)
    chosen = dict(DEFAULTS, **{key: v for key, v in zip(OUTCOME_KEYS, values) if v})
    o, _ = resolve(chosen, info)
    m = o["model"]
    notes = {key: None for key in OUTCOME_KEYS}
    off = set()   # options not used at all (their choices disabled)

    # the model: the models of its type of data; the binary models need odds ratios with the arm-level data
    allowed = set(info["models"])
    model_choices = MODELS_BY_TYPE[info["type"]]
    model_options = [{"label": MODELS[mm], "value": mm, "disabled": mm not in allowed} for mm in model_choices]
    if info["type"] != "binary":
        pass   # (inverse variance, the only model offered: no note)
    elif chosen["model"] != m:
        notes["model"] = (f"{MODELS[chosen['model']]} is not available: it needs odds ratios with the events and "
                          "participants of each arm. Inverse variance is used.")
    elif m != "Inverse":
        notes["model"] = f"{MODELS[m]}: {MODEL_FACTS[m]}."
    elif allowed == {"Inverse"}:
        notes["model"] = ("The other models need odds ratios with the events and participants of each arm ("
                          + (f"this outcome uses {info['sm']})." if info["arms"] else "this outcome has effect "
                             "estimates only)."))

    # the assumption: random effects not available with a common-effect model
    common_only = m in ("MH", "NCH")
    effects_options = [{"label": lbl, "value": v, "disabled": common_only and v == "random"}
                       for v, lbl in EFFECTS.items()]
    if common_only:
        notes["effects"] = f"Random effects are not available: {MODELS[m]} fits a common-effect model only."

    # heterogeneity estimator and intervals: inverse variance with random effects only
    for key in ("method_tau", "random_ci"):
        if not o[key]:
            off.add(key)
            notes[key] = f"Not used: {_why_not(o, key)}."
    tau_options = [{"label": lbl, "value": v, "disabled": "method_tau" in off} for v, lbl in TAU_METHODS.items()]
    ci_options = [{"label": lbl, "value": v, "disabled": "random_ci" in off} for v, lbl in RANDOM_CI.items()]

    # node-splitting: SIDDE only with Mantel-Haenszel / NCH, back-calculation only with penalised likelihood; SIDDE
    # runs in its own process (tools/sidde_jobs.py)
    split_options = [{"label": lbl, "value": v,
                      "disabled": (common_only and v == "Back-calculation") or (m == "LRP" and v == "SIDDE")}
                     for v, lbl in SPLIT_METHODS.items()]
    if common_only:
        notes["split"] = f"{MODELS[m]} allows the split of direct and indirect evidence by SIDDE only."
    elif m == "LRP":
        notes["split"] = "Penalised likelihood allows the split of direct and indirect evidence by back-calculation only."

    # zero events (binary outcomes): studies without events, inverse variance with odds / risk ratios only; the
    # correction, every model but penalised likelihood (resolve)
    for key in ("zero_studies", "zero_incr"):
        if info["binary"] and not o[key]:
            off.add(key)
    if "zero_studies" in off:
        notes["zero_studies"] = (
            f"Not used: studies without events add no information to the {MODELS[m]} model." if m != "Inverse" else
            "Not used for the risk difference: these studies are included whenever a correction is used.")
    if "zero_incr" in off:
        notes["zero_incr"] = "Not used: no continuity correction is recommended for penalised likelihood."
    elif info["binary"] and m in ("MH", "NCH"):
        notes["zero_incr"] = (f"{MODELS[m]}: netmeta's default is no correction (an arm without events in every "
                              "study of its design is then left out).")
    zero_studies_options = [{"label": lbl, "value": v, "disabled": "zero_studies" in off or not info["binary"]}
                            for v, lbl in ZERO_STUDIES.items()]
    # inverse variance: no correction is not available (an arm without events has no estimate without one: netmeta
    # leaves the study out, or fails for the risk difference)
    iv = m == "Inverse" and info["binary"]
    zero_incr_options = [{"label": lbl, "value": v,
                          "disabled": "zero_incr" in off or not info["binary"] or (iv and v == "0")}
                         for v, lbl in ZERO_INCR.items()]
    if iv:
        notes["zero_incr"] = ("Inverse variance: an arm without events needs a continuity correction (without it, "
                              "the study would be left out).")

    options = {"model": model_options, "effects": effects_options, "method_tau": tau_options,
               "random_ci": ci_options, "split": split_options, "zero_studies": zero_studies_options,
               "zero_incr": zero_incr_options}
    classes = ["analysis-option is-not-used" if key in off else "analysis-option" for key in OUTCOME_KEYS]
    return ([options[key] for key in OUTCOME_KEYS]
            + [notes[key] for key in OUTCOME_KEYS] + classes)


@callback(
    Output({"type": "aopt", "key": "effects", "index": MATCH}, "value", allow_duplicate=True),
    Output({"type": "aopt", "key": "split", "index": MATCH}, "value", allow_duplicate=True),
    Output({"type": "aopt", "key": "zero_studies", "index": MATCH}, "value", allow_duplicate=True),
    Output({"type": "aopt", "key": "zero_incr", "index": MATCH}, "value", allow_duplicate=True),
    Input({"type": "aopt", "key": "model", "index": MATCH}, "value"),
    State({"type": "analysis_measure", "index": MATCH}, "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State({"type": "aopt", "key": "zero_incr", "index": MATCH}, "value"),
    prevent_initial_call=True,
)
def common_model_choices(model, measure, net_data, names, incr=None):
    """The choices a binary model implies, selected (the other choices are disabled then, or not recommended):
    Mantel-Haenszel / NCH: "Common effect", SIDDE, studies without events excluded and no continuity correction;
    penalised likelihood: back-calculation, studies without events included (they can still be excluded), no
    continuity correction."""
    from tools.analysis_data import all_names
    names = all_names(net_data, names)
    first = ctx.outputs_list[0]
    k = (first[0] if isinstance(first, list) else first)["id"]["index"]
    df = _net(net_data)
    if df is None:
        raise PreventUpdate
    o, _ = resolve(dict(DEFAULTS, model=model or "Inverse"), _info(net_data, df, names, k, measure))
    if o["model"] in ("MH", "NCH"):
        return "common", "SIDDE", "exclude", "0"
    if o["model"] == "LRP":
        return no_update, "Back-calculation", "include", "0"
    # inverse variance (back from the other models): "No correction" is not available, 0.5
    if o["model"] == "Inverse" and o.get("zero_incr") is not None and incr == "0":
        return no_update, no_update, no_update, o["zero_incr"]
    raise PreventUpdate


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input({"type": "aopt", "key": ALL, "index": ALL}, "value"),
    Input("analysis_opt_rank", "value"),
    Input({"type": "aopt_incr", "index": ALL}, "value"),
    Input({"type": "aopt_subnet", "index": ALL}, "value"),   # (a split network: the one analysed; network_check)
    State({"type": "aopt", "key": ALL, "index": ALL}, "id"),
    State({"type": "aopt_incr", "index": ALL}, "id"),
    State({"type": "aopt_subnet", "index": ALL}, "id"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def options_save(values, rank, incr_values, subnet_values, ids, incr_ids, subnet_ids, settings):
    """The options of each outcome and the ranking (analysis_settings_STORAGE["frequentist"]; the continuity
    correction typed in with "Other": "zero_incr_value")."""
    if ctx.triggered_id == "analysis_opt_rank":
        # (the ranking only: the options of the outcomes are not read again from the cards, which may not show them,
        # e.g. after the R code was applied)
        if rank not in RANK_METHODS or ((settings or {}).get("frequentist") or {}).get("rank") == rank:
            raise PreventUpdate
        p = Patch()
        p["frequentist"] = dict((settings or {}).get("frequentist") or {}, rank=rank)
        return p
    if not ids:
        raise PreventUpdate
    outcomes = {}
    for i, v in zip(ids, values):
        if v:
            outcomes.setdefault(str(i["index"]), {})[i["key"]] = v
    for i, v in zip(incr_ids or [], incr_values or []):
        if incr_value(v):
            outcomes.setdefault(str(i["index"]), {})["zero_incr_value"] = incr_value(v)
    for i, v in zip(subnet_ids or [], subnet_values or []):
        if v:
            outcomes.setdefault(str(i["index"]), {})["subnet"] = v
    chosen = {"rank": rank if rank in RANK_METHODS else None, "outcomes": outcomes}   # (the ranking: once chosen)
    if (settings or {}).get("frequentist") == chosen:
        raise PreventUpdate
    return _set(settings, frequentist=chosen)


@callback(
    Output({"type": "aopt_incr_row", "index": MATCH}, "style"),
    Output({"type": "aopt_incr_msg", "index": MATCH}, "children"),
    Input({"type": "aopt", "key": "zero_incr", "index": MATCH}, "value"),
    Input({"type": "aopt_incr", "index": MATCH}, "value"),
)
def incr_other_shown(choice, value):
    """Zero events, "Other": the field for the correction, with a message when the value is not a number above 0."""
    if choice != "other":
        return {"display": "none"}, None
    bad = bool(str(value or "").strip()) and not incr_value(value)
    return {}, ("Enter a number above 0, e.g. 0.1." if bad else None)


@callback(
    Output({"type": "aopt_limit_row", "index": MATCH}, "style"),
    Input({"type": "aopt", "key": "split", "index": MATCH}, "value"),
)
def limit_shown(split):
    """The time limit of SIDDE: with SIDDE only."""
    return {} if split == "SIDDE" else {"display": "none"}


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input({"type": "aopt_limit", "index": ALL}, "value"),
    State({"type": "aopt_limit", "index": ALL}, "id"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def limit_save(values, ids, settings):
    """The time limit of SIDDE of each outcome (analysis_settings_STORAGE["sidde_limit"], minutes)."""
    lim = {str(i["index"]): v for i, v in zip(ids or [], values or []) if v}
    if ((settings or {}).get("sidde_limit") or {}) == lim:
        raise PreventUpdate
    return _set(settings, sidde_limit=lim)


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input({"type": "aopt_mode", "index": ALL}, "value"),
    State({"type": "aopt_mode", "index": ALL}, "id"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def mode_save(values, ids, settings):
    """Default analysis or options specified, for each outcome (analysis_settings_STORAGE["mode"])."""
    mode = {str(i["index"]): v for i, v in zip(ids or [], values or []) if v}
    if ((settings or {}).get("mode") or {}) == mode:
        raise PreventUpdate
    return _set(settings, mode=mode)


@callback(
    Output({"type": "aopt", "key": ALL, "index": ALL}, "value", allow_duplicate=True),
    Input("analysis_opt_reset", "n_clicks"),
    State({"type": "aopt", "key": ALL, "index": ALL}, "id"),
    State("analysis_outcome_idx", "data"),
    prevent_initial_call=True,
)
def options_reset(n, ids, idx):
    """The options of the outcome shown back to the defaults (the other outcomes, the effect measure and the ranking
    unchanged)."""
    if not n:
        raise PreventUpdate
    k = int(idx or 0)
    return [DEFAULTS[i["key"]] if int(i["index"]) == k else no_update for i in ids]


@callback(
    Output("analysis_opt_rank", "value", allow_duplicate=True),
    Input("analysis_page_location", "pathname"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
)
def rank_load(_path, settings):
    """The ranking chosen before (nothing preselected otherwise)."""
    rank = ((settings or {}).get("frequentist") or {}).get("rank")
    return rank if rank in RANK_METHODS else None


@callback(
    Output({"type": "aopt_freq", "index": ALL}, "style"),
    Input("analysis_framework", "value"),
    Input("analysis_outcome_panels", "children"),
    State({"type": "aopt_freq", "index": ALL}, "id"),
)
def frequentist_steps_shown(framework, _panels, ids):
    """The steps of the frequentist analysis (analysis options, model, random effects, inconsistency): hidden for
    Bayesian (the ranking: analysis_reveal_view)."""
    style = {} if framework != "bayesian" else {"display": "none"}
    return [style] * len(ids or [])


def _complete(reveal, k, skip, framework, modes=None):
    """Outcome k specified: skipped, or its last step done (Bayesian: the effect measure; frequentist: also the default
    analysis or the options specified chosen, modes: {outcome index: "default" / "custom"})."""
    if k in skip:
        return True
    if framework != "bayesian" and (modes or {}).get(str(k)) not in MODES:
        return False
    need = 2 if framework == "bayesian" else DONE
    return int(((reveal or {}).get("o") or {}).get(str(k), 0)) >= need


@callback(
    Output("analysis_reveal", "data", allow_duplicate=True),
    Input("analysis_step_fw", "n_clicks"),
    Input({"type": "astep", "index": ALL, "step": ALL}, "n_clicks"),
    Input("analysis_outcome_idx", "data"),
    Input("analysis_frequentist_step", "n_clicks"),
    Input({"type": "aopt_mode", "index": ALL}, "value"),   # default analysis: the outcome done; specify: the next card
    Input({"type": "aopt", "key": ALL, "index": ALL}, "value"),   # specify: a card done once its choices are made
    Input({"type": "analysis_measure", "index": ALL}, "value"),   # the effect measure (required): then the next card
    # the choices of the cards (a card without any choice to make: the next one appears at once)
    Input({"type": "aopt", "key": ALL, "index": ALL}, "options"),
    Input({"type": "analysis_measure", "index": ALL}, "options"),
    Input({"type": "aopt_incr", "index": ALL}, "value"),   # zero events, "Other": the correction typed in
    State({"type": "aopt", "key": ALL, "index": ALL}, "id"),
    State({"type": "analysis_measure", "index": ALL}, "id"),
    State({"type": "aopt_mode", "index": ALL}, "id"),
    State({"type": "aopt_incr", "index": ALL}, "id"),
    State("analysis_reveal", "data"),
    State("analysis_framework", "value"),
    prevent_initial_call=True,
)
def analysis_reveal_update(_fw, _steps, idx, _rank, mode_values, opt_values, measure_values, opt_options,
                           measure_options, incr_values, opt_ids, measure_ids, mode_ids, incr_ids, reveal, framework):
    """A click in a card reveals the next one: the framework, then the steps of the outcome one after the other
    (Bayesian: the effect measure only), then the ranking (once every outcome is specified), then "Run the analysis"."""
    if not isinstance(reveal, dict):
        raise PreventUpdate
    r = {"fw": reveal.get("fw", False), "rank": reveal.get("rank", False), "o": dict(reveal.get("o") or {})}
    t = ctx.triggered_id
    k = str(int(idx or 0))
    # the choice of the analysis options (its click also reaches its card, astep: the choice decides)
    mode_value = None
    for trig in ctx.triggered or []:
        if '"aopt_mode"' in trig["prop_id"] and trig.get("value"):
            t, mode_value = json.loads(trig["prop_id"].rsplit(".", 1)[0]), trig["value"]
            break
    if t == "analysis_step_fw":
        r["fw"] = True
        r["o"][k] = max(int(r["o"].get(k, 0)), 1)
    elif isinstance(t, dict) and t.get("type") == "astep":
        if not any((v or 0) > 0 for v in (_steps or [])):
            raise PreventUpdate
        kk, step = str(t["index"]), int(t["step"])
        # (every card is done by its choices, below: the effect measure, the analysis options, the options)
    elif t == "analysis_outcome_idx":
        if r["fw"]:
            r["o"][k] = max(int(r["o"].get(k, 0)), 1)
    elif t == "analysis_frequentist_step":
        if not _rank:
            raise PreventUpdate
        r["rank"] = True
    elif isinstance(t, dict) and t.get("type") == "aopt_mode":
        if not mode_value:
            raise PreventUpdate
        r["fw"] = True
        kk = str(t["index"])
        r["o"][kk] = DONE if mode_value == "default" else 3   # (specify: the cards one after the other)

    # cards without any choice (every choice but one disabled, e.g. a fixed effect measure, the random-effects
    # options with a common effect): the next card appears at once
    def enabled(options):
        return sum(1 for o in (options or []) if not o.get("disabled"))
    choices, values = {}, {}
    for i, opts, v in zip(opt_ids or [], opt_options or [], opt_values or []):
        choices[(int(i["index"]), i["key"])] = enabled(opts)
        values[(int(i["index"]), i["key"])] = v if any(o.get("value") == v and not o.get("disabled")
                                                       for o in (opts or [])) else None
    for i, opts in zip(measure_ids or [], measure_options or []):
        choices[(int(i["index"]), "measure")] = enabled(opts)

    def no_choice(kk, step):
        if step == 1:   # default analysis or specify: always a choice
            return False
        keys = {0: ["measure"], **STEP_KEYS}[step]
        return all(choices.get((kk, key), 2) <= 1 for key in keys)

    STEP_KEYS = {2: ["model", "effects"], 3: ["zero_studies", "zero_incr"], 4: ["method_tau", "random_ci"],
                 5: ["split"]}
    incr_ok = {int(i["index"]): bool(incr_value(v)) for i, v in zip(incr_ids or [], incr_values or [])}

    def chosen(kk, step):
        """Specify your analysis: a card done once each of its options with a choice to make has a value."""
        return (all(choices.get((kk, key), 2) <= 1 or values.get((kk, key)) for key in STEP_KEYS[step])
                # (zero events, "Other": a correction typed in)
                and not (step == 3 and values.get((kk, "zero_incr")) == "other" and not incr_ok.get(kk)))

    modes = {str(i["index"]): v for i, v in zip(mode_ids or [], mode_values or [])}
    measured = {str(i["index"]) for i, v in zip(measure_ids or [], measure_values or []) if v}
    need = 2 if framework == "bayesian" else DONE
    for kk, shown in list(r["o"].items()):
        shown = int(shown)
        if shown == 1 and kk in measured:   # the effect measure chosen: the next card
            shown = 2
        if framework != "bayesian" and modes.get(kk) == "custom" and shown >= 3:
            shown = 3
            while shown < DONE and chosen(int(kk), shown - 1):
                shown += 1
            r["o"][kk] = shown
            continue
        while 0 < shown < need and no_choice(int(kk), shown - 1):
            shown = need if framework == "bayesian" else shown + 1
        r["o"][kk] = shown
    if r == reveal:
        raise PreventUpdate
    return r


@callback(
    Output({"type": "astep", "index": ALL, "step": ALL}, "style"),
    Output("analysis_conn_fw", "style"),
    Output("analysis_pager", "style"),
    Output("analysis_conn_pager", "style"),
    Output("analysis_outcome_panels", "style"),
    Output("analysis_pager2", "style"),
    Output("analysis_conn_pager2", "style"),
    Output("analysis_frequentist_step", "style"),
    Output("analysis_step_run", "style"),
    Output("analysis_bayes_note", "style"),
    Input("analysis_reveal", "data"),
    Input("analysis_framework", "value"),
    Input("analysis_outcome_idx", "data"),
    Input({"type": "aopt_skip", "index": ALL}, "value"),
    Input({"type": "aopt_mode", "index": ALL}, "value"),
    Input("analysis_opt_rank", "value"),   # "Run the analysis" once the ranking is chosen
    State({"type": "astep", "index": ALL, "step": ALL}, "id"),
    State({"type": "aopt_skip", "index": ALL}, "id"),
    State({"type": "aopt_mode", "index": ALL}, "id"),
)
def analysis_reveal_view(reveal, framework, idx, skip_values, mode_values, rank, step_ids, skip_ids, mode_ids):
    """What is shown (analysis_reveal): the steps revealed, the outcome bars, the ranking and "Run the analysis"
    once every outcome is specified (or skipped)."""
    hide, show = {"display": "none"}, {}
    line = {"display": "flex", "justifyContent": "center"}
    r = reveal if isinstance(reveal, dict) else {}
    fw = bool(r.get("fw"))
    skip = {int(i["index"]) for i, v in zip(skip_ids or [], skip_values or []) if "skip" in (v or [])}
    n = len(skip_ids or [])
    k = int(idx or 0)
    default = {int(i["index"]) for i, v in zip(mode_ids or [], mode_values or []) if v == "default"}
    steps = [show if fw and int(i["step"]) < int((r.get("o") or {}).get(str(i["index"]), 0))
             and not (int(i["step"]) >= 2 and int(i["index"]) in default) else hide
             for i in (step_ids or [])]
    modes = {str(i["index"]): v for i, v in zip(mode_ids or [], mode_values or []) if v}
    all_done = fw and n > 0 and all(_complete(r, j, skip, framework, modes) for j in range(n))
    current_done = fw and _complete(r, k, skip, framework, modes)
    bayes = framework == "bayesian"
    if bayes:   # (not available yet: the "coming soon" note of the framework card only)
        return ([hide] * len(step_ids or []), hide, hide, hide, hide, hide, hide, hide, hide, {})
    return (steps,
            line if fw else hide,
            show if fw else hide,   # (the top bar: the outcome shown, also with one outcome)
            line if fw else hide,
            show if fw else hide,
            show if current_done else hide,
            line if current_done else hide,
            show if all_done and not bayes else hide,
            show if all_done and (rank in RANK_METHODS or bayes) else hide,
            {"display": "none"})


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Output({"type": "analysis_measure_note", "index": ALL}, "children"),
    Input({"type": "analysis_measure", "index": ALL}, "value"),
    State("analysis_settings_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State({"type": "analysis_measure_note", "index": ALL}, "children"),
    prevent_initial_call=True,
)
def measures_save(values, settings, net_data, notes):
    """The measures chosen (analysis_settings_STORAGE["measures"]: {outcome index: measure}); a note when the data
    will be converted to another measure (and judgements of CINeMA made before should be checked)."""
    from tools.analysis_data import stored_measure, convertible, converted
    if not values:
        raise PreventUpdate
    df = _net(net_data)
    new_notes = list(notes)
    if convertible(net_data) and df is not None:
        for k, v in enumerate(values):
            old = stored_measure(df, k)
            msgs = []
            if converted(net_data) and v and old and v != old:
                msgs.append(f"The last analysis used {old}: the data will be converted to {v} when you run the "
                            f"analysis. A CINeMA evaluation made with {old} should then be checked again.")
            if v == "ROM":
                from tools.analysis_data import nonpositive_means
                bad, total = nonpositive_means(net_data, k)
                if bad:
                    msgs.append(f"The ratio of means needs positive means: {bad} of {total} arms have a mean of zero "
                                "or less (e.g. changes from baseline), and their comparisons are left out of the "
                                "analysis.")
            new_notes[k] = " ".join(msgs) or None
    measures = {str(k): v for k, v in enumerate(values) if v}
    if (settings or {}).get("measures") == measures:
        return no_update, new_notes
    return _set(settings, measures=measures), new_notes


@callback(
    Output("analysis_outcomes", "children"),
    Input("analysis_page_location", "pathname"),
    Input({"type": "analysis_measure", "index": ALL}, "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
)
def outcomes_summary(_path, measures, net_data, names):
    """Your outcomes: the type of each outcome and its data (per arm, or effect estimates with their measure)."""
    from tools.analysis_data import convertible, all_names
    names = all_names(net_data, names)
    infos = _outcome_infos(net_data, names, measures)
    if not infos:
        return _note(html.Span("Import a dataset first (Setup): the choices offered depend on its outcomes.",
                               className="analysis-missing"))

    def described(i):
        kind = ("binary" if i["binary"] else "continuous" if i["sm"] in ("MD", "SMD", "ROM") else
                "time to event" if i["sm"] == "HR" else "")
        if i["binary"] and i["arms"]:
            data = "events and participants of each arm"
        elif kind == "continuous" and convertible(net_data):
            data = "means, standard deviations and participants of each arm"
        else:
            data = "effect estimates"
        return f"{kind}, {data}" if kind else data

    return _note(html.Span("Your outcomes", className="analysis-outcomes-title"),
                 html.Ul([html.Li([html.B(i["name"]), ": ", described(i)]) for i in infos],
                         className="analysis-outcomes-list"))


_STEPS = ["para-check-data", "para-anls-data", "para-pairwise-data", "para-LT-data", "para-FA-data"]


def _methods_note(settings, names_all, keep, split=()):
    """The note of the analysis window: for each outcome whether the default analysis or the one specified on Set up
    analysis is run (or the outcome is skipped)."""
    modes = (settings or {}).get("mode") or {}
    items = []
    for k, name in enumerate(names_all):
        if k not in keep:
            what = "not analysed (skipped)"
        elif modes.get(str(k)) == "custom":
            what = "user-specified analysis"
        else:
            what = "default analysis"
        sub = ((((settings or {}).get("frequentist") or {}).get("outcomes") or {}).get(str(k)) or {}).get("subnet")
        if k in keep and sub and k in split:
            what += f" (only the network of {sub.replace('|', ', ')})"
        items.append(html.Li([html.B(name or f"Outcome {k + 1}"), f": {what}"]))
    return [html.P("Network meta-analyses are conducted with the R package netmeta.", className="nma-methods-intro"),
            html.Ul(items, className="ui-note-list")]


@callback(
    [Output("modal_data_checks", "is_open", allow_duplicate=True)]
    + [Output(s, "data", allow_duplicate=True) for s in _STEPS]
    + [Output(s + "-modal", "children", allow_duplicate=True) for s in _STEPS]
    + [Output("results_source_STORAGE", "data", allow_duplicate=True),
       Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
       Output("net_data_STORAGE", "data", allow_duplicate=True),
       Output("analysis_data_status", "children", allow_duplicate=True),
       # (skipped outcomes: the outcomes analysed, renumbered; the CINeMA evaluation / reports and the outcomes of
       # the league table of two outcomes moved with them)
       Output("outcome_names_STORAGE", "data", allow_duplicate=True),
       Output("number_outcomes_STORAGE", "data", allow_duplicate=True),
       Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
       Output("cinema_net_data_STORAGE", "data", allow_duplicate=True),
       Output("cinema_filename_STORAGE", "data", allow_duplicate=True),
       Output("league_outcomes_RUN", "data", allow_duplicate=True),
       Output("analysis_methods_note", "children")],   # (the analysis window: default / specified analysis)
    Input("run_default_analysis", "n_clicks"),
    State("net_data_STORAGE", "data"),
    State("analysis_framework", "value"),
    State("analysis_settings_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("cinema_eval_STORAGE", "data"),
    State("cinema_net_data_STORAGE", "data"),
    State("cinema_filename_STORAGE", "data"),
    State("league_outcomes_RUN", "data"),
    State("analysis_check_STORE", "data"),   # (the outcomes whose network is split: network_check)
    prevent_initial_call=True,
    running=[(Output("run_default_analysis", "disabled"), True, False)],
)
def run_default_analysis(n, net_data, framework, settings, names, cinema_eval=None, cinema_reports=None,
                         cinema_files=None, league_pair=None, check=None):
    """Opens the analysis window: its steps start when it opens (pages/setup.py). The imported dataset is
    kept, so the analysis can be run again from here without importing it again; the progress of a previous
    run is cleared first."""
    if not n or not net_data or framework == "bayesian":   # (the Bayesian analysis: coming)
        raise PreventUpdate
    # first step: the data of all the outcomes converted to the effect measures chosen (data per arm), then the
    # outcomes not skipped only, numbered 1, 2, ... (tools/analysis_data.py)
    from tools.analysis_data import chosen_measures, build_analysis_data, all_names, analysed, remap_outcomes
    names_all = all_names(net_data, names)
    df = _net(net_data)
    n_all = len(names_all) or sum(1 for c in df.columns if str(c).startswith("effect_size"))
    measures = chosen_measures(settings, net_data, df, n_all)
    keep = [k for k in range(n_all) if k not in set((settings or {}).get("skip") or [])]
    keep_out = [no_update] * 6
    try:
        new_net = build_analysis_data(net_data, measures, keep)
    except Exception as e:   # (R: the data could not be converted)
        msg = html.Span(f"The data could not be converted to the effect measures chosen: {e}",
                        className="analysis-missing")
        return [no_update] * (1 + 2 * len(_STEPS) + 2) + [no_update, msg] + keep_out + [no_update]
    new_net["all_names"] = names_all
    prev = analysed(net_data, n_all)
    if prev != keep:
        cinema_eval, cinema_reports, cinema_files = remap_outcomes(cinema_eval, cinema_reports, cinema_files,
                                                                   prev, keep)
        pair = (league_pair or [None])[0] if isinstance(league_pair, list) else None
        if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, int) for x in pair):
            olds = [prev[x] if x < len(prev) else None for x in pair]
            league_pair = [[keep.index(o) for o in olds]] if all(o in keep for o in olds) else []
        cinema_out = [cinema_eval, cinema_reports, cinema_files, league_pair]
    else:
        cinema_out = [no_update] * 4
    # the options of this run, kept for the Results page (tools/analysis_options.used_settings), numbered as the
    # outcomes analysed
    settings = dict(settings or {})
    freq = dict(settings.get("frequentist") or {})
    own = freq.get("outcomes") or {}
    # (a network chosen: only for the outcomes whose network is split now)
    split = {int(x) for x in ((check or {}).get("split") or [])}
    own = {kk: ({x: y for x, y in v.items() if x != "subnet"} if int(kk) not in split else v)
           for kk, v in own.items() if isinstance(v, dict)}
    freq["outcomes"] = {str(j): own[str(k)] for j, k in enumerate(keep) if str(k) in own}
    # the outcomes specified stay so for the data as converted now ("Setup new analysis": the options shown at once)
    if settings.get("seen_outcomes"):
        settings["seen_outcomes"] = dict(settings["seen_outcomes"], data=_data_fingerprint(new_net))
    limits = settings.get("sidde_limit") or {}
    settings["used"] = {"framework": "frequentist", "frequentist": freq,
                        "measures": {str(j): measures[k] for j, k in enumerate(keep)},
                        "sidde_limit": {str(j): limits[str(k)] for j, k in enumerate(keep) if str(k) in limits}}
    # the options of each outcome analysed, with the data (CINeMA uses the same network: tools/utils.analysed_data)
    try:
        from tools.analysis_options import options_for
        from tools.utils import get_net_data_json
        import pandas as pd
        new_df = pd.read_json(get_net_data_json(new_net), orient="split")
        new_net["analysis_opts"] = {str(j): options_for(settings, new_df, j) for j in range(len(keep))}
    except Exception as e:
        print(f"[Run analysis] analysis_opts: {type(e).__name__}: {e}")
    # the R and package versions of this run, for the header of "See R code" (tools/r_code.py)
    try:
        import datetime
        from tools.r_code import _versions
        r_v, netmeta_v, meta_v = _versions()
        new_net.pop("analysis_versions", None)
        if r_v:
            new_net["analysis_versions"] = {"date": datetime.date.today().isoformat(), "r": r_v,
                                            "netmeta": netmeta_v, "meta": meta_v}
    except Exception as e:
        print(f"[Run analysis] analysis_versions: {type(e).__name__}: {e}")
    note = _methods_note(settings, names_all, keep, split)
    change = {k: settings[k] for k in ("seen_outcomes", "used") if k in settings}
    return ([True] + [None] * len(_STEPS) + [None] * len(_STEPS)   # results of NMAstudio
            + [{}, _set(settings, **change), new_net, None, [names_all[k] for k in keep], len(keep)] + cinema_out
            + [note])


# ---------- before "Run analysis": the treatments left out and a network split by the zero-event choices ----------

_CHECK_DATA = {}   # (the data converted to the measures chosen, by data and measures: the check runs at each change)


def _check_data(net_data, measures):
    import hashlib
    import pandas as pd
    from tools.analysis_data import build_analysis_data
    from tools.utils import get_net_data_json
    key = hashlib.md5((json.dumps(net_data, sort_keys=True, default=str) + json.dumps(measures)).encode()).hexdigest()
    if key not in _CHECK_DATA:
        if len(_CHECK_DATA) >= 4:
            _CHECK_DATA.pop(next(iter(_CHECK_DATA)))
        new = build_analysis_data(net_data, measures, list(range(len(measures))))
        _CHECK_DATA[key] = pd.read_json(get_net_data_json(new), orient="split")
    return _CHECK_DATA[key]


def _why_left_out(opts, binary=True):
    """Why treatments are left out with the options of an outcome (the zero-event choices, the model); for an outcome
    that is not binary, the comparisons without an estimate or its standard error."""
    if not binary:
        return ("the comparisons without an effect estimate or its standard error (for example a missing mean, "
                "standard deviation or number of participants) are left out")
    m, inc = opts.get("model", "Inverse"), opts.get("zero_incr")
    no_corr = inc is not None and _incr_number(inc) == 0
    if m in ("MH", "NCH") and no_corr:
        return (f"{MODELS[m]} without a continuity correction leaves out the treatment arms without events in every "
                "study of their design")
    if m == "Inverse" and no_corr:
        return "without a continuity correction the comparisons with zero events are left out"
    return "the studies without events in any arm are left out"


def _data_parts(df, k):
    """The number of separate networks of outcome k in the data (the comparisons with an estimate or with the events
    and participants of each arm), whatever the choices of the analysis."""
    import pandas as pd
    te, se = f"TE{k + 1}", f"seTE{k + 1}"
    if te not in df.columns or se not in df.columns:
        return 1
    has = pd.to_numeric(df[te], errors="coerce").notna() & pd.to_numeric(df[se], errors="coerce").notna()
    arm = [f"{c}{k + 1}" for c in ("event1", "n1", "event2", "n2")]
    if all(c in df.columns for c in arm):
        has = has | df[arm].notna().all(axis=1)
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(df.loc[has, "treat1"].astype(str), df.loc[has, "treat2"].astype(str)):
        parent[root(a)] = root(b)
    return len({root(t) for t in list(parent)}) or 1


def _incr_number(v):
    try:
        return float(str(v))
    except (TypeError, ValueError):
        return None


@callback(
    Output("analysis_network_check", "children"),
    Output("analysis_check_STORE", "data"),
    Input("analysis_settings_STORAGE", "data"),
    Input("analysis_frequentist_step", "style"),   # (shown: the analysis of every outcome is specified)
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=True,
)
def network_check(settings, rank_style, net_data, names):
    """For each outcome analysed, with its options (the zero-event choices, the model): the treatments left out of its
    network (a note), and a network split into separate networks (the one to analyse chosen here; "Run analysis"
    waits until it is chosen)."""
    from tools.analysis_data import chosen_measures, all_names
    from tools.analysis_options import options_for
    from tools.utils import zero_check
    if (not net_data or (rank_style or {}).get("display") == "none"
            or framework_of(settings) != "frequentist"):
        return None, {}
    names_all = all_names(net_data, names)
    df0 = _net(net_data)
    if df0 is None:
        return None, {}
    n_all = len(names_all) or _n_outcomes(df0, names)
    skip = set((settings or {}).get("skip") or [])
    try:
        df = _check_data(net_data, chosen_measures(settings, net_data, df0, n_all))
    except Exception:   # (the data could not be converted: "Run analysis" says so)
        return None, {}
    current = dict(settings or {}, used=None)   # (the options chosen now, not those of the last run)
    boxes, blocked, split = [], [], []
    for k in range(n_all):
        if k in skip:
            continue
        opts = options_for(current, df, k)
        chosen_net = opts.pop("subnet", None)
        try:
            res = zero_check(df, k, opts)
        except Exception:
            continue
        name = _name(names_all, k)
        try:
            binary = bool(outcome_info(df, k).get("binary"))
        except Exception:
            binary = True
        why = _why_left_out(opts, binary)
        change = ("change the choices of Zero event studies or the model for this outcome" if binary
                  else "complete the data of this outcome")
        comps = res.get("components") or []
        dropped = res.get("dropped") or []
        if len(comps) > 1:
            choices = [{"label": f"Network {j + 1}: " + ", ".join(c["treatments"])
                                 + f" ({len(c['treatments'])} treatments, {c['studies']} "
                                   f"stud{'y' if c['studies'] == 1 else 'ies'})",
                        "value": "|".join(c["treatments"])} for j, c in enumerate(comps)]
            split.append(k)
            value = chosen_net if chosen_net in [c["value"] for c in choices] else None
            if value is None:
                blocked.append(k)
            # (separate networks in the data themselves, or made by the zero-event choices / the model)
            parts = _data_parts(df, k)
            either = f" ({', '.join(dropped)} will not be in any)" if dropped else ""
            if parts >= len(comps) and not dropped:
                text = (f"{name}: the network of this outcome consists of {len(comps)} separate networks (no study "
                        "connects them), so they cannot be analysed together. Choose the network to analyse.")
            elif parts > 1:
                text = (f"{name}: the network of this outcome consists of {parts} separate networks (no study connects "
                        f"them), and with these choices {why}: {len(comps)} separate networks"
                        f"{either}. Choose the network to analyse, or {change}.")
            else:
                text = (f"{name}: {why}, and the network splits into {len(comps)} separate "
                        f"networks{either}. Choose the network to analyse, or {change}.")
            boxes.append(html.Div([
                html.Span("!", className="ui-note-icon nma-warning-icon"),
                html.Div([
                    html.Span(text),
                    dcc.RadioItems(id={"type": "aopt_subnet", "index": k}, options=choices, value=value,
                                   className="ui-choices analysis-subnet-choices"),
                ], className="sidde-text"),
            ], className="ui-note nma-warning-note analysis-network-note"))
        elif dropped:
            boxes.append(html.Div([
                html.Span("i", className="ui-note-icon"),
                html.Div(f"{name}: {why}: {', '.join(dropped)} will not be in the network of this "
                         "outcome.", className="sidde-text"),
            ], className="ui-note analysis-network-note"))
    return (boxes or None), {"blocked": blocked, "split": split}



# ---------- the analysis in R code (tools/r_editor.py): read, not run; the same choices as the cards ----------

def _r_context(net_data, names):
    """(names, data, number of outcomes, the measures each outcome allows, outcome_info of an outcome with a
    measure)."""
    from tools.analysis_data import all_names, measure_choices
    names_all = all_names(net_data, names)
    df = _net(net_data)
    n = _n_outcomes(df, names_all)
    return (names_all, df, n, lambda k: measure_choices(net_data, df, k),
            lambda k, sm: _info(net_data, df, names_all, k, sm))


def _r_generate(settings, net_data, names):
    """The R code of the choices of every outcome."""
    from tools.analysis_data import chosen_measures
    from tools.r_editor import generate
    names_all, df, n, _, info_of = _r_context(net_data, names)
    measures = chosen_measures(settings, net_data, df, n)
    return generate(settings, net_data, df, names_all, measures, [info_of(j, measures[j]) for j in range(n)])


def _applied_note(notes=None):
    """The R code applied (with the notes of the reading, if any: e.g. an argument not used with these choices)."""
    return html.Div([html.Span("i", className="ui-note-icon"),
                     html.Div([html.B("Applied: "), "the analysis is the one written in the code. Click "
                               "\u201cRun analysis\u201d below.",
                               html.Ul([html.Li(x) for x in notes]) if notes else None], className="sidde-text")],
                    className="ui-note")


@callback(
    Output("analysis_input_mode", "value"),
    Input("analysis_page_location", "pathname"),
    State("analysis_settings_STORAGE", "data"),
)
def input_mode_load(_path, settings):
    """Step by step or through the R code: as chosen before."""
    return "r" if (settings or {}).get("input_mode") == "r" else "cards"


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Input("analysis_input_mode", "value"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def input_mode_save(mode, settings):
    if mode not in ("cards", "r") or (settings or {}).get("input_mode", "cards") == mode:
        raise PreventUpdate
    return _set(settings, input_mode=mode)


@callback(
    Output("analysis_mode_block", "style"),
    Output("analysis_r_step", "style"),
    Output("analysis_cards_wrap", "style"),
    Input("analysis_framework", "value"),
    Input("analysis_input_mode", "value"),
)
def input_mode_view(framework, mode):
    """The choice once the frequentist analysis is chosen; through the R code: the editor instead of the cards."""
    hide, show = {"display": "none"}, {}
    if framework != "frequentist":
        return hide, hide, show
    return show, (show if mode == "r" else hide), (hide if mode == "r" else show)


@callback(
    Output("analysis_r_code", "value"),
    Output("analysis_r_base", "data"),
    Output("analysis_r_msg", "children"),
    Input("analysis_input_mode", "value"),
    Input("analysis_settings_STORAGE", "data"),
    Input("analysis_r_reset", "n_clicks"),
    State("analysis_r_code", "value"),
    State("analysis_r_base", "data"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
)
def r_code_fill(mode, settings, _reset, code, base, net_data, names):
    """The editor: the current choices written as R; the code applied is kept as written (its comments too, also
    when the page is opened again) until the choices change elsewhere (e.g. the network chosen above "Run analysis");
    edits not applied are kept."""
    if mode != "r" or not net_data:
        raise PreventUpdate
    try:
        gen = _r_generate(settings, net_data, names)
    except Exception as e:
        return f"# The R code of the choices could not be written: {e}", {"code": None, "gen": None}, no_update
    if ctx.triggered_id == "analysis_r_reset":
        # the default analysis of every outcome (the effect measures and the outcomes skipped as they are), in the
        # editor only: saved with "Apply"
        st = dict(settings or {})
        st["frequentist"] = {"rank": DEFAULTS["rank"], "outcomes": {}}
        st.pop("sidde_limit", None)
        default = _r_generate(st, net_data, names)
        base = base if isinstance(base, dict) else {}
        return default, (base if base.get("code") else {"code": gen, "gen": gen}), html.Div(
            [html.Span("i", className="ui-note-icon"),
             html.Div("The default analysis of every outcome is in the editor: click \u201cApply\u201d to use it.",
                      className="sidde-text")], className="ui-note")
    base = base if isinstance(base, dict) else {}
    if not code:   # (opened: the code applied before, if the choices are still its choices)
        saved = (settings or {}).get("r_code") or {}
        if isinstance(saved, dict) and saved.get("code") and saved.get("gen") == gen:
            return saved["code"], {"code": saved["code"], "gen": gen}, _applied_note()
        return gen, {"code": gen, "gen": gen}, no_update
    if code != base.get("code"):
        raise PreventUpdate   # (edits not applied: kept)
    if gen == base.get("gen"):
        raise PreventUpdate   # (nothing changed elsewhere)
    return gen, {"code": gen, "gen": gen}, no_update


@callback(
    Output("analysis_settings_STORAGE", "data", allow_duplicate=True),
    Output("analysis_r_msg", "children", allow_duplicate=True),
    Output("analysis_r_base", "data", allow_duplicate=True),
    Output("analysis_r_applied", "data"),
    Output("analysis_opt_rank", "value", allow_duplicate=True),
    Input("analysis_r_apply", "n_clicks"),
    State("analysis_r_code", "value"),
    State("analysis_settings_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=True,
)
def r_code_apply(n, code, settings, net_data, names):
    """The R code read (R parse, not run) into the choices of the analysis, when it has no error."""
    import time
    from tools.r_editor import read
    if not n or not net_data:
        raise PreventUpdate
    names_all, df, n_out, choices, info_of = _r_context(net_data, names)
    try:
        changes, errors, notes = read(code or "", settings, names_all, choices, info_of, n_out)
    except Exception as e:
        errors, notes, changes = [f"The code could not be read: {e}"], [], None
    if errors:
        msg = html.Div([html.Span("!", className="ui-note-icon nma-warning-icon"),
                        html.Div([html.B("Not applied, please correct:"),
                                  html.Ul([html.Li(e) for e in errors])], className="sidde-text")],
                       className="ui-note nma-warning-note")
        return no_update, msg, no_update, no_update, no_update
    changes["seen_outcomes"] = {"data": _data_fingerprint(net_data), "outcomes": list(range(n_out))}
    changes["input_mode"] = "r"
    gen = _r_generate(dict(settings or {}, **changes), net_data, names)
    changes["r_code"] = {"code": code, "gen": gen}
    return (_set(settings, **changes), _applied_note(notes), {"code": code, "gen": gen}, time.time(),
            changes["frequentist"]["rank"])


register_tutorial("analysis", "analysis")   # the "Watch how" button of the header (tools/tutorial_videos.py)

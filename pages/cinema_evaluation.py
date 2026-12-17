"""CINeMA evaluation in NMAstudio (opened with "Go" on the CINeMA page, pages/CINeMA.py): the network graph and
one domain at a time, two boxes as on the Results page. First domain: within-study bias (study limitations),
tools/functions_cinema_eval.py; the others are to come."""
import dash
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial
from dash import html, dcc, callback, clientside_callback, Input, Output, State, ALL, ctx, no_update
from dash.exceptions import PreventUpdate
import dash_cytoscape as cyto
import dash_bootstrap_components as dbc
import dash_daq as daq
import pandas as pd

from assets.modal_values import modal_cin, modal_edges_cin
from assets.Tabs.saveload_modal_button import saveload_modal
from assets.dropdowns_values import CIN_Dropdown_graphlayout
from assets.cytoscape_styleesheeet import get_stylesheet
from tools.layouts_KT import kt_network_tools
from tools.ui_components import graph_download_button, graph_config, zoom_buttons, panel_action
from tools.functions_cinema_eval import RULES, LEVELS, DEFAULT_THRESHOLDS, DOMAINS, NOLOOP_CHOICES
from pages.CINeMA import CINEMA_DOMAINS
from tools.cinema_rb_ui import rb_box, rb_info, rb_setup_box, register as register_rb
from tools.cinema_report_ui import rep_box, rep_info, register as register_rep

EVAL_PATH = "/cinema/evaluation"


# ---------- "i" buttons and their help window (same look as the Results page: assets/Infos/panelInfo.py) ----------
def _expand_buttons(box, d=None):
    """"Expand window" / "Reduce window" (as on the Results page): box "network" or "domain" (the column of the
    domain boxes; d: the domain of the box) across the full width, the other below. Shown / hidden by the class of
    the boxes' container (assets/cinema.css)."""
    from tools.ui_components import panel_action
    sfx = f"{box}-{d}" if d else box
    exp = panel_action("/assets/icons/expand.png", "Expand window", f"cinema-expand-{sfx}")
    red = panel_action("/assets/icons/zoomout.png", "Reduce window", f"cinema-reduce-{sfx}")
    exp.className += f" cin-expand-{box}"
    red.className += f" cin-reduce-{box}"
    return [exp, red]


def _info_button(box):
    return html.Button("i", id={"type": "cinema-info-button", "index": box}, n_clicks=0,
                       className="nma-help-button nma-panel-info", title="About this box")


def _section(title, *body):
    return html.Div([html.H3(title, className="nma-help-section-title"), *body], className="nma-help-section")


def _ref(text, doi):
    return html.P([text + " ", html.A(f"doi:{doi}", href=f"https://doi.org/{doi}", target="_blank")],
                  className="nma-help-ref")


def _info_content(box):
    """(title, body) of the help window of a box."""
    if box in ("rbpw", "rbrm"):
        return rb_info(box)
    if box in ("rep", "repsum"):
        return rep_info(box)
    if box == "network":
        from assets.Infos.panelInfo import panel_info_content
        title, body = panel_info_content("network", None)
        return title, list(body if isinstance(body, list) else [body]) + [_section(
            "On this page",
            html.P("Click interventions (nodes) or comparisons (edges) to see only their network estimates in the "
                   "domain box; click the white space of the graph to see all of them again."))]
    if box == "sl":
        return "Within-study bias (study limitations)", [
            _section("The bars", html.P(
                "Each network estimate gets a contribution from every study of the network (contribution matrix). "
                "Its bar shows the percentage contribution of the studies at low (green), moderate (yellow) and high "
                "(red) risk of bias for this outcome. Studies without a risk of bias are shown in grey and left out "
                "of the rules.")),
            _section("Summarise the risk of bias by", html.Ul([
                html.Li([html.B("Majority RoB: "), "the level of risk of bias with the largest contribution."]),
                html.Li([html.B("Average RoB: "), "the average of the levels (low 1, moderate 2, high 3) weighted by "
                                                  "their contributions, rounded."]),
                html.Li([html.B("Highest RoB: "), "the highest level of any contributing study."]),
                html.Li([html.B("Thresholds: "), "Major concerns when the studies at high risk of bias contribute at "
                                                 "least the first percentage; otherwise Some concerns when those at "
                                                 "moderate or high risk contribute at least the second; otherwise No "
                                                 "concerns."]),
            ]), html.P("Level 1, 2, 3: No concerns, Some concerns, Major concerns. As in CINeMA, no rule is applied "
                       "until you choose one.")),
            _section("Change a judgement", html.P(
                "To change the judgement of a comparison, click its bar. A field appears above the chart where you "
                "can choose No concerns, Some concerns or Major concerns for that comparison. To undo the change, "
                "choose \u201cUse the rule\u201d: the judgement goes back to what the selected rule gives. "
                "Judgements changed by hand are marked \u270e edited.")),
        ]
    if box == "ind":
        return "Indirectness", [
            _section("What it is", html.P(
                "Indirectness concerns how relevant the studies are to the question of the review: their "
                "participants, interventions, outcomes and settings. Each study is judged to have low, moderate or "
                "high indirectness; give these judgements in the data import (Setup, \u201cIndirectness "
                "(optional)\u201d for each outcome; 1/2/3 or l/m/h).")),
            _section("The bars", html.P(
                "As for within-study bias, each network estimate gets a contribution from every study (contribution "
                "matrix). Its bar shows the percentage contribution of the studies with low (green), moderate "
                "(yellow) and high (red) indirectness. Studies without a judgement are shown in grey and left out of "
                "the rules.")),
            _section("Summarise the indirectness by", html.Ul([
                html.Li([html.B("Majority indirectness: "), "the level with the largest contribution."]),
                html.Li([html.B("Average indirectness: "), "the average of the levels (low 1, moderate 2, high 3) "
                                                           "weighted by their contributions, rounded."]),
                html.Li([html.B("Highest indirectness: "), "the highest level of any contributing study."]),
                html.Li([html.B("Thresholds: "), "Major concerns when the studies with high indirectness contribute "
                                                 "at least the first percentage; otherwise Some concerns when those "
                                                 "with moderate or high indirectness contribute at least the second; "
                                                 "otherwise No concerns."]),
            ]), html.P("Level 1, 2, 3: No concerns, Some concerns, Major concerns. As in CINeMA, no rule is applied "
                       "until you choose one.")),
            _section("Change a judgement", html.P(
                "To change the judgement of a comparison, click its bar. A field appears above the chart where you "
                "can choose No concerns, Some concerns or Major concerns for that comparison. To undo the change, "
                "choose \u201cUse the rule\u201d: the judgement goes back to what the selected rule gives. "
                "Judgements changed by hand are marked \u270e edited.")),
        ]
    if box == "imp":
        return "Imprecision", [
            _section("The plot", html.P(
                "Each network estimate with its 95% confidence interval; the blue band is the range of equivalence "
                "(from the smallest worthwhile difference, top box) and the grey line the line of no effect.")),
            _section("The judgements (as CINeMA)", html.Ul([
                html.Li([html.B("No concerns: "), "the confidence interval is entirely on one side of the line of no "
                                                  "effect, or entirely within the range of equivalence."]),
                html.Li([html.B("Some concerns: "), "it extends into the range of equivalence on the other side of "
                                                    "the line of no effect, but not beyond it."]),
                html.Li([html.B("Major concerns: "), "it extends beyond the range of equivalence on the other side "
                                                     "of the line of no effect."]),
            ])),
            _section("Change a judgement", html.P(
                "Click the point of a comparison: a field appears above the plot where you can choose its judgement, "
                "or \u201cUse the rule\u201d to go back to the rule. Judgements changed by hand are marked \u270e "
                "edited.")),
        ]
    if box == "hi":
        return "Heterogeneity and incoherence", [
            _section("Heterogeneity", html.P(
                "Each network estimate with its 95% confidence interval (black) and 95% prediction interval (light "
                "red), with the range of equivalence. As in CINeMA, the judgement compares the conclusions from the "
                "two intervals: each is checked against the line of no effect and the range of equivalence on the "
                "other side of it (no boundary, one or both crossed)."), html.Ul([
                html.Li([html.B("No concerns: "), "the prediction interval leads to the same conclusion as the "
                                                  "confidence interval."]),
                html.Li([html.B("Some concerns: "), "it crosses one more boundary."]),
                html.Li([html.B("Major concerns: "), "it crosses two more boundaries (e.g. a confidence interval on "
                                                     "one side, a prediction interval reaching clinically important "
                                                     "effects on the other)."]),
            ]), html.P([html.B("Add (direct) comparison-specific τ²: "),
                        "adds a column \u03c4\u00b2 with the heterogeneity variance of the pairwise meta-analysis of "
                        "each direct comparison (as in the Results forest plots); \u201c\u2013\u201d for "
                        "comparisons with fewer than two studies or without direct evidence. It is for information: "
                        "the judgement uses the prediction interval."])),
            _section("Incoherence", html.P(
                "The direct (dark grey) and indirect (light grey) estimates of each comparison, with the range of "
                "equivalence."), html.Ul([
                html.Li([html.B("Direct and indirect evidence: "), "SIDE p-value (direct vs indirect evidence) \u2265 0.10: no "
                         "concerns; otherwise by the three areas (below, within, above the range of equivalence) "
                         "reached by the direct and the indirect confidence intervals: if they agree on all three "
                         "(both reach an area, or both do not), no concerns; on two, some concerns; on one or none, "
                         "major concerns."]),
                html.Li([html.B("Only direct evidence: "), "no concerns (the network estimate is the direct "
                         "estimate; as in the CINeMA documentation)."]),
                html.Li([html.B("Only indirect evidence: "), "the global test of inconsistency (Q between designs, "
                         "as on the Results page): p > 0.10 no concerns, 0.05 to 0.10 some concerns, \u2264 0.05 "
                         "major concerns. When there is no global test (a network without a closed loop, e.g. a "
                         "star), choose in the box: major concerns (incoherence cannot be judged; as the CINeMA "
                         "software, preselected) or no concerns (incoherence cannot occur)."]),
                html.Li([html.B("Imported results: "), "the direct and indirect estimates, their p-values (SIDE, "
                         "SIDDE or those imported) and the global test are those of the Results page."]),
            ]), html.P([html.B("Difference from the CINeMA software: "),
                        "for the global test NMAstudio uses netmeta\u2019s Q test for inconsistency between designs, "
                        "the same p-value as on the Results page. The CINeMA software uses the design-by-treatment "
                        "interaction test under random effects, which also allows for the heterogeneity within "
                        "designs. The two p-values are the same when there is no heterogeneity within designs; "
                        "otherwise the CINeMA p-value is usually larger, so some comparisons may get a different "
                        "judgement than in the CINeMA software."], className="cinema-info-note")),
            _section("Change a judgement", html.P(
                "Click the point of a comparison: a field appears above the plot where you can choose its judgement, "
                "or \u201cUse the rule\u201d to go back to the rule. Judgements changed by hand are marked \u270e "
                "edited.")),
        ]
    return "Contribution of the studies", [
        _section("What it is", html.P(
            "How much each study contributes to each network estimate, from the contribution matrix of the network "
            "meta-analysis (random effects, as the analysis of NMAstudio). The domains use it, e.g. within-study bias "
            "adds up the contributions of the studies at low, moderate and high risk of bias, and indirectness those "
            "of the studies with low, moderate and high indirectness. It is computed once for each outcome and kept "
            "with the project.")),
        _section("Shortest path (as in CINeMA software)", html.P(
            "The evidence flowing through the network is split into paths, taking the shortest paths first. This "
            "is the approach of the CINeMA software."), _ref(
            "Papakonstantinou T, et al. Estimating the contribution of studies in network meta-analysis: paths, "
            "flows and streams. F1000Research 2018;7:610.", "10.12688/f1000research.14770.3")),
        _section("Random walk", html.P(
            "The contributions come from a random walk on the network of evidence, without the choice of paths of "
            "the shortest-path method (slower to compute). netmeta gives the contributions of the direct "
            "comparisons; each is shared among its studies in proportion to their weights."), _ref(
            "Davies AL, et al. Network meta-analysis and random walks. Stat Med 2022;41(12):2091\u20132114.",
            "10.1002/sim.9346")),
        _section("Smallest worthwhile difference", html.P(
            "The smallest effect that would matter to patients (CINeMA\u2019s \u201cthreshold of clinical "
            "importance\u201d), one for each outcome, given as in NMA-KIT. It defines the range of equivalence used "
            "by imprecision, heterogeneity and incoherence; effects within it are not clinically important."),
            html.Ul([
                html.Li("Ratio measures (OR, RR, HR): the relative change as a proportion between 0 and 1. 0.2 "
                        "(a 20% change) gives the range of equivalence 1 \u2212 0.2 = 0.80 to 1 / 0.80 = 1.25; "
                        "0.1 gives 0.90 to 1.11."),
                html.Li("Differences (MD, SMD, RD): the difference on the scale of the outcome. 0.5 gives "
                        "\u22120.5 to 0.5."),
                html.Li("In the CINeMA software the threshold is entered as the ratio itself (e.g. 1.25 or 0.8); "
                        "here enter 0.2 for that range."),
            ])),
    ]



# ---------- one box per domain that splits the contributions by a study-level judgement ----------
def _rule_label(domain, key):
    """Majority RoB / Majority indirectness..."""
    short = DOMAINS[domain]["short"]
    return {"majority": f"Majority {short}", "average": f"Average {short}", "highest": f"Highest {short}",
            "threshold": "Thresholds"}[key]


def _domain_box(d):
    """Box of a domain ("sl": within-study bias, "ind": indirectness): the rule, the bars, the judgements."""
    spec = DOMAINS[d]
    short = spec["short"]
    sub = {"sl": "study limitations", "ind": "relevance of the studies to the question"}[d]
    # the studies of the two thresholds (short, so each sentence fits on one line)
    high, modhigh = {"sl": ("studies at high RoB", "studies at moderate/high RoB"),
                     "ind": ("high-indirectness studies", "moderate/high-indirectness studies")}[d]
    text = {"sl": "Each bar: the contribution of the studies at low, moderate and high risk of bias to a network "
                  "estimate. Choose a rule to turn the bars into judgements; click a bar to change its judgement "
                  "by hand.",
            "ind": "Each bar: the contribution of the studies with low, moderate and high indirectness to a network "
                   "estimate. Choose a rule to turn the bars into judgements; click a bar to change its judgement "
                   "by hand."}[d]
    return html.Div(
        [
            _info_button(d),
            # box buttons at the top (as on the Results page)
            html.Div([*_expand_buttons("domain", d), graph_download_button(f"#cinema-{d}-fig", spec["title"].lower()
                                                                          .replace(" ", "_").replace("-", "_")),
                      zoom_buttons(f"#cinema-{d}-fig")],
                     className="cinema-box-actions"),
            html.Div([html.Span(spec["title"], className="cinema-box-title"),
                      html.Span(sub, className="cinema-box-sub")], className="cinema-box-head"),
            html.P(text, className="cinema-box-text"),
            # no judgements of this domain in the data (e.g. no indirectness chosen in Setup)
            html.Div(id=f"cinema_{d}_missing", className="cinema-missing", style={"display": "none"}),
            html.Div(
                [
                    html.Div([
                        html.Span(f"Summarise the {spec['what']} by", className="cinema-field-label"),
                        dcc.Dropdown(id=f"cinema_{d}_rule",
                                     options=[{"label": _rule_label(d, k), "value": k} for k in RULES],
                                     value=None, clearable=False, searchable=False, placeholder="Choose a rule\u2026",
                                     className="ui-dropdown cinema-rule-select"),
                    ], className="cinema-option cinema-option-inline"),
                    # the rule "Thresholds": the two percentages
                    html.Div([
                        html.Label([html.Span(f"Major concerns when {high} contribute \u2265"),
                                    dcc.Input(id=f"cinema_{d}_thr_high", type="number", min=0, max=100, step=1,
                                              debounce=True, value=DEFAULT_THRESHOLDS["high"],
                                              className="cinema-thr-input"),
                                    html.Span("%")], className="cinema-thr"),
                        html.Label([html.Span(f"Some concerns when {modhigh} contribute \u2265"),
                                    dcc.Input(id=f"cinema_{d}_thr_mod", type="number", min=0, max=100, step=1,
                                              debounce=True, value=DEFAULT_THRESHOLDS["moderate"],
                                              className="cinema-thr-input"),
                                    html.Span("%")], className="cinema-thr"),
                        html.Span("Otherwise: No concerns.", className="cinema-thr-else"),
                    ], id=f"cinema_{d}_thresholds", className="cinema-thresholds", style={"display": "none"}),
                ],
                className="cinema-options",
            ),
            html.Div(id=f"cinema_{d}_summary", className="cinema-summary"),
            # change the judgement of the clicked comparison
            html.Div(
                [
                    html.Span("", id=f"cinema_{d}_edit_name", className="cinema-edit-name"),
                    dcc.Dropdown(id=f"cinema_{d}_edit_value",
                                 options=[{"label": "Use the rule", "value": "rule"}] +
                                         [{"label": v, "value": str(k)} for k, v in LEVELS.items()],
                                 value="rule", clearable=False, searchable=False,
                                 className="ui-dropdown cinema-edit-select"),
                    html.Button("Done", id=f"cinema_{d}_edit_done", n_clicks=0,
                                className="ui-button-secondary cinema-edit-done"),
                    dcc.Store(id=f"cinema_{d}_edit_comp"),
                ],
                id=f"cinema_{d}_edit", className="cinema-edit", style={"display": "none"},
            ),
            # while the contributions are computed (as the "Preparing the NMA-KIT table" panel of NMA-KIT)
            html.Div([html.Span(className="cinema-spinner"),
                      html.Span([html.B("Computing the contribution matrix\u2026"), html.Br(),
                                 "The contribution of each study to each network estimate: this takes about half a "
                                 "minute to a minute for each outcome (once; then it is kept with the project)."])],
                     id=f"cinema_{d}_loading", className="cinema-loading", style={"display": "none"}),
            html.Div([html.Span(id=f"cinema_{d}_note", className="cinema-note-inline")], className="cinema-fig-tools"),
            dcc.Loading(
                html.Div(dcc.Graph(id=f"cinema-{d}-fig", figure={}, config=graph_config(spec["title"])),
                         className="cinema-fig-scroll"),
                type="circle", color="#1f8a8a",
            ),
        ],
        id=f"cinema-box-{d}",
        className="cinema-box cinema-domain-box",
    )


# ---------- imprecision (top box), heterogeneity / incoherence (bottom box): forest plots ----------
EST_TITLES = {"imp": "Imprecision", "het": "Heterogeneity", "inc": "Incoherence"}
HI_HEADS = {"het": ("Heterogeneity", "network estimates with their 95% prediction intervals"),
            "inc": ("Incoherence", "direct and indirect estimates")}


def _est_box(box):
    """Box "imp" (imprecision) or "hi" (heterogeneity / incoherence, chosen with a toggle): forest plot of the
    comparisons with the range of equivalence, the CINeMA judgements (changed by clicking a point)."""
    head = ([html.Span("Imprecision", className="cinema-box-title"),
             html.Span("network estimates and their 95% confidence intervals", className="cinema-box-sub")]
            if box == "imp" else
            [html.Span(HI_HEADS["het"][0], id="cinema_hi_title", className="cinema-box-title"),
             html.Span(HI_HEADS["het"][1], id="cinema_hi_sub", className="cinema-box-sub")])
    toggle = (None if box == "imp" else
              dcc.RadioItems(id="cinema_hi_mode", options=[{"label": "Heterogeneity", "value": "het"},
                                                           {"label": "Incoherence", "value": "inc"}],
                             value="het", inline=True, className="nma-seg cinema-hi-toggle"))
    text = ("The 95% confidence interval of each network estimate compared with the range of equivalence. Click a "
            "point to change its judgement by hand." if box == "imp" else None)
    return html.Div(
        [
            _info_button(box),
            html.Div([*_expand_buttons("domain", box),
                      graph_download_button(f"#cinema-{box}-fig", "imprecision" if box == "imp"
                                            else "heterogeneity_incoherence"),
                      zoom_buttons(f"#cinema-{box}-fig"),
                      # the rules in a figure, every situation (assets/cinema_rules)
                      panel_action("/assets/icons/rules.svg", "Rules explained", f"cinema_{box}_rules_open")],
                     className="cinema-box-actions"),
            *([toggle] if toggle is not None else []),
            html.Div(head, className="cinema-box-head"),
            html.P(text, id=f"cinema_{box}_text", className="cinema-box-text"),
            # heterogeneity: the pairwise tau2 of each direct comparison as a column (as in the Results forest plots)
            *([html.Div([daq.ToggleSwitch(id="cinema_hi_tau2", value=False, color="#1f8a8a", size=30,
                                          persistence=True, persistence_type="local"),
                         html.Span("Add (direct) comparison-specific τ²", className="cinema-tau2-label")],
                        id="cinema_hi_tau2_row", className="cinema-tau2-row")] if box == "hi" else []),
            # comparisons with only indirect evidence and no global test: major concerns (the CINeMA software) or no
            # concerns
            *([html.Div([html.Span("Comparisons with only indirect evidence, without a global inconsistency test "
                                   "(no closed loop):", className="cinema-tau2-label"),
                         dcc.RadioItems(id="cinema_inc_noloop", value=None, className="ui-choices",
                                        options=[{"label": v, "value": k} for k, v in NOLOOP_CHOICES.items()])],
                        id="cinema_inc_noloop_row", className="cinema-noloop-row",
                        style={"display": "none"})] if box == "hi" else []),
            html.Div(id=f"cinema_{box}_missing", className="cinema-missing", style={"display": "none"}),
            html.Div(id=f"cinema_{box}_summary", className="cinema-summary"),
            html.Div(
                [
                    html.Span("", id=f"cinema_{box}_edit_name", className="cinema-edit-name"),
                    dcc.Dropdown(id=f"cinema_{box}_edit_value",
                                 options=[{"label": "Use the rule", "value": "rule"}] +
                                         [{"label": v, "value": str(k)} for k, v in LEVELS.items()],
                                 value="rule", clearable=False, searchable=False,
                                 className="ui-dropdown cinema-edit-select"),
                    html.Button("Done", id=f"cinema_{box}_edit_done", n_clicks=0,
                                className="ui-button-secondary cinema-edit-done"),
                    dcc.Store(id=f"cinema_{box}_edit_comp"),
                ],
                id=f"cinema_{box}_edit", className="cinema-edit", style={"display": "none"},
            ),
            html.Div([html.Span(className="cinema-spinner"),
                      html.Span([html.B("Computing the estimates\u2026"), html.Br(),
                                 "The network, direct and indirect estimates of every comparison: a few seconds "
                                 "(once; then they are kept)."])],
                     id=f"cinema_{box}_loading", className="cinema-loading", style={"display": "none"}),
            dcc.Loading(
                html.Div(dcc.Graph(id=f"cinema-{box}-fig", figure={}, config=graph_config(
                    "Imprecision" if box == "imp" else "Heterogeneity / incoherence")), className="cinema-fig-scroll"),
                type="circle", color="#1f8a8a",
            ),
        ],
        id=f"cinema-box-{box}",
        className="cinema-box cinema-domain-box cinema-est-box",
        style={"display": "none"},
    )

info_modal = dbc.Modal(
    [
        dbc.ModalHeader(html.Div([html.Span("Help", className="ui-eyebrow"),
                                  html.H2("", id="cinema-info-title", className="nma-modal-title")])),
        dbc.ModalBody(id="cinema-info-body"),
        dbc.ModalFooter(html.Button("Close", id="cinema-info-close", n_clicks=0, className="ui-button")),
    ],
    id="cinema-info-modal", is_open=False, scrollable=True, centered=True,
    modal_class_name="nma-modal nma-help-modal",
)
# "Rules explained": the rules of imprecision, heterogeneity or incoherence in a figure with every situation
RULES_FIGS = {
    "imp": ("Imprecision", "imprecision.svg"),
    "het": ("Heterogeneity", "heterogeneity.svg"),
    "inc": ("Incoherence", "incoherence.svg"),
}
rules_modal = dbc.Modal(
    [
        dbc.ModalHeader(html.Div([html.Span("Rules explained", className="ui-eyebrow"),
                                  html.H2("", id="cinema-rules-title", className="nma-modal-title")])),
        dbc.ModalBody([
            html.P("Every possible situation and its judgement, as NMAstudio applies the rules. The figure is "
                   "illustrated with an odds ratio and a smallest worthwhile difference of 0.2 (range of "
                   "equivalence 0.80 to 1.25); your evaluation uses the effect measure and the smallest worthwhile "
                   "difference set above.", className="cinema-rules-note"),
            html.Img(id="cinema-rules-img", src="", alt="", className="cinema-rules-img"),
        ]),
        dbc.ModalFooter(html.Button("Close", id="cinema-rules-close", n_clicks=0, className="ui-button")),
    ],
    id="cinema-rules-modal", is_open=False, size="xl", scrollable=True, centered=True,
    modal_class_name="nma-modal cinema-rules-modal",
)
dash.register_page(__name__, path=EVAL_PATH, name="CINeMA evaluation", title="CINeMA evaluation")


layout = html.Div(id="cinema-eval-page", className="nma-modern cinema-page cinema-eval-page", children=[
                    dcc.Location(id="cinema_eval_location"),
                    info_modal,
                    rules_modal,
                    html.Div(
                        [
                            html.Div(
                                [
                                    # as the title box of the Results page: the project title and the protocol
                                    html.Span("CINeMA evaluation in NMAstudio", className="ui-eyebrow"),
                                    html.H2("Title not provided", id="cinema_eval_title", className="ui-heading"),
                                    html.P(
                                        [
                                            html.Span("Protocol: ", className="results-protocol-label"),
                                            # html.A so the link can be switched off (no href) when there is none
                                            html.A("Not provided", id="cinema_eval_protocol", target="_blank",
                                                   className="results-protocol-link"),
                                        ],
                                        className="ui-intro",
                                    ),
                                ],
                                className="ui-hero-text",
                            ),
                            html.Div(
                                [
                                    tutorial_button("cinemaeval", "cinema"),   # the tutorial video (tools/tutorial_videos.py)
                                    dcc.Link("\u2190 Back to CINeMA options", href="/cinema",
                                             className="ui-button-secondary cinema-back"),
                                    # Save / Load project (assets/Tabs/saveload_modal_button.py), as on Setup and Results
                                    saveload_modal,
                                ],
                                className="ui-hero-actions",
                            ),
                        ],
                        className="ui-hero ui-hero-compact cinema-eval-hero",
                    ),
                    tutorial_modal("cinemaeval", "cinema"),
                    # the demo project: small differences from its stored results
                    html.Div(id="cinema_eval_demo_note", className="cinema-missing cinema-eval-demo-note",
                             style={"display": "none"}),
                    html.Div(
                        "Load your data in Setup and run the analysis first: the evaluation uses its results.",
                        id="cinema_eval_nodata", className="cinema-empty cinema-eval-nodata",
                        style={"display": "none"},
                    ),
                    # ---------- 2. the evaluation in NMAstudio: the network graph and the domain, two boxes as on
                    # the Results page (first domain: within-study bias; the others to come) ----------
                    html.Div(
                        [
                            html.Div(
                                [
                                    # as the "Choose which results to see" box of the Results page: the domain (prominent)
                                    # and the outcome
                                    html.Div(
                                        [
                                            html.Div(html.Div([
                                                html.Label("Choose the domains to evaluate", htmlFor="cinema_domain",
                                                           className="results-choose-title"),
                                                html.Span("The boxes on the right show the domains you pick here.",
                                                          className="results-choose-hint"),
                                            ]), className="results-choose-heading"),
                                            dcc.Dropdown(
                                                id="cinema_domain",
                                                options=[{"label": "Within-study bias & indirectness",
                                                          "value": "sl"},
                                                         {"label": "Imprecision, heterogeneity & incoherence",
                                                          "value": "ihi"},
                                                         {"label": "Reporting bias (ROB-MEN)", "value": "rb"},
                                                         {"label": "Report: all domains and confidence",
                                                          "value": "rep"}],
                                                value="sl", clearable=False, searchable=False,
                                                maxHeight=320,  # every entry, without scrolling
                                                className="ui-dropdown results-select cinema-domain-select"),
                                            html.Div([
                                                html.Label("Outcome", htmlFor="cinema_outcome",
                                                           className="results-outcome-label"),
                                                dcc.Dropdown(id="cinema_outcome", options=[], value=0, clearable=False,
                                                             searchable=False,
                                                             className="ui-dropdown results-outcome-select cinema-outcome-select"),
                                            ], className="results-outcome-field"),
                                        ],
                                        className="results-choose",
                                    ),
                                    # contribution of the studies to the network estimates: used by the domains
                                    # (one setting for the whole evaluation)
                                    html.Div([html.Span("Contribution of the studies", className="cinema-field-label"),
                                              dcc.RadioItems(
                                                  id="cinema_method",
                                                  options=[{"label": "Shortest path (as in CINeMA software)",
                                                            "value": "shortestpath"},
                                                           {"label": "Random walk (Davies et al. 2022, slower)",
                                                            "value": "randomwalk"}],
                                                  value="shortestpath", inline=True,
                                                  className="nma-seg cinema-method-toggle"),  # toggle, as in NMA-KIT
                                              # the contribution matrix of the outcome and method (CSV or Excel, as
                                              # chosen on the Results page: Downloads, Tables)
                                              html.Button([html.Img(src="/assets/icons/download.png", alt=""),
                                                           "Download contribution matrix"],
                                                          id="cinema_contrib_download", n_clicks=0,
                                                          className="ui-button-secondary cinema-contrib-download",
                                                          title="Contribution (%) of each study and of each direct "
                                                                "comparison to each network estimate, for the outcome and "
                                                                "the method chosen (Excel: two sheets; CSV: two files in "
                                                                "a zip)"),
                                              dcc.Download(id="cinema_contrib_file"),
                                              dcc.Store(id="cinema_contrib_req")],
                                             className="cinema-field cinema-method-field"),
                                    # the smallest worthwhile difference of the outcome: the range of equivalence of
                                    # imprecision, heterogeneity and incoherence (kept per outcome)
                                    html.Div([
                                        html.Span("Smallest worthwhile difference", className="cinema-field-label"),
                                        # what to enter for the outcome's measure (cinema_roe_text)
                                        html.Span(id="cinema_swd_unit", className="cinema-swd-unit"),
                                        dcc.Input(id="cinema_swd", type="text", inputMode="decimal", debounce=True,
                                                  placeholder="e.g. 0.2", className="cinema-swd-input"),
                                        html.Span(id="cinema_roe_text", className="cinema-roe-text"),
                                    ], className="cinema-field cinema-swd-field"),
                                    _info_button("contrib"),
                                ],
                                className="ui-card results-controls cinema-eval-controls",
                            ),
                            # reporting bias: the general assumption about publication bias (tools/cinema_rb_ui.py)
                            rb_setup_box(),
                            html.Div(
                                [
                                    # ---- left: the network graph (same toolbar and options as the other graphs) ----
                                    html.Div(
                                        [
                                            _info_button("network"),
                                            html.Div([modal_cin, modal_edges_cin], className="network-toolbar-modals"),
                                            kt_network_tools("cin", CIN_Dropdown_graphlayout, extra=_expand_buttons("network")),
                                            cyto.Cytoscape(
                                                id="cytoscape_cinema", responsive=False, autoRefreshLayout=True,
                                                minZoom=0.2, maxZoom=3, elements=[],
                                                style={"height": "62vh", "width": "100%"},
                                                layout={"name": "circle", "animate": False, "fit": True},
                                                stylesheet=get_stylesheet(),
                                            ),
                                            # info on the clicked comparison (as on the Results page)
                                            html.Div(id="cinema-edge-info", className="results-network-selection"),
                                            html.Div(id="cin-class-legend", className="results-class-legend",
                                                     style={"display": "none"}),
                                        ],
                                        className="cinema-box cinema-network-box",
                                    ),
                                    # ---- right: the domains, one box each (within-study bias, then indirectness) ----
                                    # (separate boxes, as the top and bottom boxes of the Results page: each one is
                                    # expanded on its own)
                                    _domain_box("sl"),
                                    _domain_box("ind"),
                                    # imprecision (top), heterogeneity / incoherence (bottom, toggle)
                                    _est_box("imp"),
                                    _est_box("hi"),
                                    # reporting bias (ROB-MEN): tools/cinema_rb_ui.py
                                    rb_box("rbpw", _info_button, _expand_buttons),
                                    rb_box("rbrm", _info_button, _expand_buttons),
                                    # the report of all domains: tools/cinema_report_ui.py
                                    rep_box("rep", _info_button, _expand_buttons),
                                    rep_box("repsum", _info_button, _expand_buttons),
                                ],
                                id="cinema_eval_boxes",
                                className="cinema-eval-boxes",
                            ),
                        ],
                        id="cinema_eval_main",
                        className="cinema-eval",
                    ),
                ])


# no data yet: a note instead of the evaluation
@callback(
    Output("cinema_eval_nodata", "style"),
    Output("cinema_eval_main", "style"),
    Input("net_data_STORAGE", "data"),
    Input("number_outcomes_STORAGE", "data"),
)
def cinema_eval_has_data(net_data, n_out):
    # (the analysis run: a dataset imported but not analysed yet has no results to evaluate)
    ok = isinstance(net_data, dict) and bool(net_data.get("data")) and int(n_out or 0) > 0
    return ({"display": "none"}, {}) if ok else ({}, {"display": "none"})




def _upload_states():
    from tools.functions_cinema_eval import upload_states
    return upload_states()


def _net_df(net_data, as_analysed=True):
    """The data of the evaluation; as_analysed: the estimates of each outcome as the analysis run used them (the
    network chosen, the zero-event choices; tools/utils.analysed_data)."""
    from tools.utils import get_net_data_json, analysed_data
    df = pd.read_json(get_net_data_json(net_data), orient="split")
    return analysed_data(df, net_data) if as_analysed else df


def _state(store, d, k):
    """Settings of domain d for outcome k: rule, overrides, thresholds."""
    st = ((store or {}).get(d) or {}).get(str(k)) or {}
    thr = dict(DEFAULT_THRESHOLDS, **(st.get("thresholds") or {}))
    return {"rule": st.get("rule"), "overrides": dict(st.get("overrides") or {}), "thresholds": thr,
            **({"noloop": st["noloop"]} if st.get("noloop") else {})}


def _patch(store, parent, key, value):
    """Change one entry of the evaluation store (store[parent][key] = value; parent None: store[key] = value)
    with a partial update (dash.Patch): the callbacks writing the store at the same time (e.g. the
    contributions, which take a while, and a choice made meanwhile) do not overwrite each other's changes."""
    from dash import Patch
    if not isinstance(store, dict):
        return {key: value} if parent is None else {parent: {key: value}}
    p = Patch()
    if parent is None:
        p[key] = value
    elif isinstance(store.get(parent), dict):
        p[parent][key] = value
    else:
        p[parent] = {key: value}
    return p


def _method(store):
    """Contribution method of the whole evaluation (shortest path unless chosen otherwise)."""
    return (store or {}).get("method") or "shortestpath"


# outcomes of the analysis
@callback(
    Output("cinema_outcome", "options"),
    Output("cinema_outcome", "value"),
    Input("number_outcomes_STORAGE", "data"),
    Input("outcome_names_STORAGE", "data"),
    State("cinema_outcome", "value"),
)
def cinema_outcomes(n_out, names, current):
    n = int(n_out or 0)
    names = names if isinstance(names, list) else []
    opts = [{"label": (names[i] if i < len(names) and names[i] else f"Outcome {i + 1}"), "value": i} for i in range(n)]
    # keep the chosen outcome while it exists
    return opts, (current if isinstance(current, int) and 0 <= current < n else 0)


# the network graph of the outcome
@callback(
    Output("cytoscape_cinema", "elements"),
    Input("cinema_outcome", "value"),
    Input("cinema_eval_location", "pathname"),
    Input("net_data_STORAGE", "data"),
)
def cinema_network(out_idx, path, net_data):
    if path != EVAL_PATH or not net_data:
        raise PreventUpdate
    from tools.functions_skt_others import get_skt_elements
    try:
        # (the parts of the network the analysis run did not use: greyed)
        k = int(out_idx or 0)
        opts = ((net_data or {}).get("analysis_opts") or {}).get(str(k)) if isinstance(net_data, dict) else None
        elements = get_skt_elements(_net_df(net_data, as_analysed=False).round(3), k, opts)
    except Exception as e:
        print(f"[CINeMA] network graph: {e}")
        raise PreventUpdate
    return elements or []


# the contribution method of the whole evaluation (top bar)
@callback(
    Output("cinema_method", "value"),
    Input("cinema_eval_location", "pathname"),
    State("cinema_eval_STORAGE", "data"),
)
def cinema_method_load(_path, store):
    return _method(store)


@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Input("cinema_method", "value"),
    State("cinema_eval_STORAGE", "data"),
    prevent_initial_call=True,
)
def cinema_method_save(method, store):
    method = method or "shortestpath"
    if _method(store) == method:
        raise PreventUpdate
    return _patch(store, None, "method", method)


# contributions of the studies (R, about half a minute) and their split for each domain: once per outcome, method
# and data, then kept (the contributions are shared by the domains)
@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Output("cinema_sl_note", "children", allow_duplicate=True),
    Output("cinema_ind_note", "children", allow_duplicate=True),
    Input("cinema_eval_location", "pathname"),
    Input("cinema_outcome", "value"),
    Input("cinema_method", "value"),
    State("net_data_STORAGE", "data"),
    State("cinema_eval_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
    running=[(Output(f"cinema_{d}_loading", "style"), {}, {"display": "none"}) for d in DOMAINS],
)
def cinema_contributions(path, out_idx, method, net_data, store):
    if path != EVAL_PATH or not net_data:
        raise PreventUpdate
    from dash import Patch
    from tools.functions_cinema_eval import fingerprint, study_contributions, study_levels, rob_split
    k = int(out_idx or 0)
    method = method or "shortestpath"
    df = _net_df(net_data)
    if f"TE{k + 1}" not in df.columns:
        raise PreventUpdate
    split = (store or {}).get("split") or {}
    todo = {}
    for d in DOMAINS:
        fp = fingerprint(df, k, method, d)
        if (split.get(f"{d}|{k}|{method}") or {}).get("fp") != fp:
            todo[d] = fp
    if not todo:
        raise PreventUpdate
    try:
        contrib = study_contributions(df, k, method)
    except Exception as e:
        print(f"[CINeMA] contributions: {e}")
        msg = f"The contributions could not be computed: {e}"
        return no_update, msg, msg
    entries = {f"{d}|{k}|{method}": {"fp": fp, "rows": rob_split(contrib, study_levels(df, k, d))}
               for d, fp in todo.items()}
    if not isinstance(store, dict):
        return {"split": entries}, "", ""
    p = Patch()
    if isinstance(store.get("split"), dict):
        for key, v in entries.items():
            p["split"][key] = v
    else:
        p["split"] = entries
    return p, "", ""


def _register_domain(d):
    """The callbacks of the box of domain d."""

    # the rule and the thresholds of the outcome (kept per outcome)
    @callback(
        Output(f"cinema_{d}_rule", "value"),
        Output(f"cinema_{d}_thr_high", "value"),
        Output(f"cinema_{d}_thr_mod", "value"),
        Input("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
    )
    def load(out_idx, store):
        st = _state(store, d, int(out_idx or 0))
        return st["rule"], st["thresholds"]["high"], st["thresholds"]["moderate"]

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input(f"cinema_{d}_rule", "value"),
        Input(f"cinema_{d}_thr_high", "value"),
        Input(f"cinema_{d}_thr_mod", "value"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def save(rule, thr_high, thr_mod, out_idx, store):
        k = str(int(out_idx or 0))
        st = _state(store, d, k)
        thr = {"high": st["thresholds"]["high"] if thr_high is None else max(0, min(100, float(thr_high))),
               "moderate": st["thresholds"]["moderate"] if thr_mod is None else max(0, min(100, float(thr_mod)))}
        if st["rule"] == rule and st["thresholds"] == thr:
            raise PreventUpdate
        st.update(rule=rule, thresholds=thr)
        return _patch(store, d, k, st)

    # the two percentages: only with the rule "Thresholds"
    @callback(Output(f"cinema_{d}_thresholds", "style"), Input(f"cinema_{d}_rule", "value"))
    def thresholds_shown(rule):
        return {} if rule == "threshold" else {"display": "none"}

    # the bars and the judgements of the comparisons shown (all, or those selected in the network graph)
    @callback(
        Output(f"cinema-{d}-fig", "figure"),
        Output(f"cinema_{d}_summary", "children"),
        Output(f"cinema_{d}_missing", "children"),
        Output(f"cinema_{d}_missing", "style"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input(f"cinema_{d}_rule", "value"),
        Input("cinema_method", "value"),
        Input("cytoscape_cinema", "selectedNodeData"),
        Input("cytoscape_cinema", "selectedEdgeData"),
        State("net_data_STORAGE", "data"),
        State("outcome_names_STORAGE", "data"),
    )
    def figure(store, out_idx, rule, method, nodes, edges, net_data, names):
        from tools.functions_cinema_eval import (fingerprint, selected_comparisons, study_limitations_figure,
                                                 summary_counts, domain_column, LEVEL_COLOURS)
        import plotly.graph_objects as go
        if not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        method = method or "shortestpath"
        empty = go.Figure().update_layout(height=120, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                          xaxis=dict(visible=False), yaxis=dict(visible=False))
        hidden = {"display": "none"}
        try:
            df = _net_df(net_data)
        except Exception:
            raise PreventUpdate
        if domain_column(df, k, d) is None:
            names = names if isinstance(names, list) else []
            name = names[k] if k < len(names) and names[k] else f"outcome {k + 1}"
            what = DOMAINS[d]["what"]
            note = [html.Span("i", className="cinema-missing-icon"),
                    html.Span([f"No {what} was given for {name} in the data import. Choose the column of the "
                               f"{what} of the studies (“{what.capitalize()} (optional)”) in ",
                               dcc.Link("Setup", href="/setup?edit=1"), " to evaluate this domain."])]
            return empty, "", note, {}
        entry = ((store or {}).get("split") or {}).get(f"{d}|{k}|{method}") or {}
        if not entry.get("rows") or entry.get("fp") != fingerprint(df, k, method, d):
            return empty, "", "", hidden
        rows = entry["rows"]
        st = _state(store, d, k)
        overrides, thresholds = st["overrides"], st["thresholds"]
        show = selected_comparisons(rows, nodes, edges)
        fig = study_limitations_figure(rows, rule, overrides, show, thresholds, what=DOMAINS[d]["what"])
        counts = summary_counts(rows, rule, overrides, show, thresholds)
        chips = []
        if rule or overrides:
            for lvl, name in LEVELS.items():
                chips.append(html.Span([html.B(counts[lvl]), f" {name.lower()}"], className="cinema-chip",
                                       style={"color": LEVEL_COLOURS[lvl], "borderColor": LEVEL_COLOURS[lvl]}))
        else:
            # the usual red-orange note: easy to see that a choice is needed
            chips.append(html.Div([html.Span("i", className="cinema-missing-icon"),
                                   html.Span("Choose a rule above to make the judgements.")],
                                  className="cinema-missing cinema-rule-hint"))
        return fig, chips, "", hidden

    # click a bar: change its judgement (or back to the rule)
    @callback(
        Output(f"cinema_{d}_edit", "style"),
        Output(f"cinema_{d}_edit_name", "children"),
        Output(f"cinema_{d}_edit_value", "value"),
        Output(f"cinema_{d}_edit_comp", "data"),
        Input(f"cinema-{d}-fig", "clickData"),
        Input(f"cinema_{d}_edit_done", "n_clicks"),
        Input("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def edit_open(click, _done, out_idx, store):
        from tools.functions_cinema_eval import comparison_label
        if ctx.triggered_id != f"cinema-{d}-fig":
            return {"display": "none"}, "", "rule", None
        try:
            comp = click["points"][0]["customdata"]
        except (TypeError, KeyError, IndexError):
            raise PreventUpdate
        own = _state(store, d, int(out_idx or 0))["overrides"].get(comp)
        return {}, f"Judgement of {comparison_label(comp)}:", (str(own) if own else "rule"), comp

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input(f"cinema_{d}_edit_value", "value"),
        State(f"cinema_{d}_edit_comp", "data"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def edit_save(value, comp, out_idx, store):
        if not comp:
            raise PreventUpdate
        k = str(int(out_idx or 0))
        st = _state(store, d, k)
        old = st["overrides"].get(comp)
        if value in (None, "rule"):
            if old is None:
                raise PreventUpdate
            st["overrides"].pop(comp, None)
        else:
            if old == int(value):
                raise PreventUpdate
            st["overrides"][comp] = int(value)
        return _patch(store, d, k, st)


for _d in DOMAINS:
    _register_domain(_d)


# "Go to the domain": the page scrolls to the box of the chosen domain
clientside_callback(
    """
    function(d) {
        if (!d) { return window.dash_clientside.no_update; }
        var box = document.getElementById('cinema-box-' + d);
        if (box) { setTimeout(function() { box.scrollIntoView({behavior: 'smooth', block: 'start'}); }, 50); }
        return window.dash_clientside.no_update;
    }
    """,
    Output("cinema_domain", "title"),
    Input("cinema_domain", "value"),
    prevent_initial_call=True,
)


# the clicked comparison under the network graph: "A vs B: n studies" (as on the Results page)
@callback(
    Output("cinema-edge-info", "children"),
    Input("cytoscape_cinema", "selectedEdgeData"),
)
def cinema_edge_info(edges):
    if edges:
        e = edges[0]
        try:
            n = int(float(e.get("weight_lab")))
            studies = f"{n} " + ("studies" if n != 1 else "study")
        except (TypeError, ValueError):
            studies = ""
        text = f"{str(e.get('source', '')).upper()} vs {str(e.get('target', '')).upper()}"
        return text + (f": {studies}" if studies else "")
    return html.Span("Click on an edge to see the number of studies in this comparison",
                     className="results-network-selection-hint")


# the "i" buttons: the help window of their box
@callback(
    Output("cinema-info-modal", "is_open"),
    Output("cinema-info-title", "children"),
    Output("cinema-info-body", "children"),
    Input({"type": "cinema-info-button", "index": ALL}, "n_clicks"),
    Input("cinema-info-close", "n_clicks"),
    prevent_initial_call=True,
)
def cinema_info(_buttons, _close):
    trig = ctx.triggered_id
    if trig == "cinema-info-close":
        return False, no_update, no_update
    if not isinstance(trig, dict) or not ctx.triggered or not ctx.triggered[0]["value"]:
        raise PreventUpdate
    title, body = _info_content(trig["index"])
    return True, title, body


# "Rules explained": the figure of the box (the bottom box: heterogeneity or incoherence, as its toggle)
@callback(
    Output("cinema-rules-modal", "is_open"),
    Output("cinema-rules-title", "children"),
    Output("cinema-rules-img", "src"),
    Output("cinema-rules-img", "alt"),
    Input("cinema_imp_rules_open", "n_clicks"),
    Input("cinema_hi_rules_open", "n_clicks"),
    Input("cinema-rules-close", "n_clicks"),
    State("cinema_hi_mode", "value"),
    prevent_initial_call=True,
)
def cinema_rules(_imp, _hi, _close, hi_mode):
    trig = ctx.triggered_id
    if trig == "cinema-rules-close":
        return False, no_update, no_update, no_update
    if not ctx.triggered or not ctx.triggered[0]["value"]:
        raise PreventUpdate
    title, fig = RULES_FIGS["imp" if trig == "cinema_imp_rules_open" else (hi_mode or "het")]
    return True, title, f"/assets/cinema_rules/{fig}", f"{title}: the rules of the judgements, every situation"


# "Expand window" / "Reduce window": the network box or the domain boxes across the full width (the other below),
# then the graph and the charts are drawn again at their new size
clientside_callback(
    """
    function() {
        var trig = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || '';
        var el0 = document.getElementById('cinema_eval_boxes');
        var now = el0 ? el0.className : '';
        var has = function (c) { return (' ' + now + ' ').indexOf(' ' + c + ' ') >= 0; };
        var top = has('expand-top'), bottom = has('expand-bottom'), net = has('expand-network');
        var m = trig.match(/cinema-(?:expand|reduce)-domain-([a-z]+)/);
        var d = m ? m[1] : null;
        var isTop = d === 'sl' || d === 'imp' || d === 'rbpw' || d === 'rep';
        // the network graph alone across the full width; the two boxes on the right each expand and reduce on their
        // own (both can be expanded, as on the Results page)
        if (trig.indexOf('cinema-expand-network') === 0) { net = true; top = false; bottom = false; }
        else if (trig.indexOf('cinema-reduce-network') === 0) { net = false; }
        else if (trig.indexOf('cinema-expand-domain') === 0 && d) { net = false; if (isTop) { top = true; } else { bottom = true; } }
        else if (trig.indexOf('cinema-reduce-domain') === 0 && d) { if (isTop) { top = false; } else { bottom = false; } }
        var cls = 'cinema-eval-boxes' + (net ? ' expand-network' : '') + (top ? ' expand-top' : '') +
                  (bottom ? ' expand-bottom' : '');
        setTimeout(function() {
            window.dispatchEvent(new Event('resize'));
            var el = document.getElementById('cytoscape_cinema');
            var cy = el && el._cyreg && el._cyreg.cy;
            if (cy) { cy.resize(); cy.fit(undefined, 30); }
            var box = document.getElementById(d ? 'cinema-box-' + d : 'cytoscape_cinema');
            if (box) { box.scrollIntoView({behavior: 'smooth', block: 'start'}); }
        }, 120);
        return cls;
    }
    """,
    Output("cinema_eval_boxes", "className"),
    Input("cinema-expand-network", "n_clicks"),
    Input("cinema-reduce-network", "n_clicks"),
    [Input(f"cinema-{w}-domain-{d}", "n_clicks") for d in list(DOMAINS) + ["imp", "hi", "rbpw", "rbrm", "rep", "repsum"]
     for w in ("expand", "reduce")],
    prevent_initial_call=True,
)


# the project title and the protocol in the title box (as on the Results page)
@callback(
    Output("cinema_eval_title", "children"),
    Output("cinema_eval_protocol", "href"),
    Output("cinema_eval_protocol", "children"),
    Input("project_title_STORAGE", "data"),
    Input("protocol_link_STORAGE", "data"),
)
def cinema_eval_title(title, protocol):
    title = title.strip() if isinstance(title, str) and title.strip() else "Title not provided"
    if isinstance(protocol, str) and protocol.strip():
        link = protocol.strip()
        return title, link, (link if len(link) <= 60 else link[:57] + "...")
    return title, None, "Not provided"  # no protocol: plain text, not a link


# "Download contribution matrix": the file type chosen on the Results page (Tables: CSV / Excel), then the file
clientside_callback(
    """
    function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        return {fmt: window.nmaTableFormat ? window.nmaTableFormat() : 'csv', ts: Date.now()};
    }
    """,
    Output("cinema_contrib_req", "data"),
    Input("cinema_contrib_download", "n_clicks"),
    prevent_initial_call=True,
)


@callback(
    Output("cinema_contrib_file", "data"),
    Input("cinema_contrib_req", "data"),
    State("cinema_outcome", "value"),
    State("cinema_method", "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=True,
    running=[(Output("cinema_contrib_download", "disabled"), True, False)],
)
def cinema_contrib_download(req, out_idx, method, net_data, names):
    if not isinstance(req, dict) or not net_data:
        raise PreventUpdate
    import io
    from tools.functions_cinema_eval import study_contributions, contribution_matrix
    k = int(out_idx or 0)
    method = method or "shortestpath"
    df = _net_df(net_data)
    if f"TE{k + 1}" not in df.columns:
        raise PreventUpdate
    from tools.functions_cinema_eval import contribution_matrix_direct
    contrib = study_contributions(df, k, method)  # computed once, then kept
    # per study and per direct comparison: two sheets (Excel) or two CSV files in a zip
    tables = [("Per study", "per_study", contribution_matrix(contrib))]
    md = contribution_matrix_direct(contrib)
    if md is not None:
        tables.append(("Per direct comparison", "per_direct_comparison", md))
    names = names if isinstance(names, list) else []
    name = names[k] if k < len(names) and names[k] else f"outcome{k + 1}"
    base = "contribution_matrix_" + "".join(ch if ch.isalnum() else "_" for ch in str(name)) + f"_{method}"
    if req.get("fmt") == "xlsx":
        def to_xlsx(buf):
            with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
                for sheet, _, m in tables:
                    m.to_excel(w, index=False, sheet_name=sheet)
                    w.sheets[sheet].freeze_panes(1, 1)
        return dcc.send_bytes(to_xlsx, f"{base}.xlsx")
    import zipfile

    def to_zip(buf):
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for _, suffix, m in tables:
                z.writestr(f"{base}_{suffix}.csv", m.to_csv(index=False))
    return dcc.send_bytes(to_zip, f"{base}.zip")


# =====================================================================================================================
# Imprecision, heterogeneity, incoherence (tools/functions_cinema_eval.py: estimates, CINeMA's rules, forest plots)
# =====================================================================================================================

# the domains of the menu: within-study bias & indirectness, or imprecision & heterogeneity / incoherence
@callback(
    Output("cinema-box-sl", "style"),
    Output("cinema-box-ind", "style"),
    Output("cinema-box-imp", "style"),
    Output("cinema-box-hi", "style"),
    Output("cinema-box-rbpw", "style"),
    Output("cinema-box-rbrm", "style"),
    Output("cinema_rb_setup_box", "style"),
    Output("cinema-box-rep", "style"),
    Output("cinema-box-repsum", "style"),
    Input("cinema_domain", "value"),
)
def cinema_domain_group(group):
    on, off = {}, {"display": "none"}
    if group == "ihi":
        return off, off, on, on, off, off, off, off, off
    if group == "rb":
        return off, off, off, off, on, on, on, off, off
    if group == "rep":
        return off, off, off, off, off, off, off, on, on
    return on, on, off, off, off, off, off, off, off


# the smallest worthwhile difference of the outcome (kept per outcome) and the range of equivalence it gives
@callback(
    Output("cinema_swd", "value"),
    Input("cinema_outcome", "value"),
    State("cinema_eval_STORAGE", "data"),
)
def cinema_swd_load(out_idx, store):
    """The value set here for the outcome, else the one typed in NMA-KIT (cinema_eval_STORAGE "kt_swd") as default."""
    k = str(int(out_idx or 0))
    return ((store or {}).get("swd") or {}).get(k) or ((store or {}).get("kt_swd") or {}).get(k)


@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Input("cinema_swd", "value"),
    State("cinema_outcome", "value"),
    State("cinema_eval_STORAGE", "data"),
    prevent_initial_call=True,
)
def cinema_swd_save(value, out_idx, store):
    k = str(int(out_idx or 0))
    if ((store or {}).get("swd") or {}).get(k) == value:
        raise PreventUpdate
    return _patch(store, "swd", k, value)


def _sm(df, k):
    col = f"effect_size{k + 1}"
    return str(df[col].dropna().iloc[0]) if col in df.columns and df[col].notna().any() else ""


@callback(
    Output("cinema_roe_text", "children"),
    Output("cinema_swd_unit", "children"),
    Output("cinema_swd", "placeholder"),
    Input("cinema_swd", "value"),
    Input("cinema_outcome", "value"),
    State("net_data_STORAGE", "data"),
)
def cinema_roe_text(value, out_idx, net_data):
    """The range of equivalence, and what to enter for the outcome's measure: ratio measures take a relative change as
    a proportion (0.2 = 20%, as in NMA-KIT), the others a difference on the scale of the measure."""
    from tools.functions_cinema_eval import range_of_equivalence, RATIO_MEASURES
    if not net_data:
        raise PreventUpdate
    sm = _sm(_net_df(net_data), int(out_idx or 0))
    ratio = sm in RATIO_MEASURES
    unit = ("relative change as a proportion: 0.2 = 20%" if ratio else
            f"absolute difference on the {sm} scale" if sm else "absolute difference")
    placeholder = "e.g. 0.2" if ratio else "e.g. 0.5"
    roe = range_of_equivalence(value, sm)
    if roe is None:
        if value in (None, ""):
            text = ("Not set (e.g. 0.2 for a 20% relative change: 0.80 to 1.25)" if ratio else
                    "Not set (e.g. 0.5 for -0.5 to 0.5)")
        else:
            text = ("Not usable: enter a proportion between 0 and 1 (e.g. 0.2 for 20%, not 20)" if ratio else
                    "Not usable: enter a positive number")
        return text, unit, placeholder
    x = float(str(value).strip().replace(",", "."))
    pct = f"{x * 100:.4g}% relative change: " if ratio else ""
    return f"{pct}range of equivalence {roe[0]:.2f} to {roe[1]:.2f} ({sm})", unit, placeholder


# the estimates of every comparison (R, a few seconds; then kept)
@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Input("cinema_eval_location", "pathname"),
    Input("cinema_outcome", "value"),
    Input("cinema_domain", "value"),
    # (SIDDE finishing: its direct and indirect estimates, then the incoherence)
    Input("sidde_jobs_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("cinema_eval_STORAGE", "data"),
    State("results_source_STORAGE", "data"), State("forest_data_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"), State("consistency_data_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
    running=[(Output(f"cinema_{b}_loading", "style"), {}, {"display": "none"}) for b in ("imp", "hi")],
)
def cinema_estimates(path, out_idx, group, sidde_jobs, net_data, store, source, forest, netsplit_all, consistency):
    if path != EVAL_PATH or group != "ihi" or not net_data:
        raise PreventUpdate
    from tools.functions_cinema_eval import (effective_estimates, contrib_fingerprint, uploaded_results,
                                             uploaded_fingerprint)
    k = int(out_idx or 0)
    df = _net_df(net_data)
    if f"TE{k + 1}" not in df.columns:
        raise PreventUpdate
    # the results of the Results page (imported, or of the analysis run): used where they have the value
    uploaded = uploaded_results(source, forest, netsplit_all, consistency, k, sidde_jobs)
    base = contrib_fingerprint(df, k, "estimates-v3")
    fp = base + uploaded_fingerprint(uploaded)
    if (((store or {}).get("est") or {}).get(str(k)) or {}).get("fp") == fp:
        raise PreventUpdate
    try:
        est, used = effective_estimates(df, k, uploaded)
    except Exception as e:
        print(f"[CINeMA] estimates: {e}")
        raise PreventUpdate
    rows = est.where(pd.notna(est), None).to_dict("records")
    return _patch(store, "est", str(k), {"fp": fp, "base": base, "used": used, "rows": rows,
                                         "own": bool(uploaded and uploaded.get("own"))})


def _est_figure(store, out_idx, swd, nodes, edges, net_data, mode, tau2=None):
    """(figure, summary chips, note) of a box of imprecision / heterogeneity / incoherence."""
    from tools.functions_cinema_eval import (contrib_fingerprint, estimates_figure, estimate_counts,
                                             range_of_equivalence, selected_comparisons, LEVEL_COLOURS)
    import plotly.graph_objects as go
    empty = go.Figure().update_layout(height=120, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                      xaxis=dict(visible=False), yaxis=dict(visible=False))
    k = int(out_idx or 0)
    df = _net_df(net_data)
    entry = ((store or {}).get("est") or {}).get(str(k)) or {}
    if not entry.get("rows") or (entry.get("base") or entry.get("fp")) != contrib_fingerprint(df, k, "estimates-v3"):
        return empty, "", ""
    rows = entry["rows"]
    if mode == "inc":   # (only indirect evidence without a global test: the choice of the box)
        from tools.functions_cinema_eval import with_noloop
        rows = with_noloop(rows, _state(store, "inc", k).get("noloop"))
    sm = _sm(df, k)
    roe = range_of_equivalence(swd, sm)
    show = selected_comparisons(rows, nodes, edges)
    overrides = _state(store, mode, k)["overrides"]
    fig = estimates_figure(rows, mode, roe, sm, show, overrides, tau2=tau2)
    chips = []
    if roe is not None or mode == "inc" or overrides:
        counts = estimate_counts(rows, mode, roe, show, overrides, sm)
        for lvl, name in LEVELS.items():
            chips.append(html.Span([html.B(counts[lvl]), f" {name.lower()}"], className="cinema-chip",
                                   style={"color": LEVEL_COLOURS[lvl], "borderColor": LEVEL_COLOURS[lvl]}))
    lines = []
    if roe is None:
        lines.append(html.Div("Set the smallest worthwhile difference of this outcome in the top box: the range of "
                              "equivalence it gives is needed to make the judgements" +
                              (" (comparisons with direct and indirect evidence and SIDE p < 0.10)." if mode == "inc"
                               else ".")))
    if mode == "inc" and any(r.get("split_wait") is True for r in rows):
        lines.append(html.Div("SIDDE is still running for this outcome: the incoherence is judged when it has "
                              "finished, with its direct and indirect estimates (this box updates by itself)."))
    if entry.get("used"):
        from tools.functions_cinema_eval import uploaded_note
        lines.append(html.Div(uploaded_note(entry["used"], entry.get("own")), className="cinema-rb-note-secondary"))
    note = [html.Span("i", className="cinema-missing-icon"), html.Div(lines, className="cinema-rb-note-lines")] \
        if lines else ""
    return fig, chips, note


@callback(
    Output("cinema-imp-fig", "figure"),
    Output("cinema_imp_summary", "children"),
    Output("cinema_imp_missing", "children"),
    Output("cinema_imp_missing", "style"),
    Input("cinema_eval_STORAGE", "data"),
    Input("cinema_outcome", "value"),
    Input("cinema_swd", "value"),
    Input("cytoscape_cinema", "selectedNodeData"),
    Input("cytoscape_cinema", "selectedEdgeData"),
    Input("cinema_domain", "value"),
    State("net_data_STORAGE", "data"),
)
def cinema_imp_figure(store, out_idx, swd, nodes, edges, group, net_data):
    if group != "ihi" or not net_data:
        raise PreventUpdate
    fig, chips, note = _est_figure(store, out_idx, swd, nodes, edges, net_data, "imp")
    return fig, chips, note, ({} if note else {"display": "none"})


@callback(
    Output("cinema-hi-fig", "figure"),
    Output("cinema_hi_summary", "children"),
    Output("cinema_hi_missing", "children"),
    Output("cinema_hi_missing", "style"),
    Output("cinema_hi_text", "children"),
    Output("cinema_hi_title", "children"),
    Output("cinema_hi_sub", "children"),
    Output("cinema_hi_tau2_row", "style"),
    Output("cinema_inc_noloop_row", "style"),
    Output("cinema_inc_noloop", "value"),
    Input("cinema_eval_STORAGE", "data"),
    Input("cinema_outcome", "value"),
    Input("cinema_swd", "value"),
    Input("cytoscape_cinema", "selectedNodeData"),
    Input("cytoscape_cinema", "selectedEdgeData"),
    Input("cinema_domain", "value"),
    Input("cinema_hi_mode", "value"),
    Input("cinema_hi_tau2", "value"),
    State("net_data_STORAGE", "data"),
    State("forest_data_prws_STORAGE", "data"),
)
def cinema_hi_figure(store, out_idx, swd, nodes, edges, group, mode, add_tau2, net_data, pw_data):
    from tools.functions_cinema_eval import pairwise_tau2
    if group != "ihi" or not net_data:
        raise PreventUpdate
    mode = mode or "het"
    k = int(out_idx or 0)
    tau2 = None
    if mode == "het" and add_tau2:
        tau2 = pairwise_tau2(pw_data[k]) if isinstance(pw_data, list) and k < len(pw_data) and pw_data[k] else {}
    fig, chips, note = _est_figure(store, out_idx, swd, nodes, edges, net_data, mode, tau2)
    text = ("The 95% confidence interval and the 95% prediction interval of each network estimate compared with "
            "the range of equivalence. Click a point to change its judgement by hand." if mode == "het" else
            "The direct and indirect estimates of each comparison, the p-value of direct vs indirect evidence (SIDE or "
            "SIDDE), or the p-value of the global inconsistency test (as on the Results page) for comparisons with only "
            "indirect evidence; only direct evidence: no concerns. Click a point to change its judgement by hand.")
    # (incoherence, comparisons with only indirect evidence without a global test: the choice for them)
    from tools.functions_cinema_eval import no_global_test, NOLOOP_DEFAULT
    entry = ((store or {}).get("est") or {}).get(str(k)) or {}
    loopless = mode == "inc" and any(no_global_test(r) and not r.get("split_wait")
                                     for r in (entry.get("rows") or []))
    noloop = _state(store, "inc", k).get("noloop") or NOLOOP_DEFAULT
    return (fig, chips, note, ({} if note else {"display": "none"}), text, *HI_HEADS[mode],
            {} if mode == "het" else {"display": "none"}, {} if loopless else {"display": "none"}, noloop)


@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Input("cinema_inc_noloop", "value"),
    State("cinema_outcome", "value"),
    State("cinema_eval_STORAGE", "data"),
    prevent_initial_call=True,
)
def cinema_noloop_save(value, out_idx, store):
    """Incoherence of the comparisons with only indirect evidence without a global test: the choice, per outcome."""
    from tools.functions_cinema_eval import NOLOOP_CHOICES, NOLOOP_DEFAULT
    if value not in NOLOOP_CHOICES:
        raise PreventUpdate
    k = str(int(out_idx or 0))
    st = _state(store, "inc", k)
    if (st.get("noloop") or NOLOOP_DEFAULT) == value:
        raise PreventUpdate
    st["noloop"] = value
    return _patch(store, "inc", k, st)


def _register_est_edit(box):
    """Click a point of the box's forest plot: change the judgement of the comparison (or back to the rule)."""

    @callback(
        Output(f"cinema_{box}_edit", "style"),
        Output(f"cinema_{box}_edit_name", "children"),
        Output(f"cinema_{box}_edit_value", "value"),
        Output(f"cinema_{box}_edit_comp", "data"),
        Input(f"cinema-{box}-fig", "clickData"),
        Input(f"cinema_{box}_edit_done", "n_clicks"),
        Input("cinema_outcome", "value"),
        Input("cinema_hi_mode", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def edit_open(click, _done, out_idx, hi_mode, store):
        from tools.functions_cinema_eval import comparison_label
        if ctx.triggered_id != f"cinema-{box}-fig":
            return {"display": "none"}, "", "rule", None
        try:
            comp = click["points"][0]["customdata"]
        except (TypeError, KeyError, IndexError):
            raise PreventUpdate
        if not comp:
            raise PreventUpdate
        mode = "imp" if box == "imp" else (hi_mode or "het")
        own = _state(store, mode, int(out_idx or 0))["overrides"].get(comp)
        return ({}, f"{EST_TITLES[mode]} of {comparison_label(comp)}:", (str(own) if own else "rule"), comp)

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input(f"cinema_{box}_edit_value", "value"),
        State(f"cinema_{box}_edit_comp", "data"),
        State("cinema_outcome", "value"),
        State("cinema_hi_mode", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def edit_save(value, comp, out_idx, hi_mode, store):
        if not comp:
            raise PreventUpdate
        mode = "imp" if box == "imp" else (hi_mode or "het")
        k = str(int(out_idx or 0))
        st = _state(store, mode, k)
        old = st["overrides"].get(comp)
        if value in (None, "rule"):
            if old is None:
                raise PreventUpdate
            st["overrides"].pop(comp, None)
        else:
            if old == int(value):
                raise PreventUpdate
            st["overrides"][comp] = int(value)
        return _patch(store, mode, k, st)


for _b in ("imp", "hi"):
    _register_est_edit(_b)


# reporting bias (ROB-MEN): the callbacks of its two boxes
def _selected(rows, nodes, edges):
    from tools.functions_cinema_eval import selected_comparisons
    return selected_comparisons(rows, nodes, edges)


register_rb(_net_df, _selected)
register_rep(_net_df, _selected)


@callback(
    Output("cinema_eval_demo_note", "children"),
    Output("cinema_eval_demo_note", "style"),
    Input("forest_data_STORAGE", "data"),
)
def cinema_eval_demo_note(forest_data):
    from tools.functions_cinema_eval import is_demo_results, DEMO_NOTE
    if not is_demo_results(forest_data):
        return [], {"display": "none"}
    return [html.Span("!", className="cinema-missing-icon"), html.Span(DEMO_NOTE)], {}


register_tutorial("cinemaeval", "cinema")   # the "Watch how" button of the header (tools/tutorial_videos.py)

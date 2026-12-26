"""CINeMA evaluation in NMAstudio (pages/cinema_evaluation.py): the reporting bias domain, following ROB-MEN.

Two boxes (domain menu "Reporting bias"): the Pairwise comparisons table (top) and the ROB-MEN table (bottom).
Judgements are kept in cinema_eval_STORAGE["rb"][outcome] = {
    "pw": {"A:B": {"q1": "Yes"|"No", "q2": "Yes"|"No", "wfav": treatment, "across": "no"|"fav:<treatment>"}},
    "rm": {"A:B": {"contr": value, "sse": value, "overall": 1|2|3}},   (changes of the proposals / of the rule)
    "thr": percentage points}
Calculations: tools/functions_cinema_rb.py. Grid dropdowns: assets/cinema_rb_grid.js.
"""

from tools.effect_measures import is_ratio
import dash_ag_grid as dag
import dash_bootstrap_components as dbc
import pandas as pd
from dash import html, dcc, callback, Input, Output, State, ALL, ctx, no_update
from dash.exceptions import PreventUpdate

from tools.functions_cinema_eval import LEVEL_COLOURS
from tools.functions_cinema_rb import (DEFAULT_RB_THRESHOLD, RB_LEVELS, GROUPS, pkey, rkey, judgement_label,
                                       label_judgement, contribution_label, smallstudy_label, label_value)

RB_BOXES = ("rbpw", "rbrm")
_PW_TEXT = ("Step 1 of 2. Judge, for every pair of interventions, whether results may be missing because of what they "
            "showed. Start with your general assumption about publication bias (the box above): the table is filled "
            "in from it and from the data, and you only review and change what needs it. Click a comparison (or an edge of the "
            "network graph) to see its details and answer its questions.")
_RM_TEXT = ("Step 2 of 2. The risk of bias of every network estimate follows from step 1, the contribution matrix and "
            "a network meta-regression for small-study effects. Each row says why; the proposals and the overall level "
            "can be changed in the table.")

_GRID_STYLE = {"height": "62vh", "width": "100%"}
_DEFAULT_COL = {"resizable": True, "sortable": True, "wrapHeaderText": True, "autoHeaderHeight": True,
                "suppressMovable": True, "cellStyle": {"lineHeight": "1.35", "whiteSpace": "normal",
                                                        "wordBreak": "break-word", "display": "flex",
                                                        "alignItems": "center", "overflow": "hidden"}}
# fixed row heights (text wraps inside, long texts in a tooltip): automatic heights made the browser measure every
# row and froze the page for seconds when the tables were drawn
_ROW_HEIGHT = 58
_JUDGE_CLASSES = {"rb-cell-no": "params.value === 'No bias detected'",
                  "rb-cell-fav": "params.value && params.value.indexOf('Suspected bias favouring') === 0"}


def _pw_columns():
    sel = "agSelectCellEditor"
    return [
        {"field": "group", "headerName": "Group", "width": 92, "pinned": "left",
         "headerTooltip": "A: observed for this outcome · B: observed for other outcomes only · C: unobserved",
         "tooltipField": "group_name"},
        {"field": "comparison", "headerName": "Comparison (click for details)", "width": 160, "pinned": "left",
         "cellClass": "rb-link"},
        {"field": "rep", "headerName": "Studies reporting this outcome (participants)", "width": 130},
        {"field": "ident", "headerName": "Studies identified in the review (participants)", "width": 130},
        {"field": "egger", "headerName": "Small-study test (≥ 10 studies)", "width": 150,
         "headerTooltip": "Egger's test for the studies of the comparison (at least 10 studies)"},
        {"headerName": "Within-study assessment of bias (selective outcome reporting)", "children": [
            {"field": "q1", "headerName": "1. Results unavailable because of their p-value, size or direction?",
             "width": 150, "editable": {"function": "params.data.group !== 'C'"}, "cellEditor": sel,
             "cellEditorParams": {"values": ["", "Yes", "No"]},
             "headerTooltip": "Was there any eligible study for which results for the outcome of interest were "
                              "unavailable, likely because of the p-value, magnitude or direction of the result?",
             "cellClass": {"function": "params.data.group !== 'C' ? 'rb-editable' : ''"}},
            {"field": "q2", "headerName": "2. Enough missing to change the pooled result notably?", "width": 140,
             "editable": {"function": "params.data.group !== 'C' && params.data.q1 === 'Yes'"},
             "cellEditor": sel, "cellEditorParams": {"values": ["", "Yes", "No"]},
             "headerTooltip": "(If Yes to question 1) Was the amount of information omitted from the synthesis "
                              "sufficient to have a notable effect on the magnitude of the synthesised result?",
             "cellClass": {"function": "params.data.group !== 'C' && params.data.q1 === 'Yes' ? 'rb-editable' : ''"}},
            {"field": "wfav", "headerName": "Missing results favour", "width": 120,
             "editable": {"function": "params.data.q1 === 'Yes' && params.data.q2 === 'Yes'"},
             "cellEditor": sel, "cellEditorParams": {"function": "rbFavValues(params)"},
             "cellClass": {"function": "params.data.q1 === 'Yes' && params.data.q2 === 'Yes' ? 'rb-editable' : ''"}},
            {"field": "within", "headerName": "Within-study judgement", "width": 150, "tooltipField": "within_tip",
             "cellClassRules": dict(_JUDGE_CLASSES, **{"rb-from-rule": "params.data.within_src === 'auto'"})},
        ]},
        {"field": "across", "headerName": "Across-study assessment of bias (publication bias)", "width": 190,
         "editable": True, "cellEditor": sel, "cellEditorParams": {"function": "rbAcrossValues(params)"},
         "cellClass": "rb-editable", "tooltipField": "across_tip",
         "cellClassRules": dict(_JUDGE_CLASSES, **{"rb-from-rule": "params.data.across_src === 'rule'"})},
        {"field": "overall", "headerName": "Overall judgement", "width": 190, "cellClassRules": _JUDGE_CLASSES},
    ]


def _rm_columns():
    sel = "agSelectCellEditor"
    level_rules = {"rb-level-1": "params.value && params.value.indexOf('Low risk') === 0",
                   "rb-level-2": "params.value && params.value.indexOf('Some concerns') === 0",
                   "rb-level-3": "params.value && params.value.indexOf('High risk') === 0"}
    return [
        {"field": "comparison", "headerName": "Network estimate", "width": 150, "pinned": "left"},
        {"field": "type", "headerName": "Evidence", "width": 100,
         "headerTooltip": "Mixed: direct (and indirect) evidence; indirect: indirect evidence only"},
        {"headerName": "Contribution from direct evidence with suspected bias", "children": [
            {"field": "c1_txt", "headerName": "Favouring the first (%)", "width": 110},
            {"field": "c2_txt", "headerName": "Favouring the second (%)", "width": 110},
            {"field": "contr", "headerName": "Evaluation of the contribution", "width": 210, "editable": True,
             "cellEditor": sel, "cellEditorParams": {"function": "rbContrValues(params)"}, "cellClass": "rb-editable"},
        ]},
        {"field": "ind", "headerName": "Bias assessment for indirect evidence", "width": 170,
         "cellClassRules": _JUDGE_CLASSES},
        {"headerName": "Small-study effects", "children": [
            {"field": "nma", "headerName": "Network estimate (95% CI)", "width": 140},
            {"field": "nmr", "headerName": "Meta-regression at the smallest variance (95% CI)", "width": 150},
            {"field": "iv", "headerName": "The two intervals", "width": 150, "cellRenderer": "RbIntervals",
             "sortable": False, "headerTooltip": "Dark: network estimate; light: meta-regression at the smallest "
                                                 "variance; grey line: no effect"},
            {"field": "sse", "headerName": "Evaluation of small-study effects", "width": 210, "editable": True,
             "cellEditor": sel, "cellEditorParams": {"function": "rbSseValues(params)"}, "cellClass": "rb-editable"},
        ]},
        {"field": "why", "headerName": "Why", "width": 360, "sortable": False, "tooltipField": "why"},
        {"field": "overall", "headerName": "Overall risk of bias", "width": 160, "editable": True,
         "cellEditor": sel, "cellEditorParams": {"function": "rbOverallValues(params)"},
         "cellClass": "rb-editable", "cellClassRules": level_rules},
    ]


def _grid(gid, columns):
    return dag.AgGrid(
        id=gid, columnDefs=columns, rowData=[], defaultColDef=_DEFAULT_COL,
        getRowId="params.data.key", className="ag-theme-alpine cinema-rb-grid", style=_GRID_STYLE,
        dashGridOptions={"singleClickEdit": True, "stopEditingWhenCellsLoseFocus": True, "tooltipShowDelay": 300,
                         "rowHeight": _ROW_HEIGHT, "rowBuffer": 10,
                         "enableBrowserTooltips": False, "animateRows": False,
                         "overlayNoRowsTemplate": "No comparison for the interventions selected in the network graph"},
    )


def _order_picker(pid):
    """Interventions in an order, by clicking them: every intervention is a button; a click adds it with its position
    (1, 2, 3...), a second click takes it out. The order is in the dcc.Store `pid` (data), the interventions to show
    in the dcc.Store `pid`_opts."""
    return html.Div([
        dcc.Store(id=pid, data=[]),
        dcc.Store(id=f"{pid}_opts", data=[]),
        html.Div(id=f"{pid}_chips", className="cinema-rb-chips"),
        html.Div([html.Span(id=f"{pid}_text", className="cinema-rb-chips-text"),
                  html.Button("Clear", id=f"{pid}_clear", n_clicks=0, className="ui-button-secondary cinema-rb-setall")],
                 className="cinema-rb-chips-foot"),
    ], className="cinema-rb-order-picker")


def _setup_card():
    """Step 0: the general assumption about publication bias, which fills in the across-study assessment."""
    from tools.functions_cinema_rb import FAVOUR_RULES
    return html.Div([
        html.Div([html.Span("1", className="cinema-rb-step"),
                  html.Span("Your general assumption about publication bias", className="cinema-rb-setup-title")],
                 className="cinema-rb-setup-head"),
        html.P("Most reviews have one expectation for the whole network (e.g. that unpublished studies would have "
               "favoured the newer drug). It fills in the across-study column for every pair; you then change only the "
               "exceptions.", className="cinema-rb-setup-text"),
        html.Div([
            html.Button(html.Span([html.Img(src="/assets/icons/expand.png", alt=""),
                                   html.Span("See the comparison-adjusted funnel plot")], className="panel-action-inner"),
                        id="cinema_rbs_funnel_open", n_clicks=0, className="panel-action",
                        title="Small-study effects in the network as a whole (as on the Results page)"),
        ], className="cinema-rb-setup-actions"),
        dbc.Modal([
            dbc.ModalHeader(dbc.ModalTitle("Comparison-adjusted funnel plot")),
            dbc.ModalBody([
                html.P("Each dot is a study, centred at the pooled effect of its comparison: points spread "
                       "symmetrically around zero give no indication of small-study effects in the network as a whole. "
                       "The comparisons need a meaningful direction, the one in which small-study effects would act "
                       "(e.g. active vs inactive, newer vs older, sponsored vs non-sponsored): with comparisons in "
                       "different directions an asymmetry can be hidden or created. It starts from your general "
                       "assumption.", className="cinema-rb-setup-text"),
                html.Div([html.Span("Direction of the comparisons", className="cinema-field-label"),
                          dcc.RadioItems(id="cinema_rbs_funnel_mode", options=[
                              {"label": "Against one intervention", "value": "ref"},
                              {"label": "By an order", "value": "order"}], value="ref", inline=True,
                              className="nma-seg"),
                          html.Span("By an order: e.g. from the oldest to the newest, or so that in each comparison the "
                                    "sponsored intervention comes later; every comparison is shown as later vs earlier",
                                    className="cinema-rb-funnel-hint")],
                         className="cinema-rb-funnel-ref cinema-rb-funnel-mode"),
                html.Div([html.Span("Reference intervention", className="cinema-field-label"),
                          dcc.Dropdown(id="cinema_rbs_funnel_ref", clearable=False, className="ui-dropdown",
                                       style={"minWidth": "240px"})], id="cinema_rbs_funnel_ref_row",
                         className="cinema-rb-funnel-ref"),
                html.Div([html.Span(id="cinema_rbs_funnel_seq_label", className="cinema-field-label"),
                          _order_picker("cinema_rbs_funnel_seq")],
                         id="cinema_rbs_funnel_seq_row", className="cinema-rb-funnel-ref", style={"display": "none"}),
                dcc.Graph(id="cinema_rbs_funnel_fig", figure={}, config={"displayModeBar": False},
                          style={"height": "60vh"}),
            ]),
            dbc.ModalFooter(html.Button("Close", id="cinema_rbs_funnel_close", n_clicks=0,
                                        className="ui-button-secondary")),
        ], id="cinema_rbs_funnel_modal", size="xl", is_open=False, className="nma-modal"),
        html.Div([html.Span("Do you suspect publication bias in this network?", className="cinema-field-label"),
                  dcc.RadioItems(id="cinema_rbs_suspect", options=[
                      {"label": "No (e.g. comprehensive search, trial registries, unpublished data obtained)",
                       "value": "no"},
                      {"label": "Yes", "value": "yes"}], value=None, className="cinema-rb-radio")],
                 className="cinema-rb-q"),
        html.Div([
            html.Div([html.Span("If there is bias, which intervention would it favour?", className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rbs_favour",
                                     options=[{"label": v[0].upper() + v[1:], "value": k} for k, v in FAVOUR_RULES.items()],
                                     value=None, className="cinema-rb-radio")], className="cinema-rb-q"),
            html.Div([html.Span("Interventions from the oldest to the newest (choose them in this order)",
                                id="cinema_rbs_order_label", className="cinema-field-label"),
                      _order_picker("cinema_rbs_order")], id="cinema_rbs_order_row", className="cinema-rb-q"),
            html.Div([html.Span("Inactive interventions (placebo, no treatment, usual care\u2026)",
                                className="cinema-field-label"),
                      dcc.Dropdown(id="cinema_rbs_inactive", multi=True, className="ui-dropdown")],
                     id="cinema_rbs_inactive_row", className="cinema-rb-q"),
            html.Div([html.Span("Interventions of the sponsor(s)", className="cinema-field-label"),
                      dcc.Dropdown(id="cinema_rbs_sponsor", multi=True, className="ui-dropdown")],
                     id="cinema_rbs_sponsor_row", className="cinema-rb-q"),
            html.Div([html.Span("Interventions with unpublished data obtained (no publication bias assumed for them)",
                                className="cinema-field-label"),
                      dcc.Dropdown(id="cinema_rbs_unpub", multi=True, className="ui-dropdown")],
                     className="cinema-rb-q"),
        ], id="cinema_rbs_more", style={"display": "none"}),
        html.Div(id="cinema_rbs_summary", className="cinema-rb-setup-summary"),
    ], className="cinema-rb-setup")


def _detail_panel():
    """One pair at a time: its data and its questions in plain words (opened from the table or the network graph)."""
    return html.Div([
        html.Div([html.Span(id="cinema_rbd_title", className="cinema-rb-detail-title"),
                  html.Button("\u00d7", id="cinema_rbd_close", n_clicks=0, className="cinema-rb-detail-close",
                              title="Close")], className="cinema-rb-detail-head"),
        html.Div(id="cinema_rbd_facts", className="cinema-rb-detail-facts"),
        html.Div([
            html.Div("Selective outcome reporting (studies known to exist)", className="cinema-rb-detail-sub"),
            html.Div([html.Span("1. Are results for this outcome unavailable in some of these studies, probably "
                                "because of their p-value, size or direction?", className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rbd_q1", options=["Yes", "No"], value=None, inline=True,
                                     className="cinema-rb-radio")], className="cinema-rb-q"),
            html.Div([html.Span("2. Is the missing information enough to change the pooled result notably?",
                                className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rbd_q2", options=["Yes", "No"], value=None, inline=True,
                                     className="cinema-rb-radio")], id="cinema_rbd_q2_row", className="cinema-rb-q"),
            html.Div([html.Span("3. Which intervention would the missing results favour?",
                                className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rbd_wfav", options=[], value=None, inline=True,
                                     className="cinema-rb-radio")], id="cinema_rbd_wfav_row", className="cinema-rb-q"),
        ], id="cinema_rbd_within"),
        html.Div([
            html.Div("Publication bias (studies that remain unpublished)", className="cinema-rb-detail-sub"),
            html.Div([html.Span("Signs to consider (for your notes)", className="cinema-field-label"),
                      dcc.Checklist(id="cinema_rbd_reasons", options=[
                          {"label": "No search for unpublished studies or grey literature", "value": "nosearch"},
                          {"label": "A few small positive studies of a new intervention", "value": "new"},
                          {"label": "Earlier evidence of publication bias for this comparison", "value": "earlier"},
                          {"label": "Industry sponsorship of the studies", "value": "industry"},
                          {"label": "Against bias: trial registration, unpublished data obtained", "value": "against"},
                      ], value=[], className="cinema-rb-check")], className="cinema-rb-q"),
            html.Div([html.Span("Judgement", className="cinema-field-label"),
                      dcc.RadioItems(id="cinema_rbd_across", options=[], value=None, className="cinema-rb-radio")],
                     className="cinema-rb-q"),
        ]),
        dcc.Graph(id="cinema_rbd_funnel", figure={}, config={"displayModeBar": False},
                  style={"display": "none", "height": "320px"}),
        html.Div(id="cinema_rbd_result", className="cinema-rb-detail-result"),
        dcc.Store(id="cinema_rbd_key"),
    ], id="cinema_rbd", className="cinema-rb-detail", style={"display": "none"})


def rb_setup_box():
    """The general assumption about publication bias in a box of its own, under the box of the outcome and the
    smallest worthwhile difference (shown with the reporting bias domain)."""
    return html.Div(_setup_card(), id="cinema_rb_setup_box", className="ui-card cinema-rb-setup-box",
                    style={"display": "none"})


def rb_box(box, info_button, expand_buttons):
    """The two boxes of the reporting bias domain."""
    if box == "rbpw":
        title, sub, text, grid = ("Reporting bias", "ROB-MEN step 1: pairwise comparisons", _PW_TEXT,
                                  _grid("cinema-rbpw-grid", _pw_columns()))
        options = html.Div([
            html.Div([
                html.Span("Show in the table", className="cinema-field-label cinema-rb-show-label"),
                dcc.RadioItems(id="cinema_rbpw_show", options=[{"label": "Comparisons to do", "value": "todo"},
                                                               {"label": "All comparisons", "value": "all"}],
                               value="todo", inline=True, className="nma-seg cinema-rb-show"),
                html.Div([
                    html.Span("Within-study", className="cinema-rb-setall-label"),
                    html.Button("Set all to \u201cNo\u201d", id="cinema_rbpw_all_within", n_clicks=0,
                                className="ui-button-secondary cinema-rb-setall",
                                title="Question 1 = No for the comparisons shown that have studies (groups A and B)"),
                    html.Button("Clear all answers", id="cinema_rbpw_clear_within", n_clicks=0,
                                className="ui-button-secondary cinema-rb-setall",
                                title="Remove your answers to the questions for the comparisons shown"),
                ], className="cinema-rb-setall-group"),
                html.Div([
                    html.Span("Across-study", className="cinema-rb-setall-label"),
                    html.Button("Set all to \u201cNo bias detected\u201d", id="cinema_rbpw_all_across", n_clicks=0,
                                className="ui-button-secondary cinema-rb-setall", title="For the comparisons shown"),
                    html.Button("Back to my general assumption", id="cinema_rbpw_clear_across", n_clicks=0,
                                className="ui-button-secondary cinema-rb-setall",
                                title="Remove your own publication-bias judgements for the comparisons shown: they follow "
                                      "your general assumption again (suspected bias needs a direction, which the "
                                      "general assumption gives for each comparison)"),
                ], className="cinema-rb-setall-group"),
            ], className="cinema-rb-options"),
            _detail_panel(),
        ])
    else:
        title, sub, text, grid = ("ROB-MEN table", "ROB-MEN step 2: risk of bias in each network estimate", _RM_TEXT,
                                  _grid("cinema-rbrm-grid", _rm_columns()))
        options = html.Div([
            html.Span("Show in the table", className="cinema-field-label cinema-rb-show-label"),
            dcc.RadioItems(id="cinema_rbrm_show", options=[{"label": "All network estimates", "value": "all"},
                                                           {"label": "Estimates to review", "value": "review"}],
                           value="all", inline=True, className="nma-seg cinema-rb-show"),
            html.Label([html.Span("Substantial contribution when the difference is \u2265"),
                        dcc.Input(id="cinema_rbrm_thr", type="number", min=0, max=100, step=1, debounce=True,
                                  value=DEFAULT_RB_THRESHOLD, className="cinema-thr-input"),
                        html.Span("percentage points")], className="cinema-thr"),
            html.Button("Use the proposals for all", id="cinema_rbrm_reset", n_clicks=0,
                        className="ui-button-secondary cinema-rb-setall",
                        title="Forget the changes made in the table (contribution, small-study effects, overall)"),
            # meta-regression for small-study effects: a second model when the general assumption is "active vs one
            # common inactive reference"
            html.Div([
                html.Span("Meta-regression for small-study effects", className="cinema-field-label"),
                dcc.RadioItems(id="cinema_rbrm_model", options=[], value="unrelated",
                               className="cinema-rb-radio cinema-rb-model-choice"),
                html.Div([html.Span("Inactive common comparator", className="cinema-field-label"),
                          dcc.Dropdown(id="cinema_rbrm_model_ref", clearable=True, placeholder="e.g. placebo",
                                       className="ui-dropdown", style={"minWidth": "200px"})],
                         id="cinema_rbrm_model_ref_row", className="cinema-rb-model-ref", style={"display": "none"}),
            ], id="cinema_rbrm_model_row", className="cinema-rb-model-row", style={"display": "none"}),
        ], className="cinema-rb-options")
    return html.Div(
        [
            info_button(box),
            html.Div([*expand_buttons("domain", box),
                      html.Button(html.Span([html.Img(src="/assets/icons/download.png", alt=""),
                                             html.Span("Download")], className="panel-action-inner"),
                                  id=f"cinema_{box}_download", n_clicks=0, className="panel-action",
                                  title="Download the table (file type of the Results page: CSV or Excel)"),
                      dcc.Download(id=f"cinema_{box}_file"), dcc.Store(id=f"cinema_{box}_req")],
                     className="cinema-box-actions"),
            html.Div([html.Span(title, className="cinema-box-title"), html.Span(sub, className="cinema-box-sub")],
                     className="cinema-box-head"),
            html.P(text, className="cinema-box-text"),
            options,
            html.Div(id=f"cinema_{box}_missing", className="cinema-missing", style={"display": "none"}),
            html.Div(id=f"cinema_{box}_summary", className="cinema-summary"),
            html.Div([html.Span(className="cinema-spinner"),
                      html.Span([html.B("Preparing the table…"), html.Br(),
                                 "The network estimates, the contribution matrix and the network meta-regression: "
                                 "the first time for an outcome this can take up to a minute (then it is kept)."])],
                     id=f"cinema_{box}_loading", className="cinema-loading", style={"display": "none"}),
            html.Div(grid, className="cinema-rb-grid-wrap"),
        ],
        id=f"cinema-box-{box}", className="cinema-box cinema-domain-box", style={"display": "none"},
    )


def rb_info(box):
    """(title, body) of the help windows of the two boxes."""
    from pages.cinema_evaluation import _section, _ref  # noqa: the page's helpers (imported when used)
    refs = [_ref("Chiocchia V, Nikolakopoulou A, Higgins JPT, et al. ROB-MEN: a tool to assess risk of bias due to "
                 "missing evidence in network meta-analysis. BMC Med 2021;19:304.", "10.1186/s12916-021-02166-3"),
            _ref("Chiocchia V, Holloway A, Salanti G. Semi-automated assessment of the risk of bias due to missing "
                 "evidence in network meta-analysis: a guidance paper for the ROB-MEN web-application. BMC Med Res "
                 "Methodol 2023;23:223.", "10.1186/s12874-023-02038-9")]
    if box == "rbpw":
        return "Reporting bias: pairwise comparisons", [
            _section("How to complete it", html.Ol([
                html.Li([html.B("Your general assumption. "), "Say whether you suspect publication bias in the "
                         "network and, if so, which intervention it would favour (the newer one, the active one, the "
                         "sponsor's). Every pair gets a starting publication-bias judgement from it (shown in italics)."]),
                html.Li([html.B("What follows from the data. "), "Pairs where every study reports the outcome need no "
                         "within-study assessment: \u201cNo bias detected\u201d is filled in (in italics)."]),
                html.Li([html.B("Comparisons to do. "), "By default the table shows only the comparisons that still "
                         "need your judgement, usually those with studies that do not report the outcome. Click a comparison (or an "
                         "edge of the network graph): its studies, the missing ones, the funnel plot and the questions "
                         "in plain words open above the table."]),
                html.Li([html.B("Exceptions. "), "Change any judgement in the table or in the details; choose "
                         "\u201cAll comparisons\u201d to review everything. Your own answers always take precedence."]),
            ])),
            _section("ROB-MEN step 1", html.P(
                "The risk of bias due to missing evidence is first judged for every pair of interventions of the "
                "network, whether or not studies compared them. The pairs are grouped automatically:"), html.Ul([
                html.Li([html.B("A, observed for this outcome: "), "studies of the pair report the outcome."]),
                html.Li([html.B("B, observed for other outcomes: "), "studies of the pair exist but report only "
                                                                      "other outcomes."]),
                html.Li([html.B("C, unobserved: "), "no study compared the pair."]),
            ]), html.P("The numbers of studies (and participants) reporting the outcome and identified in the review "
                       "(any outcome of the dataset) show how much is missing. Studies of the uploaded file that report "
                       "none of the analysed outcomes are counted as identified (when the import settings are known); "
                       "they take no part in any calculation.")),
            _section("Within-study assessment (groups A and B)", html.P(
                "Selective non-reporting of results in studies known to exist, with the two guiding questions of "
                "ROB-MEN (Table 4):"), html.Ol([
                html.Li("Was there any eligible study for which results for the outcome of interest were unavailable, "
                        "likely because of the p-value, magnitude or direction of the result generated?"),
                html.Li("(If Yes) Was the amount of information omitted from the synthesis sufficient to have a "
                        "notable effect on the magnitude of the synthesised result?"),
            ]), html.P("Yes to both: suspected bias favouring the intervention you choose; otherwise no bias detected. "
                       "When few studies (or participants) are missing compared with those reporting the outcome, "
                       "“No” can be given without a detailed assessment.")),
            _section("Across-study assessment (all groups)", html.P(
                "Studies that remain unpublished. Mainly qualitative: signs of bias are no search for unpublished "
                "studies, a few positive early studies of a new intervention, earlier evidence of publication bias; "
                "signs against are unpublished data obtained, or a field with prospective trial registration. For "
                "comparisons with at least 10 studies Egger's test is shown (ROB-MEN's app uses the score test for "
                "binary outcomes; NMAstudio has the effects of the comparisons), and the funnel plots are on the "
                "Results page (Consistency & reporting bias). Note the intervention the bias would favour.")),
            _section("Overall judgement", html.P(
                "Suspected bias in the within-study assessment is the overall judgement; otherwise the across-study "
                "assessment (the only one for group C), as in the ROB-MEN application.")),
            *refs,
        ]
    return "ROB-MEN table", [
        _section("ROB-MEN step 2", html.P(
            "The judgements of the pairs are combined into a risk of bias for each network estimate. The estimates "
            "are “mixed / only direct” (the pair is in group A) or “only indirect”.")),
        _section("Contribution from evidence with suspected bias", html.P(
            "With the contribution matrix (the method chosen in the top box), the contribution of the direct "
            "comparisons judged at suspected bias favouring the first and the second intervention of the estimate is "
            "added up (as in the ROB-MEN application, a bias favouring a third intervention is not counted for "
            "either). Proposed evaluation: substantial contribution favouring an intervention when its share is at "
            "least the chosen number of percentage points larger (ROB-MEN's examples use 15); balanced when the "
            "contributions favouring the two interventions add up to that much but neither is that much larger; "
            "otherwise no substantial contribution. The evaluation can be changed in the table.")),
        _section("Bias assessment for indirect evidence", html.P(
            "For estimates from indirect evidence only, the overall judgement of the pair in the pairwise table "
            "(groups B and C): studies of that comparison may be missing.")),
        _section("Small-study effects", html.P(
            "A network meta-regression with the study variance as covariate (treatment-specific coefficients) gives "
            "the estimate at the smallest observed variance, i.e. for the largest studies. Proposed: evidence of "
            "small-study effects when the network estimate lies outside the 95% interval of the meta-regression "
            "estimate (this includes intervals that do not overlap), favouring the intervention that the network "
            "estimate favours more. A meta-regression estimate outside the network interval alone is not used: the "
            "extrapolation is often very imprecise. The small plot in each row shows the two intervals. It "
            "assumes no other explanation (e.g. another covariate) for the difference."),
            html.P([html.B("The models compared. "),
                    "The meta-regression is a frequentist random-effects inverse-variance model of the study "
                    "estimates (R package metafor, REML; the same model as netmeta's netmetareg), with the study "
                    "variance as covariate (multi-arm studies: the mean of the variances of their comparisons; their "
                    "comparisons are correlated, as in the network meta-analysis). The network estimate it is compared "
                    "with is the one of the model specified on Set up analysis. When that model is not inverse "
                    "variance (Mantel\u2013Haenszel, non-central hypergeometric, penalised likelihood), the "
                    "meta-regression still uses inverse variance (continuity correction of 0.5), so part of the "
                    "difference between the two estimates can come from the models themselves rather than from "
                    "small-study effects; with rare events this difference can be large. For interventions in a single "
                    "study, the network meta-regression and the NMA give the same estimate for the comparison in that "
                    "study (the result of that study)."]),
            html.P([html.B("One common slope. "), "When your general assumption is that bias favours the active "
                    "interventions over one common inactive intervention (e.g. placebo), or that there is no publication "
                    "bias (then choose the inactive common comparator), a second model can be chosen: "
                    "one slope shared by every active intervention against it, like ROB-MEN's exchangeable "
                    "coefficients taken to their limit. It needs far fewer parameters, so its estimates are more "
                    "precise, but it assumes that small-study effects are the same for every active intervention "
                    "against the reference; comparisons between two active interventions get no slope."])),
        _section("Overall risk of bias (ROB-MEN rule)", html.Ul([
            html.Li([html.B("Low risk: "), "no substantial contribution from biased evidence (or balanced), and no "
                                           "small-study effects (or, for indirect estimates, no suspected bias in the "
                                           "indirect comparison)."]),
            html.Li([html.B("High risk: "), "substantial contribution favouring an intervention, and small-study effects "
                                            "favouring the same one (or, for indirect estimates, suspected bias of the "
                                            "indirect comparison favouring it)."]),
            html.Li([html.B("Some concerns: "), "all other combinations."]),
        ]), html.P("The overall level can be changed in the table (marked ✎); please justify such changes.")),
        *refs,
    ]


# ---------------------------------------------------------------------------------------------------------------
# data of the two tables
# ---------------------------------------------------------------------------------------------------------------
def _rb_state(store, k):
    st = ((store or {}).get("rb") or {}).get(str(k)) or {}
    return {"pw": dict(st.get("pw") or {}), "rm": dict(st.get("rm") or {}), "setup": dict(st.get("setup") or {}),
            "thr": st.get("thr") if st.get("thr") is not None else DEFAULT_RB_THRESHOLD,
            "model": st.get("model") or "unrelated", "model_ref": st.get("model_ref")}


def _rb_patch(store, k, section, key, value):
    """store["rb"][k][section][key] = value as a partial update (section None: store["rb"][k][key] = value)."""
    from dash import Patch
    k = str(k)
    rb = (store or {}).get("rb") if isinstance(store, dict) else None
    out = (store or {}).get("rb", {}).get(k, {}) if isinstance(rb, dict) else {}
    if not isinstance(store, dict):
        base = {key: value} if section is None else {section: {key: value}}
        return {"rb": {k: base}}
    p = Patch()
    if not isinstance(rb, dict):
        p["rb"] = {k: ({key: value} if section is None else {section: {key: value}})}
    elif not isinstance(rb.get(k), dict):
        p["rb"][k] = {key: value} if section is None else {section: {key: value}}
    elif section is None:
        p["rb"][k][key] = value
    elif not isinstance(out.get(section), dict):
        p["rb"][k][section] = {key: value}
    else:
        p["rb"][k][section][key] = value
    return p


def _fmt_est(te, lo, hi):
    from tools.functions_cinema_eval import _fmt, _finite
    if not _finite(te, lo, hi):
        return "–"
    return f"{_fmt(te)} ({_fmt(lo)}, {_fmt(hi)})"


def pairwise_table(net_df, k, store, raw_data=None, settings=None):
    """(rows for the grid, info): every pair of interventions with its judgements."""
    from tools.functions_cinema_eval import comparison_estimates
    from tools.functions_cinema_rb import (pairwise_rows, raw_extra_pairs, within_judgement, overall_pairwise,
                                           funnel_tests)
    est = comparison_estimates(net_df, k)
    trts = sorted({t for c in est["comparison"].astype(str) for t in c.split(":", 1)})
    raw_df = None
    if isinstance(raw_data, dict) and raw_data.get("data"):
        try:
            import io
            raw_df = pd.read_json(io.StringIO(raw_data["data"]), orient="split")
        except (ValueError, TypeError):
            raw_df = None
    extra = raw_extra_pairs(raw_df, settings, net_df)
    # more than one dataset: also the studies of the datasets added (each with its own format and columns)
    for e in (raw_data.get("extra") or []) if isinstance(raw_data, dict) else []:
        try:
            import io
            o = list(e.get("overall") or [])
            ovr = [o[0], None, o[1]] if e.get("format") == "long" else [o[0], None, o[1], o[2]]
            extra += raw_extra_pairs(pd.read_json(io.StringIO(e["data"]), orient="split"),
                                     {"format": e.get("format"), "overall": ovr}, net_df)
        except (ValueError, TypeError, KeyError, IndexError):
            continue
    extra = list(dict.fromkeys(extra))
    rows = pairwise_rows(net_df, k, trts, extra)
    tests = {}
    try:
        for _, r in funnel_tests(net_df, k).iterrows():
            tests[rkey(r["comparison"])] = r
    except Exception as e:  # the table works without the tests
        print(f"[CINeMA] reporting bias, funnel tests: {e}")
    from tools.functions_cinema_rb import auto_within, setup_across
    st = _rb_state(store, k)
    pw, setup = st["pw"], st["setup"]
    beneficial = _beneficial(net_df, k)
    out = []
    for r in rows:
        j = pw.get(r["key"]) or {}
        # within-study: your answers; otherwise "no bias detected" when no study misses the outcome
        within = within_judgement(r["group"], j.get("q1"), j.get("q2"), j.get("wfav"))
        within_src = "you" if within not in (None, "na") else ""
        if within is None:
            auto = auto_within(r["group"], r["n_rep"], r["n_id"])
            if auto:
                within, within_src = auto, "auto"
        # across-study: your judgement; otherwise the general assumption of the set-up
        across = j.get("across")
        across_src = "you" if across else ""
        if not across:
            rule = setup_across(setup, r["t1"], r["t2"])
            if rule:
                across, across_src = rule, "rule"
        overall = overall_pairwise(r["group"], within, across)
        n_miss = len(r.get("missing") or [])
        todo = overall is None or (r["group"] != "C" and within is None)
        t = tests.get(r["key"])
        egger = ""
        if t is not None and pd.notna(t.get("p_egger")):
            # the effects of "A:B" from R are A vs B with R's order of the names: the side of the small studies
            ra, rb_ = str(t["comparison"]).split(":", 1)
            larger_first = float(t["bias"]) > 0
            fav = ra if (larger_first == beneficial) else rb_
            egger = f"p = {float(t['p_egger']):.2f} · small studies favour {fav} (k = {int(t['k'])})"
        out.append({
            "key": r["key"], "t1": r["t1"], "t2": r["t2"], "group": r["group"], "group_name": GROUPS[r["group"]],
            "comparison": f"{r['t1']} vs {r['t2']}",
            "rep": f"{r['n_rep']}" + (f" ({r['p_rep']})" if r.get("p_rep") else ""),
            "ident": f"{r['n_id']}" + (f" ({r['p_id']})" if r.get("p_id") else ""),
            "egger": egger, "q1": "" if r["group"] == "C" else (j.get("q1") or ""),
            "q2": "" if r["group"] == "C" else (j.get("q2") or ""), "wfav": j.get("wfav") or "",
            "within": judgement_label(within), "across": judgement_label(across), "overall": judgement_label(overall),
            "_overall": overall, "within_src": within_src, "across_src": across_src, "todo": todo,
            "missing": r.get("missing") or [], "n_rep": r["n_rep"], "n_id": r["n_id"], "p_rep": r.get("p_rep"),
            "p_id": r.get("p_id"), "reasons": j.get("reasons") or [], "_within": within, "_across": across,
            "within_tip": ("No study of this pair misses the outcome" if within_src == "auto" else
                           f"{n_miss} stud{'y' if n_miss == 1 else 'ies'} of this pair do not report the outcome"
                           if n_miss else ""),
            "across_tip": ("From your general assumption (set-up); change it here for this pair"
                           if across_src == "rule" else ""),
        })
    order = {"A": 0, "B": 1, "C": 2}
    out.sort(key=lambda x: (order[x["group"]], x["comparison"]))
    info = {"extra": len({s for s, _, _ in extra}), "raw_known": raw_df is not None and isinstance(settings, dict)}
    return out, info


def _all_finite(t, ratio):
    """All three values usable (ratios: also above 0, for the log scale)."""
    from tools.functions_cinema_eval import _finite
    if t is None or not _finite(*t):
        return False
    return all(float(v) > 0 for v in t) if ratio else True


def _beneficial(net_df, k):
    col = f"outcome{k + 1}_direction"
    if col in net_df.columns and net_df[col].notna().any():
        return str(net_df[col].dropna().iloc[0]).strip().lower() != "harmful"
    return True


def robmen_table(net_df, k, store, pw_rows, uploaded=None):
    """Rows of the ROB-MEN table (every network estimate) from the pairwise judgements (network estimates: the
    imported results when there are, uploaded_results)."""
    from tools.functions_cinema_eval import effective_estimates, study_contributions
    from tools.functions_cinema_rb import (direct_contributions, bias_contribution, propose_contribution,
                                           propose_smallstudy, overall_robmen, smallstudy_estimates)
    est, _ = effective_estimates(net_df, k, uploaded)
    contrib = direct_contributions(study_contributions(net_df, k, (store or {}).get("method") or "shortestpath"))
    st = _rb_state(store, k)
    from tools.functions_cinema_rb import common_reference
    trts = sorted({t for c in est["comparison"].astype(str) for t in c.split(":", 1)})
    ref = common_reference(st["setup"], trts, st.get("model_ref"))
    model = "common" if ref and st.get("model") == "common" else "unrelated"
    try:
        nmr = {rkey(r["comparison"]): r for _, r in smallstudy_estimates(net_df, k, model, ref).iterrows()}
    except Exception as e:
        print(f"[CINeMA] reporting bias, network meta-regression: {e}")
        nmr = {}
    pw_overall = {r["key"]: r["_overall"] for r in pw_rows}
    groups = {r["key"]: r["group"] for r in pw_rows}
    sm = str(est["sm"].dropna().iloc[0]) if "sm" in est.columns and est["sm"].notna().any() else ""
    ratio = is_ratio(sm)
    beneficial = _beneficial(net_df, k)
    rows = []
    for _, e in est.iterrows():
        key = rkey(e["comparison"])
        a, b = key.split(":", 1)
        c1, c2, tot = bias_contribution(key, contrib.get(key), pw_overall)
        indirect_only = groups.get(key) != "A"
        ind = pw_overall.get(key) if indirect_only else None
        own = st["rm"].get(key) or {}
        prop_c = propose_contribution(c1, c2, tot, a, b, st["thr"])
        m = nmr.get(key)
        nmr_t = (m["nmr_te"], m["nmr_lo"], m["nmr_hi"]) if m is not None else None
        # NMR estimates are A vs B in R's order: turned to the order of the key
        ra = str(e["comparison"]).split(":", 1)[0]
        nma_t = (e["te"], e["lo"], e["hi"])
        if ra != a:   # R's first name is the key's second: invert both (ratio: 1/x; difference: -x)
            inv = (lambda v: 1 / v) if ratio else (lambda v: -v)
            nma_t = tuple(inv(v) for v in (nma_t[0], nma_t[2], nma_t[1]))
            if nmr_t is not None:
                nmr_t = tuple(inv(v) for v in (nmr_t[0], nmr_t[2], nmr_t[1]))
        prop_s = propose_smallstudy(nma_t, nmr_t, a, b, beneficial, ratio)
        contr = own.get("contr") or prop_c
        sse = own.get("sse") or prop_s
        rule = overall_robmen(contr, sse, indirect_only, ind)
        level = own.get("overall") or rule
        from tools.functions_cinema_rb import explain_level
        why = explain_level(level, rule, contr, sse, indirect_only, ind, c1, c2, a, b, bool(own))
        rows.append({
            "key": key, "t1": a, "t2": b, "comparison": f"{a} vs {b}",
            "type": "Indirect" if indirect_only else "Mixed",
            "c1": round(c1, 1), "c2": round(c2, 1), "c1_txt": f"{c1:.1f} ({a})", "c2_txt": f"{c2:.1f} ({b})",
            "contr": contribution_label(contr) + (" ✎" if own.get("contr") else ""),
            "ind": judgement_label(ind) if indirect_only else "–",
            "nma": _fmt_est(*nma_t), "nmr": _fmt_est(*nmr_t) if nmr_t is not None else "–",
            "sse": (smallstudy_label(sse) or "Not available") + (" ✎" if own.get("sse") else ""),
            "overall": (RB_LEVELS.get(level, "") + (" ✎" if own.get("overall") else "")) if level else "",
            "_level": level, "why": why, "review": bool(level and level > 1) or bool(own),
            # the two intervals drawn in the table (assets/cinema_rb_grid.js, RbIntervals)
            "iv": {"nma": [float(v) for v in nma_t] if _all_finite(nma_t, ratio) else None,
                   "nmr": [float(v) for v in nmr_t] if _all_finite(nmr_t, ratio) else None,
                   "log": ratio, "null": 1.0 if ratio else 0.0},
        })
    rows.sort(key=lambda x: (x["type"] != "Mixed", x["comparison"]))
    return rows


def _chips(counts, labels_colours):
    return [html.Span([html.B(n), f" {lab}"], className="cinema-chip", style={"color": col, "borderColor": col})
            for (lab, col), n in zip(labels_colours, counts)]


# ---------------------------------------------------------------------------------------------------------------
# callbacks
# ---------------------------------------------------------------------------------------------------------------
def _upload_states():
    from tools.functions_cinema_eval import upload_states
    return upload_states()


def _uploaded(up, k):
    """The imported results of outcome k from the values of upload_states (None: computed by NMAstudio)."""
    from tools.functions_cinema_eval import uploaded_results
    # (up: the four tables, then the SIDDE jobs; functions_cinema_eval.upload_states)
    return uploaded_results(*up[:4], k, *up[4:5]) if up else None


def register(net_df_of, selected_comparisons):
    """Callbacks of the two boxes (net_df_of: net_data -> DataFrame)."""

    def _filter(rows, nodes, edges):
        show = set(selected_comparisons([{"comparison": r["key"]} for r in rows], nodes, edges))
        return [r for r in rows if r["key"] in show]

    @callback(
        Output("cinema-rbpw-grid", "rowData"),
        Output("cinema_rbpw_summary", "children"),
        Output("cinema_rbpw_missing", "children"),
        Output("cinema_rbpw_missing", "style"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        Input("cytoscape_cinema", "selectedNodeData"),
        Input("cytoscape_cinema", "selectedEdgeData"),
        Input("cinema_rbpw_show", "value"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        running=[(Output("cinema_rbpw_loading", "style"), {}, {"display": "none"})],
    )
    def rb_pairwise(store, out_idx, group, nodes, edges, show, net_data, raw_data, settings):
        if group != "rb" or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        try:
            rows, info = pairwise_table(df, k, store, raw_data, settings)
        except Exception as e:
            print(f"[CINeMA] reporting bias, pairwise table: {e}")
            raise PreventUpdate
        shown = _filter(rows, nodes, edges)
        all_done = False
        if show == "todo":
            todo_rows = [r for r in shown if r["todo"]]
            # nothing left to do: every comparison is shown for review instead of an empty table
            all_done = not todo_rows and bool(shown)
            shown = todo_rows or shown
        n_fav = sum(1 for r in rows if (r["_overall"] or "").startswith("fav:"))
        n_no = sum(1 for r in rows if r["_overall"] == "no")
        n_todo = sum(1 for r in rows if r["todo"])
        chips = [html.Span([html.B(f"{len(rows) - n_todo} of {len(rows)}"), " comparisons judged"],
                           className="cinema-chip cinema-rb-progress")]
        chips += _chips([n_no, n_fav, n_todo], [("no bias detected", LEVEL_COLOURS[1]),
                                                ("suspected bias", LEVEL_COLOURS[3]), ("to do", "#7a8794")])
        if all_done:
            chips.append(html.Span("\u2713 Every comparison is judged: all of them are shown below for review "
                                   "(judgements in italics come from your general assumption or from the data).",
                                   className="cinema-rb-done"))
        lines = []
        if n_todo:
            # comparisons still waiting for a judgement: what to do, and what happens meanwhile
            lines.append(html.Div([html.B(f"{n_todo} comparison{'s' if n_todo != 1 else ''} still need"
                                          f"{'' if n_todo != 1 else 's'} your judgement. "),
                                   "Answer the questions of the comparisons in the table (\u201cComparisons to do\u201d), "
                                   "or click one for its details; your general assumption above can fill in the "
                                   "publication bias for many of them. Until then the ROB-MEN table counts them as "
                                   "without suspected bias."]))
        if not info["raw_known"]:
            lines.append(html.Div("Studies identified in the review: those of the analysed data (any outcome). "
                                  "Studies of the uploaded file reporting none of the analysed outcomes can be counted "
                                  "when the data are imported in Setup (the import settings are not known for this "
                                  "project).", className="cinema-rb-note-secondary"))
        note = [html.Span("!" if n_todo else "i", className="cinema-missing-icon"),
                html.Div(lines, className="cinema-rb-note-lines")] if lines else []
        return (shown, chips, note, ({} if note else {"display": "none"}))

    @callback(
        Output("cinema-rbrm-grid", "rowData"),
        Output("cinema_rbrm_summary", "children"),
        Output("cinema_rbrm_missing", "children"),
        Output("cinema_rbrm_missing", "style"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        Input("cytoscape_cinema", "selectedNodeData"),
        Input("cytoscape_cinema", "selectedEdgeData"),
        Input("cinema_rbrm_show", "value"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        *_upload_states(),
        running=[(Output("cinema_rbrm_loading", "style"), {}, {"display": "none"})],
    )
    def rb_robmen(store, out_idx, group, nodes, edges, show, net_data, raw_data, settings, *up):
        if group != "rb" or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        try:
            pw_rows, _ = pairwise_table(df, k, store, raw_data, settings)
            rows = robmen_table(df, k, store, pw_rows, _uploaded(up, k))
        except Exception as e:
            print(f"[CINeMA] reporting bias, ROB-MEN table: {e}")
            raise PreventUpdate
        shown = _filter(rows, nodes, edges)
        if show == "review":
            shown = [r for r in shown if r["review"]]
        counts = [sum(1 for r in rows if r["_level"] == lvl) for lvl in (1, 2, 3)]
        chips = _chips(counts, [(RB_LEVELS[l].lower(), LEVEL_COLOURS[l]) for l in (1, 2, 3)])
        open_pairs = sum(1 for r in pw_rows if r["_overall"] is None)
        note = []
        if open_pairs:
            note = [html.Span("i", className="cinema-missing-icon"),
                    html.Span(f"{open_pairs} pair{'s are' if open_pairs != 1 else ' is'} not judged yet in the "
                              "pairwise comparisons table (top box): the table below counts them as without "
                              "suspected bias until they are.")]
        return shown, chips, note, ({} if note else {"display": "none"})

    # judgements typed in the pairwise table
    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema-rbpw-grid", "cellValueChanged"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_pairwise_edit(changes, out_idx, store):
        if not changes:
            raise PreventUpdate
        k = int(out_idx or 0)
        pw = _rb_state(store, k)["pw"]
        upd = {}
        for ch in (changes if isinstance(changes, list) else [changes]):
            data, col = ch.get("data") or {}, ch.get("colId")
            key = data.get("key")
            if not key or col not in ("q1", "q2", "wfav", "across"):
                continue
            j = dict(upd.get(key) or pw.get(key) or {})
            val = ch.get("value") or None
            if col == "across":
                j["across"] = label_judgement(val)
            else:
                j[col] = val
                if col == "q1" and val != "Yes":   # the later questions follow from question 1
                    j.pop("q2", None)
                    j.pop("wfav", None)
                if col == "q2" and val != "Yes":
                    j.pop("wfav", None)
            upd[key] = j
        if not upd:
            raise PreventUpdate
        new = dict(pw, **upd)
        return _rb_patch(store, k, None, "pw", new)

    # "set all" buttons of the pairwise table
    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rbpw_all_within", "n_clicks"),
        Input("cinema_rbpw_all_across", "n_clicks"),
        Input("cinema_rbpw_clear_within", "n_clicks"),
        Input("cinema_rbpw_clear_across", "n_clicks"),
        State("cinema-rbpw-grid", "rowData"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        State("cytoscape_cinema", "selectedNodeData"),
        State("cytoscape_cinema", "selectedEdgeData"),
        prevent_initial_call=True,
    )
    def rb_pairwise_all(_w, _a, _cw, _ca, rows, out_idx, store, nodes, edges):
        trig = ctx.triggered_id
        if trig not in ("cinema_rbpw_all_within", "cinema_rbpw_all_across", "cinema_rbpw_clear_within",
                        "cinema_rbpw_clear_across") or not ctx.triggered[0]["value"]:
            raise PreventUpdate
        k = int(out_idx or 0)
        pw = _rb_state(store, k)["pw"]
        new = dict(pw)
        # "set all": the comparisons shown; "clear" / "back to the assumption": every comparison you judged (also those
        # no longer in "Comparisons to do"), within the selection of the network graph
        if trig in ("cinema_rbpw_clear_within", "cinema_rbpw_clear_across"):
            keys = selected_comparisons([{"comparison": kk} for kk in pw], nodes, edges)
            rows = [{"key": kk, "group": ""} for kk in keys]
        for r in rows or []:
            j = dict(new.get(r["key"]) or {})
            if trig == "cinema_rbpw_all_within":
                if r["group"] == "C":
                    continue
                j["q1"] = "No"
                j.pop("q2", None)
                j.pop("wfav", None)
            elif trig == "cinema_rbpw_clear_within":
                for f in ("q1", "q2", "wfav"):
                    j.pop(f, None)
            elif trig == "cinema_rbpw_clear_across":
                j.pop("across", None)
            else:
                j["across"] = "no"
            new[r["key"]] = j
        return _rb_patch(store, k, None, "pw", new)

    # changes made in the ROB-MEN table, the threshold, back to the proposals
    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema-rbrm-grid", "cellValueChanged"),
        Input("cinema_rbrm_thr", "value"),
        Input("cinema_rbrm_reset", "n_clicks"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_robmen_edit(changes, thr, _reset, out_idx, store):
        k = int(out_idx or 0)
        st = _rb_state(store, k)
        trig = ctx.triggered_id
        if trig == "cinema_rbrm_thr":
            try:
                v = float(thr)
            except (TypeError, ValueError):
                raise PreventUpdate
            if v < 0 or v == st["thr"]:
                raise PreventUpdate
            return _rb_patch(store, k, None, "thr", v)
        if trig == "cinema_rbrm_reset":
            if not ctx.triggered[0]["value"] or not st["rm"]:
                raise PreventUpdate
            return _rb_patch(store, k, None, "rm", {})
        if not changes:
            raise PreventUpdate
        rm = dict(st["rm"])
        for ch in (changes if isinstance(changes, list) else [changes]):
            data, col = ch.get("data") or {}, ch.get("colId")
            key = data.get("key")
            if not key or col not in ("contr", "sse", "overall"):
                continue
            val = str(ch.get("value") or "").replace(" ✎", "")
            j = dict(rm.get(key) or {})
            if col == "overall":
                lvl = {v: kk for kk, v in RB_LEVELS.items()}.get(val)
                if lvl:
                    j["overall"] = lvl
                else:
                    j.pop("overall", None)   # "By the rule"
            else:
                v = label_value(val)
                if v and val != "Proposed":
                    j[col] = v
                else:
                    j.pop(col, None)
            if j:
                rm[key] = j
            else:
                rm.pop(key, None)
        return _rb_patch(store, k, None, "rm", rm)

    @callback(
        Output("cinema_rbrm_thr", "value"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
    )
    def rb_thr_load(out_idx, group, store):
        if group != "rb":
            raise PreventUpdate
        return _rb_state(store, int(out_idx or 0))["thr"]

    # ---------- the order pickers (interventions clicked in order) ----------
    for pid in ("cinema_rbs_order", "cinema_rbs_funnel_seq"):
        @callback(
            Output(f"{pid}_chips", "children"),
            Output(f"{pid}_text", "children"),
            Output(f"{pid}_clear", "style"),
            Input(pid, "data"),
            Input(f"{pid}_opts", "data"),
        )
        def picker_view(seq, opts, _pid=pid):
            seq = [t for t in (seq or []) if t in (opts or [])]
            chips = []
            for t in opts or []:
                n = seq.index(t) + 1 if t in seq else None
                chips.append(html.Button(
                    ([html.Span(str(n), className="cinema-rb-chip-n")] if n else []) + [html.Span(t)],
                    id={"type": f"{_pid}-chip", "index": t}, n_clicks=0,
                    className="cinema-rb-chip" + (" is-on" if n else ""),
                    title=("Take out of the order" if n else "Add next in the order")))
            text = ("Order: " + " \u2192 ".join(seq)) if seq else "Click the interventions in order (first = earliest)."
            return chips, text, ({} if seq else {"display": "none"})

        @callback(
            Output(pid, "data", allow_duplicate=True),
            Input({"type": f"{pid}-chip", "index": ALL}, "n_clicks"),
            Input(f"{pid}_clear", "n_clicks"),
            State(pid, "data"),
            prevent_initial_call=True,
        )
        def picker_toggle(_clicks, _clear, seq, _pid=pid):
            trig = ctx.triggered_id
            if not ctx.triggered or not ctx.triggered[0]["value"]:
                raise PreventUpdate
            if trig == f"{_pid}_clear":
                return []
            if not isinstance(trig, dict):
                raise PreventUpdate
            t = trig["index"]
            seq = list(seq or [])
            if t in seq:
                seq.remove(t)
            else:
                seq.append(t)
            return seq

    # ---------- the general assumption (set-up): load, save, show the questions it needs ----------
    @callback(
        Output("cinema_rbs_suspect", "value"),
        Output("cinema_rbs_favour", "value"),
        Output("cinema_rbs_order_opts", "data"),
        Output("cinema_rbs_order", "data", allow_duplicate=True),
        Output("cinema_rbs_inactive", "options"),
        Output("cinema_rbs_inactive", "value"),
        Output("cinema_rbs_sponsor", "options"),
        Output("cinema_rbs_sponsor", "value"),
        Output("cinema_rbs_unpub", "options"),
        Output("cinema_rbs_unpub", "value"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        prevent_initial_call="initial_duplicate",
    )
    def rb_setup_load(out_idx, group, store, net_data):
        if group != "rb" or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        valid = df[pd.to_numeric(df.get(f"seTE{k + 1}"), errors="coerce") > 0] if f"seTE{k + 1}" in df else df
        trts = sorted(set(valid["treat1"].astype(str)) | set(valid["treat2"].astype(str)))
        st = _rb_state(store, k)["setup"]
        keep = lambda v: [x for x in (v or []) if x in trts]
        return (st.get("suspect"), st.get("favour"), trts, keep(st.get("order")), trts, keep(st.get("inactive")),
                trts, keep(st.get("sponsor")), trts, keep(st.get("unpub")))

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rbs_suspect", "value"),
        Input("cinema_rbs_favour", "value"),
        Input("cinema_rbs_order", "data"),
        Input("cinema_rbs_inactive", "value"),
        Input("cinema_rbs_sponsor", "value"),
        Input("cinema_rbs_unpub", "value"),
        State("cinema_outcome", "value"),
        State("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_setup_save(suspect, favour, order, inactive, sponsor, unpub, out_idx, group, store):
        if group != "rb":
            raise PreventUpdate
        k = int(out_idx or 0)
        new = {"suspect": suspect, "favour": favour, "order": list(order or []), "inactive": list(inactive or []),
               "sponsor": list(sponsor or []), "unpub": list(unpub or [])}
        old = _rb_state(store, k)["setup"]
        norm = lambda d: {kk: d.get(kk) or ([] if kk not in ("suspect", "favour") else None) for kk in new}
        if norm(old) == norm(new):
            raise PreventUpdate
        return _rb_patch(store, k, None, "setup", new)

    @callback(
        Output("cinema_rbs_more", "style"),
        Output("cinema_rbs_order_row", "style"),
        Output("cinema_rbs_inactive_row", "style"),
        Output("cinema_rbs_sponsor_row", "style"),
        Output("cinema_rbs_order_label", "children"),
        Output("cinema_rbs_summary", "children"),
        Input("cinema_rbs_suspect", "value"),
        Input("cinema_rbs_favour", "value"),
        Input("cinema_rbs_order", "data"),
        Input("cinema_rbs_inactive", "value"),
        Input("cinema_rbs_sponsor", "value"),
    )
    def rb_setup_view(suspect, favour, order, inactive, sponsor):
        on, off = {}, {"display": "none"}
        more = on if suspect == "yes" else off
        if suspect == "no":
            text = ("Every pair starts as \u201cNo bias detected\u201d for publication bias; change the "
                    "exceptions in the table.")
        elif suspect == "yes" and favour == "newer":
            text = ("Pairs start as \u201cSuspected bias favouring\u201d the newer of the two interventions "
                    "(the order you chose)." if order else "Choose the interventions from the oldest to the newest.")
        elif suspect == "yes" and favour == "active":
            text = ("Pairs of an active and an inactive intervention start as suspected bias favouring the active "
                    "one; other pairs as no bias detected." if inactive else "Choose the inactive interventions.")
        elif suspect == "yes" and favour == "sponsor":
            text = ("Pairs start as \u201cSuspected bias favouring\u201d the intervention that comes later in your "
                    "order (the sponsored one)." if order else
                    "Choose the interventions in order, so that in each comparison the sponsored one comes later.")
        elif suspect == "yes" and favour == "pairwise":
            text = "No starting judgement: judge publication bias for each pair in the table."
        elif suspect == "yes":
            text = "Choose which intervention the bias would favour."
        else:
            text = "Answer this first: it fills in the publication bias column for you."
        order_label = ("Interventions in order, so that in each comparison the sponsored one comes later (choose "
                       "them in this order)" if favour == "sponsor" else
                       "Interventions from the oldest to the newest (choose them in this order)")
        return (more, on if favour in ("newer", "sponsor") else off, on if favour == "active" else off,
                off, order_label, text)

    # ---------- the comparison-adjusted funnel plot (as on the Results page), in a window ----------
    @callback(
        Output("cinema_rbs_funnel_modal", "is_open"),
        Output("cinema_rbs_funnel_ref", "options"),
        Output("cinema_rbs_funnel_ref", "value"),
        Output("cinema_rbs_funnel_mode", "value"),
        Output("cinema_rbs_funnel_seq_opts", "data"),
        Output("cinema_rbs_funnel_seq", "data", allow_duplicate=True),
        Input("cinema_rbs_funnel_open", "n_clicks"),
        Input("cinema_rbs_funnel_close", "n_clicks"),
        State("cinema_rbs_inactive", "value"),
        State("cinema_rbs_order", "data"),
        State("cinema_rbs_sponsor", "value"),
        State("cinema_rbs_favour", "value"),
        State("cinema_rbs_funnel_ref", "value"),
        State("cinema_outcome", "value"),
        State("net_data_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_funnel_window(_open, _close, inactive, order, sponsor, favour, current, out_idx, net_data):
        if ctx.triggered_id == "cinema_rbs_funnel_close":
            return False, no_update, no_update, no_update, no_update, no_update
        if not ctx.triggered or not ctx.triggered[0]["value"] or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        se = pd.to_numeric(df.get(f"seTE{k + 1}"), errors="coerce") if f"seTE{k + 1}" in df else None
        valid = df[se > 0] if se is not None else df
        counts = pd.concat([valid["treat1"], valid["treat2"]]).astype(str).value_counts()
        trts = sorted(counts.index)
        # the reference: an inactive intervention or the oldest one of the set-up, else the most connected
        ref = current if current in trts else next(
            (t for t in list(inactive or []) + list(order or [])[:1] if t in trts), counts.index[0] if len(counts) else None)
        # the direction of the general assumption
        mode, seq = "ref", []
        if favour in ("newer", "sponsor") and order:
            mode, seq = "order", [t for t in order if t in trts]
        return True, trts, ref, mode, trts, seq

    @callback(
        Output("cinema_rbs_funnel_fig", "figure"),
        Output("cinema_rbs_funnel_ref_row", "style"),
        Output("cinema_rbs_funnel_seq_row", "style"),
        Output("cinema_rbs_funnel_seq_label", "children"),
        Input("cinema_rbs_funnel_ref", "value"),
        Input("cinema_rbs_funnel_mode", "value"),
        Input("cinema_rbs_funnel_seq", "data"),
        Input("cinema_rbs_funnel_modal", "is_open"),
        State("cinema_outcome", "value"),
        State("funnel_data_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
    )
    def rb_funnel_fig(ref, mode, seq, is_open, out_idx, funnel_data, net_data):
        if not is_open:
            raise PreventUpdate
        on, off = {}, {"display": "none"}
        k = int(out_idx or 0)
        if mode == "order":
            from tools.functions_funnel_plot import funnel_oriented
            label = "Interventions in order, earliest first (e.g. oldest first; choose them in this order)"
            return funnel_oriented(funnel_data, k, net_data, "order", seq), off, on, label
        if not ref:
            raise PreventUpdate
        from tools.functions_funnel_plot import __Tap_funnelplot as _adjusted
        return _adjusted([{"label": ref, "id": ref}], k, funnel_data, net_data), on, off, ""

    # ---------- one pair at a time: details and questions ----------
    def _pair_rows(store, k, net_data, raw_data, settings):
        rows, _ = pairwise_table(net_df_of(net_data), k, store, raw_data, settings)
        return {r["key"]: r for r in rows}

    @callback(
        Output("cinema_rbd_key", "data"),
        Output("cinema_rbd", "style"),
        Output("cinema_rbd_title", "children"),
        Output("cinema_rbd_facts", "children"),
        Output("cinema_rbd_within", "style"),
        Output("cinema_rbd_q1", "value"),
        Output("cinema_rbd_q2", "value"),
        Output("cinema_rbd_q2_row", "style"),
        Output("cinema_rbd_wfav", "options"),
        Output("cinema_rbd_wfav", "value"),
        Output("cinema_rbd_wfav_row", "style"),
        Output("cinema_rbd_reasons", "value"),
        Output("cinema_rbd_across", "options"),
        Output("cinema_rbd_across", "value"),
        Output("cinema_rbd_result", "children"),
        Output("cinema_rbd_funnel", "figure"),
        Output("cinema_rbd_funnel", "style"),
        Input("cinema-rbpw-grid", "cellClicked"),
        Input("cytoscape_cinema", "selectedEdgeData"),
        Input("cinema_rbd_close", "n_clicks"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        State("cinema_rbd_key", "data"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        State("forest_data_prws_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_detail(cell, edges, _close, store, out_idx, group, key, net_data, raw_data, settings, pw_data):
        hidden = ({"display": "none"},) + (no_update,) * 15
        trig = ctx.triggered_id
        if group != "rb" or not net_data or trig == "cinema_rbd_close" or trig in ("cinema_outcome",
                                                                                  "cinema_domain"):
            return (None,) + hidden
        if trig == "cinema-rbpw-grid":
            if not cell or cell.get("colId") not in ("comparison", "group", "rep", "ident", "egger"):
                raise PreventUpdate
            key = cell.get("rowId") or key
        elif trig == "cytoscape_cinema":
            if not edges or len(edges) != 1:
                raise PreventUpdate
            key = pkey(edges[0].get("source"), edges[0].get("target"))
        if not key:
            raise PreventUpdate
        k = int(out_idx or 0)
        rows = _pair_rows(store, k, net_data, raw_data, settings)
        r = rows.get(key)
        if r is None:
            return (None,) + hidden
        a, b = r["t1"], r["t2"]
        j = _rb_state(store, k)["pw"].get(key) or {}
        # facts of the pair
        miss = r["missing"]
        facts = [html.Div([html.B(GROUPS[r["group"]]), html.Span(f" \u00b7 {r['rep']} studies reporting this "
                                                                f"outcome, {r['ident']} identified in the review")])]
        if miss:
            share = ""
            if r.get("p_id") and r.get("p_rep") is not None:
                lost = max(0, r["p_id"] - (r["p_rep"] or 0))
                share = f" ({lost} of {r['p_id']} participants, {100 * lost / r['p_id']:.0f}%)" if r["p_id"] else ""
            facts.append(html.Div([html.Span(f"Studies not reporting this outcome{share}: "),
                                   html.Span(", ".join(f"{m[0]}" + (f" (n = {m[1]})" if m[1] else "")
                                                       for m in miss[:12]) + (" \u2026" if len(miss) > 12 else ""))],
                                  className="cinema-rb-missing-list"))
        elif r["group"] != "C":
            facts.append(html.Div("Every study of this pair reports the outcome: no results are missing within studies "
                                  "(the first questions are answered \u201cNo bias detected\u201d for you).",
                                  className="cinema-rb-ok"))
        else:
            facts.append(html.Div("No study compared these two interventions: only publication bias (unpublished "
                                  "studies of this comparison) applies.", className="cinema-rb-ok"))
        if r["egger"]:
            facts.append(html.Div(["Small-study effects (Egger's test): ", r["egger"]]))
        # questions
        q2_show = {} if j.get("q1") == "Yes" else {"display": "none"}
        fav_show = {} if j.get("q1") == "Yes" and j.get("q2") == "Yes" else {"display": "none"}
        across_opts = [{"label": "No bias detected", "value": "no"},
                       {"label": f"Suspected bias favouring {a}", "value": f"fav:{a}"},
                       {"label": f"Suspected bias favouring {b}", "value": f"fav:{b}"}]
        from tools.functions_cinema_rb import setup_across
        rule = setup_across(_rb_state(store, k)["setup"], a, b)
        if rule:
            across_opts.append({"label": f"Use my general assumption ({judgement_label(rule)})", "value": "rule"})
        across_val = j.get("across") or ("rule" if rule else None)
        # the resulting judgement as a sentence
        res = []
        if r["_within"] and r["_within"] != "na":
            res.append(f"Selective outcome reporting: {judgement_label(r['_within'])}"
                       + (" (no study misses the outcome)" if r["within_src"] == "auto" else "") + ".")
        if r["_across"]:
            res.append(f"Publication bias: {judgement_label(r['_across'])}"
                       + (" (your general assumption)" if r["across_src"] == "rule" else "") + ".")
        res.append(html.B(f"Overall: {judgement_label(r['_overall'])}." if r["_overall"] else
                          "Overall: not judged yet (answer the questions above)."))
        result = [html.Div(x) for x in res]
        # funnel plot of the comparison (at least 5 studies)
        fig, fstyle = {}, {"display": "none"}
        if r["n_rep"] >= 5:
            try:
                from tools.functions_funnel_plot import __Tap_funnelplot_normal as _funnel
                fig = _funnel([{"source": a, "target": b}], k, net_data, pw_data)
                fstyle = {"height": "320px"}
            except Exception as e:
                print(f"[CINeMA] reporting bias, funnel plot: {e}")
        return (key, {}, f"{a} vs {b}", facts, {"display": "none"} if r["group"] == "C" else {},
                j.get("q1"), j.get("q2"), q2_show, [a, b], j.get("wfav"), fav_show, j.get("reasons") or [],
                across_opts, across_val, result, fig, fstyle)

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rbd_q1", "value"),
        Input("cinema_rbd_q2", "value"),
        Input("cinema_rbd_wfav", "value"),
        Input("cinema_rbd_across", "value"),
        Input("cinema_rbd_reasons", "value"),
        State("cinema_rbd_key", "data"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_detail_save(q1, q2, wfav, across, reasons, key, out_idx, store):
        if not key:
            raise PreventUpdate
        k = int(out_idx or 0)
        pw = _rb_state(store, k)["pw"]
        j = dict(pw.get(key) or {})
        new = dict(j)
        new["q1"] = q1
        new["q2"] = q2 if q1 == "Yes" else None
        new["wfav"] = wfav if q1 == "Yes" and q2 == "Yes" else None
        new["across"] = None if across in (None, "rule") else across
        new["reasons"] = list(reasons or [])
        clean = lambda d: {kk: v for kk, v in d.items() if v not in (None, [], "")}
        if clean(new) == clean(j):
            raise PreventUpdate
        return _rb_patch(store, k, None, "pw", dict(pw, **{key: clean(new)}))

    # the meta-regression model: offered when the general assumption is "active vs one common inactive reference"
    @callback(
        Output("cinema_rbrm_model_row", "style"),
        Output("cinema_rbrm_model", "options"),
        Output("cinema_rbrm_model", "value"),
        Output("cinema_rbrm_model_ref_row", "style"),
        Output("cinema_rbrm_model_ref", "options"),
        Output("cinema_rbrm_model_ref", "value"),
        Input("cinema_eval_STORAGE", "data"),
        Input("cinema_outcome", "value"),
        Input("cinema_domain", "value"),
        State("net_data_STORAGE", "data"),
    )
    def rb_model_view(store, out_idx, group, net_data):
        if group != "rb" or not net_data:
            raise PreventUpdate
        from tools.functions_cinema_rb import common_reference, common_model_offered
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        trts = sorted(set(df["treat1"].astype(str)) | set(df["treat2"].astype(str)))
        st = _rb_state(store, k)
        off = {"display": "none"}
        # not offered: hidden, and the saved choice is left as it is (the table then uses a slope for each intervention)
        if not common_model_offered(st["setup"]):
            return off, no_update, no_update, off, no_update, no_update
        from_setup = st["setup"].get("suspect") == "yes"
        ref = common_reference(st["setup"], trts, st.get("model_ref"))
        if from_setup and not ref:   # "active" with none or several inactive interventions: no common reference
            return off, no_update, no_update, off, no_update, no_update
        opts = [{"label": "A slope for each intervention (ROB-MEN's recommended choice)", "value": "unrelated"},
                {"label": (f"One common slope, every active intervention vs {ref}" if ref else
                           "One common slope vs an inactive comparator"), "value": "common",
                 "disabled": not ref and from_setup}]
        model = st["model"] if st["model"] in ("unrelated", "common") else "unrelated"
        ref_row = {} if (not from_setup and model == "common") else off
        return {}, opts, model, ref_row, trts, st.get("model_ref")

    @callback(
        Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
        Input("cinema_rbrm_model", "value"),
        Input("cinema_rbrm_model_ref", "value"),
        State("cinema_outcome", "value"),
        State("cinema_domain", "value"),
        State("cinema_eval_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def rb_model_save(model, ref, out_idx, group, store):
        if group != "rb":
            raise PreventUpdate
        k = int(out_idx or 0)
        st = _rb_state(store, k)
        trig = ctx.triggered_id
        if trig == "cinema_rbrm_model":
            if model not in ("unrelated", "common") or st["model"] == model:
                raise PreventUpdate
            return _rb_patch(store, k, None, "model", model)
        if (ref or None) == st.get("model_ref"):
            raise PreventUpdate
        return _rb_patch(store, k, None, "model_ref", ref or None)

    # downloads: the file type chosen on the Results page (Tables: CSV / Excel)
    for box in RB_BOXES:
        from dash import clientside_callback
        clientside_callback(
            """
            function(n) {
                if (!n) { return window.dash_clientside.no_update; }
                return {fmt: window.nmaTableFormat ? window.nmaTableFormat() : 'csv', ts: Date.now()};
            }
            """,
            Output(f"cinema_{box}_req", "data"),
            Input(f"cinema_{box}_download", "n_clicks"),
            prevent_initial_call=True,
        )

    @callback(
        Output("cinema_rbpw_file", "data"),
        Output("cinema_rbrm_file", "data"),
        Input("cinema_rbpw_req", "data"),
        Input("cinema_rbrm_req", "data"),
        State("cinema_outcome", "value"),
        State("cinema_eval_STORAGE", "data"),
        State("net_data_STORAGE", "data"),
        State("raw_data_STORAGE", "data"),
        State("import_settings_STORAGE", "data"),
        State("outcome_names_STORAGE", "data"),
        *_upload_states(),
        prevent_initial_call=True,
    )
    def rb_download(req_pw, req_rm, out_idx, store, net_data, raw_data, settings, names, *up):
        trig = ctx.triggered_id
        req = req_pw if trig == "cinema_rbpw_req" else req_rm
        if not isinstance(req, dict) or not net_data:
            raise PreventUpdate
        k = int(out_idx or 0)
        df = net_df_of(net_data)
        pw_rows, _ = pairwise_table(df, k, store, raw_data, settings)
        if trig == "cinema_rbpw_req":
            table = pd.DataFrame([{
                "Group": r["group_name"], "Comparison": r["comparison"],
                "Studies reporting this outcome (participants)": r["rep"],
                "Studies identified in the review (participants)": r["ident"],
                "Small-study test (>= 10 studies)": r["egger"],
                "Q1 results unavailable because of the result": r["q1"], "Q2 enough to change the result": r["q2"],
                "Missing results favour": r["wfav"], "Within-study assessment of bias": r["within"],
                "Across-study assessment of bias": r["across"], "Overall judgement": r["overall"]} for r in pw_rows])
            base = "pairwise_comparisons_table"
        else:
            rows = robmen_table(df, k, store, pw_rows, _uploaded(up, k))
            table = pd.DataFrame([{
                "Network estimate": r["comparison"],
                "Evidence": "Mixed / only direct" if r["type"] == "Mixed" else "Only indirect",
                f"Contribution from bias favouring the first (%)": r["c1"],
                f"Contribution from bias favouring the second (%)": r["c2"],
                "Evaluation of contribution": r["contr"], "Bias assessment for indirect evidence": r["ind"],
                "Network estimate (95% CI)": r["nma"], "Meta-regression at smallest variance (95% CI)": r["nmr"],
                "Evaluation of small-study effects": r["sse"], "Overall risk of bias": r["overall"]} for r in rows])
            base = "robmen_table"
        names = names if isinstance(names, list) else []
        name = names[k] if k < len(names) and names[k] else f"outcome{k + 1}"
        base += "_" + "".join(ch if ch.isalnum() else "_" for ch in str(name))
        if req.get("fmt") == "xlsx":
            def to_xlsx(buf):
                with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
                    table.to_excel(w, index=False, sheet_name="ROB-MEN")
            file = dcc.send_bytes(to_xlsx, f"{base}.xlsx")
        else:
            file = dcc.send_data_frame(table.to_csv, f"{base}.csv", index=False)
        return (file, no_update) if trig == "cinema_rbpw_req" else (no_update, file)

# Knowledge Translation Page
# Ported from NMAstudio-app-main/tools/layouts_KT.py

from tools.effect_measures import is_ratio
import dash
from dash import html, dcc, callback, Input, Output, State, ctx, no_update, clientside_callback, ALL
import dash_bootstrap_components as dbc
from tools.ui_components import empty_state
from tools.utils import fit_header_widths, modifier_name
import dash_daq as daq
from dash.exceptions import PreventUpdate
import base64
import io


from tools.layouts_KT import *

from tools.skt_table import treat_compare_grid, modal_compare_grid
from tools.functions_skt_others import (
    get_skt_elements,
    skt_stylesheet,
    __generate_skt_stylesheet,
    __generate_skt_stylesheet2,
)
from tools.functions_skt_boxplot import __show_boxplot, __show_scatter
from tools.functions_skt_abs_forest import __Change_Abs
from assets.cytoscape_styleesheeet import get_stylesheet

# Navbar is added globally in app.py, not needed here
from tools.skt_data_helpers import (
    Generate_advanced_data,
    Generate_kt_standad_data,
    Generate_kt_standad_columnDefs,
    add_absolute_labels,
    summary_effect_mode,
    Generate_advanced_columnDefs,
    Generate_advanced_detailColumnDefs,
    update_kt_plots_scale,
    _change_abs_diff
)
import pandas as pd
import numpy as np
from io import StringIO
from tools.kt_info import kt_info_content
from tools.tutorial_videos import register_tutorial

# Register page with Dash
dash.register_page(
    __name__, path="/knowledge-translation", name="NMA-KIT"
)

# Page layout with redirect support
layout = html.Div(
    id="kt_page",
    children=[
        # Hidden location component for redirects when results are reset
        dcc.Location(id="kt_page_location", refresh=True),
        # Placeholder shown when results are not ready
        # Note: Navbar is added globally in app.py, no need to add here
        html.Div(
            id="kt_not_ready_placeholder",
            className="nma-modern ui-empty-page",
            style={"display": "none"},
            children=empty_state(
                "NMA-KIT",
                "The NMA-KIT needs analysis results",
                "The NMA-KIT builds an interactive summary of your findings from the network meta-analysis results, so it becomes available once an analysis has been run.",
                steps=[
                    "Go to Setup and upload your dataset (a demonstration dataset can be downloaded there).",
                    "Complete the setup steps and click Run analysis.",
                    "When the analysis has finished, come back to this page.",
                ],
            ),
        ),
        # Main KT content - uses Sktpage layout from skt_layout.py
        # Note: Navbar is added globally in app.py, no need to add here
        html.Div(
            id="kt_main_content",
            className="nma-modern nma-kt",
            style={"display": "none"},
            # (node-splitting by SIDDE running in the background: tools/sidde_jobs.py)
            children=[html.Div(id="sidde_status_kit", className="sidde-status-list"), Sktpage()],
        ),
    ],
)


# ================================
# CALLBACKS FOR KNOWLEDGE TRANSLATION PAGE
# ================================


# Toggle between Standard and Advanced versions
# @callback(
#     Output("skt_sub_content", "children"),
#     Input("toggle_grid_select", "value"),
#     prevent_initial_call=True,
# )
# def toggle_skt_version(toggle_value):
#     """Switch between Standard (non-expert) and Advanced (expert) versions."""
#     if toggle_value:
#         return skt_layout()
#     else:
#         return skt_nonexpert()

@callback(
    Output("skt_nonexpert_page", "style"),
    Output("sky_expert_page", "style"),
    Output("kt_outcome_summary", "style"),
    Output("kt_outcome_detailed", "style"),
    Input("kt_page_location", "pathname"),
    Input("toggle_grid_select", "value"),
    prevent_initial_call=True,
)
def toggle_skt_version(path, toggle_value):
    """Switch between Standard (non-expert) and Advanced (expert) versions,
    and show the outcome dropdown of the shown version."""
    show, hide = {"display": "block"}, {"display": "none"}
    # outcome of the detailed report: hidden but keeping its space, so the options card keeps the same
    # size in both reports
    # (shown: no display value, so assets/kt.css keeps the label next to the dropdown)
    # (opacity too: the dropdown arrow sets its own visibility and stayed visible)
    keep_space, shown = {"visibility": "hidden", "opacity": 0, "pointerEvents": "none"}, {}
    if toggle_value:
        return show, hide, show, keep_space
    else:
        return hide, show, hide, shown


@callback(
    Output("cinema_warning_div", "style"),
    Input("kt_page_location", "pathname"),
    State("cinema_net_data_STORAGE", "data"),
)
def show_cinema_warning(pathname, cinema_data):
    """Show warning if no CINeMA files are uploaded."""
    if pathname != "/knowledge-translation":
        raise PreventUpdate
    
    # Check if cinema_data has any valid data
    has_cinema_data = False
    if cinema_data and isinstance(cinema_data, list):
        has_cinema_data = any(item is not None and item != "" for item in cinema_data)
    
    if has_cinema_data:
        return {"display": "none"}
    else:
        return {"display": "block"}


from tools.functions_skt_abs_forest import __Change_Abs




clientside_callback(
    """(id) => {
        dash_ag_grid.getApiAsync(id).then((grid) => {
            grid.addEventListener('rowGroupOpened', (em) => {
                if (em.node.detailNode && em.expanded) {
                    const gridDetail = em.node.detailNode.detailGridInfo
                    gridDetail.api.addEventListener('cellClicked', 
                    (ed) => {
                    // the clicked intervention travels with the row id ("::name"), so the right comparison
                    // opens also after the rows were dragged into another order
                    const name = ed.data && ed.data.Treatment != null ? '::' + encodeURIComponent(ed.data.Treatment) : ''
                    const newChange = {...ed, node: {id:`${gridDetail.id} - ${ed.node.id}${name}`}}
                    em.api.getGridOption('onCellClicked')(newChange)
                    })
                    // rows dragged into another order: keep that order in the table's data, so it stays
                    // when the table is redrawn (smallest worthwhile difference, scale, options...)
                    gridDetail.api.addEventListener('rowDragEnd', () => {
                        const list = em.node.data && em.node.data.Treatments
                        if (!Array.isArray(list)) { return }
                        const shown = []
                        gridDetail.api.forEachNodeAfterFilterAndSort((n) => { if (n.data) { shown.push(n.data) } })
                        const hidden = list.filter((r) => shown.indexOf(r) < 0)
                        list.splice(0, list.length, ...hidden, ...shown)
                    })
                }
            })
        })
        return window.dash_clientside.no_update
    }""",
    Output('forest-fig-pairwise', 'id'),
    Input('quickstart-grid', 'id')
)


@callback(
    Output("modal_forest", "is_open"), 
    Input("quickstart-grid", "cellClicked"),
    Input("close_forest", "n_clicks"),
)

def display_forestplot2(cell, _):
    if ctx.triggered_id == "close_forest":
        return False
    if cell is not None and len(cell) != 0 and 'colId' in cell and cell['colId'] == "direct" and cell['value'] is not None and cell['value']!= '':
        return True
    return no_update

from tools.functions_show_forest_plot import __show_forest_plot

@callback(
   [ Output('forest-fig-pairwise', 'figure'),
    Output('forest-fig-pairwise', 'style'),
    Output('kt_pairwise_het', 'children')],
    [Input("quickstart-grid", "cellClicked"),
    State('forest-fig-pairwise', 'style'),
    State('forest_data_prws_STORAGE', 'data'),
    State("quickstart-grid", "rowData"),
    State("net_data_STORAGE", "data"),
    State("sktdropdown-out", "value"),
    State("results_source_STORAGE", "data"),
    ]
)

def show_forest_plot(cell, style_pair, forest_data_storage, rowData, net_data, out_idx, source=None):
    """Pairwise forest plot of a comparison (click a "Direct effect" cell of a nested table): the same
    plot as on the Results page (tools/functions_pairwise_plots.py)."""
    if not cell or cell.get("colId") != "direct" or not cell.get("value") or not rowData:
        raise PreventUpdate
    if isinstance(source, dict) and source.get("results") == "uploaded" and not source.get("pairwise"):
        # uploaded results ("Import existing results") without the pairwise meta-analyses: say so
        import plotly.graph_objects as go
        note = html.Div(
            [html.Span("i", className="ui-note-icon"),
             html.Span(["The pairwise meta-analyses forest plots are not available: the results were uploaded and "
                        "NMAstudio was not asked to produce them (Import existing results). ",
                        html.A("Change this choice", href="/import-results?change=1", className="kt-change-link")])],
            className="ui-note kt-not-available")
        return go.Figure(), dict(style_pair or {}, display="none"), note
    out_idx = int(out_idx or 0)
    # nested row id "detail_<comparator> - <position in the nested table>"; the position counts the
    # hidden scale row, so it is used instead of the row index shown on screen
    row_id = str(cell.get("rowId", ""))
    try:
        from urllib.parse import unquote
        src = row_id.split("_", 1)[1].rsplit(" - ", 1)[0]
        tail = row_id.rsplit(" - ", 1)[1]
        if "::" in tail:
            # the clicked intervention is in the row id (also right after the rows were reordered)
            trgt = unquote(tail.split("::", 1)[1])
        else:
            pos = int(tail)
            master = next(r for r in rowData if r.get("Reference") == src)
            trgt = master["Treatments"][pos]["Treatment"]
    except (IndexError, ValueError, StopIteration, KeyError, TypeError):
        raise PreventUpdate
    from tools.functions_pairwise_plots import __update_forest_pairwise, pairwise_heterogeneity
    fig, style = __update_forest_pairwise([{"source": src, "target": trgt}], out_idx,
                                          forest_data_storage, dict(style_pair or {}), net_data,
                                          orient=(trgt, src))  # intervention vs comparator, as in the table
    style.update({"width": "100%", "display": "block"})
    return fig, style, pairwise_heterogeneity(src, trgt, out_idx, forest_data_storage)



@callback(
    Output("treat_comp", "children"),
    Output("num_RCT", "children"), 
    Output("num_sample", "children"),
    Output("mean_modif", "children"),
    Input("quickstart-grid", "cellClicked"),
    State("sktdropdown-out", "value"),
    State("net_data_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    State("kt_modifier_names", "data"),
)
def display_sktinfo3(cell, out_idx, net_data, effect_modifiers, mod_names=None):
    treat_comp = num_RCT = num_sample = text_info = ''

    if not cell or cell.get('colId') != "Treatment" or not cell.get('value'):
        return treat_comp, num_RCT, num_sample, text_info

    treat = cell['value']
    refer = cell['rowId'].split('_')[1].split(' ')[0]
    # heading: the comparison (styles: .kt-detail-* and .kt-stat in assets/kt.css)
    treat_comp = html.Div([html.Div(f"{treat} vs {refer}", className="kt-detail-title"),
                           html.Div("Intervention vs comparator", className="kt-detail-sub")])

    from tools.utils import get_net_data_json, count_participants
    df_net = pd.read_json(get_net_data_json(net_data), orient="split").round(3)

    # studies that compare the two interventions directly
    pair_set = {(treat, refer), (refer, treat)}
    dat_extract = df_net[df_net.apply(lambda row: (row['treat1'], row['treat2']) in pair_set, axis=1)]
    n_studies = dat_extract["studlab"].nunique() if "studlab" in dat_extract.columns else len(dat_extract)
    num_RCT = kt_stat("Studies comparing them directly", n_studies)

    if n_studies == 0:
        return (treat_comp, num_RCT,
                html.Div("No study compares these two interventions directly: their comparison in the "
                         "network comes from indirect evidence only.", className="kt-detail-note"), "")

    # participants: same count as the rest of the app (each arm of each study once)
    total = count_participants(dat_extract, out_idx)
    num_sample = kt_stat("Participants in these studies", f"{total:,}" if total is not None else "–")

    # mean of the effect modifiers (the study values are means) in these studies
    rows = []
    for modif in effect_modifiers or []:
        col = modif + '1' if modif + '1' in dat_extract.columns else modif
        if col in dat_extract.columns:
            mean_val = pd.to_numeric(dat_extract.drop_duplicates("studlab")[col], errors="coerce").mean()
            rows.append(kt_stat(f"Mean {modifier_name(modif, mod_names)}",
                                "–" if pd.isna(mean_val) else round(mean_val, 2)))
    text_info = [html.Div("Potential effect modifiers", className="kt-detail-section")] + rows if rows else ""

    return treat_comp, num_RCT, num_sample, text_info




@callback(
    Output("modal_transitivity", "is_open"), 
    Input("trans_button", "n_clicks"),
    Input("close_trans", "n_clicks"),
)

def display_transitivity(cell, _):
    if ctx.triggered_id == "close_trans":
        return False
    if ctx.triggered_id == "trans_button":
        return True


# Callback for save_picos button (Standard version) - disable after click, re-enable when textarea is edited
@callback(
    Output("save_picos", "disabled"),
    Output("save_picos", "style"),
    Output("save_picos", "className"),
    Output("picos_text_STORAGE", "data", allow_duplicate=True),
    Output("picos_textarea_advanced", "value", allow_duplicate=True),
    Input("save_picos", "n_clicks"),
    Input("picos_textarea", "value"),
    State("save_picos", "style"),
    State("picos_text_STORAGE", "data"),
    State("picos_textarea_advanced", "value"),
    prevent_initial_call=True,
)
def toggle_save_picos_button(n_clicks, textarea_value, current_style, current_storage, advanced_value):
    """
    Disable the save_picos button after clicking it (turns gray).
    Re-enable it when the picos_textarea is edited (and content differs from storage).
    Save textarea content to storage when save button is clicked.
    Sync with advanced textarea.
    """
    triggered_id = ctx.triggered_id
    
    # Base style from layout
    base_style = {
        'color': 'white',
        'background-color': 'rgb(0 172 156)',
        'display': 'inline-block',
        'justify-self': 'end',
        'border': 'unset',
        'padding': '4px'
    }
    
    disabled_style = {
        'color': '#999',
        'background-color': '#ccc',
        'display': 'inline-block',
        'justify-self': 'end',
        'border': 'unset',
        'padding': '4px',
        'cursor': 'not-allowed',
        'pointer-events': 'none'
    }
    
    if triggered_id == "save_picos":
        # Button was clicked - disable it, save text to storage, sync advanced textarea
        # Only sync if values differ to avoid unnecessary triggers
        sync_value = textarea_value if textarea_value != advanced_value else no_update
        return True, disabled_style, "sub-button disabled-btn", textarea_value, sync_value
    elif triggered_id == "picos_textarea":
        # Only re-enable if textarea content differs from stored value (actual edit, not load/sync)
        if textarea_value != current_storage:
            return False, base_style, "sub-button", no_update, no_update
        # Content matches storage (this is a load or sync), keep disabled
        return no_update, no_update, no_update, no_update, no_update
    
    return no_update, no_update, no_update, no_update, no_update


# Callback for save_picos_advanced button (Advanced version) - disable after click, re-enable when textarea is edited
@callback(
    Output("save_picos_advanced", "disabled"),
    Output("save_picos_advanced", "style"),
    Output("save_picos_advanced", "className"),
    Output("picos_text_STORAGE", "data", allow_duplicate=True),
    Output("picos_textarea", "value", allow_duplicate=True),
    Input("save_picos_advanced", "n_clicks"),
    Input("picos_textarea_advanced", "value"),
    State("save_picos_advanced", "style"),
    State("picos_text_STORAGE", "data"),
    State("picos_textarea", "value"),
    prevent_initial_call=True,
)
def toggle_save_picos_advanced_button(n_clicks, textarea_value, current_style, current_storage, standard_value):
    """
    Disable the save_picos_advanced button after clicking it (turns gray).
    Re-enable it when the picos_textarea_advanced is edited (and content differs from storage).
    Save textarea content to storage when save button is clicked.
    Sync with standard textarea.
    """
    triggered_id = ctx.triggered_id
    
    # Base style from layout
    base_style = {
        'color': 'white',
        'background-color': 'rgb(0 172 156)',
        'display': 'inline-block',
        'justify-self': 'end',
        'border': 'unset',
        'padding': '4px'
    }
    
    disabled_style = {
        'color': '#999',
        'background-color': '#ccc',
        'display': 'inline-block',
        'justify-self': 'end',
        'border': 'unset',
        'padding': '4px',
        'cursor': 'not-allowed',
        'pointer-events': 'none'
    }
    
    if triggered_id == "save_picos_advanced":
        # Button was clicked - disable it, save text to storage, sync standard textarea
        # Only sync if values differ to avoid unnecessary triggers
        sync_value = textarea_value if textarea_value != standard_value else no_update
        return True, disabled_style, "sub-button disabled-btn", textarea_value, sync_value
    elif triggered_id == "picos_textarea_advanced":
        # Only re-enable if textarea content differs from stored value (actual edit, not load/sync)
        if textarea_value != current_storage:
            return False, base_style, "sub-button", no_update, no_update
        # Content matches storage (this is a load or sync), keep disabled
        return no_update, no_update, no_update, no_update, no_update
    
    return no_update, no_update, no_update, no_update, no_update


# Callback to load PICOS text from storage when page loads (both textareas)
@callback(
    Output("picos_textarea", "value"),
    Output("picos_textarea_advanced", "value"),
    Input("kt_page_location", "pathname"),
    State("picos_text_STORAGE", "data"),
    prevent_initial_call=False,
)
def load_picos_text(pathname, stored_text):
    """
    Load PICOS text from storage when the KT page is loaded.
    Populates both standard and advanced textareas.
    """
    if pathname == "/knowledge-translation" and stored_text:
        return stored_text, stored_text
    return no_update, no_update
    


# Transitivity window: same figure as the Results page; comparisons selected (clicked edges) in the
# network graph of the shown report are highlighted
from tools.functions_boxplots import __update_boxplot, __update_scatter


@callback(Output('boxplot_skt', 'figure'),
              Input('box_kt_scatter', 'value'),
              Input('ddskt-trans', 'value'),
              Input('modal_transitivity', 'is_open'),
              State('toggle_grid_select', 'value'),
              State('cytoscape_skt2', 'selectedEdgeData'),
              State('cytoscape_skt', 'selectedEdgeData'),
              State('net_data_STORAGE', 'data'),
              Input('kt_modifier_names', 'data'),
              State('stand-sktdropdown-out', 'value'),
              State('sktdropdown-out', 'value'),
              )
def update_boxplot_scatter(scatter, value, is_open, summary_shown, edges_summary, edges_detailed, net_data,
                           mod_names=None, outcome_summary=0, outcome_detailed=0):
    edges = edges_summary if summary_shown else edges_detailed
    label = modifier_name(value, mod_names) if value else None  # the user's own name (effect modifier cards)
    if scatter:
        # (point size: the inverse variance for the outcome of the report shown)
        outcome = outcome_summary if summary_shown else outcome_detailed
        return __update_scatter(value, edges, net_data, label, outcome=int(outcome or 0))
    return __update_boxplot(value, edges, net_data, label)


# "Download" in the transitivity window: the plot as PNG
clientside_callback(
    """
    function(n) {
        if (!n) { return window.dash_clientside.no_update; }
        var el = document.querySelector('#boxplot_skt .js-plotly-plot');
        if (el && window.Plotly) {
            var fmt = window.nmaFigureFormat ? window.nmaFigureFormat() : 'png';  // file type chosen on Results
            window.Plotly.downloadImage(el, {format: fmt, filename: 'transitivity', scale: 3});
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output('kt-trans-download', 'title'),
    Input('kt-trans-download', 'n_clicks'),
    prevent_initial_call=True,
)



# ---------- the two network graphs: same look and options as the Results page ----------
# prefix "kt" = KIT summary graph (cytoscape_skt2), "kt2" = Detailed report graph (cytoscape_skt)
from tools.functions_generate_stylesheet import __generate_stylesheet

KT_GRAPHS = {"kt": "cytoscape_skt2", "kt2": "cytoscape_skt",
             # CINeMA page (evaluation in NMAstudio, pages/CINeMA.py): the same graph options and behaviour
             "cin": "cytoscape_cinema"}

for prefix, graph_id in KT_GRAPHS.items():
    @callback(
        Output(graph_id, "stylesheet"),
        Input(graph_id, "tapNode"),
        Input(graph_id, "selectedNodeData"),
        Input(graph_id, "elements"),
        Input(graph_id, "selectedEdgeData"),
        Input(f"{prefix}_nclr", "children"),
        Input(f"{prefix}_eclr", "children"),
        Input(f"node_color_input_{prefix}", "value"),
        Input(f"edge_color_input_{prefix}", "value"),
        Input(f"{prefix}_label_size_input", "value"),
        Input(f"{prefix}_treat_name_input", "value"),
        Input(f"{prefix}_nds", "children"),
        Input(f"{prefix}_egs", "children"),
        Input(f"{prefix}_size_scale", "value"),
    )
    def kt_graph_stylesheet(node, slct_nodesdata, elements, slct_edgedata, dd_nclr, dd_eclr,
                            custom_nd_clr, custom_edg_clr, label_size, treat_name, dd_nds, dd_egs, size_scale):
        stylesheet, _, _ = __generate_stylesheet(
            node, slct_nodesdata, elements, slct_edgedata, dd_nclr, dd_eclr, custom_nd_clr,
            custom_edg_clr, label_size, treat_name, dd_nds, dd_egs, None, None, False,
            size_scale=size_scale,
        )
        return stylesheet

    @callback(
        Output(graph_id, "layout"),
        Input(f"{prefix}-graph-layout-dropdown", "children"),
        prevent_initial_call=False,
    )
    def kt_graph_layout(layout):
        return {"name": (layout or "circle").lower(), "fit": True}

    # "Reset graph": back to the default network graph
    @callback(
        Output(f"{prefix}-graph-layout-dropdown", "children", allow_duplicate=True),
        Output(f"{prefix}_nds", "children", allow_duplicate=True),
        Output(f"{prefix}_nclr", "children", allow_duplicate=True),
        Output(f"{prefix}_egs", "children", allow_duplicate=True),
        Output(f"{prefix}_eclr", "children", allow_duplicate=True),
        Output(f"node_color_input_{prefix}", "value", allow_duplicate=True),
        Output(f"edge_color_input_{prefix}", "value", allow_duplicate=True),
        Output(f"{prefix}_label_size_input", "value"),
        Output(f"{prefix}_treat_name_input", "value"),
        Output(f"{prefix}_size_scale", "value"),
        Input(f"{prefix}-network-reset", "n_clicks"),
        prevent_initial_call=True,
    )
    def kt_reset_graph(n_clicks):
        if not n_clicks:
            raise PreventUpdate
        from tools.layouts_KT import KT_DEFAULT_SIZE_SCALE
        return "Circle", "Tot randomized", "", "Number of studies", "", None, None, "", "", KT_DEFAULT_SIZE_SCALE

    # deselect everything and fit the graph in its frame again after a reset
    clientside_callback(
        """
        function(n) {
            if (!n) { return window.dash_clientside.no_update; }
            // both NMA-KIT graphs: "Reset graph" in one report resets the graph of the other too (CINeMA page:
            // its own graph)
            ('%s' === 'cytoscape_cinema' ? ['cytoscape_cinema'] : ['cytoscape_skt2', 'cytoscape_skt']).forEach(function(id) {
                var el = document.getElementById(id);
                var cy = el && el._cyreg && el._cyreg.cy;
                if (!cy) { return; }
                if (id === '%s') { cy.elements().unselect(); }
                setTimeout(function() {
                    cy.layout({name: 'circle', fit: !!el.offsetParent, padding: 30, animate: false}).run();
                }, 1500);
            });
            return window.dash_clientside.no_update;
        }
        """ % (graph_id, graph_id),
        Output(f"{prefix}-network-reset", "title"),
        Input(f"{prefix}-network-reset", "n_clicks"),
        prevent_initial_call=True,
    )

    # PNG with a white background; with the legend of the class colours when the nodes are coloured by class
    # (assets/graph_download.js)
    clientside_callback(
        """
        function(n) {
            if (!n) { return window.dash_clientside.no_update; }
            if (window.nmaDownloadNetworkWithLegend &&
                window.nmaDownloadNetworkWithLegend('%s', '%s-class-legend',
                    window.nmaFigureFormat ? window.nmaFigureFormat() : 'png', 'network')) {
                return window.dash_clientside.no_update;
            }
            // file type chosen on the Results page (Downloads: Figures)
            var f = window.nmaFigureFormat ? window.nmaFigureFormat() : 'png';
            return {type: ({svg: 'svg', jpeg: 'jpg'})[f] || 'png', action: 'download',
                    options: {scale: 3, bg: '#ffffff'}, filename: 'network'};
        }
        """ % (graph_id, prefix),
        Output(graph_id, "generateImage"),
        Input(f"{prefix}-network-download", "n_clicks"),
        prevent_initial_call=True,
    )

    # "Grouping by class" only when intervention classes were provided in setup
    @callback(
        Output(f"{prefix}_nclr_class", "disabled"),
        Output(f"{prefix}_nclr_class", "children"),
        Input("net_data_STORAGE", "data"),
    )
    def kt_toggle_group_by_class(data):
        from tools.utils import get_net_data_json
        has_classes = False
        if data:
            try:
                nd = pd.read_json(get_net_data_json(data), orient="split")
                has_classes = all(c in nd.columns and nd[c].notna().any()
                                  for c in ("treat_class1", "treat_class2"))
            except (ValueError, KeyError, TypeError):
                has_classes = False
        if has_classes:
            return False, "Grouping by class"
        return True, "Grouping by class (add intervention classes in Setup)"

    # legend of the class colours while "Grouping by class" is selected
    @callback(
        Output(f"{prefix}-class-legend", "children"),
        Output(f"{prefix}-class-legend", "style"),
        Input(graph_id, "elements"),
        Input(f"{prefix}_nclr", "children"),
    )
    def kt_class_legend(elements, node_colour):
        hidden = {"display": "none"}
        if node_colour != "By class" or not elements:
            return None, hidden
        colour_by_class = {}
        for el in elements:
            data = el.get("data", {})
            if "source" in data or not el.get("classes") or data.get("class_name") is None:
                continue
            colour_by_class.setdefault(data["class_name"], el["classes"].replace(" ", ""))
        if not colour_by_class:
            return None, hidden
        items = [
            html.Span([html.Span(className="results-class-dot", style={"background": colour}), name],
                      className="results-class-item")
            for name, colour in sorted(colour_by_class.items(), key=lambda kv: kv[0].lower())
        ]
        return [html.Span("Classes", className="results-class-title")] + items, {"display": "flex"}


from tools.functions_generate_text_info import __generate_text_info__
@callback(
    Output('trigger_info', 'children'),
    Input('cytoscape_skt', 'selectedNodeData'),
    Input('cytoscape_skt', 'selectedEdgeData'),
    Input("treat_instruction", "data"),  # the "Select a node or edge" note appears once descriptions are uploaded
    State("sktdropdown-out", "value"),
    State("net_data_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    State("kt_modifier_names", "data"),
)
def generate_text_info(nodedata, edgedata,  instruct_data, out_idx, net_data, effect_modifiers, mod_names=None):
    if not net_data:   # (no data imported: nothing to describe)
        raise PreventUpdate
    return __generate_text_info__(nodedata, edgedata, instruct_data, out_idx, net_data, effect_modifiers,
                                  mod_names)


@callback(
    Output('treat_instruction', 'data'),
    Output('treat-instruction-filename', 'children'),
    Output('treat_instruction_STORAGE', 'data'),
    Output('treat_instruction_filename_STORAGE', 'data'),
    Input("treat-instruction-upload", "contents"),
    State("treat-instruction-upload", "filename"),
    prevent_initial_call=True
)
def display_upload_instructon(contents, filename):
    """
    Handle upload of treatment instructions CSV file.
    Saves data to both SKT storage (treat_instruction) and main STORAGE for export/import.
    """
    if not contents or not filename:
        raise PreventUpdate

    # only allow csv
    if not filename.lower().endswith(".csv"):
        return None, None, no_update, no_update

    try:
        _, content_string = contents.split(",")
        decoded = base64.b64decode(content_string)
        df = pd.read_csv(io.StringIO(decoded.decode("utf-8")))
        filename_display = f"Uploaded file: {filename}"
    except Exception:
        return None, None, no_update, no_update

    data_records = df.to_dict("records")
    # Save to both SKT storage and main STORAGE (for export/import)
    return data_records, filename_display, data_records, filename


# "First, upload a CSV ..." note: only while no treatment descriptions are uploaded
@callback(
    Output("treat-instruct-span", "style"),
    Output("treat-instruction-download", "style"),
    Input("treat_instruction", "data"),
)
def toggle_treat_instruction_note(instruct_data):
    uploaded = isinstance(instruct_data, list) and len(instruct_data) > 0
    if uploaded:
        return {"display": "none"}, {"display": "inline-flex"}
    return {"display": "flex"}, {"display": "none"}


# "Download" next to the uploaded description of the interventions: the uploaded table as CSV
@callback(
    Output("treat-instruction-download-file", "data"),
    Input("treat-instruction-download", "n_clicks"),
    State("treat_instruction", "data"),
    State("treat_instruction_filename_STORAGE", "data"),
    prevent_initial_call=True,
)
def download_treat_instruction(n_clicks, instruct_data, filename):
    if not n_clicks or not instruct_data:
        raise PreventUpdate
    name = filename if isinstance(filename, str) and filename.lower().endswith(".csv") else "interventions_description.csv"
    return dcc.send_data_frame(pd.DataFrame(instruct_data).to_csv, name, index=False)


# Callback to load treat_instruction from STORAGE when project is imported
@callback(
    Output('treat_instruction', 'data', allow_duplicate=True),
    Output('treat-instruction-filename', 'children', allow_duplicate=True),
    Input("kt_page_location", "pathname"),
    State("treat_instruction_STORAGE", "data"),
    State("treat_instruction_filename_STORAGE", "data"),
    prevent_initial_call=True,
)
def load_treat_instruction_from_storage(pathname, stored_data, stored_filename):
    """
    Load treatment instruction data from STORAGE when navigating to KT page.
    This restores the data when a project is imported.
    """
    if pathname != "/knowledge-translation":
        raise PreventUpdate
    
    # Only update if there's stored data
    if stored_data and isinstance(stored_data, list) and len(stored_data) > 0:
        filename_display = f"Uploaded file: {stored_filename}" if stored_filename else None
        return stored_data, filename_display
    
    return no_update, no_update


# ---------- full intervention names (CSV: abbreviation, fullname) ----------
# Uploaded in both reports (prefix kt = KIT summary, kt2 = Detailed report); kept in treat_fullname (and in
# STORAGE for Save/Load Project). Once available: full names in the tables (assets/dashAgGridComponentFunctions.js,
# ktName) and a legend under each network graph.
KT_NAME_PREFIXES = ("kt", "kt2")
_ABBR_COLS = ("abbreviation", "abbr", "abbreviations", "short", "short name", "treatment", "treat", "intervention")
_FULL_COLS = ("fullname", "full name", "full_name", "full names", "name", "full")


def _read_fullnames(contents):
    """Records [{"abbreviation", "fullname"}] from an uploaded CSV, or None if it cannot be read.
    Columns "abbreviation" and "fullname" (any case); otherwise the first two columns."""
    try:
        _, content_string = contents.split(",", 1)
        text = base64.b64decode(content_string).decode("utf-8-sig")
        df = pd.read_csv(io.StringIO(text), sep=None, engine="python", dtype=str)
    except Exception:
        return None
    if df.shape[1] < 2:
        return None
    lower = {str(c).strip().lower(): c for c in df.columns}
    abbr = next((lower[c] for c in _ABBR_COLS if c in lower), df.columns[0])
    full = next((lower[c] for c in _FULL_COLS if c in lower and lower[c] != abbr),
                next(c for c in df.columns if c != abbr))
    out = pd.DataFrame({"abbreviation": df[abbr].astype(str).str.strip(),
                        "fullname": df[full].astype(str).str.strip()})
    out = out[(out.abbreviation != "") & (out.abbreviation.str.lower() != "nan")
              & (out.fullname != "") & (out.fullname.str.lower() != "nan")]
    return out.drop_duplicates("abbreviation").to_dict("records") or None


@callback(
    Output("treat_fullname", "data"),
    Output("treat_fullname_STORAGE", "data"),
    Output("treat_fullname_filename_STORAGE", "data"),
    Output("kt_fullname_error", "data"),
    [Input(f"{p}-fullname-upload", "contents") for p in KT_NAME_PREFIXES],
    [State(f"{p}-fullname-upload", "filename") for p in KT_NAME_PREFIXES],
    prevent_initial_call=True,
)
def kt_upload_fullnames(*args):
    n = len(KT_NAME_PREFIXES)
    trig = ctx.triggered_id
    if trig not in [f"{p}-fullname-upload" for p in KT_NAME_PREFIXES]:
        raise PreventUpdate
    i = [f"{p}-fullname-upload" for p in KT_NAME_PREFIXES].index(trig)
    contents, filename = args[i], args[n + i]
    if not contents or not filename:
        raise PreventUpdate
    records = _read_fullnames(contents) if str(filename).lower().endswith(".csv") else None
    if not records:
        return no_update, no_update, no_update, (
            f"Could not read {filename}: upload a CSV file with the columns \"abbreviation\" and \"fullname\".")
    return records, records, filename, None


# Uploaded file name (green) + Download button, or an error, in both reports
@callback(
    [Output(f"{p}-fullname-filename", "children") for p in KT_NAME_PREFIXES]
    + [Output(f"{p}-fullname-filename", "className") for p in KT_NAME_PREFIXES]
    + [Output(f"{p}-fullname-download", "style") for p in KT_NAME_PREFIXES],
    Input("treat_fullname", "data"),
    Input("treat_fullname_filename_STORAGE", "data"),
    Input("kt_fullname_error", "data"),
)
def kt_show_fullname_file(names, filename, error):
    n = len(KT_NAME_PREFIXES)
    if error:
        return [error] * n + ["kt-upload-error"] * n + [{"display": "none"}] * n
    if isinstance(names, list) and names:
        text = f"Uploaded file: {filename or 'full names'}"
        return [text] * n + ["ui-filename kt-upload-filename"] * n + [{"display": "inline-flex"}] * n
    return [None] * n + ["ui-filename kt-upload-filename"] * n + [{"display": "none"}] * n


def _download_fullnames(n_clicks, names, filename):
    if not n_clicks or not names:
        raise PreventUpdate
    name = filename if isinstance(filename, str) and filename.lower().endswith(".csv") else "intervention_full_names.csv"
    return dcc.send_data_frame(pd.DataFrame(names).to_csv, name, index=False)


for _p in KT_NAME_PREFIXES:
    callback(
        Output(f"{_p}-fullname-download-file", "data"),
        Input(f"{_p}-fullname-download", "n_clicks"),
        State("treat_fullname", "data"),
        State("treat_fullname_filename_STORAGE", "data"),
        prevent_initial_call=True,
    )(_download_fullnames)


# a saved / imported project: take the full names from STORAGE
@callback(
    Output("treat_fullname", "data", allow_duplicate=True),
    Input("kt_page_location", "pathname"),
    State("treat_fullname_STORAGE", "data"),
    prevent_initial_call=True,
)
def load_treat_fullname_from_storage(pathname, stored_data):
    if pathname != "/knowledge-translation":
        raise PreventUpdate
    if isinstance(stored_data, list) and stored_data:
        return stored_data
    return no_update


# legend under both network graphs: abbreviation - full name
@callback(
    [Output(f"{p}-names-legend", "children") for p in KT_NAME_PREFIXES]
    + [Output(f"{p}-names-legend", "style") for p in KT_NAME_PREFIXES],
    Input("treat_fullname", "data"),
)
def kt_names_legend_content(names):
    n = len(KT_NAME_PREFIXES)
    if not (isinstance(names, list) and names):
        return [None] * n + [{"display": "none"}] * n
    rows = sorted((str(r.get("abbreviation", "")), str(r.get("fullname", ""))) for r in names if isinstance(r, dict))
    children = [
        html.Div("Intervention names", className="kt-names-legend-title"),
        html.Div([html.Div([html.Span(a, className="kt-names-abbr"), html.Span(f, className="kt-names-full")],
                           className="kt-names-item") for a, f in rows], className="kt-names-list"),
    ]
    return [children] * n + [{"display": "block"}] * n


# full names in the tables: the abbreviation -> full name map for ktName (valueFormatter), then redraw
clientside_callback(
    """function(names) {
        const map = {};
        (Array.isArray(names) ? names : []).forEach(r => {
            if (r && r.abbreviation != null && r.fullname) { map[String(r.abbreviation).trim()] = String(r.fullname).trim(); }
        });
        window.ktFullNames = map;
        ['quickstart-grid', 'grid_treat_compare'].forEach(id => {
            if (!window.dash_ag_grid) { return; }
            dash_ag_grid.getApiAsync(id).then(api => {
                api.refreshCells({force: true});
                if (api.forEachDetailGridInfo) { api.forEachDetailGridInfo(d => d.api && d.api.refreshCells({force: true})); }
                if (api.resetRowHeights) { api.resetRowHeights(); }
            }).catch(() => {});
        });
        return Object.keys(map).length;
    }""",
    Output("kt_fullnames_applied", "data"),
    Input("treat_fullname", "data"),
)


@callback(
    Output("skt_modal_copareinfo", "is_open"), 
    Input("quickstart-grid", "cellClicked"),
    Input("close_compare", "n_clicks"),
)
def display_sktinfo1(cell, _):
    if ctx.triggered_id == "close_compare":
        return False
    if cell is None or len(cell) == 0:  
        return False
    else:
        if ('colId' in cell and cell['colId'] == "Treatment" and cell['value']is not None):
            return True
    return no_update


# from tools.kt_table_standard import df_origin

@callback(
        Output("grid_treat_compare", "rowData", allow_duplicate=True),
        [Input('cytoscape_skt2', 'selectedNodeData'), 
         Input('cytoscape_skt2', 'selectedEdgeData')],
        State("grid_treat_compare", "rowData"),
        State("KT_standard_data_STORAGE", "data"),
        prevent_initial_call=True
)
def filter_data(node_data, edge_data, rowdata, kt_data):
    rowdata = pd.DataFrame(kt_data)

    if node_data or edge_data:
        slctd_nods = {n['id'] for n in node_data} if node_data else set()
        slctd_edgs = [e['source'] + e['target'] for e in edge_data] if edge_data else []
        if len(slctd_nods) == 1:
            # one intervention clicked: every comparison with it
            by_nodes = rowdata.Treatment.isin(slctd_nods) | rowdata.Reference.isin(slctd_nods)
        else:
            # several interventions: the comparisons between them
            by_nodes = rowdata.Treatment.isin(slctd_nods) & rowdata.Reference.isin(slctd_nods)
        rowdata = rowdata[by_nodes
                    | ((rowdata.Treatment + rowdata.Reference).isin(slctd_edgs) | (rowdata.Reference + rowdata.Treatment).isin(slctd_edgs))]

    return rowdata.to_dict('records')


import re
@callback(
    Output("skt_modal_compare_simple", "is_open"), 
    Input("grid_treat_compare", "cellClicked"),
    Input("close_compare_simple", "n_clicks"),
)

def display_sktinfo2(cell, _):
    if ctx.triggered_id == "close_compare_simple":
        return False
    if cell is None or len(cell) == 0:  
        return False
    else:
        if (
            'colId' in cell
            and re.fullmatch(r"(RR|OR|HR|MD|SMD)_out\d+(?:_label)?", str(cell['colId']))
            and cell.get('value') is not None
            and str(cell.get('value')).strip() != ""   # empty cell (no estimate): nothing to open
        ):
            return True
    return no_update


@callback(
    Output("modal_ranking", "is_open"), 
    Input("ranking_button", "n_clicks"),
    Input("close_rank", "n_clicks"),
)

def display_ranking(cell, _):
    if ctx.triggered_id == "close_rank":
        return False
    if ctx.triggered_id == "ranking_button":
        return True
    return no_update


from tools.functions_ranking_plots import __ranking_plot_skt, __ranking_plot
# "Click to see the ranking for the selected outcome": P-scores of the outcome chosen in the network graph box
@callback(Output('tab-rank1', 'figure'),
              Output('kt_rank_title', 'children'),
              Input("ranking_button", "n_clicks"),
              State("stand-sktdropdown-out", "value"),
              State('ranking_data_STORAGE', 'data'),
              State('net_data_STORAGE', 'data'),
              State('outcome_names_STORAGE', 'data'),
              State('results_source_STORAGE', 'data'),
              State('analysis_settings_STORAGE', 'data'),
              )
def update_boxplot(cell, out_idx, ranking_data, net_data, outcome_names, source=None, analysis_settings=None):
    if not ranking_data or not net_data:
        raise PreventUpdate
    k = int(out_idx or 0)
    names = outcome_names if isinstance(outcome_names, list) else []
    name = names[k] if k < len(names) and names[k] else f"Outcome {k + 1}"
    from tools.analysis_options import score_name, relabel_scores
    label = score_name(analysis_settings, source, k)
    score = "P-scores" if label == "P-score" else label
    if not _has_ranking(ranking_data, k):   # (not estimated: "No ranking"; or not in the uploaded results)
        from tools.plot_prompt import empty_prompt_figure
        return empty_prompt_figure("No ranking results for this outcome"), f"Ranking: {name}"
    if isinstance(source, dict) and source.get("results") == "uploaded":
        score = str((source.get("ranking") or {}).get(str(k)) or "scores")
    return (relabel_scores(__ranking_plot_skt(ranking_data, net_data, outcome_names, indices=[k]), label),
            f"Ranking ({score}): {name}")


def _has_ranking(ranking_data, k):
    """Uploaded results may come without ranking (all scores missing)."""
    try:
        sc = pd.read_json(io.StringIO(ranking_data[int(k)]), orient="split")["pscore"]
        return pd.to_numeric(sc, errors="coerce").notna().any()
    except (IndexError, KeyError, ValueError, TypeError):
        return True


@callback(
    Output("kt_ranking_buttons", "style"),
    Input("kt_page_location", "pathname"),
    State("ranking_data_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
)
def ranking_buttons_shown(_path, ranking_data, source):
    """Uploaded results without any ranking: no ranking buttons."""
    if isinstance(source, dict) and source.get("results") == "uploaded" and ranking_data and not any(
            _has_ranking(ranking_data, k) for k in range(len(ranking_data))):
        return {"display": "none"}
    return {}


# "Click to see the ranking for two outcomes": the window, its outcomes and the plot (as on the Results page)
@callback(
    Output("modal_ranking2", "is_open"),
    Input("ranking_button2", "n_clicks"),
    Input("close_rank2", "n_clicks"),
    prevent_initial_call=True,
)
def toggle_ranking2(_open, _close):
    return ctx.triggered_id == "ranking_button2"


@callback(
    Output("kt_rank2_out1", "options"),
    Output("kt_rank2_out2", "options"),
    Output("kt_rank2_out1", "value"),
    Output("kt_rank2_out2", "value"),
    Input("modal_ranking2", "is_open"),
    State("outcome_names_STORAGE", "data"),
    State("stand-sktdropdown-out", "value"),
    State("kt_rank2_out1", "value"),
    State("kt_rank2_out2", "value"),
    prevent_initial_call=True,
)
def ranking2_outcomes(is_open, outcome_names, selected, a, b):
    if not is_open:
        raise PreventUpdate
    names = outcome_names if isinstance(outcome_names, list) else []
    options = [{"label": n or f"Outcome {i + 1}", "value": i} for i, n in enumerate(names)]
    n = len(options)
    if a is None or b is None or a >= n or b >= n:
        a = int(selected or 0) if n else 0
        b = (a + 1) % n if n > 1 else a
    return options, options, a, b


@callback(
    Output("tab-rank2", "figure"),
    Input("kt_rank2_out1", "value"),
    Input("kt_rank2_out2", "value"),
    State("modal_ranking2", "is_open"),
    State("ranking_data_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=True,
)
def ranking2_figure(a, b, is_open, ranking_data, net_data, outcome_names):
    from tools.plot_prompt import empty_prompt_figure
    if a is None or b is None or not ranking_data or not net_data:
        raise PreventUpdate
    if len(ranking_data) < 2:
        return empty_prompt_figure("The ranking for two outcomes needs at least two outcomes")
    if a == b:
        return empty_prompt_figure("Choose two different outcomes")
    if not _has_ranking(ranking_data, a) or not _has_ranking(ranking_data, b):
        return empty_prompt_figure("No ranking results for one of these outcomes")
    names = outcome_names if isinstance(outcome_names, list) else []
    options = [{"label": n or f"Outcome {i + 1}"} for i, n in enumerate(names)]
    _heat, scatter = __ranking_plot(ranking_data, len(ranking_data), int(a), options, int(b), net_data)
    return scatter


# --- Helper to pick the latest clicked button ---
def pick_latest(values, timestamps):
    timestamps = [t or 0 for t in timestamps]
    return values[timestamps.index(max(timestamps))]


# ---------------------- MAIN CALLBACKS ----------------------

# Graph Options of the two NMA-KIT graphs: same menu, internal values and behaviour as the
# Results page (pages/results.py). "kt" = KIT summary graph, "kt2" = Detailed report graph.
KT_LAYOUT_OPTIONS = ["Circle", "Cose", "Cola", "Spread"]

for prefix in KT_GRAPHS:
    @callback(
        Output(f"{prefix}_nds", "children"),
        Input(f"{prefix}_nds_default", "n_clicks_timestamp"),
        Input(f"{prefix}_nds_tot_rnd", "n_clicks_timestamp"),
        prevent_initial_call=True,
    )
    def update_nds(default_t, tot_rnd_t):
        return pick_latest(["Default", "Tot randomized"], [default_t, tot_rnd_t])

    @callback(
        Output(f"{prefix}_egs", "children"),
        Input(f"{prefix}_egs_default", "n_clicks_timestamp"),
        Input(f"{prefix}_egs_tot_rnd", "n_clicks_timestamp"),
        prevent_initial_call=True,
    )
    def update_egs(default_t, tot_rnd_t):
        return pick_latest(["No size", "Number of studies"], [default_t, tot_rnd_t])

    @callback(
        Output(f"{prefix}_nclr", "children"),
        Output(f"close_modal_{prefix}_nclr_input", "n_clicks"),
        Output(f"open_modal_{prefix}_nclr_input", "n_clicks"),
        Input(f"{prefix}_nclr_default", "n_clicks_timestamp"),
        Input(f"{prefix}_nclr_rob", "n_clicks_timestamp"),
        Input(f"{prefix}_nclr_class", "n_clicks_timestamp"),
        Input(f"close_modal_{prefix}_nclr_input", "n_clicks"),
        prevent_initial_call=True,
    )
    def update_nclr(default_t, rob_t, class_t, closing_modal):
        if closing_modal:
            return None, None, None
        return pick_latest(["Default", "Risk of Bias", "By class"], [default_t, rob_t, class_t]), None, None

    @callback(
        Output(f"{prefix}_eclr", "children"),
        Output(f"close_modal_{prefix}_eclr_input", "n_clicks"),
        Output(f"open_modal_{prefix}_eclr_input", "n_clicks"),
        Input(f"{prefix}_edge_default", "n_clicks_timestamp"),
        Input(f"{prefix}_edge_label", "n_clicks_timestamp"),
        Input(f"close_modal_{prefix}_eclr_input", "n_clicks"),
        prevent_initial_call=True,
    )
    def update_eclr(default_t, label_t, closing_modal):
        if closing_modal:
            return None, None, None
        return pick_latest(["Default", "Add label"], [default_t, label_t]), None, None

    @callback(
        Output(f"{prefix}-graph-layout-dropdown", "children"),
        [Input(f"{prefix}_ngl_{name.lower()}", "n_clicks_timestamp") for name in KT_LAYOUT_OPTIONS],
        prevent_initial_call=True,
    )
    def update_layout_choice(*times):
        return pick_latest(KT_LAYOUT_OPTIONS, list(times))

    # custom colour windows: clicking a swatch fills in the colour field
    for what in ["node", "edge"]:
        @callback(
            Output(f"{what}_color_input_{prefix}", "value"),
            Input({"type": "color-swatch", "target": f"{what}_{prefix}", "index": ALL}, "n_clicks"),
            prevent_initial_call=True,
        )
        def pick_swatch(_clicks):
            if not ctx.triggered or not ctx.triggered[0]["value"]:
                raise PreventUpdate
            return ctx.triggered_id["index"]


#################################################################
############### Bootstrap MODALS callbacks for KT ###############
#################################################################

# ----- node color modal -----#
for prefix in KT_GRAPHS:
    @callback(Output(f"modal_{prefix}", "is_open"),
                [Input(f"open_modal_{prefix}_nclr_input", "n_clicks"),
                Input(f"close_modal_{prefix}_nclr_input", "n_clicks")],
                )
    def toggle_modal(open_t, close):
        if open_t: return True
        if close: return False
        return False

# ----- edge color modal -----#
for prefix in KT_GRAPHS:
    @callback(Output(f"modal_edge_{prefix}", "is_open"),
                [Input(f"open_modal_{prefix}_eclr_input", "n_clicks"),
                Input(f"close_modal_{prefix}_eclr_input", "n_clicks")],
                )
    def toggle_modal_edge(open_t, close):
        if open_t: return True
        if close: return False
        return False



######################################################################



from tools.functions_modal_info import display_modal_barplot

@callback(
    Output("barplot_compare", "figure"),
    Output("modal_info_head", "children"),
    Output("barchart-col", "style"),
    Output("risk_input_row", "style"),
    Input("grid_treat_compare", "cellClicked"), 
    Input("simple_abvalue", "value"),
    Input("kt_modal_chart_style", "value"),
    State('grid_treat_compare','rowData'),
    prevent_initial_call=True
)

def display_sktinfo(cell, value, dots, rowdata):
    # the risks as bars, or as dots (one dot = one person in 1000)
    return display_modal_barplot(cell, value, rowdata, dots=bool(dots))



from tools.functions_modal_info import display_modal_text
@callback(
    # Output("risk_range", "children"),
    Output("text_info_col", "children"),
    Output("enter_label", "children"),
    Output("risk_range", "children"),
    Input("grid_treat_compare", "cellClicked"), 
    Input("simple_abvalue", "value"),
    State('grid_treat_compare','rowData'),
    State("outcome_names_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True
)

def display_textinfo(cell,value,rowdata, outcome_names, net_data):
    return display_modal_text(cell,value,rowdata, outcome_names, net_data)

from tools.functions_modal_info import display_modal_data, display_modal_column

@callback(
    Output("modal_treat_compare", "rowData"),
    Output("modal_treat_compare", "columnDefs"),
    Input("grid_treat_compare", "cellClicked"), 
    State('grid_treat_compare','rowData'),
    State("net_data_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    State("kt_modifier_names", "data"),
    prevent_initial_call=True
)

def display_modaldata(cell, rowdata, net_data, effect_modifiers, mod_names=None):
    """Study information table of the window: the studies of the clicked comparison."""
    if not cell or len(cell) == 0:
        raise PreventUpdate
    
    from tools.utils import get_net_data_json
    # Load modal data
    df_modal = pd.read_json(get_net_data_json(net_data), orient="split").round(3)

    # Accept outcome-specific metric columns, e.g. 'RR_out1_label', 'OR_out2_label', 'MD_out1_label', 'SMD_out1_label'
    colid = str(cell.get("colId"))
    m = re.fullmatch(r"(RR|OR|HR|MD|SMD)_out(\d+)(?:_label)?", colid)
    if not m:
        # not an outcome metric column we handle
        raise PreventUpdate
    
    data = display_modal_data(cell, rowdata, df_modal, m)
    colunmdef = display_modal_column(m, effect_modifiers, df_modal, names=mod_names)
    return data, fit_header_widths(colunmdef)


# "See all studies" (PICOS box of both reports): every study of the network for one outcome
@callback(
    Output("modal_all_studies", "is_open"),
    Input("kt_all_studies_button", "n_clicks"),
    Input("kt_all_studies_button_adv", "n_clicks"),
    Input("close_all_studies", "n_clicks"),
    prevent_initial_call=True,
)
def toggle_all_studies(_a, _b, _close):
    if ctx.triggered_id == "close_all_studies" or not (_a or _b):
        return False
    return True


@callback(
    Output("kt_all_studies_grid", "rowData"),
    Output("kt_all_studies_grid", "columnDefs"),
    Input("modal_all_studies", "is_open"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    State("kt_modifier_names", "data"),
    prevent_initial_call=True,
)
def fill_all_studies(is_open, net_data, outcome_names, effect_modifiers, mod_names=None):
    """Every study and comparison, with the effect and risk of bias of every outcome."""
    if not is_open or not net_data:
        raise PreventUpdate
    from tools.utils import get_net_data_json
    from tools.functions_modal_info import all_studies_table
    df = pd.read_json(get_net_data_json(net_data), orient="split").round(3)
    rows, columns = all_studies_table(df, outcome_names, effect_modifiers, mod_names=mod_names)
    return rows, fit_header_widths(columns)


# "Download" of the study tables (effect window, "See all studies"): Excel file with the risk of bias
# coloured, as the league tables (tools/functions_export.py study_table_xlsx)
@callback(
    Output("kt_study_table_file", "data"),
    Input("kt_study_table_download", "n_clicks"),
    State("modal_treat_compare", "rowData"),
    State("modal_treat_compare", "columnDefs"),
    State("grid_treat_compare", "cellClicked"),
    State("grid_treat_compare", "rowData"),
    prevent_initial_call=True,
)
def download_study_table(n, rows, columns, cell, summary_rows):
    if not n:
        raise PreventUpdate
    from tools.functions_export import study_table_xlsx
    name = "study_information"
    try:
        row = pd.DataFrame(summary_rows).loc[cell["rowIndex"]]
        name = f"studies_{row['Treatment']}_vs_{row['Reference']}"
    except (KeyError, TypeError, IndexError):
        pass
    return study_table_xlsx(rows, columns, f"{name}.xlsx")


@callback(
    Output("kt_all_studies_file", "data"),
    Input("kt_all_studies_download", "n_clicks"),
    State("kt_all_studies_grid", "rowData"),
    State("kt_all_studies_grid", "columnDefs"),
    prevent_initial_call=True,
)
def download_all_studies(n, rows, columns):
    if not n:
        raise PreventUpdate
    from tools.functions_export import study_table_xlsx
    return study_table_xlsx(rows, columns, "all_studies.xlsx", sheet="All studies")


# effect window: the risk of the comparator starts at its mean risk in the dataset (it can be changed)
@callback(
    Output("simple_abvalue", "value"),
    Input("grid_treat_compare", "cellClicked"),
    State("grid_treat_compare", "rowData"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def default_comparator_risk(cell, rowdata, net_data):
    if not cell or not rowdata or not net_data:
        raise PreventUpdate
    m = re.fullmatch(r"(RR|OR|HR)_out(\d+)(?:_label)?", str(cell.get("colId")))
    if not m:
        raise PreventUpdate
    try:
        compare = pd.DataFrame(rowdata).loc[cell["rowIndex"], "Reference"]
    except (KeyError, IndexError):
        raise PreventUpdate
    from tools.utils import get_net_data_json
    from tools.skt_data_helpers import comparator_mean_risk
    nd = pd.read_json(get_net_data_json(net_data), orient="split")
    mean = comparator_mean_risk(nd, int(m.group(2)) - 1, compare)
    if mean is None:
        raise PreventUpdate
    return str(int(round(mean)))

# @callback(
#     Output("quickstart-grid", "dashGridOptions"),
#     Input("grid-printer-layout-btn", "n_clicks"),
#     Input("grid-regular-layout-btn", "n_clicks"),
#     State("quickstart-grid", "dashGridOptions")
# )
# def toggle_layout(print, regular, options): 
#     if ctx.triggered_id == "grid-printer-layout-btn":
#         options['domLayout']="print"
#         return  options
#     options['domLayout']=None
#     return  options

################################FAQ#######################################

@callback(
    Output("faq_toast", "is_open"),
    Input("faq_button", "n_clicks"),
    Input("close_faq", "n_clicks")
)
def open_toast(cell, _):
    if ctx.triggered_id == "close_faq":
        return False
    if ctx.triggered_id == "faq_button":
        return True
    return no_update


def make_sub_callback(i):
    @callback(
        Output(f"faq_block{i}", "is_open"),
        Input(f"faq_sub{i}", "n_clicks"),
        State(f"faq_block{i}", "is_open"),
    )
    def toggle_sub(n, is_open):
        if n:
            return not is_open
        return is_open


from tools.layouts_KT import FAQ_N_SECTIONS, FAQ_N_QUESTIONS

for i in range(1, FAQ_N_SECTIONS + 1):
    make_sub_callback(i)


def make_ques_callback(i):
    @callback(
        Output(f"faq_ans{i}", "is_open"),
        Input(f"faq_ques{i}", "n_clicks"),
        State(f"faq_ans{i}", "is_open"),
    )
    def toggle_ans(n, is_open):
        if n:
            return not is_open
        return is_open


for i in range(1, FAQ_N_QUESTIONS + 1):
    make_ques_callback(i)



# Unified clientside callback to manage AG Grid events
clientside_callback(
    """
    function(gridId) {
        dash_ag_grid.getApiAsync(gridId).then((gridApi) => {
            // Make the API available globally for debugging
            window.gridApi = gridApi;

            // Handle row group expansion
            gridApi.addEventListener('rowGroupOpened', (event) => {
                if (event.node && event.expanded && event.node.detailNode) {
                    // Trigger Dash clientside data update
                    if (window.dash_clientside?.set_props) {
                        window.dash_clientside.set_props("detail-status", { data: "test" });
                    }
                }
            });
        }).catch((error) => {
            console.error("Error initializing grid API:", error);
        });

        return window.dash_clientside.no_update;
    }
    """,
    Output("quickstart-grid", "selectedRows"),
    Input("quickstart-grid", "id")
)


import time


# The graph of the report that was hidden was drawn at zero size (zoomed in, partly outside its
# frame): when a report is shown, resize its graph and fit it in the frame.
clientside_callback(
    """
    function(summaryShown) {
        var id = summaryShown ? 'cytoscape_skt2' : 'cytoscape_skt';
        // once the report is shown (and again a moment later, when its layout has settled)
        [400, 1200, 2500].forEach(function(delay) {
            setTimeout(function() {
                var el = document.getElementById(id);
                var cy = el && el._cyreg && el._cyreg.cy;
                if (cy && el.offsetParent) { cy.resize(); cy.fit(undefined, 30); }
            }, delay);
        });
        return window.dash_clientside.no_update;
    }
    """,
    Output("toggle_grid_select", "className"),
    Input("toggle_grid_select", "value"),
)


# "Size of points and lines" of the forest plots in the nested tables: applied in the browser, the open
# nested tables are redrawn (no rebuild of the table on the server)
clientside_callback(
    """
    function(scale) {
        window.ktForestScale = scale || 1;
        if (window.dash_ag_grid && dash_ag_grid.getApiAsync) {
            dash_ag_grid.getApiAsync('quickstart-grid').then(function(api) {
                api.forEachDetailGridInfo(function(info) {
                    if (info.api) { info.api.refreshCells({force: true, columns: ['Graph']}); }
                });
            }).catch(function() {});
        }
        return scale;
    }
    """,
    Output("kt_forest_scale_applied", "data"),
    Input("kt_forest_scale", "value"),
)


# ---------- info window ("i" buttons, same window as on the Results page) ----------
@callback(
    Output("kt-info-modal", "is_open"),
    Output("kt-info-title", "children"),
    Output("kt-info-body", "children"),
    Input({"type": "kt-info-button", "index": ALL}, "n_clicks"),
    Input("kt-info-close", "n_clicks"),
    Input("kt_header_info", "data"),  # "i" in a table column title (assets/dashAgGridComponentFunctions.js)
    prevent_initial_call=True,
)
def open_kt_info(_buttons, _close, header_info):
    trig = ctx.triggered_id
    if trig == "kt-info-close":
        return False, no_update, no_update
    if trig == "kt_header_info":
        if not isinstance(header_info, dict) or not header_info.get("key"):
            raise PreventUpdate
        title, body = kt_info_content(str(header_info["key"]))
        return True, title, body
    if not isinstance(trig, dict) or not ctx.triggered or not ctx.triggered[0]["value"]:
        raise PreventUpdate
    title, body = kt_info_content(trig["index"])
    return True, title, body


#####################chatbot#######################################################

from tools.functions_chatbot import *

@callback(
    Output(component_id="display-conversation", component_property="children"), 
    Input(component_id="store-conversation", component_property="data")
)
def update_display(chat_history):
    return [
        render_textbox(x, box="human") if i % 2 == 0 else render_textbox(x, box="AI")
        for i, x in enumerate(chat_history.split("<split>")[:-1])
    ]

@callback(
    Output(component_id="user-input", component_property="value"),
    Input(component_id="submit", component_property="n_clicks"), 
    Input(component_id="user-input", component_property="n_submit"),
)
def clear_input(n_clicks, n_submit):
    return ""

@callback(
    Output(component_id="store-conversation", component_property="data"), 
    Output(component_id="loading-component", component_property="children"),
    Input(component_id="submit", component_property="n_clicks"), 
    Input(component_id="user-input", component_property="n_submit"),
    State(component_id="user-input", component_property="value"), 
    State(component_id="store-conversation", component_property="data"),
)
def run_chatbot(n_clicks, n_submit, user_input, chat_history):
    if n_clicks == 0 and n_submit is None:
        return "", None

    if user_input is None or user_input == "":
        return chat_history, None
    
    chat_history += f"Human: {user_input}<split>ChatBot: "
    # result_ai = conversation.predict(input=user_input)
    # model_output = result_ai.strip()
    # an error or an empty answer: say so in the chat (it used to show nothing), the reason in the server log
    try:
        result_ai = chain.invoke({"text": f"base on {chat_history},{user_input}. Please generate less than 100 words (20-50 wloud be good) and be concise and clear. avoiding the use of bullet points, asterisks (*), or any special formatting."})
        model_output = (getattr(result_ai, "content", "") or "").strip()
        if not model_output:
            print(f"[Dr.Bot] empty answer: {getattr(result_ai, 'response_metadata', '')}")
            model_output = "Sorry, I could not produce an answer this time. Please try again or rephrase the question."
    except Exception as e:  # network, key, quota or model errors of the AI service
        print(f"[Dr.Bot] error: {type(e).__name__}: {e}")
        model_output = ("Sorry, Dr.Bot is not available right now (the AI service did not respond). "
                        "Please try again later.")
    chat_history += f"{model_output}<split>"
    return chat_history, None



######################################################################


# ================================
# PAGE VISIBILITY & REDIRECT CALLBACKS
# ================================


@callback(
    [
        Output("kt_not_ready_placeholder", "style"),
        Output("kt_main_content", "style"),
    ],
    Input("results_ready_STORAGE", "data"),
    prevent_initial_call=False,
)
def toggle_kt_page_visibility(results_ready):
    """
    Show/hide the KT page content based on results_ready_STORAGE.
    When results are not ready, show placeholder message.
    When results are ready, show the actual KT page content.
    """
    if results_ready:
        # Results are ready - hide placeholder, show main page
        return {"display": "none"}, {"display": "block"}
    else:
        # Results not ready - show placeholder, hide main page
        return {"display": "block"}, {"display": "none"}


# (Removed: redirect_kt_on_reset used to redirect to /setup when no results were available.
#  The page now shows an explanatory message instead - see the not-ready placeholder.)


# ================================
# DATA LOADING FROM STORAGE CALLBACKS
# ================================
# @callback(
#     Output("KT_standard_data_STORAGE", "data"),
#     Output("grid_treat_compare", "rowData"),
#     Output("grid_treat_compare", "columnDefs"),
#     Input("kt_page_location", "pathname"),
#     State("results_ready_STORAGE", "data"),
#     State("net_data_STORAGE", "data"),
#     State("forest_data_STORAGE", "data"),
#     State("number_outcomes_STORAGE", "data"),
#     State("outcome_names_STORAGE", "data"),
#     State("KT_standard_data_STORAGE", "data"),
#     State("cinema_net_data_STORAGE", "data"),
#     prevent_initial_call="initial_duplicate",
# )
# def generate_kt_standad_data(curr_path, results_ready, net_data, 
#                              forest_data_STORAGE, num_outcomes, 
#                              outcome_names, kt_standard_data, cinema_data):
#     if not results_ready or not net_data or not forest_data_STORAGE:
#         raise PreventUpdate
    
#     from tools.utils import get_net_data_json

#     net_df = pd.read_json(get_net_data_json(net_data), orient="split").round(3)

#     num_outcomes = int(num_outcomes or 0)
#     effect_sizes = [
#         net_df[f"effect_size{i+1}"].iloc[0]
#         for i in range(num_outcomes)
#         if f"effect_size{i+1}" in net_df.columns
#     ]
    
#     data = Generate_kt_standad_data(forest_data_STORAGE, num_outcomes, effect_sizes)
#     data["index"] = data.index
    
#     # data.to_csv('db/test_kt_standard_data.csv', index=False)

#     ColumnDefs_treat_compare = Generate_kt_standad_columnDefs(num_outcomes, outcome_names, effect_sizes)
#     return (
#         data.to_dict("records"),
#         data.to_dict("records"),
#         ColumnDefs_treat_compare
#     )

def kt_stat(label, value):
    """One line of the Overall Info / effect modifiers cards: label on the left, value in bold on the right."""
    return html.Span([html.Span(str(label), className="kt-stat-label"), html.Span(str(value), className="kt-stat-value")],
                     className="kt-stat")


def _kt_fingerprint(*parts):
    """Short fingerprint of the analysis results a NMA-KIT table is built from (tools: hashlib)."""
    import hashlib
    import json as _json
    h = hashlib.md5()
    # version of the way the tables are built: changing it makes saved tables be built again once
    # (2: forest plots in the cells drawn from unrounded values)
    h.update(b"kt-table-v10|")  # 7: absolute differences (risk at most 1000 per 1000), CINeMA domains; 8: "i" left of the forest plot title; 9: absolute differences of the switched comparison; 10: indirect estimates plotted without direct evidence
    for part in parts:
        h.update(_json.dumps(part, sort_keys=True, default=str).encode("utf-8"))
        h.update(b"|")
    return h.hexdigest()


def _kt_summary_widths(column_defs):
    """Starting column widths of the KIT summary table: the names fit, the effect estimates (e.g. "2.26
    (1.31, 3.88)") are never cut, and the spare width is shared evenly by the outcome columns (instead of
    all going to the last one). Users can still drag every column narrower or wider."""
    fixed = {"Treatment": 170, "Reference": 170, "switch": 64}
    defs = fit_header_widths(column_defs)
    for col in defs:
        if col.get("field") in fixed:
            col["width"] = fixed[col["field"]]
            col["flex"] = 0
        for child in col.get("children") or []:
            if child.get("hide"):
                continue  # CINeMA domain columns keep their own width
            is_conf = str(child.get("field", "")).startswith("Certainty")
            start = max(int(child.get("width") or 0), 135 if is_conf else 125)
            child["width"] = start
            child["minWidth"] = start  # starting width (dragging narrower: see resizable)
            child["flex"] = 1
    return defs


@callback(
    Output("KT_standard_data_STORAGE", "data"),
    Output("KT_standard_key_SKT", "data"),
    Output("grid_treat_compare", "rowData"),
    Output("grid_treat_compare", "columnDefs"),
    Input("kt_page_location", "pathname"),
    Input("kt_summary_effect_mode", "value"),
    State("results_ready_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("forest_data_STORAGE", "data"),
    State("number_outcomes_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("KT_standard_data_STORAGE", "data"),
    State("cinema_net_data_STORAGE", "data"),
    State("KT_standard_key_SKT", "data"),
    prevent_initial_call="initial_duplicate",
)
def generate_kt_standad_data(
    curr_path,
    absolute,
    results_ready,
    net_data,
    forest_data_STORAGE,
    num_outcomes,
    outcome_names,
    kt_standard_data,
    cinema_data,
    stored_key,
):
    if not results_ready or not net_data or not forest_data_STORAGE:
        raise PreventUpdate

    # results unchanged since the table was built: reuse the saved table (no rebuild)
    key = _kt_fingerprint("standard", forest_data_STORAGE, cinema_data, num_outcomes, outcome_names)
    reuse = key == stored_key and isinstance(kt_standard_data, list) and len(kt_standard_data) > 0

    from tools.utils import get_net_data_json

    net_df = pd.read_json(
        get_net_data_json(net_data),
        orient="split"
    ).round(3)

    num_outcomes = int(num_outcomes or 0)

    effect_sizes = [
        net_df[f"effect_size{i+1}"].iloc[0]
        for i in range(num_outcomes)
        if f"effect_size{i+1}" in net_df.columns
    ]

    ColumnDefs_treat_compare = summary_effect_mode(
        Generate_kt_standad_columnDefs(num_outcomes, outcome_names, effect_sizes), bool(absolute))
    # "Relative effects" / "Absolute differences": only the columns change (rows, order and filters are kept)
    if ctx.triggered_id == "kt_summary_effect_mode" and reuse:
        return no_update, no_update, no_update, _kt_summary_widths(ColumnDefs_treat_compare)
    if reuse:
        return no_update, no_update, kt_standard_data, _kt_summary_widths(ColumnDefs_treat_compare)

    data = Generate_kt_standad_data(
        forest_data_STORAGE,
        num_outcomes,
        effect_sizes,
        cinema_data,
    )
    data = add_absolute_labels(data, net_df, num_outcomes, effect_sizes)

    data["index"] = data.index

    return (
        data.to_dict("records"),
        key,
        data.to_dict("records"),
        _kt_summary_widths(ColumnDefs_treat_compare),
    )


@callback(
    Output('cytoscape_skt2', 'elements'),
    Input("kt_page_location", "pathname"),
    Input("stand-sktdropdown-out", "value"), 
    State("results_ready_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
)
def generate_kt_diagram_data(curr_path, out_idx,results_ready, net_data, settings=None):
    if not results_ready or not net_data:
        raise PreventUpdate
    
    from tools.utils import get_net_data_json, graph_options

    net_df = pd.read_json(get_net_data_json(net_data), orient="split").round(3)
    k = int(out_idx or 0)
    # (the parts of the network the analysis run did not use: greyed)
    element = get_skt_elements(net_df, k, graph_options(settings, net_df, k))
    return element


# a treatment or comparison of the network graph that the analysis did not use (greyed), selected: the message
for _prefix, _graph in (("kt", "cytoscape_skt2"), ("kt2", "cytoscape_skt")):
    @callback(
        Output(f"{_prefix}-not-analysed-note", "children"),
        Output(f"{_prefix}-not-analysed-note", "style"),
        Input(_graph, "selectedNodeData"),
        Input(_graph, "selectedEdgeData"),
    )
    def kt_not_analysed(nodes, edges):
        from tools.utils import not_analysed_message
        msg = not_analysed_message(nodes) or not_analysed_message(edges)
        if not msg:
            return None, {"display": "none"}
        return [html.Span("i", className="ui-note-icon"), html.Span(msg)], {}



# Detailed report: building the table of another outcome takes a few seconds; the grid shows its
# "Preparing the NMA-KIT table…" message (overlayLoadingTemplate, tools/kt_table_advance.py) from the change
# of outcome until the new rows arrive
clientside_callback(
    """
    function(outcome) {
        function api() {
            try { return window.dash_ag_grid && dash_ag_grid.getApi('quickstart-grid'); } catch (e) { return null; }
        }
        var a = api();
        if (a) {
            a.showLoadingOverlay();
            // never left on (e.g. no table could be built): taken off after a while in any case
            clearTimeout(window.__ktLoadingTimer);
            window.__ktLoadingTimer = setTimeout(function () { var b = api(); if (b) { b.hideOverlay(); } }, 60000);
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("sktdropdown-out", "className"),
    Input("sktdropdown-out", "value"),
    prevent_initial_call=True,
)

clientside_callback(
    """
    function(rows) {
        clearTimeout(window.__ktLoadingTimer);
        // after the new rows are drawn
        setTimeout(function () {
            try { var a = dash_ag_grid.getApi('quickstart-grid'); if (a) { a.hideOverlay(); } } catch (e) {}
        }, 0);
        return window.dash_clientside.no_update;
    }
    """,
    Output("quickstart-grid", "className", allow_duplicate=True),
    Input("quickstart-grid", "rowData"),
    prevent_initial_call=True,
)


def _swd_number(v):
    """A smallest worthwhile difference typed as text (decimal comma accepted): the number, or None."""
    try:
        x = float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


# the smallest worthwhile difference typed here: kept per outcome (cinema_eval_STORAGE "kt_swd"), used again for the
# outcome and as the default of the CINeMA evaluation (pages/cinema_evaluation.py) when no value was set there
@callback(
    Output("cinema_eval_STORAGE", "data", allow_duplicate=True),
    Input("range_lower", "value"),
    State("sktdropdown-out", "value"),
    State("cinema_eval_STORAGE", "data"),
    prevent_initial_call=True,
)
def kt_swd_save(value, out_idx, store):
    k = str(int(out_idx or 0))
    x = _swd_number(value)
    store = store if isinstance(store, dict) else {}
    kept = (store.get("kt_swd") or {}).get(k)
    # (the value shown from the CINeMA evaluation is not a value typed here)
    from_cinema = _swd_number((store.get("swd") or {}).get(k))
    if x is None:
        # the field emptied by the user: the value typed before for this outcome is removed
        if kept is None or str(value or "").strip():
            raise PreventUpdate
        new = dict(store)
        new["kt_swd"] = {kk: v for kk, v in (store.get("kt_swd") or {}).items() if kk != k}
        return new
    if (kept is None and from_cinema is not None and abs(x - from_cinema) < 1e-12) \
            or (_swd_number(kept) is not None and abs(_swd_number(kept) - x) < 1e-12):
        raise PreventUpdate
    new = dict(store)
    new["kt_swd"] = dict(store.get("kt_swd") or {}, **{k: f"{x:g}"})
    return new


@callback(
    Output("KT_advanced_data_STORAGE", "data"),
    Output("KT_advanced_key_SKT", "data"),
    Output("quickstart-grid", "rowData", allow_duplicate=True),
    Output("quickstart-grid", "columnDefs"),
    Output("quickstart-grid", "detailCellRendererParams"),
    Output("range_lower", "value"),
    Input("kt_page_location", "pathname"),
    Input("sktdropdown-out", "value"),
    State("range_lower", "value"),
    State("cinema_eval_STORAGE", "data"),
    State("results_ready_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("consistency_data_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("ranking_data_STORAGE", "data"),
    State("forest_data_STORAGE", "data"),
    State("cinema_net_data_STORAGE", "data"),
    State("KT_advanced_data_STORAGE", "data"),
    State("KT_advanced_key_SKT", "data"),
    State("analysis_settings_STORAGE", "data"),   # P-score or SUCRA (ranking column)
    State("results_source_STORAGE", "data"),
    prevent_initial_call=True,
)
def generate_kt_advanced_data(
    curr_path,
    out_idx,
    lower,
    cinema_eval,
    results_ready,
    net_data,
    consistency_data,
    net_split_data,
    ranking_data,
    forest_data_storage,
    cinema_data,
    stored_rows,
    stored_key,
    analysis_settings=None,
    source=None,
):
    if not results_ready or not net_data or not forest_data_storage:
        raise PreventUpdate

    from tools.utils import get_net_data_json

    out_idx = int(out_idx or 0)
    # the smallest worthwhile difference set for this outcome in the CINeMA evaluation (/cinema/evaluation) is the
    # default: used for the table and shown in the field (a value typed here applies until the page opens again or
    # the outcome changes). Done here, not in a callback of its own: that one redrew the old rows while this table
    # was being built (the "Preparing the table" message went away, the new table could get the old value).
    lower_field = no_update
    # (the value typed here for this outcome first, else the one of the CINeMA evaluation: cinema_eval_STORAGE
    # "kt_swd" / "swd", per outcome)
    own = _swd_number(((cinema_eval or {}).get("kt_swd") or {}).get(str(out_idx)))
    if own is None:
        own = _swd_number(((cinema_eval or {}).get("swd") or {}).get(str(out_idx)))
    if own is not None and own > 0:
        try:
            same = abs(float(str(lower).replace(",", ".")) - own) < 1e-12
        except (TypeError, ValueError):
            same = False
        if not same:
            lower_field = f"{own:g}"
        lower = own
    else:
        # no value for this outcome (here or in CINeMA): the field empty, no range of equivalence (the value of
        # another outcome is not used: the smallest worthwhile difference is specific to the outcome)
        if str(lower or "").strip():
            lower_field = ""
        lower = 0
    lower = float(lower or 0)

    # results of this outcome unchanged since the table was built: reuse the saved table, with the
    # user's edits and options (no rebuild when coming back to the page)
    def _part(lst):
        return lst[out_idx] if isinstance(lst, list) and len(lst) > out_idx else None
    key = _kt_fingerprint("advanced", out_idx, _part(forest_data_storage), _part(ranking_data),
                          _part(consistency_data), _part(net_split_data), _part(cinema_data))
    reuse = key == stored_key and isinstance(stored_rows, list) and len(stored_rows) > 0

    net_df = pd.read_json(
        get_net_data_json(net_data),
        orient="split"
    ).round(3)

    effect_size = net_df[f"effect_size{out_idx+1}"].iloc[0]
    # the outcome's direction (the forest plots' "favours" title)
    dcol = f"outcome{out_idx + 1}_direction"
    direction = str(net_df[dcol].dropna().iloc[0]) if dcol in net_df.columns and net_df[dcol].notna().any() else "beneficial"
    if reuse:
        columnDefs, detailCellRendererParams = _kt_advanced_grid_defs(effect_size, direction, _score_of(analysis_settings, source, out_idx))
        # (a new value in the field updates the saved table's forest plots: update_kt_plots)
        # (a table saved before the forest plots were slimmed: saved again, smaller)
        from tools.skt_data_helpers import slim_kt_rows
        slim = slim_kt_rows(stored_rows)
        return (slim if slim != stored_rows else no_update), no_update, slim, columnDefs, detailCellRendererParams, \
            lower_field

    consistency_data = pd.read_json(
        consistency_data[out_idx],
        orient="split"
    )
    
    forest_df = pd.read_json(
        forest_data_storage[out_idx],
        orient="split"
    )

    ranking_df = pd.read_json(
        ranking_data[out_idx],
        orient="split"
    )

    data = Generate_advanced_data(
        forest_df,
        ranking_df,
        net_df,
        effect_size,
        out_idx,
        consistency_data,
        net_split_data [out_idx] if net_split_data and len(net_split_data) > out_idx else None,
        lower,
        cinema_data[out_idx] if cinema_data and len(cinema_data) > out_idx else None
    )

    data["index"] = data.index

    from tools.skt_data_helpers import slim_kt_rows
    records = slim_kt_rows(data.to_dict("records"))   # (the forest plots without the full template: browser storage)
    columnDefs, detailCellRendererParams = _kt_advanced_grid_defs(effect_size, direction, _score_of(analysis_settings, source, out_idx))
    return records, key, records, columnDefs, detailCellRendererParams, lower_field


def _prompt_cells(column_defs):
    """Cells holding a prompt ("Enter a number", "Enter a value for lower", "Enter a reason"...): shown light, as the
    examples in empty fields (class kt-cell-prompt, assets/theme.css)."""
    for col in column_defs or []:
        if isinstance(col, dict) and col.get("field"):
            rules = dict(col.get("cellClassRules") or {})
            # (an AG Grid expression: the value of the cell is x)
            rules["kt-cell-prompt"] = "(params.value + '').indexOf('Enter a ') === 0"
            col["cellClassRules"] = rules


def _score_of(analysis_settings, source, k):
    """The ranking score of outcome k: P-score or SUCRA (tools/analysis_options.py)."""
    from tools.analysis_options import score_name
    return score_name(analysis_settings, source, k)


def _kt_advanced_grid_defs(effect_size, direction="beneficial", score="P-score"):
    """Columns and nested-table settings of the Detailed report table (score: the ranking score of the outcome)."""
    detail = Generate_advanced_detailColumnDefs(effect_size)
    # direction of the forest plots in the column title: each plot shows the row's intervention vs the
    # comparator of the nested table; values to the right favour the intervention for a beneficial outcome,
    # the comparator for a harmful one
    sides = (("comparator", "intervention") if str(direction or "beneficial") == "beneficial"
             else ("intervention", "comparator"))
    for col in detail:
        if col.get("field") == "Graph":
            col["headerName"] = f"Forest plot\n\u2190 favours {sides[0]} | favours {sides[1]} \u2192"
    # columns start at least as wide as their names (tools/utils.py)
    columns = Generate_advanced_columnDefs(effect_size)
    _prompt_cells(columns)
    _prompt_cells(detail)
    for col in columns:   # the ranking column: P-scores or SUCRA
        if col.get("field") == "pscore":
            col["headerName"] = "Ranking\n(P-scores)" if score == "P-score" else f"Ranking\n({score})"
    columnDefs = fit_header_widths(columns)
    detailColumnDefs = fit_header_widths(detail)
    getRowStyle = {
        "styleConditions": [
            {
                "condition": "params.data.RR === 'RR'",
                "style": {"backgroundColor": "#eef6f6",'font-weight': 'bold'},
            },
        ]
    }

    detailCellRendererParams={
                "detailGridOptions": {
                "columnDefs": detailColumnDefs,
                "rowHeight": 96,  # room for each forest plot and its axis
                "rowDragManaged": True,
                "rowDragMultiRow": True,
                "rowDragEntireRow": True,
                "rowSelection": "multiple",
                "singleClickEdit": True,  # one click on an editable cell starts typing
                # the scale is drawn in every forest-plot cell: the separate axis row (no intervention)
                # is not shown
                "isExternalFilterPresent": {"function": "true"},
                "doesExternalFilterPass": {"function": "params.data && params.data.Treatment != null"},
                'getRowStyle': getRowStyle,
                "detailCellClass": "ag-details-grid",
                },
                "detailColName": "Treatments",
                "suppressCallback": True,
            }
    return columnDefs, detailCellRendererParams


# keep the user's changes to the Detailed report table (risk, rationale, options) in the saved table
@callback(
    Output("KT_advanced_data_STORAGE", "data", allow_duplicate=True),
    Input("quickstart-grid", "rowData"),
    State("KT_advanced_key_SKT", "data"),
    prevent_initial_call=True,
)
def save_kt_advanced_rows(rows, key):
    if not key or not isinstance(rows, list) or not rows:
        raise PreventUpdate
    from tools.skt_data_helpers import slim_kt_rows
    return slim_kt_rows(rows)



@callback(
    Output("quickstart-grid", "rowData", allow_duplicate=True),
    Input("quickstart-grid", "cellValueChanged"),
    State("sktdropdown-out", "value"),
    State("quickstart-grid", "rowData"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def change_abs(value_change, out_idx, rowData, net_data):
    from tools.utils import get_net_data_json

    if not value_change or not rowData:
        return rowData

    change = value_change[0]
    if change.get("colId") != "risk" or not change.get("value") or change["value"] == "Enter a number":
        return rowData

    out_idx = int(out_idx or 0)

    net_df = pd.read_json(
        get_net_data_json(net_data), orient="split"
    ).round(3)
    effect_size = net_df[f"effect_size{out_idx+1}"].iloc[0]
    return _change_abs_diff(change, rowData, effect_size)



@callback(
    Output("quickstart-grid", "rowData", allow_duplicate=True),
    Input("checklist_effects", "value"),
    Input("quickstart-grid", "cellValueChanged"),
    Input("range_lower", "value"),
    Input("kt_scale_lower", "value"),
    Input("kt_scale_upper", "value"),
    State("quickstart-grid", "rowData"),
    State("sktdropdown-out", "value"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def update_kt_plots(value_effect, value_change, lower, scale_lower, scale_upper, rowData, out_idx, net_data):
    triggered = ctx.triggered_id
    lower = float(lower or 0)
    if (
        triggered == "quickstart-grid"
        and value_change
        and value_change[0].get("colId") == "risk"
    ):
        raise PreventUpdate
    
    from tools.utils import get_net_data_json

    out_idx = int(out_idx or 0)
    net_df = pd.read_json(get_net_data_json(net_data), orient="split").round(3)
    effect_size = net_df[f"effect_size{out_idx+1}"].iloc[0]

    return update_kt_plots_scale(
        value_effect,
        value_change,
        lower,
        rowData,
        effect_size,
        scale_lower,
        scale_upper,
    )



@callback(
    [
        Output("kt_numstudies", "children"),
        Output("kt_int", "children"),
        Output("kt_par", "children"),
        Output("kt_com", "children"),
        Output("kt_numstudies2", "children"),
        Output("kt_int2", "children"),
        Output("kt_par2", "children"),
        Output("kt_com_direct", "children"),
        Output("kt_com_indirect", "children"),
        Output("kt_global_incons", "children"),
        Output("kt_global_incons2", "children"),
        Output("kt_tau2", "children"),
        Output("kt_tau2_2", "children"),
    ],
    Input("kt_page_location", "pathname"),
    Input("stand-sktdropdown-out", "value"),
    Input("sktdropdown-out", "value"),
    State("net_data_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    State("consistency_data_STORAGE", "data"),
    State("forest_data_STORAGE", "data"),
    State("results_source_STORAGE", "data"),
    prevent_initial_call= True,
)
def infor_overall(curr_path, out_summary, out_detailed, net_data, outcome_names, consistency_data,
                  forest_data, source=None):
    if not net_data:
        raise PreventUpdate
    
    from tools.utils import get_net_data_json
    import itertools
    net_data = pd.read_json(get_net_data_json(net_data), orient="split").round(3)
    # each number as "label ........ value" (styles: .kt-stat in assets/kt.css)
    n_studies = len(net_data.studlab.unique())
    num_study = kt_stat("Studies", n_studies)

    combined_treats = pd.concat([net_data["treat1"], net_data["treat2"]])
    n_treat = combined_treats.nunique()
    num_treat = kt_stat("Interventions", n_treat)

    unique_combinations = list(itertools.combinations(combined_treats.unique(), 2))
    num_unique_combinations = len(unique_combinations)

    # (shown with the direct comparisons below)
    # participants for the chosen outcome: same count as the Results page (tools/utils.py)
    from tools.utils import count_participants
    names = outcome_names if isinstance(outcome_names, list) else []

    def participants(out_idx):
        total = count_participants(net_data, out_idx)
        if total is None:
            return ""
        k = int(out_idx or 0)
        label = names[k] if k < len(names) and names[k] else f"outcome {k + 1}"
        return kt_stat(f"Participants ({label})", f"{total:,}")

    num_par = participants(out_summary)
    num_par2 = participants(out_detailed)

    # direct comparisons: pairs compared in at least one study ("A vs B" and "B vs A" are the same pair)
    direct_combinations = {frozenset(p) for p in zip(net_data["treat1"], net_data["treat2"])}
    n_com = len(direct_combinations)

    # comparisons: all pairs of interventions (estimated by the network) and those with direct evidence,
    # in both reports
    total_line = kt_stat("Comparisons (total)", num_unique_combinations)
    num_com = [total_line, kt_stat("Comparisons (direct)", n_com)]
    num_com_direct = [total_line, kt_stat("Comparisons (direct)", n_com)]

    n_com_without = num_unique_combinations - n_com
    num_com_without = kt_stat("Comparisons without direct evidence", n_com_without)

    # global inconsistency (design-by-treatment interaction model) for the chosen outcome; it used to
    # be shown in the first (scale) row of the nested tables
    def global_inconsistency(out_idx):
        k = int(out_idx or 0)
        try:
            row = pd.read_json(consistency_data[k], orient="split").iloc[0]
            p, q, dfq = float(row["p-value"]), float(row["Q"]), row.get("df(Q)")
        except (TypeError, IndexError, KeyError, ValueError):
            return ""
        # uploaded results ("Import existing results", pages/import_results.py) without the global test
        if pd.isna(p) and isinstance(source, dict) and source.get("results") == "uploaded":
            name = names[k] if k < len(names) else None
            change = ([" \u00b7 ", html.A("Change this choice", href="/import-results?change=1",
                                           className="kt-change-link")]
                      if name in (source.get("missing_p") or []) else [])
            return html.Span([kt_stat("Global inconsistency", "not provided"),
                              html.Span(["Not included in the uploaded results"] + change, className="kt-stat-note")])
        # no closed loop in the network (e.g. two interventions): nothing to assess (R gives df = 0 and a
        # missing value, which arrived as -2147483648)
        if pd.isna(p) or dfq is None or pd.isna(dfq) or float(dfq) <= 0 or q < -1e9:
            return html.Span([kt_stat("Global inconsistency", "not applicable"),
                              html.Span("No closed loops in the network: inconsistency cannot be assessed",
                                        className="kt-stat-note")])
        p_txt = "< 0.001" if p < 0.001 else f"{p:.3f}" if p < 0.01 else f"{p:.2f}"
        detail = f"Q = {q:.2f}" + (f", df = {int(dfq)}" if dfq is not None and pd.notna(dfq) else "")
        return html.Span([kt_stat("Global inconsistency, p-value", p_txt),
                          html.Span(f"Design-by-treatment interaction model ({detail})", className="kt-stat-note")])

    # heterogeneity of the network meta-analysis (random effects): tau-squared, common to all comparisons
    # (tau2 column of the netmeta results, R_Codes/all_R_functions.R run_NetMeta_new)
    def network_tau2(out_idx):
        k = int(out_idx or 0)
        try:
            tau2 = float(pd.read_json(forest_data[k], orient="split")["tau2"].dropna().iloc[0])
        except (TypeError, IndexError, KeyError, ValueError):
            return ""
        txt = "0" if tau2 == 0 else ("< 0.001" if 0 < tau2 < 0.001 else f"{tau2:.3f}")
        return kt_stat("Heterogeneity, τ² (network)", txt)

    return (num_study, num_treat, num_par, num_com, num_study, num_treat, num_par2, num_com_direct,
            num_com_without, global_inconsistency(out_summary), global_inconsistency(out_detailed),
            network_tau2(out_summary), network_tau2(out_detailed))


def _modifier_rows(net_data, effect_modifiers, stat, names, report):
    """Rows of the "Potential effect modifiers" card: the statistic (mean with SD or median with IQR of the
    study values),
    the name (editable: the user's own name, or the variable name) and the value."""
    rows = []
    names = names if isinstance(names, dict) else {}
    word = "Median" if stat == "median" else "Mean"
    for var in effect_modifiers or []:
        if not var:
            continue
        col = var if var in net_data.columns else (var + "1" if var + "1" in net_data.columns else None)
        if col is None:
            continue
        values = pd.to_numeric(net_data[["studlab", col]].drop_duplicates("studlab")[col], errors="coerce").dropna()
        v = values.median() if stat == "median" else values.mean()
        # spread next to the value: SD with the mean, interquartile range (25th to 75th percentile) with the median
        if values.empty:
            spread = ""
        elif stat == "median":
            spread = f" (IQR {values.quantile(0.25):.2f}\u2013{values.quantile(0.75):.2f})"
        else:
            sd = values.std()
            spread = "" if pd.isna(sd) else f" (SD {sd:.2f})"
        rows.append(html.Span([
            html.Span([
                html.Span(word, className="kt-mod-word"),
                dcc.Input(id={"type": "kt-mod-name", "report": report, "var": var}, type="text", debounce=True,
                          value=names.get(var, ""), placeholder=var, className="kt-mod-name"),
            ], className="kt-stat-label kt-mod-label",
               title=f"Name shown for the variable \"{var}\" (empty: the variable name)"),
            html.Span(["–"] if pd.isna(v) else [f"{v:.2f}", html.Span(spread, className="kt-mod-spread")],
                      className="kt-stat-value"),
        ], className="kt-stat"))
    return rows


@callback(
    Output("kt_modifiers_info", "children"),
    Output("kt_modifiers_info2", "children"),
    Output("ddskt-trans", "options"),
    Input("kt_page_location", "pathname"),
    Input("kt_mod_stat", "value"),
    Input("kt_modifier_names", "data"),
    State("net_data_STORAGE", "data"),
    State("effect_modifiers_STORAGE", "data"),
    prevent_initial_call=True,
)
def infor_effectmodifier(curr_path, stat, names, net_data, effect_modifiers):
    """Effect modifier cards of both reports (mean or median, own names) and the modifier list of the
    transitivity window (own names as labels)."""
    if not net_data:
        raise PreventUpdate
    from tools.utils import get_net_data_json
    net_data = pd.read_json(get_net_data_json(net_data), orient="split")
    names = names if isinstance(names, dict) else {}
    options = [{"label": names.get(col) or col, "value": col} for col in (effect_modifiers or [])]
    return (_modifier_rows(net_data, effect_modifiers, stat, names, "s"),
            _modifier_rows(net_data, effect_modifiers, stat, names, "d"), options)


# the Mean / Median choice: the same in both reports
@callback(
    Output("kt_mod_stat", "value"),
    Output("kt_mod_stat2", "value"),
    Input("kt_mod_stat", "value"),
    Input("kt_mod_stat2", "value"),
    prevent_initial_call=True,
)
def sync_modifier_stat(a, b):
    v = b if ctx.triggered_id == "kt_mod_stat2" else a
    return v, v


# own names of the effect modifiers (typed in either card): kept in the browser
@callback(
    Output("kt_modifier_names", "data"),
    Input({"type": "kt-mod-name", "report": ALL, "var": ALL}, "value"),
    State("kt_modifier_names", "data"),
    prevent_initial_call=True,
)
def save_modifier_names(_values, current):
    trig = ctx.triggered_id
    if not isinstance(trig, dict):
        raise PreventUpdate
    value = (ctx.triggered[0].get("value") or "").strip()
    current = dict(current) if isinstance(current, dict) else {}
    if (current.get(trig["var"]) or "") == value:
        raise PreventUpdate
    if value:
        current[trig["var"]] = value
    else:
        current.pop(trig["var"], None)
    return current


@callback(
    Output("stand-sktdropdown-out", "options"),
    Output("sktdropdown-out", "options"),
    Output("stand-sktdropdown-out", "value"),
    Output("sktdropdown-out", "value"),
    Input("outcome_names_STORAGE", "data"),
    State("stand-sktdropdown-out", "value"),
    State("sktdropdown-out", "value"),
)
def kt_outcome_options(out_names, value_summary, value_detailed):
    """Outcome choices of the controls card (both reports), also on first page load.
    The dropdowns start without options, which clears their value: select the first
    outcome again (or keep a still valid choice)."""
    options_out = [{'label': '{}'.format(col), 'value': i} for i, col in enumerate(out_names or [])]
    if not options_out:
        return options_out, options_out, no_update, no_update
    valid = {o["value"] for o in options_out}
    keep = lambda v: v if v in valid else 0
    return options_out, options_out, keep(value_summary), keep(value_detailed)



@callback(
    Output("cytoscape_skt", "elements", allow_duplicate=True),
    [Input("results_ready_STORAGE", "data"), 
     Input("kt_page_location", "pathname"),
     Input("sktdropdown-out", "value"),],
    State("net_data_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call="initial_duplicate",
)
def update_skt_advanced_network_from_storage(results_ready, pathname, out_idx, net_data_storage, settings=None):
    """
    Update the Advanced KT network graph with data from STORAGE.
    """
    if not results_ready or not net_data_storage:
        raise PreventUpdate
    
    from tools.utils import get_net_data_json
    net_data = pd.read_json(get_net_data_json(net_data_storage), orient="split").round(3)
    outcome_idx = int(out_idx) if out_idx is not None else 0
    from tools.utils import graph_options
    # (the parts of the network the analysis run did not use: greyed)
    elements = get_skt_elements(net_data, outcome_idx, graph_options(settings, net_data, outcome_idx))
    if not elements:
        raise PreventUpdate

    return elements





# @callback(
#     Output("quickstart-grid", "rowData", allow_duplicate=True),
#     [Input("results_ready_STORAGE", "data"), 
#      Input("kt_page_location", "pathname")],
#     [
#         State("forest_data_STORAGE", "data"),
#         State("net_split_data_STORAGE", "data"),
#         State("ranking_data_STORAGE", "data"),
#         State("cinema_net_data_STORAGE", "data"),
#         State("net_data_STORAGE", "data"),
#     ],
#     prevent_initial_call="initial_duplicate",
# )
# def generate_skt_advanced_grid_from_storage(
#     results_ready,
#     pathname,
#     forest_data_storage,
#     net_split_storage,
#     ranking_storage,
#     cinema_storage,
#     net_data_storage,
# ):
#     """
#     Update the Advanced KT grid with data from STORAGE.
#     """
#     if not results_ready or not forest_data_storage:
#         raise PreventUpdate

#     try:
#         finall_all = Generate_finall_data(
#             forest_data_storage, 
#             net_split_data_storage, 
#             outcome_idx=0)
        
#         row_data_records, _ = Generate_advanced_data(
#             forest_data_storage,
#             net_split_storage,
#             ranking_storage,
#             cinema_storage,
#             net_data_storage,
#             outcome_idx=0,
#         )

#         if not row_data_records:
#             print("[DEBUG] update_skt_advanced_grid: row_data_records is empty")
#             raise PreventUpdate

#         print(
#             f"[DEBUG] update_skt_advanced_grid: returning {len(row_data_records)} rows"
#         )
#         return row_data_records
#     except Exception as e:
#         print(f"[ERROR] update_skt_advanced_grid: {e}")
#         import traceback

#         traceback.print_exc()
#         raise PreventUpdate


# ================================
# PROJECT TITLE AND PROTOCOL LINK CALLBACKS
# ================================


@callback(
    [
        Output("skt_protocol_link", "href"),
        Output("skt_protocol_link", "children"),
    ],
    Input("protocol_link_STORAGE", "data"),
    prevent_initial_call=False,
)
def update_skt_protocol_link(protocol_link):
    """
    Update protocol link display in SKT page from STORAGE.
    """
    if protocol_link and isinstance(protocol_link, str) and protocol_link.strip():
        link = protocol_link.strip()
        display_text = link if len(link) <= 60 else link[:57] + "..."
        return link, display_text
    # no protocol: plain text, not a link
    return None, "Not provided"

# publication of the review (title card): the link once added, "Add link" / "Edit"
@callback(
    Output("skt_publication_link", "href"),
    Output("skt_publication_link", "children"),
    Output("kt_pub_edit", "children"),
    Output("kt_pub_edit", "title"),
    Input("publication_link_STORAGE", "data"),
    prevent_initial_call=False,
)
def kt_publication_link(link):
    if link and isinstance(link, str) and link.strip():
        link = link.strip()
        return link, (link if len(link) <= 60 else link[:57] + "..."), "Edit", "Change or remove the publication link"
    return None, "Not provided", "Add link", "Add the link or DOI of the published review (if published)"


# "Add link" / "Edit": a field for the link or DOI; Save (or Enter) keeps it with the project, an empty field
# removes it
@callback(
    Output("kt_pub_editor", "style"),
    Output("kt_pub_edit", "style"),
    Output("kt_pub_input", "value"),
    Output("kt_pub_error", "children"),
    Output("publication_link_STORAGE", "data", allow_duplicate=True),
    Input("kt_pub_edit", "n_clicks"),
    Input("kt_pub_cancel", "n_clicks"),
    Input("kt_pub_save", "n_clicks"),
    Input("kt_pub_input", "n_submit"),
    State("kt_pub_input", "value"),
    State("publication_link_STORAGE", "data"),
    prevent_initial_call=True,
)
def kt_publication_edit(_edit, _cancel, _save, _submit, value, current):
    shown, hidden = {"display": "inline-flex"}, {"display": "none"}
    trig = ctx.triggered_id
    # only a real click / Enter (the page is drawn with all of them at 0, which also calls this)
    if not {"kt_pub_edit": _edit, "kt_pub_cancel": _cancel, "kt_pub_save": _save,
            "kt_pub_input": _submit}.get(trig):
        raise PreventUpdate
    if trig == "kt_pub_edit":
        return shown, hidden, current or "", "", no_update
    if trig == "kt_pub_cancel":
        return hidden, {}, no_update, "", no_update
    # Save / Enter
    if not (value or "").strip():
        return hidden, {}, "", "", ""  # removed
    from tools.utils import validate_link
    link, ok, error = validate_link(value)
    if not ok:
        return no_update, no_update, no_update, f"{error}. Enter a web address (https://...) or a DOI (10.xxxx/...).", no_update
    return hidden, {}, link, "", link


@callback(
    Output("kt_hero_title", "children"),
    Input("project_title_STORAGE", "data"),
    prevent_initial_call=False,
)
def update_skt_title_input(project_title):
    """
    Update the project title in the title card of the NMA-KIT page from STORAGE.
    """
    if project_title and isinstance(project_title, str) and project_title.strip():
        return project_title.strip()
    return "Title not provided"



# ---------- click a p-value (consistency) of a nested table: direct vs indirect forest plot ----------
@callback(
    Output("modal_incons", "is_open"),
    Output("kt_incons_title", "children"),
    Output("kt_incons_text", "children"),
    Output("kt-incons-fig", "figure"),
    Input("quickstart-grid", "cellClicked"),
    Input("close_incons", "n_clicks"),
    State("quickstart-grid", "rowData"),
    State("sktdropdown-out", "value"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("range_lower", "value"),
    State("results_source_STORAGE", "data"),
    State("outcome_names_STORAGE", "data"),
    prevent_initial_call=True,
)
def kt_incons_plot(cell, _close, rowData, out_idx, netsplit_all, net_data, lower, source=None, outcome_names=None):
    if ctx.triggered_id == "close_incons":
        return False, no_update, no_update, no_update
    if cell and cell.get("colId") == "p-value" and cell.get("value") in (None, "") and isinstance(source, dict) \
            and source.get("results") == "uploaded":
        # uploaded results without consistency p-values: say so (with a link to change this choice)
        k = int(out_idx or 0)
        names = outcome_names if isinstance(outcome_names, list) else []
        name = names[k] if k < len(names) else None
        if (source.get("consistency") or {}).get(str(k)) == "none" and name in (source.get("missing_p") or []):
            import plotly.graph_objects as go
            note = html.Div(
                [html.Span("i", className="ui-note-icon"),
                 html.Span(["The consistency evaluation is not available: no consistency p-values were uploaded "
                            "and NMAstudio was not asked to evaluate the consistency (Import existing results). ",
                            html.A("Change this choice", href="/import-results?change=1",
                                   className="kt-change-link")])],
                className="ui-note kt-not-available")
            empty = go.Figure()
            empty.update_layout(height=10, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(visible=False),
                                yaxis=dict(visible=False), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            return True, "Direct and indirect evidence", note, empty
    if not cell or cell.get("colId") != "p-value" or cell.get("value") in (None, ""):
        raise PreventUpdate
    if "Global" in str(cell.get("value")):
        raise PreventUpdate
    from urllib.parse import unquote
    import numpy as np
    from tools.utils import get_net_data_json
    from tools.forest_plot_builder import forest_figure, fmt_interval
    row_id = str(cell.get("rowId", ""))
    try:
        ref = row_id.split("_", 1)[1].rsplit(" - ", 1)[0]
        tail = row_id.rsplit(" - ", 1)[1]
        if "::" in tail:
            treat = unquote(tail.split("::", 1)[1])
        else:
            master = next(r for r in rowData if r.get("Reference") == ref)
            treat = master["Treatments"][int(tail)]["Treatment"]
        k_out = int(out_idx or 0)
        ns = pd.read_json(netsplit_all[k_out], orient="split")
        nd = pd.read_json(get_net_data_json(net_data), orient="split")
    except (IndexError, ValueError, StopIteration, KeyError, TypeError):
        raise PreventUpdate
    sm = str(nd[f"effect_size{k_out + 1}"].dropna().iloc[0]) if f"effect_size{k_out + 1}" in nd.columns else ""
    log = is_ratio(sm)

    # the comparison as treatment vs comparator (R gives "t1:t2"; the other order is inverted)
    row, flip = None, False
    for _, r in ns.iterrows():
        a, b = str(r["comparison"]).split(":", 1)
        if (a, b) == (treat, ref):
            row = r; break
        if (a, b) == (ref, treat):
            row, flip = r, True; break
    if row is None:
        raise PreventUpdate

    def orient(est, lo, hi):
        vals = [pd.to_numeric(v, errors="coerce") for v in (est, lo, hi)]
        if not flip:
            return vals
        if log:
            e, l_, h = vals
            return [1 / e, 1 / h, 1 / l_]
        e, l_, h = vals
        return [-e, -h, -l_]

    d = orient(row["direct"], row["direct_low"], row["direct_up"])
    ind = orient(row["indirect"], row["indirect_low"], row["indirect_up"])
    k = int(row["k"]) if pd.notna(row.get("k")) else 0
    p = pd.to_numeric(row.get("p-value"), errors="coerce")
    rows = [
        {"label": f"Direct ({k} {'study' if k == 1 else 'studies'})", "est": d[0], "lo": d[1], "hi": d[2]},
        {"label": "Indirect", "est": ind[0], "lo": ind[1], "hi": ind[2]},
    ]
    columns = [(sm or "Effect", [f"{r['est']:.2f}" if np.isfinite(r["est"]) else "–" for r in rows], ""),
               ("95% CI", [fmt_interval(r["lo"], r["hi"]) for r in rows], "")]

    # direction of the outcome: which side favours which intervention
    beneficial = True
    col = f"outcome{k_out + 1}_direction"
    if col in nd.columns and len(nd) > 1:
        beneficial = nd[col].iloc[1] == "beneficial"
    left, right = (f"Favours {ref}", f"Favours {treat}") if beneficial else (f"Favours {treat}", f"Favours {ref}")

    fig, height = forest_figure(rows, effect_label=sm, log=log, columns=columns, name_header="Evidence",
                                left_label=left, right_label=right, title=f"{treat} vs {ref}")

    # range of equivalence (smallest worthwhile difference in the Options box): blue band
    try:
        swd = float(lower or 0)
    except (TypeError, ValueError):
        swd = 0
    if swd > 0:
        lo_eq, hi_eq = ((1 - swd, 1 / (1 - swd)) if log and swd < 1 else (-swd, swd))
        fig.add_vrect(x0=lo_eq, x1=hi_eq, fillcolor="#6fa8dc", opacity=0.22, line_width=0, layer="below")
        # keep the band in view
        xa = fig.layout.xaxis
        if xa.range:
            a, b = xa.range
            ea, eb = (np.log10(lo_eq), np.log10(hi_eq)) if log else (lo_eq, hi_eq)
            fig.update_xaxes(range=[min(a, ea - 0.05 * abs(b - a)), max(b, eb + 0.05 * abs(b - a))])
    fig.update_layout(height=max(height, 260))

    p_txt = "–" if not np.isfinite(p) else ("< 0.001" if p < 0.001 else f"{p:.3f}")
    eq_txt = (f" · blue band: range of equivalence ({(1 - swd):.2f} to {1 / (1 - swd):.2f})" if log and 0 < swd < 1
              else f" · blue band: range of equivalence ({-swd:g} to {swd:g})" if swd > 0 else "")
    text = f"Consistency between direct and indirect evidence: p-value = {p_txt}{eq_txt}"
    return True, f"Direct and indirect evidence: {treat} vs {ref}", text, fig



# ---------- "Enlarge" button of a forest plot cell (nested tables): the plot in a large window ----------
# the button only marks the time of its click (assets/dashAgGridComponentFunctions.js, DCC_GraphClickData);
# the click on the cell that follows opens the window (a click in the plot itself does not: it pans the plot)
clientside_callback(
    """
    function(cell) {
        if (!cell || cell.colId !== 'Graph') { return window.dash_clientside.no_update; }
        if (Date.now() - (window.__ktForestExpandAt || 0) > 1500) { return window.dash_clientside.no_update; }
        window.__ktForestExpandAt = 0;
        return {rowId: cell.rowId, ts: Date.now()};
    }
    """,
    Output("kt_forest_big_REQ", "data"),
    Input("quickstart-grid", "cellClicked"),
    prevent_initial_call=True,
)


def _first_number(text):
    """Leading number of a table value such as "1.75\n(1.59, 1.91)" (NaN when there is none)."""
    m = re.search(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", str(text if text is not None else ""))
    return float(m.group(0)) if m else np.nan


@callback(
    Output("modal_forest_big", "is_open"),
    Output("kt_forest_big_title", "children"),
    Output("kt_forest_big_text", "children"),
    Output("kt-forest-big-fig", "figure"),
    Input("kt_forest_big_REQ", "data"),
    Input("close_forest_big", "n_clicks"),
    State("quickstart-grid", "rowData"),
    State("sktdropdown-out", "value"),
    State("net_data_STORAGE", "data"),
    State("range_lower", "value"),
    prevent_initial_call=True,
)
def kt_forest_big(req, _close, rowData, out_idx, net_data, lower):
    """Forest plot of one comparison of a nested table, large: the network (mixed) estimate with its 95% CI
    and prediction interval, the direct and the indirect estimates (when there are), their values, and the
    range of equivalence, as intervention vs comparator (as in the table)."""
    if ctx.triggered_id == "close_forest_big":
        return False, no_update, no_update, no_update
    if not isinstance(req, dict) or not rowData:
        raise PreventUpdate
    from urllib.parse import unquote
    from tools.utils import get_net_data_json
    from tools.forest_plot_builder import forest_figure, fmt_interval
    row_id = str(req.get("rowId", ""))
    try:
        ref = row_id.split("_", 1)[1].rsplit(" - ", 1)[0]
        tail = row_id.rsplit(" - ", 1)[1]
        master = next(r for r in rowData if r.get("Reference") == ref)
        if "::" in tail:
            treat = unquote(tail.split("::", 1)[1])
            t = next(x for x in master["Treatments"] if x.get("Treatment") == treat)
        else:
            t = master["Treatments"][int(tail)]
            treat = t["Treatment"]
        k_out = int(out_idx or 0)
        nd = pd.read_json(get_net_data_json(net_data), orient="split")
    except (IndexError, ValueError, StopIteration, KeyError, TypeError):
        raise PreventUpdate
    if not treat:
        raise PreventUpdate
    sm = str(nd[f"effect_size{k_out + 1}"].dropna().iloc[0]) if f"effect_size{k_out + 1}" in nd.columns else ""
    log = is_ratio(sm)
    num = lambda v: pd.to_numeric(v, errors="coerce")

    rows = []
    nma = _first_number(t.get(sm))
    if np.isfinite(nma):
        pi_lo, pi_hi = num(t.get("pre_lower")), num(t.get("pre_upper"))
        rows.append({"label": "Network meta-analysis", "est": nma, "lo": num(t.get("CI_lower")),
                     "hi": num(t.get("CI_upper")), "pi_lo": pi_lo, "pi_hi": pi_hi})
    for key, label in (("direct", "Direct"), ("indirect", "Indirect")):
        est = _first_number(t.get(key))
        if np.isfinite(est):
            rows.append({"label": label, "est": est, "lo": num(t.get(f"{key}_low")), "hi": num(t.get(f"{key}_up"))})
    if not rows:
        raise PreventUpdate
    has_pi = bool(rows[0]["label"].startswith("Network") and np.isfinite(rows[0].get("pi_lo", np.nan))
                  and np.isfinite(rows[0].get("pi_hi", np.nan)))
    columns = [(sm or "Effect", [f"{r['est']:.2f}" for r in rows], ""),
               ("95% CI", [fmt_interval(r["lo"], r["hi"]) for r in rows], "")]
    if has_pi:
        columns.append(("95% PI", [fmt_interval(r["pi_lo"], r["pi_hi"]) if i == 0 else "" for i, r in enumerate(rows)], ""))

    # direction of the outcome: which side favours which intervention
    beneficial = True
    col = f"outcome{k_out + 1}_direction"
    if col in nd.columns and len(nd) > 1:
        beneficial = nd[col].iloc[1] == "beneficial"
    left, right = (f"Favours {ref}", f"Favours {treat}") if beneficial else (f"Favours {treat}", f"Favours {ref}")

    fig, height = forest_figure(rows, effect_label=sm, log=log, columns=columns, name_header="Estimate",
                                left_label=left, right_label=right, show_pi=has_pi, title=f"{treat} vs {ref}")

    # range of equivalence (smallest worthwhile difference in the Options box): blue band
    try:
        swd = float(lower or 0)
    except (TypeError, ValueError):
        swd = 0
    if swd > 0:
        lo_eq, hi_eq = ((1 - swd, 1 / (1 - swd)) if log and swd < 1 else (-swd, swd))
        fig.add_vrect(x0=lo_eq, x1=hi_eq, fillcolor="#6fa8dc", opacity=0.22, line_width=0, layer="below")
        xa = fig.layout.xaxis
        if xa.range:
            a, b = xa.range
            ea, eb = (np.log10(lo_eq), np.log10(hi_eq)) if log else (lo_eq, hi_eq)
            fig.update_xaxes(range=[min(a, ea - 0.05 * abs(b - a)), max(b, eb + 0.05 * abs(b - a))])
    fig.update_layout(height=max(height, 280))

    parts = []
    if t.get("Certainty"):
        parts.append(f"Confidence (CINeMA): {t.get('Certainty')}")
    p = num(t.get("p-value"))
    if np.isfinite(p):
        parts.append(f"consistency p-value: {'< 0.001' if p < 0.001 else f'{p:.2f}'}")
    if has_pi:
        parts.append("light band: 95% prediction interval")
    if swd > 0:
        parts.append(f"blue band: range of equivalence ({(1 - swd):.2f} to {1 / (1 - swd):.2f})" if log and swd < 1
                     else f"blue band: range of equivalence ({-swd:g} to {swd:g})")
    text = " · ".join(parts)
    return True, f"Forest plot: {treat} vs {ref}", text, fig


# no potential effect modifiers given in Setup: the same highlighted warning as on the Results page
@callback(
    Output("kt_em_warning", "children"),
    Input("kt_page_location", "pathname"),
    Input("effect_modifiers_STORAGE", "data"),
    State("results_ready_STORAGE", "data"),
)
def kt_effect_modifier_warning(_path, effect_modifiers, results_ready):
    if not results_ready:
        return None
    from pages.results import effect_modifier_warning
    return effect_modifier_warning(effect_modifiers)



# Graph Options, font size and node & edge size: kept across pages and shared with the Results graph
from tools.graph_settings import register_graph_settings, register_graph_sync, kt_holders
for _prefix, _graph_id in KT_GRAPHS.items():
    register_graph_settings(_graph_id, kt_holders(_prefix))
# a change made in the graph of one report is made in the graph of the other report too
register_graph_sync(kt_holders("kt"), kt_holders("kt2"))



@callback(
    Output("sidde_status_kit", "children"),
    Input("sidde_jobs_STORAGE", "data"),
)
def sidde_status_kit(store):
    """SIDDE running / waiting / the question after the time limit (tools/sidde_jobs.py)."""
    from tools.sidde_jobs import status_children
    return status_children(store)


register_tutorial("kit", "kit")   # the "Watch how" button of the header (tools/layouts_KT.py)

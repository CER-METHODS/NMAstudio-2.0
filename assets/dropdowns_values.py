####### contains all lists of values (except for data variables) for the app dropdowns #######
from assets.modal_values import *


def __graph_option_group(title, items):
    """One group of the Graph Options menu: a heading and its choices, always visible."""
    return html.Div(
        [html.Div(title, className="graph-options-heading")] + items,
        className="graph-options-group",
    )


# Graph Options: one menu showing every choice, grouped by heading (previously a menu of
# sub-menus that each had to be opened). Used on the Results page (prefix "dd") and on the
# NMA-KIT page (prefix "kt" = KIT summary graph, "kt2" = Detailed report graph), so both
# pages offer the same options. Item ids and the hidden stores
# (<layout_store>, <prefix>_egs, _nds, _nclr, _eclr) are used by callbacks.
# Styles: .graph-options-* in assets/results.css.
def graph_options_menu(prefix, layout_store):
    p = prefix
    return dbc.DropdownMenu(
        label="Graph Options",
        children=[
            # Labels are what users see; the callbacks store fixed internal values.
            __graph_option_group(
                "Graph layout",
                # layouts that keep interventions and edges readable also in large networks
                [dbc.DropdownMenuItem("Circle", id=f'{p}_ngl_circle'),
                 dbc.DropdownMenuItem("Force-directed (Cose)", id=f'{p}_ngl_cose'),
                 dbc.DropdownMenuItem("Force-directed (Cola)", id=f'{p}_ngl_cola'),
                 dbc.DropdownMenuItem("Spread", id=f'{p}_ngl_spread')],
            ),
            __graph_option_group(
                "Node size",
                [dbc.DropdownMenuItem("Equal size", id=f'{p}_nds_default'),
                 dbc.DropdownMenuItem("Total randomised", id=f'{p}_nds_tot_rnd')],
            ),
            __graph_option_group(
                "Node colour",
                [dbc.DropdownMenuItem("Same colour", id=f'{p}_nclr_default'),
                 dbc.DropdownMenuItem("Risk of bias", id=f'{p}_nclr_rob'),
                 dbc.DropdownMenuItem("Grouping by class", id=f'{p}_nclr_class'),
                 dbc.DropdownMenuItem("Custom selection", id=f'open_modal_{p}_nclr_input')],  # opens a window
            ),
            __graph_option_group(
                "Edge size",
                [dbc.DropdownMenuItem("Number of studies", id=f'{p}_egs_tot_rnd'),
                 dbc.DropdownMenuItem("Equal size", id=f'{p}_egs_default')],
            ),
            __graph_option_group(
                "Edge colour",
                [dbc.DropdownMenuItem("Same colour", id=f'{p}_edge_default'),
                 dbc.DropdownMenuItem("Custom selection", id=f'open_modal_{p}_eclr_input'),  # opens a window
                 dbc.DropdownMenuItem("Add number of studies", id=f'{p}_edge_label')],
            ),
            # hidden stores for the current choices
            html.Div(
                [html.Div(id=i) for i in [layout_store, f'{p}_egs', f'{p}_nds', f'{p}_nclr', f'{p}_eclr']],
                style={'display': 'none'},
            ),
        ],
        className="graph-options",
        toggle_class_name="graph-options-toggle",
    )


Dropdown_graphlayout = graph_options_menu("dd", "graph-layout-dropdown")


################################# NMA-KIT GRAPH OPTIONS #############################################
# same menu as the Results page: "kt" = KIT summary graph, "kt2" = Detailed report graph
KT_Dropdown_graphlayout = graph_options_menu("kt", "kt-graph-layout-dropdown")
KT2_Dropdown_graphlayout = graph_options_menu("kt2", "kt2-graph-layout-dropdown")
# CINeMA page (evaluation in NMAstudio): the same menu for its network graph
CIN_Dropdown_graphlayout = graph_options_menu("cin", "cin-graph-layout-dropdown")


"""One info window per Results box (network, top results box, bottom results box).

The content of the results boxes depends on the section chosen in "Show"
(result_selected: 0 Data & Transitivity, 1 Forest plots, 2 League tables,
3 Ranking, 4 Consistency & Reporting bias). The texts reuse the existing
explanations in the other assets/Infos modules.
Styles: .nma-help-button / .nma-help-modal in assets/theme.css.
"""

import dash_bootstrap_components as dbc
from dash import html

from assets.Infos.dataInfo import scatter_info, year_info
from assets.Infos.forestInfo import forest_info, forest_info2
from assets.Infos.funnelInfo import funnel_info, funnel_info2
from assets.Infos.graphInfo import graph_info
from assets.Infos.inconsInfo import incons_info
from assets.Infos.leagueInfo import cinema_info, league2_info, league_info, rob_info
from assets.Infos.rankInfo import rank_info


def __section(title, *body):
    return html.Div(
        [html.H3(title, className="nma-help-section-title"), *body],
        className="nma-help-section",
    )


transitivity_info = html.P(
    "Transitivity requires that the distribution of potential effect modifiers is similar "
    "across the different comparisons. Choose an effect modifier to compare its distribution "
    "across comparisons with box plots, or switch to scatter plots. "
    "Network graph: click a comparison (edge) to highlight it in the plot (in red-orange); hold Shift to "
    "highlight several. Hover over a box to see the statistics and the studies of that comparison."
)

pairwise_forest_info = html.P(
    "Click an edge (a comparison) in the network graph to display the forest plot of the "
    "studies that compare these two interventions directly, together with the summary "
    "estimate of the pairwise meta-analysis. To look at part of the plot more closely, drag across it "
    "with the mouse (left to right) to zoom in; double-click the plot to go back to the full view."
)


def _network():
    return "Network graph", [__section("Network graph", graph_info)]


def _upper(selected):
    if selected == 1:
        return "Forest plots of network estimates", [
            __section("One outcome", forest_info),
            __section("Two outcomes", forest_info2),
        ]
    if selected == 2:
        return "League tables", [
            __section("League table", league_info),
            __section("Risk of bias colouring", rob_info),
            __section("CINeMA rating colouring", cinema_info),
        ]
    if selected == 3:
        return "Ranking plots", [__section("Ranking plots", rank_info)]
    if selected == 4:
        return "Consistency evaluation", [__section("Consistency evaluation", incons_info)]
    return "Data", [__section("Network over time", year_info)]


rankogram_info = html.Div([
    html.P("A rankogram shows, for each intervention, the probability of being ranked first, second, and so on "
           "for the outcome chosen in the box above (rank 1 = best, taking into account whether the outcome is "
           "beneficial or harmful). The darker bar is the most likely rank."),
    html.P("The probabilities come from resampling the network meta-analysis results (1000 samples, "
           "netmeta::rankogram). SUCRA, shown above each plot, summarises them in one number between 0 and 1 "
           "(1 = certain to be the best) and is close to the P-score. The plots are ordered by SUCRA."),
    html.P("Click interventions in the network graph to show only those. Rank probabilities should be read with "
           "the effect estimates and their uncertainty, not on their own."),
])


def _lower(selected):
    if selected == 1:
        return "Forest plots for direct estimates", [
            __section("Pairwise forest plot", pairwise_forest_info),
        ]
    if selected == 2:
        return "League table for two outcomes", [
            __section("League table for two outcomes", league2_info),
            __section("Risk of bias colouring", rob_info),
            __section("CINeMA rating colouring", cinema_info),
        ]
    if selected == 3:
        return "Rankograms", [__section("Rankograms", rankogram_info)]
    if selected == 4:
        return "Funnel plots", [
            __section("Comparison-adjusted funnel plot", funnel_info),
            __section("Standard funnel plot", funnel_info2),
        ]
    return "Transitivity assessment", [
        __section("Transitivity assessment", transitivity_info),
        __section("Scatter plots", scatter_info),
    ]


def panel_info_content(panel, selected):
    """(title, children) for the info window of a Results box."""
    if panel == "network":
        return _network()
    if panel == "lower":
        return _lower(selected)
    return _upper(selected)


def panel_info_button(panel):
    """The "i" button placed in the top-right corner of a Results box."""
    return html.Button(
        "i",
        id={"type": "panel-info-button", "index": panel},
        n_clicks=0,
        className="nma-help-button nma-panel-info",
        title="About this box",
    )


# One shared window; its title and text are filled by a callback in pages/results.py
panel_info_modal = dbc.Modal(
    [
        dbc.ModalHeader(
            html.Div(
                [
                    html.Span("Help", className="ui-eyebrow"),
                    html.H2("", id="panel-info-title", className="nma-modal-title"),
                ]
            )
        ),
        dbc.ModalBody(id="panel-info-body"),
        dbc.ModalFooter(
            html.Button("Close", id="panel-info-close", n_clicks=0, className="ui-button")
        ),
    ],
    id="panel-info-modal",
    is_open=False,
    scrollable=True,
    centered=True,
    modal_class_name="nma-modal nma-help-modal",
)

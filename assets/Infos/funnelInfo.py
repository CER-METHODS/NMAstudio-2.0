from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

funnel_info = html.P(
    "Network graph: click an intervention (node) to show the comparisons with that intervention. "
    "Comparison-adjusted funnel plots where each point correspond to the difference "
    "between the study effects and the corresponding direct summary effect. When the "
    "points are symmetrically positioned around zero, there is no indication of small-study "
    "effects in the network as a whole. Comparisons with one study only have been removed "
    "from the graph as they will always appear on the zero line. Click the color points "
    "in the legend to remove or put back in the graph interventions",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

# the intervention clicked is the comparator of every comparison shown ("other vs clicked")
funnel_info = html.Div([
    funnel_info,
    html.P(
        [html.B("Choosing the reference intervention: "),
         "the intervention you click is the comparator of all comparisons in the plot. Choose it so that the "
         "comparisons have a meaningful direction, the one in which small-study effects would be expected to "
         "act, for example active interventions against an inactive one (placebo, no treatment), or newer "
         "interventions against an older one (standard care). With comparisons in different directions, an "
         "asymmetry can be hidden or created."],
        className="infoModal",
        style={"display": "inline-block", "text-align": "left", "font-size": "large"},
    ),
])

infoFunnel = __info_modal(
    "funnel", "Comparison-adjusted funnel plot", funnel_info
)


funnel_info2 = html.P(
    "Standard funnel plots display each study's effect estimate against a measure of its "
    "precision (such as sample size or standard error). In a typical funnel-shaped plot, "
    "smaller and less precise studies appear widely scattered at the bottom, while larger "
    "and more precise studies cluster toward the top with narrower spread. If the plot shows "
    "asymmetry or missing points at the bottom, it may indicate publication bias, where "
    "studies with non-significant or unfavorable results are less likely to be published. "
    "Users can select a comparison that includes at least five studies in the network graph "
    "to generate the plot, and at least ten studies are required to assess potential asymmetry.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoFunnel2 = __info_modal("funnel2", "Standard funnel plot", funnel_info2)

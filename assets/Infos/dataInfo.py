from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

expand_info = html.P(
    "Click this button to expand or reduce the corresponding window. This button is available for all outputs and the network graph.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoExpand = __info_modal("expand", "Expand window", expand_info)

year_info = html.P(
    "Use the slider to see the evolution of the network over time. The data table will be filtered accordingly. "
    "Network graph: click an intervention (node) to see only the studies that include it, or a comparison (edge) "
    "to see only its studies; hold Shift to select several, and click the white space of the graph to see all studies again.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoYear = __info_modal("year", "Network over time", year_info)

scatter_info = html.P(
    "Each point is a study, shown under the comparison it makes and at its value of the effect modifier. The size "
    "of a point is proportional to the inverse variance of the study's effect estimate (1/SE\u00b2) for the "
    "outcome shown, so more precise studies have larger points; hover over a point to see the study and its "
    "weight. If the standard errors are not available, all points have the same size.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoscatter = __info_modal("scatter", "Effect modifier plots", scatter_info)

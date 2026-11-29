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
    "Please include a 'sample_size' column in your dataset to make the scatter point sizes proportional to sample size. Otherwise, all points will have the same size.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoscatter = __info_modal("scatter", "Effect modifier plots", scatter_info)

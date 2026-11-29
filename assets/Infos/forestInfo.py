from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

forest_info = html.P(
    "Network graph: click an intervention (node) to use it as the reference: the plot shows every other "
    "intervention compared with it. "
    "Switch on or off the display of the prediction intervals on top of the confidence intervals. Prediction intervals show the interval within which the effect of a future study is expected to lie and serve as a way to evaluate the impact of heterogeneity (tau-square) in the results. "
    "To look at part of the plot more closely, drag across it with the mouse (left to right) to zoom in; "
    "double-click the plot to go back to the full view.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoForest = __info_modal("forest", "Forest plot", forest_info)


forest_info2 = html.P(
    "Summary estimates and confidence intervals for two outcomes simultaneously, versus the intervention clicked "
    "(node) in the network graph, used as the reference. Click the points in the legends to remove or put back in the graph corresponding interventions. "
    "Drag a box over part of the plot to zoom in; double-click the plot to go back to the full view.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoForest2 = __info_modal("forest2", "Forest plot for two outcomes", forest_info2)

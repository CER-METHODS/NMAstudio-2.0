from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

incons_info = html.P(
    "Network graph: click comparisons (edges, hold Shift for several) to show only those comparisons in "
    "the table of direct and indirect evidence; click the white space of the graph to see all again. Comparisons in "
    "red are those with statistically significant inconsistency (p-value≤0.05) and "
    "those in yellow are those with 0.05<p-value≤0.10 (the whole row is coloured).",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoIncons = __info_modal("incons", "Consistency evaluation", incons_info)

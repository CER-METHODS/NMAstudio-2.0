from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

league_info = html.P(
    "The lower triangle shows all the network estimates "
    "for the selected outcome and the upper triangles shows the direct estimates. "
    "Each cell includes the relative effect along with the respective confidence "
    "interval of the intervention in the column versus the intervention in the row. "
    "Empty cells correspond to comparisons without direct evidence. "
    "Network graph: click interventions (nodes, hold Shift for several) to show only those interventions in "
    "the table, in the order you click them; click the white space of the graph to see all again.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoLeague1 = __info_modal("league1", "League table", league_info, "left")

rob_info = html.P(
    "By default, the colors in the cells represent the average risk of bias of the "
    "studies in each direct comparison. Use this button to switch to colors representing "
    "the CINeMA evaluations for all comparisons. This requires that the CINeMA report "
    "has already been uploaded",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoRoB = __info_modal("RoB", "Risk of bias colouring", rob_info)

cinema_info = html.P(
    "This requires that the CINeMA evaluation has been already performed for the "
    "selected outcome. If not, please visit https://cinema.med.auth.gr/. The final "
    "CINeMA report including the columns 'Comparison', 'Confidence rating', and "
    "'Reasons for downgrading', can be uploaded. Then the ratings of all comparisons "
    "appear optionally in the league table as different colors",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoCinema = __info_modal("cinema", "CINeMA rating colouring", cinema_info)

league2_info = html.P(
    "The lower triangle corresponds to the network estimates for the first outcome "
    "and the upper triangle to the network estimates for the second outcome. At first these are "
    "the two outcomes chosen in the Setup page (main league table); choose the outcomes of the lower and the upper triangle above the table "
    "to make it for any other two outcomes (the table is then computed again, which takes a few "
    "seconds). Select the interventions in the network diagram in the desired order to re-order or "
    "reduce the interventions in the diagonal of the table.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoLeague2 = __info_modal("league2", "League table for two outcomes", league2_info, "left")

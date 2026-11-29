from dash import html
import dash_bootstrap_components as dbc
from assets.Infos.info import __info_modal

rank_info = html.P(
    "P-scores for two selected outcomes simultaneously. Interventions lying in the upper-right corner are those that are ranked high for both outcomes. The different colors represent different clusters of interventions with similar performance based on the p-score values. The ranking always uses the whole network: it does not change with selections "
    "in the network graph.",
    className="infoModal",
    style={"display": "inline-block", "text-align": "left", "font-size": "large"},
)

infoRank = __info_modal("rank", "Ranking plots", rank_info)

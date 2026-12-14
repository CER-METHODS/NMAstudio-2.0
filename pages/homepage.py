"""Home page (/): welcome title, the procedure, what results you get, NMA-KIT, and how to get started.
Team, funding and citation are on the About page (pages/about.py).
Styles: assets/home.css (the animated title colours are in assets/style.css)."""

import dash
from dash import html, dcc, Input, Output, callback
from dash_extensions import Download
from dash_extensions.snippets import send_file

dash.register_page(__name__, path="/", redirect_from=["/home"])

MAIN_PIC = "/assets/logos/mainpage.png"
TUTORIAL_URL = "https://youtu.be/CGj729iqBOQ"

# what NMAstudio produces (animated icons in assets/logos)
RESULTS = [
    ("/assets/logos/network.gif", "Network plots of interventions"),
    ("/assets/logos/boxplot.gif", "Boxplots for transitivity assessment"),
    ("/assets/logos/forest.gif", "Forest plots for direct and network estimates"),
    ("/assets/logos/table.gif", "League tables of relative effects"),
    ("/assets/logos/rank.gif", "Relative rankings of interventions"),
    ("/assets/logos/consist.gif", "Global & local consistency assessment"),
    ("/assets/logos/funel.gif", "Funnel plots for small-study effects"),
]

# the two NMA-KIT reports (circle icons in the style of the procedure picture)
KIT_REPORTS = [
    ("/assets/logos/kit_report.svg", "Detailed report", "home-kit-name-report",
     "In-depth exploration of the treatment effects, the underlying data, the assumptions "
     "and the confidence in the evidence"),
    ("/assets/logos/kit_summary.svg", "KIT summary", "home-kit-name-summary",
     "Concise, clinically focused results for all outcomes at a glance"),
]


def _heading(text):
    return html.H3(text, className="home-heading")


layout = html.Div(
    [
        # ---------- animated title ----------
        html.H2(
            [
                html.Span("Welcome ", className="title-word title-word-1"),
                html.Span("to ", className="title-word title-word-2"),
                html.Span("NMA", className="title-word title-word-3"),
                html.Span("studio 2.1", className="title-word title-word-4"),
            ],
            className="home-title",
        ),
        html.P(
            "An interactive web application to perform network meta-analysis, visualise its results "
            "and communicate the findings",
            className="home-tagline",
        ),
        # ---------- procedure ----------
        html.Img(src=MAIN_PIC, alt="Procedure: upload your dataset, select effect modifiers, run the analysis, "
                                   "get your results", className="home-main-pic"),
        # ---------- results ----------
        _heading("What results can you get from NMAstudio?"),
        html.Div(
            [
                html.Div([html.Img(alt="", className="home-result-icon", **{"data-src": icon}),
                          html.Span(label, className="home-result-label")], className="home-result")
                for icon, label in RESULTS
            ],
            className="home-results",
        ),
        # ---------- NMA-KIT ----------
        _heading("…and communicate your findings with NMA-KIT"),
        html.P(
            "NMA-KIT (NMA Knowledge Interactive Translation) is integrated in NMAstudio 2.0, for a seamless "
            "workflow from the analysis to the communication of the results, for example to inform clinical "
            "guidelines, health policy and decision-making. Choose between two reports:",
            className="home-text",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Img(alt="", className="home-kit-icon", **{"data-src": icon}),
                        html.Div(name, className="home-kit-name " + name_class),
                        html.Div(text, className="home-kit-text"),
                    ],
                    className="home-kit",
                )
                for icon, name, name_class, text in KIT_REPORTS
            ],
            className="home-kits",
        ),
        html.P(
            "Interactive filtering through the network graph · customisable forest plots and graphs · "
            "absolute effects from a risk you specify · study-level information · projects you can save and share",
            className="home-kit-features",
        ),
        # ---------- before uploading ----------
        _heading("Before uploading your data, you can:"),
        html.Div(
            [
                html.Div([
                    html.Button("Download a demonstration dataset", id="demodata", n_clicks=0,
                                className="ui-button ui-button-secondary"),
                    Download(id="download-demodata"),
                ]),
                html.Span("and", className="home-and"),
                html.Div([
                    html.Button("See an explanation of the included variables", id="data_explain", n_clicks=0,
                                className="ui-button ui-button-secondary"),
                    Download(id="download-data-explain"),
                ]),
            ],
            className="home-actions",
        ),
        html.A("Click here to watch a tutorial video", href=TUTORIAL_URL, target="_blank",
               className="home-tutorial"),
        html.Span("More tutorials coming soon...", className="home-muted"),
        # ---------- start ----------
        _heading("Now you are ready to:"),
        dcc.Link("Start", href="/setup", id="upload_homepage", className="ui-button home-start"),
        # ---------- questions ----------
        _heading("Any questions?"),
        html.P([
            "Please get in touch at ",
            html.A("anna.chaimani@medisin.uio.no", href="mailto:anna.chaimani@medisin.uio.no",
                   className="home-link"),
        ], className="home-contact"),
        # ---------- institutions ----------
        html.Div(
            [
                html.Img(alt="University of Oslo", className="home-inst-logo", **{"data-src": "/assets/logos/oslo_logo.png"}),
                html.Img(alt="Université Paris Cité", className="home-inst-logo", **{"data-src": "/assets/logos/universite2.jpeg"}),
                html.Img(alt="Inserm", className="home-inst-logo", **{"data-src": "/assets/logos/inserm_logo.png"}),
            ],
            className="home-institutions",
        ),
        # ---------- footer ----------
        html.Footer(
            [
                html.Span("Copyright © 2025. All rights reserved."),
                html.Span(["Team, funding and how to cite: see ", dcc.Link("About", href="/about", className="home-link")]),
            ],
            className="home-footer",
        ),
    ],
    className="nma-modern nma-home",
)


### download demo data ####
@callback(
    Output("download-demodata", "data"),
    Input("demodata", "n_clicks"),
    prevent_initial_call=True,
)
def func(n_clicks):
    return send_file("db/psoriasis_long_complete.csv")


@callback(
    Output("download-data-explain", "data"),
    Input("data_explain", "n_clicks"),
    prevent_initial_call=True,
)
def func_explain(n_clicks):
    return send_file("Documentation/variables_explain.pdf")

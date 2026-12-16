"""Home page (/): welcome title, the procedure, what results you get, NMA-KIT, and how to get started.
Team, funding and citation are on the About page (pages/about.py).
Styles: assets/home.css (the animated title colours are in assets/style.css)."""

import dash
from dash import html, dcc
from tools.tutorial_videos import tutorial_button, tutorial_modal, register_tutorial

dash.register_page(__name__, path="/", redirect_from=["/home"])

MAIN_PIC = "/assets/logos/mainpage.png"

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
        # ---------- tutorial videos (tools/tutorial_videos.py) ----------
        html.Div(
            [
                html.Span("Tutorial videos:", className="home-tutorials-label"),
                tutorial_button("home", "import", ["\u25B6 ", "Importing your data (5 min)"],
                                className="home-tutorial"),
                tutorial_modal("home", "import"),
                tutorial_button("home", "analysis", ["\u25B6 ", "Setting up the analysis (4 min)"],
                                className="home-tutorial"),
                tutorial_modal("home", "analysis"),
                tutorial_button("home", "results", ["\u25B6 ", "Exploring the results (7 min)"],
                                className="home-tutorial"),
                tutorial_modal("home", "results"),
                tutorial_button("home", "cinema", ["\u25B6 ", "Evaluating the confidence with CINeMA (5 min)"],
                                className="home-tutorial"),
                tutorial_modal("home", "cinema"),
                tutorial_button("home", "kit", ["\u25B6 ", "Building the NMA-KIT (7 min)"],
                                className="home-tutorial"),
                tutorial_modal("home", "kit"),
            ],
            className="home-tutorials",
        ),
        # ---------- start ----------
        _heading("Now you are ready to:"),
        dcc.Link("Start", href="/setup", id="upload_homepage", className="ui-button home-start"),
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


register_tutorial("home", "import")
register_tutorial("home", "analysis")
register_tutorial("home", "results")
register_tutorial("home", "cinema")
register_tutorial("home", "kit")

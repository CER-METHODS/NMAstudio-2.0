"""About page (/about): how to cite, and the teams and funding of NMAstudio and NMA-KIT (latest first).
Styles: assets/about.css (shared pieces from assets/theme.css)."""

import dash
from dash import html

dash.register_page(__name__, path="/about", name="About")


def _people(names):
    """Names on one line, separated by commas (wrapping when long)."""
    return html.P(", ".join(names), className="about-people")


def _row(label, body):
    """One row of a card: the label on the left, the content on the right."""
    return html.Div([html.Div(label, className="about-label"), html.Div(body, className="about-value")],
                    className="about-row")


def _card(eyebrow, title, rows, extra_class="", logo=None):
    """logo: optional (src, alt), shown on the right of the card title."""
    head = [html.Span(eyebrow, className="ui-eyebrow"), html.H3(title, className="about-card-title")]
    if logo:
        head.append(html.Img(src=logo[0], alt=logo[1], className="about-card-logo"))
    return html.Div(
        [
            html.Div(head, className="about-card-head"),
            html.Div([_row(label, body) for label, body in rows], className="about-rows"),
        ],
        className=("ui-card about-card " + extra_class).strip(),
    )


def _reference(authors, title, journal, details, url, doi):
    return html.P(
        [
            authors + ". ",
            html.A(title + ".", href=url, target="_blank", className="about-ref-title"),
            " ",
            html.Em(journal),
            f". {details}. ",
            html.A(f"doi:{doi}", href=f"https://doi.org/{doi}", target="_blank", className="about-link"),
        ],
        className="about-ref",
    )


# collaborators of NMA-KIT: names and order as in the author list of the NMA-KIT article
# (Yu T, ... Chaimani A; the core team is listed separately)
NMA_KIT_COLLABORATORS = [
    "Tianjing Li",
    "Ian Jude Saldanha",
    "Georgia Salanti",
    "Toshi A. Furukawa",
    "Adriani Nikolakopoulou",
    "Theodoros Papakonstantinou",
    "Sally Yaacoub",
    "Haliton Alves de Oliveira Junior",
    "Guido Schwarzer",
    "Amalia Karahalios",
    "Michael McCaul",
    "Nicky J. Welton",
    "Isabelle Boutron",
]


EU_FLAG = ("/assets/logos/funder_eu.png", "European Union flag")


def _funding(logos, text):
    """A funding line with the funder's logo(s) (assets/logos/funder_*): a list of (src, alt)."""
    return html.Div([html.Div([html.Img(src=src, alt=alt, className="about-funder-logo") for src, alt in logos],
                              className="about-funder-logos"),
                     html.Div(text, className="about-text")], className="about-funding")


ANR_TEXT = "French National Research Agency – project OptiCER (ANR-22-CE36-0013)"
ANR = _funding([("/assets/logos/funder_anr.jpg", "ANR logo")], ANR_TEXT)

CITE_NMASTUDIO = _reference(
    "Yu T, Metelli S, Papakonstantinou T, Chaimani A",
    "NMAstudio 2.0: An interactive tool for network meta-analysis to enhance understanding, interpretation, "
    "and communication of the findings",
    "Research Synthesis Methods", "2026;17(4):836–849",
    "https://www.cambridge.org/core/journals/research-synthesis-methods/article/nmastudio-20-an-interactive-"
    "tool-for-network-metaanalysis-to-enhance-understanding-interpretation-and-communication-of-the-findings/"
    "3DB23DBDF9356BF4330FF22C59CDF7F7",
    "10.1017/rsm.2026.10074",
)

CITE_NMA_KIT = _reference(
    "Yu T, Li T, Saldanha IJ, Salanti G, Furukawa TA, Nikolakopoulou A, Papakonstantinou T, Yaacoub S, "
    "Alves de Oliveira Junior H, Schwarzer G, Karahalios A, McCaul M, Welton NJ, Boutron I, Chaimani A",
    "NMA-KIT: An interactive knowledge translation tool for network meta-analysis to bridge evidence and practice",
    "Journal of Clinical Epidemiology", "2026:112594",
    "https://www.sciencedirect.com/science/article/pii/S0895435626004701",
    "10.1016/j.jclinepi.2026.112594",
)

layout = html.Div(
    [
        html.Div(
            html.Div(
                [
                    html.Span("About", className="ui-eyebrow"),
                    html.H2("About NMAstudio 2 and NMA-KIT", className="ui-heading"),
                    # software: in the title card, with the netmeta reference clearly labelled
                    html.P([
                        "NMAstudio 2 is written in Python, and linked to the R package ",
                        html.Em("netmeta"),
                        " for performing network meta-analysis. NMA-KIT is also written in Python and uses "
                        "confidence ratings from the CINeMA framework.",
                    ], className="ui-intro about-intro"),
                    html.P([
                        html.Span("netmeta: ", className="about-hero-ref-label"),
                        "Balduzzi S, Rücker G, Nikolakopoulou A, Papakonstantinou T, Salanti G, Efthimiou O, "
                        "Schwarzer G. netmeta: An R Package for Network Meta-Analysis Using Frequentist Methods. ",
                        html.Em("Journal of Statistical Software"), ". 2023;106(2):1–40. ",
                        html.A("doi:10.18637/jss.v106.i02", href="https://doi.org/10.18637/jss.v106.i02",
                               target="_blank", className="about-link"),
                    ], className="about-hero-ref"),
                    html.P([
                        html.Span("CINeMA: ", className="about-hero-ref-label"),
                        "Nikolakopoulou A, Higgins JPT, Papakonstantinou T, Chaimani A, Del Giovane C, Egger M, "
                        "Salanti G. CINeMA: An approach for assessing confidence in the results of a network "
                        "meta-analysis. ",
                        html.Em("PLoS Medicine"), ". 2020;17(4):e1003082. ",
                        html.A("doi:10.1371/journal.pmed.1003082", href="https://doi.org/10.1371/journal.pmed.1003082",
                               target="_blank", className="about-link"),
                    ], className="about-hero-ref"),
                    html.P([
                        html.Span("ROB-MEN: ", className="about-hero-ref-label"),
                        "Chiocchia V, Nikolakopoulou A, Higgins JPT, Page MJ, Papakonstantinou T, Cipriani A, "
                        "Furukawa TA, Siontis GCM, Egger M, Salanti G. ROB-MEN: a tool to assess risk of bias due to "
                        "missing evidence in network meta-analysis. ",
                        html.Em("BMC Medicine"), ". 2021;19:304. ",
                        html.A("doi:10.1186/s12916-021-02166-3", href="https://doi.org/10.1186/s12916-021-02166-3",
                               target="_blank", className="about-link"),
                    ], className="about-hero-ref"),
                ],
                className="ui-hero-text",
            ),
            className="ui-hero ui-hero-compact about-hero",
        ),
        _card("Citation", "How to cite", [
            ("NMAstudio 2", CITE_NMASTUDIO),
            ("NMA-KIT", CITE_NMA_KIT),
        ], "about-card-cite"),
        # data: where the demonstration data come from
        _card("Data", "Datasets", [
            ("Datasets", html.Div([
                html.P("Embedded and demonstration datasets taken from:", className="about-text"),
                html.P([
                    "Sbidian E, Chaimani A, Garcia-Doval I, Doney L, Dressler C, Hua C, et al. ",
                    html.Span("Systemic pharmacological treatments for chronic plaque psoriasis: a network "
                              "meta-analysis.", className="about-ref-title"),
                    " ", html.Em("Cochrane Database Syst Rev"), ". 2021 Apr 19;4:CD011535. ",
                    html.A("doi:10.1002/14651858.CD011535.pub4",
                           href="https://doi.org/10.1002/14651858.CD011535.pub4",
                           target="_blank", className="about-link"),
                ], className="about-ref"),
            ])),
        ], "about-card-software"),
        # teams and funding, the latest at the top
        _card("Current versions", "NMAstudio 2.1 & NMA-KIT 1.1 (in progress)", [
            ("Core team and development", _people(["Tianqi Yu", "Anna Chaimani"])),
            ("Funding", _funding([EU_FLAG, ("/assets/logos/funder_erc.jpg", "European Research Council logo")], [
                "European Research Council (ERC) – project KaLeIDO-CARE · DOI: ",
                html.A("https://doi.org/10.3030/101230885", href="https://doi.org/10.3030/101230885",
                       target="_blank", className="about-link"),
            ])),
        ], "about-card-current"),
        _card("Knowledge translation", "NMA-KIT", [
            ("Core team", _people(["Tianqi Yu", "Anna Chaimani"])),
            ("Development", _people(["Tianqi Yu"])),
            ("Collaborators", _people(NMA_KIT_COLLABORATORS)),
            ("Funding", ANR),
        ]),
        _card("Version 2.0", "NMAstudio 2.0", [
            ("Core team", _people(["Tianqi Yu", "Anna Chaimani"])),
            ("Development", _people(["Tianqi Yu", "Theodoros Papakonstantinou"])),
            ("Funding", ANR),
        ]),
        _card("Version 1", "NMAstudio", [
            ("Core team", _people(["Silvia Metelli", "Anna Chaimani"])),
            ("Development", _people(["Silvia Metelli"])),
            ("Funding", _funding([EU_FLAG, ("/assets/logos/funder_msca.png", "Marie Curie Actions logo")],
                                 "EU H2020 research and innovation programme – Marie Skłodowska-Curie grant 101031840")),
        ]),
        # institutions
        html.Div(
            [
                html.Img(src="/assets/logos/oslo_logo.png", alt="University of Oslo", className="about-inst-logo"),
                html.Img(src="/assets/logos/universite2.jpeg", alt="Université Paris Cité", className="about-inst-logo"),
                html.Img(src="/assets/logos/inserm_logo.png", alt="Inserm", className="about-inst-logo"),
                # hosting
                html.P([
                    "NMAstudio 2 is powered by ",
                    html.A("NREC", href="https://www.nrec.no/", target="_blank", className="about-link"),
                    " – Norwegian Research and Education Cloud",
                ], className="about-hosting"),
            ],
            className="ui-card about-institutions",
        ),
    ],
    className="nma-modern nma-about",
)

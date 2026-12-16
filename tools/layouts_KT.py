from tools.ui_components import two_way  # two-option choices

import dash_bootstrap_components as dbc, dash_html_components as html
from tools.navbar import Navbar
from dash_extensions import Download
from dash import dcc
import dash_daq as daq
import dash_cytoscape as cyto
from tools.functions_skt_others import get_skt_elements, skt_stylesheet
from tools.functions_chatbot import render_chatbot
from tools.r_code import r_code_modal  # "See R code" window
from tools.tutorial_videos import tutorial_button, tutorial_modal
from assets.Tabs.saveload_modal_button import saveload_modal  # Save / Load project (title box)
from tools.kt_table_standard import treat_compare_grid, modal_compare_grid, modal_fullname_grid
from tools.kt_table_advance import grid
from assets.dropdowns_values import *
from tools.functions_ranking_plots import __ranking_plot_skt


from dash import html
import dash_bootstrap_components as dbc
from tools.ui_components import graph_config, panel_action, zoom_buttons, graph_download_button
from tools.kt_info import kt_info_button, kt_info_modal

# ---------- Frequently Asked Questions (floating window of the NMA-KIT page) ----------
# Sections of questions and answers; the open / close callbacks in pages/knowledge_translation.py use
# FAQ_N_SECTIONS and FAQ_N_QUESTIONS, so questions can be added or removed here only.
FAQ_SECTIONS = [
    ("General", [
        ("What is NMA-KIT?",
         "NMA-KIT is an interactive knowledge translation tool. It presents the results of a network meta-analysis "
         "run in NMAstudio so that they can be explored, understood and communicated, from a short summary to the "
         "full details."),
        ("Who is it for?",
         "Clinicians, guideline developers, policymakers, researchers, students and anyone who needs to read or "
         "explain the results of a network meta-analysis."),
    ]),
    ("About network meta-analysis", [
        ("What is a network meta-analysis?",
         "A network meta-analysis compares several interventions at the same time by combining direct evidence "
         "(studies comparing two interventions head to head) and indirect evidence (comparisons through common "
         "comparators, e.g. A vs B estimated from A vs C and B vs C studies)."),
        ("Do I need to be an expert in network meta-analysis?",
         "No. The KIT summary presents the key results in a simple format and every part has an \u201ci\u201d button "
         "that explains it. The Detailed report gives the full results and is best read with some experience, or "
         "with a methodologist. NMA-KIT supports, but does not replace, an understanding of the methods."),
    ]),
    ("The two reports", [
        ("What is the KIT summary?",
         "A one-page overview: the network graph, the ranking of the interventions (P-scores), and a table with the "
         "effect of every comparison and its confidence rating (CINeMA) for each outcome. Click an effect to see "
         "its absolute difference (as bars or dots), the studies behind it and more."),
        ("What is the Detailed report?",
         "The full results for one outcome at a time: for each comparator, the mixed (network), direct and "
         "indirect estimates with forest plots, absolute differences at a risk you can set, the consistency p-value, "
         "the confidence rating and its CINeMA domains, and space for your comments."),
        ("Which report should I start with?",
         "Review the results and the underlying data first through the Detailed report, ideally with a "
         "methodologist, so that the limitations are understood. The KIT summary alone is not sufficient for a "
         "reliable interpretation."),
    ]),
    ("Using NMA-KIT", [
        ("How do I use NMA-KIT for my own project?",
         "In NMAstudio, import your dataset on the Setup page and click \u201cSubmit and setup analysis\u201d, then "
         "\u201cRun default analysis\u201d and \u201cGo to the results\u201d. NMA-KIT then shows the results "
         "automatically. Upload the CINeMA reports on the CINeMA page to add the confidence ratings."),
        ("Can I focus on some interventions or comparisons?",
         "Yes. Click an intervention in the network graph to see all its comparisons, or a comparison (edge) to see "
         "only that one; hold Shift to select several. Click the white space of the graph to see all again."),
        ("Can I show the full names of the interventions?",
         "Yes. Upload a CSV file with the abbreviations and the full names (\u201cUpload the full intervention "
         "names\u201d in the network graph box); the tables then show the full names, with a legend."),
        ("What is the difference between relative effects and absolute differences?",
         "Relative effects (e.g. risk ratio or odds ratio) compare the interventions on a ratio scale. Absolute "
         "differences show how many more or fewer people per 1000 have the outcome with one intervention than with "
         "the other, at a given risk with the comparator (by default its mean risk in the data). Switch between "
         "them above the KIT summary table."),
        ("What do the colours of the confidence ratings mean?",
         "They are the CINeMA confidence ratings of each result: high, moderate, low or very low. Hover over a "
         "rating to see its CINeMA domains, or click \u201c+\u201d in the column title to show the six domains as "
         "columns."),
        ("Can I see the studies behind the results?",
         "Yes. Click an effect in the KIT summary to see the studies comparing the two interventions directly, or "
         "\u201cSee all studies\u201d in the PICOS box for every study with its effects, risk of bias and effect "
         "modifiers. Both tables can be downloaded."),
    ]),
    ("Help", [
        ("Where can I find help?",
         "Every box, table and column has an \u201ci\u201d button that explains it, and marks in the tables show "
         "which cells can be clicked or hovered for more. This FAQ window can stay open while you use the page."),
        ("What is Dr.Bot?",
         "An AI assistant you can ask general questions, e.g. about an intervention. Its answers are generated by "
         "an AI model and can be wrong: check them against reliable sources, and do not enter personal or "
         "confidential information."),
    ]),
    ("Saving, sharing and downloading", [
        ("Where are my data kept and how can I share a project?",
         "Your project is kept in your browser on this computer. Use \u201cSave/Load Project\u201d to save it as a "
         "file, which you or others can load later to see the same results. The file includes the CINeMA "
         "reports, the PICOS text, the intervention names and descriptions, and the comments and risks typed "
         "in the Detailed report."),
        ("What can I download?",
         "Each report as a PDF (\u201cDownload PDF\u201d, with all comparisons), every graph (\u201cDownload\u201d "
         "in its box), the study tables as Excel files, and the exact R code of the analysis (\u201cSee R "
         "code\u201d)."),
    ]),
    ("Limitations and future plans", [
        ("What are the current limitations?",
         "NMA-KIT supports network meta-analyses run in NMAstudio (frequentist, random effects) of binary and "
         "continuous outcomes, and of time-to-event outcomes given as log hazard ratios (inverse-variance data). "
         "Confidence ratings need CINeMA reports, absolute differences start from the comparator's risk in the "
         "data only when the data have event counts, and inconsistency can only be assessed when the network has "
         "closed loops."),
        ("Will NMA-KIT be updated?",
         "Yes. New features and improvements are added regularly, based on user feedback."),
    ]),
]


def _faq_layout(sections):
    """The FAQ as collapsible sections and questions (ids faq_sub<i> / faq_block<i>, faq_ques<k> / faq_ans<k>)."""
    children, k = [], 0
    for i, (title, questions) in enumerate(sections, start=1):
        items = []
        for question, answer in questions:
            k += 1
            items += [
                dbc.Button(question, id=f"faq_ques{k}", className="faq_ques", n_clicks=0),
                dbc.Collapse(dbc.Card(dbc.CardBody(answer)), id=f"faq_ans{k}", is_open=False, className="faq_ans"),
            ]
        children += [
            dbc.Button(title, id=f"faq_sub{i}", className="faq_subtitle", n_clicks=0),
            dbc.Collapse(html.Div(items), id=f"faq_block{i}", is_open=False),
        ]
    return html.Div(children)


FAQ_N_SECTIONS = len(FAQ_SECTIONS)
FAQ_N_QUESTIONS = sum(len(q) for _, q in FAQ_SECTIONS)
FAQ_total = _faq_layout(FAQ_SECTIONS)



def Sktpage():
    return html.Div([
                     switch_table(),
                     kt_info_modal,  # info window of all "i" buttons on this page
                     dcc.Store(id="kt_header_info", data=None),
                     dcc.Store(id="kt_modifier_names", data={}, storage_type="local"),  # own names of the effect modifiers       # "i" in a table column title (key + time)
                     dcc.Store(id="kt_fullname_error", data=None),     # message when a full-names file cannot be read
                     dcc.Store(id="kt_fullnames_applied", data=None),  # set when the tables got the full names
                     html.Button(
                                [
                                    html.Img(src="/assets/icons/question-talk.png", className="icon-faq"),
                                    html.Span("Frequently Asked Questions", className="text-faq"),
                                ],
                                className="button-faq", id='faq_button'
                            ),
                        dbc.Toast(
                                    [
                                        dbc.Row(
                                            [
                                                html.P("Frequently Asked Questions", id = 'faq_head'),
                                                html.Img(src="/assets/icons/cancel.png", id ='close_faq')
                                                ], className='faq-header'),
                                        html.Div(FAQ_total, className="faq-scroll")],
                                    id="faq_toast",
                                    # header="Frequently Asked Questions",
                                    is_open=False,
                                    dismissable=True,
                                    # top: 66 positions the toast below the navbar
                                    className='toast-faq'
                                ),
                     html.Div([skt_nonexpert(), skt_layout()], id='skt_sub_content')
                     ], id='skt_page_content')


KT_DEFAULT_SIZE_SCALE = 0.8  # NMA-KIT graphs sit in smaller frames than on Results


def kt_network_tools(prefix, graph_options, extra=None):
    """Toolbar above an NMA-KIT network graph: the same controls as the Results network box
    (Graph Options, Download, Reset graph, Font size, Search, tip). prefix "kt" = KIT summary graph,
    "kt2" = Detailed report graph. Styles: .network-* / .results-network-hint in assets/results.css."""
    return html.Div(
        [
            html.Div(
                [
                    html.Div([graph_options] + (list(extra) if isinstance(extra, (list, tuple)) else [extra])
                             if extra is not None else graph_options,
                             className="network-toolbar-group"),
                    html.Div(
                        [
                            panel_action("/assets/icons/download.png", "Download", f"{prefix}-network-download"),
                            dbc.Tooltip("Download the network graph (PNG)", placement="top",
                                        target=f"{prefix}-network-download"),
                            zoom_buttons({"kt": "#cytoscape_skt2", "kt2": "#cytoscape_skt",
                                          "cin": "#cytoscape_cinema"}.get(prefix, "#cytoscape_skt")),
                            html.Button(
                                [html.Span("↺", className="network-reset-icon"), "Reset graph"],
                                id=f"{prefix}-network-reset",
                                n_clicks=0,
                                className="ui-button-secondary network-reset-button",
                                title="Back to the default network graph",
                            ),
                        ],
                        className="network-toolbar-icons",
                    ),
                ],
                className="network-toolbar",
            ),
            html.Div(
                [
                    html.Label(
                        [html.Span("Font size", className="network-field-label"),
                         dcc.Input(id=f"{prefix}_label_size_input", type="text", placeholder="e.g. 30px",
                                   className="network-field-input")],
                        className="network-field",
                    ),
                    html.Label(
                        [html.Span("Node & edge size", className="network-field-label"),
                         # overall scale of nodes and edges; NMA-KIT starts smaller (smaller frame than Results)
                         dcc.Dropdown(id=f"{prefix}_size_scale", options=[{"label": f"{p}%", "value": p / 100} for p in (50, 60, 70, 80, 90, 100, 125, 150, 200)],
                                      value=KT_DEFAULT_SIZE_SCALE, clearable=False, searchable=False,
                                      className="ui-dropdown network-scale-select")],
                        className="network-field",
                    ),
                    html.Label(
                        [html.Span("Search an intervention", className="network-field-label"),
                         dcc.Input(id=f"{prefix}_treat_name_input", type="text", placeholder="e.g. PBO",
                                   className="network-field-input")],
                        className="network-field",
                    ),
                ],
                className="network-toolbar-fields",
            ),
            html.P(
                [
                    html.Span("Tip", className="results-network-hint-tag"),
                    "Hold ", html.Kbd("Shift"),
                    " and click to select multiple network nodes/edges, and click anywhere in the white "
                    "space of the graph frame to deselect all nodes/edges",
                ],
                className="results-network-hint",
            ),
        ],
        className="kt-network-tools",
    )


def kt_class_legend(prefix):
    """Legend of the class colours ("Grouping by class"), filled by a callback."""
    return html.Div(id=f"{prefix}-class-legend", className="results-class-legend", style={"display": "none"})


def kt_not_analysed_note(prefix):
    """The message when a treatment or comparison of the network graph that the analysis did not use is selected
    (greyed in the graph; callback kt_not_analysed in pages/knowledge_translation.py)."""
    return html.Div(id=f"{prefix}-not-analysed-note", className="results-prompt", style={"display": "none"})


def kt_fullname_upload(prefix, info=None):
    """"Upload the full intervention names" (CSV: abbreviation, fullname), then the uploaded file name
    in green with a Download button, as for the description of the interventions.
    Callbacks: kt_upload_fullnames / kt_show_fullname_file in pages/knowledge_translation.py."""
    return html.Div([
        html.Div([
            dcc.Upload(html.A('Upload the full intervention names', className='treat-instruct'),
                       id=f'{prefix}-fullname-upload', multiple=False, className='kt-file-upload'),
            info,  # optional "i" next to the button
        ], className='kt-file-upload-row'),
        html.Div([
            html.Span(id=f'{prefix}-fullname-filename', className='ui-filename kt-upload-filename'),
            html.Button('Download', id=f'{prefix}-fullname-download', n_clicks=0, className='kt-file-download',
                        style={'display': 'none'}, title='Download the uploaded full intervention names'),
            dcc.Download(id=f'{prefix}-fullname-download-file'),
        ], className='kt-upload-file-row'),
    ], className='kt-file-block')


def kt_names_legend(prefix):
    """Under a network graph: each abbreviation with its full name (once the full names are uploaded)."""
    return html.Div(id=f"{prefix}-names-legend", className="kt-names-legend", style={"display": "none"})


def kt_table_info(key, title, extra=None):
    """One "i" for a whole table (explains all its columns), above the table.
    extra: optional (key, label) of a second "i", e.g. for the nested tables."""
    children = [html.Span(title, className="kt-table-info-title"), kt_info_button(key, "table")]
    if extra:
        extra_key, extra_label = extra
        children += [html.Span(extra_label, className="kt-table-info-extra"), kt_info_button(extra_key, "table")]
    # how to spot cells that open more information (marks drawn by assets/kt.css)
    children.append(html.Span([
        html.Span([html.Span("↗", className="kt-mark kt-mark-click"),
                   html.Span(["Click", " a cell with this mark for more details"])], className="kt-legend-item"),
        html.Span([html.Span("i", className="kt-mark kt-mark-hover"),
                   html.Span(["Hover", " over a confidence rating to see its CINeMA domains"])],
                  className="kt-legend-item"),
    ], className="kt-legend"))
    return html.Div(children, className="kt-table-info")


def table_download_button(elem_id):
    """"Download" (same look as the graph Download buttons) for a table: Excel file of all its rows, the risk
    of bias coloured (callbacks in pages/knowledge_translation.py; file_id: its dcc.Download)."""
    return html.Button(
        html.Span([html.Img(src="/assets/icons/download.png", alt=""), html.Span("Download")],
                  className="panel-action-inner"),
        id=elem_id, n_clicks=0, className="panel-action", title="Download the table (Excel, with colours)",
    )


def model_all_studies():
    """"See all studies" (PICOS box of both reports): every study of the network with its comparison, the
    effect and risk of bias of each outcome, size and effect modifiers (filled in pages/knowledge_translation.py)."""
    from tools.kt_table_standard import all_studies_grid
    return dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle("All studies")),
            dbc.ModalBody([
                html.P("One row per study and comparison (a study with more than two arms has several rows), "
                       "with the effect and the risk of bias of every outcome. Effects are shown as in the data: "
                       "first intervention vs second. Use the column menus to filter or sort.",
                       className="kt-all-studies-note"),
                html.Div([table_download_button("kt_all_studies_download"), dcc.Download(id="kt_all_studies_file")],
                         className="kt-table-tools"),
                all_studies_grid,
            ]),
            dbc.ModalFooter(dbc.Button("Close", id="close_all_studies", className="ms-auto", n_clicks=0)),
        ],
        id="modal_all_studies", size="xl", is_open=False, scrollable=True,
        modal_class_name="nma-modal kt-window",
    )


def switch_table():
    """Page header: title card with the report switch, plus the two notes.
    Styles: assets/kt.css (page) and assets/theme.css (shared .ui-* pieces)."""
    return html.Div([
        # title card (same as the Results page): project title and protocol
        html.Div(
            [
                html.Div(
                    [
                        html.Span("NMA-KIT 1.1", className="ui-eyebrow"),
                        html.H2("Title not provided", id="kt_hero_title", className="ui-heading"),
                        html.P(
                            [
                                html.Span("Protocol: ", className="kt-protocol-label"),
                                # html.A so the link can be switched off (no href) when no protocol is given
                                html.A("Not provided", id="skt_protocol_link", target="_blank",
                                       className="kt-protocol-link"),
                            ],
                            className="ui-intro",
                        ),
                        # publication of the review (if published): added here, saved with the project
                        # (publication_link_STORAGE; kt_publication_* callbacks in pages/knowledge_translation.py)
                        html.P(
                            [
                                html.Span("Publication: ", className="kt-protocol-label"),
                                html.A("Not provided", id="skt_publication_link", target="_blank",
                                       className="kt-protocol-link"),
                                html.Button("Add link", id="kt_pub_edit", n_clicks=0, type="button",
                                            className="kt-pub-edit",
                                            title="Add the link or DOI of the published review"),
                                html.Span(
                                    [
                                        dcc.Input(id="kt_pub_input", type="text", debounce=False,
                                                  placeholder="Link or DOI of the publication",
                                                  className="kt-pub-input", n_submit=0),
                                        html.Button("Save", id="kt_pub_save", n_clicks=0, type="button",
                                                    className="kt-pub-save"),
                                        html.Button("Cancel", id="kt_pub_cancel", n_clicks=0, type="button",
                                                    className="kt-pub-cancel"),
                                        html.Span("", id="kt_pub_error", className="kt-pub-error"),
                                    ],
                                    id="kt_pub_editor", className="kt-pub-editor", style={"display": "none"},
                                ),
                            ],
                            className="ui-intro kt-publication",
                        ),
                    ],
                    className="ui-hero-text",
                ),
                # Save / Load project (assets/Tabs/saveload_modal_button.py), as on the Setup page
                # and the tutorial video (tools/tutorial_videos.py; registered in pages/knowledge_translation.py)
                html.Div([tutorial_button("kit", "kit"), saveload_modal], className="ui-hero-actions"),
            ],
            className="ui-hero ui-hero-compact kt-hero",
        ),
        tutorial_modal("kit", "kit"),
        # own card: report version + outcome
        html.Div(
            [
                html.Div(
                    [
                        html.Span("Choose the report to see", className="kt-control-title"),
                        html.Div(
                            [
                                two_way("toggle_grid_select", "Detailed report", "KIT summary", value=False, persistence=True),  # choice between two options
                            ],
                            className="kt-switch-row",
                        ),
                    ],
                    className="kt-control",
                ),
                html.Div(
                    [
                        # Detailed report: the outcome of the whole report (KIT summary: the outcome is chosen
                        # in its network graph box, as it only applies to the graph and the ranking)
                        # (shown / hidden by toggle_skt_version in pages/knowledge_translation.py)
                        html.Div([
                            html.Label("Outcome", className="kt-control-title"),
                            dcc.Dropdown(id="sktdropdown-out", options=[], clearable=False,
                                         searchable=False, placeholder="", value=0, persistence=True, persistence_type="local",
                                         className="ui-dropdown kt-outcome-select"),
                        ], id="kt_outcome_detailed", className="kt-outcome-field"),
                        # "See R code": the exact R code of the analysis, for both reports (tools/r_code.py)
                        html.Button("See R code", id="statsettings", className="sub-button kt-rcode-button",
                                    title="See the exact R code that was run for this analysis"),
                        # the report shown as a PDF (all comparisons, no info / tip boxes): assets/kt_pdf.js
                        html.Button("Download PDF", id="kt-pdf-button", className="sub-button kt-rcode-button kt-pdf-button",
                                    title="Save the report shown as a PDF: all comparisons, several pages"),
                        # (while the PDF is prepared a cover with a spinning icon and Stop: assets/kt_pdf.js)
                        r_code_modal(),
                    ],
                    className="kt-control",
                ),
            ],
            className="ui-card kt-controls",
        ),
        html.Div(
            [
                html.Span("i", className="ui-note-icon"),
                html.Span(
                    "This tool supports NMA practice but does not replace understanding of NMA methods, "
                    "assumptions, and limitations. Users should ensure appropriate analyses and critically "
                    "evaluate their results."
                ),
            ],
            className="ui-note kt-note",
        ),
        # CINeMA warning - shown when no CINeMA files are uploaded (style set by show_cinema_warning)
        html.Div(
            id="cinema_warning_div",
            children=html.Div(
                [
                    html.Span("i", className="ui-note-icon"),
                    html.Span([
                        "No CINeMA evaluation yet, so some features are not available. Go to the ",
                        dcc.Link("CINeMA", href="/cinema"),
                        " page to run the evaluation.",
                    ]),
                ],
                className="ui-note kt-note",
            ),
            style={"display": "none"},
        ),
        # no potential effect modifiers given in Setup (kt_effect_modifier_warning in pages/knowledge_translation.py)
        html.Div(id="kt_em_warning"),
        model_all_studies(),
    ], className="kt-header")


def skt_nonexpert():
    return html.Div([
            html.Div(id='skt_all',children=[
                                            html.Br(id='yoda_stand_start'),html.Br(),
                                            # Interpretation warning (Standard only): same note as the disclaimer at the top
                                            html.Div(
                                                [
                                                    html.Span("i", className="ui-note-icon"),
                                                    html.Span(
                                                        "The results shown in the KIT summary alone are not sufficient for reliable interpretation. "
                                                        "We recommend consulting a NMA methodologist and review the results and underlying data first "
                                                        "through the Detailed report to ensure that potential limitations are fully understood."
                                                    ),
                                                ],
                                                className="ui-note kt-note kt-summary-warning",
                                            ),
                                            # dcc.Markdown('Instruction: Hover your mouse over the table header to see how you can interact with it.',
                                            #     className="markdown_style_main",
                                            #     style={
                                            #         "font-size": '25px',
                                            #         'text-align': 'start',
                                            #         'font-family': 'math',
                                            #         "font-weight": 'bold',
                                            #         'color':'rgb(184 80 66)',
                                            #         'width': '90%'
                                            #            }),
                                            html.Div([# (project title: shown in the title card at the top of the page)

                                                      dbc.Row([dbc.Col([
                                                          dbc.Toast([dbc.Row([html.Span('PICOS', className='study_design'),
                                                                              html.Div([ 
                                                                                kt_info_button("picos", "infoicon-standard-picos"),],id="query-PICOS",),
                                                                                html.Span('✎ Click to type', className='kt-edit-hint'),
                                                                                html.Button('Save', id='save_picos',className='sub-button',
                                                                                                        style={'color': 'white',
                                                                                                                'background-color':'rgb(0 172 156)',
                                                                                                                'display': 'inline-block',
                                                                                                                'justify-self':'end',
                                                                                                                'border': 'unset',
                                                                                                                'padding': '4px'}),
                                                                                ], id='picos_row'),
                                                                     dcc.Textarea(placeholder ='Patients: (e.g. patients with psoriasis)\n'+
                                                                                'Primary outcome: (e.g. PASI90, SAE)\n'+
                                                                                'Study design: (e.g. randomized control trial)'
                                                                                ,className='skt_span1', 
                                                                                style={'width':'200%', 'height':'126px'},
                                                                                id='picos_textarea'
                                                                                ),
                                                                     # every study of the network in a table (window: model_all_studies)
                                                                     html.Button('See all studies', id='kt_all_studies_button',
                                                                                 className='sub-button kt-all-studies-button'),
                                                                            #   html.Span('Primary outcome: PASI90',className='skt_span1'), 
                                                                            #   html.Span('Study design: randomized control study', className='skt_span1'),
                                                                              ], className='tab1',headerClassName='headtab1',bodyClassName='bodytab1')
                                                                              ],className='tab1_col2'),
                                                           dbc.Col(dbc.Toast(
                                                                              [html.Span('Overall info', className='study_design'),
                                                                              html.Span(className='skt_span1', id="kt_numstudies"),
                                                                              html.Span(className='skt_span1', id="kt_int"),
                                                                              html.Span(className='skt_span1',id="kt_par"), 
                                                                              html.Span(className='skt_span1',id="kt_com"),
                                                                              html.Span(className='skt_span1', id="kt_tau2"),  # network heterogeneity (tau2)
                                                                              html.Span(className='skt_span1', id="kt_global_incons"),
                                                                              ], className='skt_studyinfo',headerClassName='headtab1'), style={'width':'25%'}),
                                                            dbc.Col(dbc.Toast(
                                                                              [
                                                                              html.Div([html.Span('Potential effect modifiers', className='study_design'),
                                                                                       dcc.RadioItems(id='kt_mod_stat', options=[{'label': 'Mean', 'value': 'mean'}, {'label': 'Median', 'value': 'median'}],
                                                                                                      value='mean', inline=True, persistence=True, persistence_type='local',
                                                                                                      className='kt-mod-stat')],
                                                                                      className='kt-mod-head'),
                                                                              html.Span('✎ Click a name to rename it', className='kt-edit-hint kt-mod-hint'),
                                                                               dbc.Col(
                                                                                #    [
                                                                                #    html.Span('Mean age: 45.3',className='skt_span1'),
                                                                                #    html.Span('Mean male percentage: 43.4%',className='skt_span1')],
                                                                                   id = 'kt_modifiers_info'),
                                                                              html.Button('Effect modifiers across comparisons', id='trans_button',className='sub-button',
                                                                                                            style={'color': 'rgb(118 135 123)',
                                                                                                                   'background-color':'#dedecf',
                                                                                                                    'display': 'inline-block',
                                                                                                                    'justify-self':'center',
                                                                                                                    'border': 'unset',
                                                                                                                    'padding': '4px'}),
                                                                              ], className='skt_studyinfo',headerClassName='headtab1', bodyClassName='bodytab2'), style={'width':'25%','margin-left': '1%'}),
                                
                                                            model_transitivity,
                                                            model_ranking,
                                                            model_ranking2,
                                                            html.Div(modal_kt, style={'display': 'inline-block', 'font-size': '11px'}),
                                                            html.Div(modal_edges_kt, style={'display': 'inline-block', 'font-size': '11px'}),            
                                                                              ], className='row_skt'),

                                                      dbc.Row([
                                                            dbc.Col([
                                                                        dbc.Row([
                                                                            dbc.Row([html.Span('Network graph', className='inter_label'),
                                                                            html.Div([
                                                                                    kt_info_button("diagram", "infoicon-standard-diagram")
                                                                                    ],id="query-diagram",),
],
                                                                            className='kt-graph-head'),
                                                                            html.Div(),  # (Ask Dr.Bot: in the right column, under the intervention files)
                                                                            #  html.Span('Please tick to select the reference treatment', className='note_tick')
                                                                                ], style={'padding-top': 0, 'display':'grid', 'grid-template-columns': '1fr 1fr'}),
                                                                        dbc.Row([
                                                                            dbc.Col([kt_network_tools("kt", KT_Dropdown_graphlayout, extra=html.Div([
                                                                                         html.Label("Outcome", className="kt-control-title"),
                                                                                         dcc.Dropdown(id="stand-sktdropdown-out", options=[], clearable=False,
                                                                                                      searchable=False, placeholder="", value=0, persistence=True,
                                                                                                      persistence_type="local", className="ui-dropdown kt-outcome-select"),
                                                                                     ], id="kt_outcome_summary", className="kt-outcome-field kt-outcome-inbox")),
                                                                                     cyto.Cytoscape(id='cytoscape_skt2', responsive=False, autoRefreshLayout=True,
                                                                                    minZoom=0.2, maxZoom=3,  # room to zoom both ways (wheel step: assets/results_network.js)
  panningEnabled=True,   
                                                                                    # elements=get_skt_elements(),
                                                                                    style={ 
                                                                                        'height': '94%', 
                                                                                        'width': '100%', 
                                                                                        'margin-top': '-2%',
                                                                                        'z-index': '999',
                                                                                        'padding-left': '-10px', 
                                                                                            # 'max-width': 'calc(52vw)',
                                                                                        },
                                                                            layout={'name':'circle','animate': False, 'fit':True },
                                                                            stylesheet=get_stylesheet()),
                                                                            kt_class_legend("kt"), kt_not_analysed_note("kt"),
                                                                            # ranking results (P-score heatmap window): under the network graph
                                                                            html.Div([
                                                                                html.Button('Click to see the ranking for the selected outcome', id='ranking_button',
                                                                                            className='sub-button kt-ranking-button'),
                                                                                html.Button('Click to see the ranking for two outcomes', id='ranking_button2',
                                                                                            className='sub-button kt-ranking-button'),
                                                                            ], id='kt_ranking_buttons', className='kt-ranking-buttons'),
                                                                            # html.Button('Upload CINeMA files', id='cinema_button',className='sub-button',
                                                                            #                                 style={'color': 'rgb(118 135 123)',
                                                                            #                                     'background-color':'#dedecf',
                                                                            #                                         'display': 'inline-block',
                                                                            #                                         'justify-self':'center',
                                                                            #                                         'border': 'unset',
                                                                            #                                         'margin-left':'2%',
                                                                            #                                         'padding': '4px'})
                                                                                                                    ], 
                                                                            style={'border-right': '3px solid #B85042',
                                                                                    'width': '50%'},),
                                                                            # right of the graph: intervention files, ranking and names legend at the top,
                                                                            # then Ask Dr.Bot, with its question box at the bottom of the box
                                                                            dbc.Col([
                                                                                html.Div([
                                                                                    html.Div([kt_fullname_upload("kt", kt_info_button("intervention_files", "summary"))],
                                                                                             className='kt-graph-actions'),
                                                                                    kt_names_legend("kt"),
                                                                                ], className='kt-summary-files'),
                                                                                html.Div([
                                                                                    html.Div([
                                                                                        html.Div([kt_info_button("chatbot", "infoicon-standard-chatbot")], id="query-chatbot"),
                                                                                        html.Span('Ask Dr.Bot', className='skt_span1',
                                                                                                  style={'color': '#B85042', 'font-weight': 'bold'}),
                                                                                        html.Img(src="/assets/icons/chatbot.png", style={"height": 30, 'margin-left': '7px'}),
                                                                                    ], className='kt-bot-title'),
                                                                                    render_chatbot(),
                                                                                ], className='kt-bot-section'),
                                                                            ], className='kt-bot-col', style={'width': '50%'})
                                                                                    ])
                                                                                    ], className='tab3_col2')], className='row_skt'),
                                                      html.Br(),
                                                      dbc.Row(
                                                        [dbc.Col(
                                                            [
                                                                 kt_table_info("table_summary", "KIT summary table"),
                                                                 # relative effects or absolute differences (per 1000, RR / OR outcomes)
                                                                 html.Div([html.Span("Show", className="kt-control-title"),
                                                                           two_way("kt_summary_effect_mode", "Relative effects",
                                                                                   "Absolute differences", persistence=True),
                                                                           html.Span("Absolute differences: per 1000, at the comparator's mean risk in the data",
                                                                                     className="kt-effect-mode-note")],
                                                                          className="kt-effect-mode"),
                                                                model_skt_compare_simple,
                                                                dbc.Row(treat_compare_grid, 
                                                                        style={'width':'95%', 'justify-self':'center'}),
                                                                        ],
                                                              className='tab3_col2', id='col_nonexpert')],
                                                              className='row_skt') 
                                                        ]),html.Br(), html.Br(),
                                                      html.Div()  # (expert committee list removed; the collaborators are on the About page) 
                                                        ], style={'display':'block'}),
                                                # html.Button(
                                                #         [
                                                #             html.Img(src="/assets/icons/question-talk.png", className="icon-faq"),
                                                #             html.Span("Frequently Asked Questions", className="text-faq"),
                                                #         ],
                                                #         className="button-faq", id='faq_button'
                                                #     ),
                                                # dbc.Toast(
                                                #             [
                                                #              dbc.Row(
                                                #                     [
                                                #                         html.P("Frequently Asked Questions"),
                                                #                         html.Img(src="/assets/icons/cancel.png", id ='close_faq')
                                                #                      ], className='faq-header'),
                                                #              html.P("This is the content of the toast")],
                                                #             id="faq_toast",
                                                #             # header="Frequently Asked Questions",
                                                #             is_open=False,
                                                #             dismissable=True,
                                                #             # top: 66 positions the toast below the navbar
                                                #             className='toast-faq'
                                                #         ),
                                                    ], id="skt_nonexpert_page",style={'display':'block'})

options_effects = [
       {'label': 'Prediction interval', 'value': 'PI'},
       {'label': 'Direct effects', 'value': 'direct'},
       {'label': 'Indirect effects', 'value': 'indirect'},
   ]

def skt_layout():
    return html.Div([
            html.Div(id='skt_all',
                     children=[
                                # (no leading line breaks: spacing comes from assets/kt.css)
                                # dcc.Markdown('Instruction: Hover your mouse over the table header to see how you can interact with it.',
                                #     className="markdown_style_main",
                                #     style={
                                #         "font-size": '25px',
                                #         'text-align': 'start',
                                #         'font-family': 'math',
                                #         "font-weight": 'bold',
                                #         'color':'rgb(184 80 66)',
                                #         'width': '90%'
                                #             }),
                                html.Br(),
                                html.Div([# (project title: shown in the title card at the top of the page)

                                            dbc.Row([
                                                dbc.Col([
                                                        dbc.Toast([dbc.Row([html.Span('PICOS', className='study_design'),
                                                                    html.Div([kt_info_button("picos", "infoicon-advanced-picos"),
                                                                    ],id="query-PICOS",),
                                                                    html.Span('✎ Click to type', className='kt-edit-hint'),
                                                                                html.Button('Save', id='save_picos_advanced',className='sub-button',
                                                                                                        style={'color': 'white',
                                                                                                                'background-color':'rgb(0 172 156)',
                                                                                                                'display': 'inline-block',
                                                                                                                'justify-self':'end',
                                                                                                                'border': 'unset',
                                                                                                                'padding': '4px'}),
                                                                                    ], id='picos_row_advanced'),
                                                            dcc.Textarea(placeholder ='Patients: (e.g., patients with psoriasis)\n'+
                                                                    'Primary outcome: (e.g., PASI90)\n'+
                                                                    'Study design: (e.g., randomized controlled trial)'
                                                                    ,className='skt_span1', style={'width':'160%', 'height':'50vh'},
                                                                    id='picos_textarea_advanced'),
                                                            html.Button('See all studies', id='kt_all_studies_button_adv',
                                                                        className='sub-button kt-all-studies-button'),
                                                                #   html.Span('Primary outcome: PASI90',className='skt_span1'), 
                                                                #   html.Span('Study design: randomized control study', className='skt_span1'),
                                                                    ], className='tab1',headerClassName='headtab1',bodyClassName='bodytab1')
                                                                    ],className='tab1_col'),
                                                    dbc.Col([
                                                                dbc.Row([html.Span('Network graph', className='inter_label'),
                                                                         html.Div([
                                                                             kt_info_button("diagram", "infoicon-advanced-diagram"),
                                                                         ], id="query-diagram-advanced", style={'width': '3%', 'display': 'flex', 'justify-content': 'center'}),
                                                                        ], style={'padding-top': 0}),
                                                                dbc.Row([dbc.Col([kt_network_tools("kt2", KT2_Dropdown_graphlayout),
                                                                    cyto.Cytoscape(id='cytoscape_skt', responsive=False, autoRefreshLayout=True,
                                                                            minZoom=0.2, maxZoom=3,  # room to zoom both ways (wheel step: assets/results_network.js)
  panningEnabled=True,   
                                                                            # elements=get_skt_elements(),
                                                                            style={ 
                                                                                'height': '50vh', 
                                                                                'width': '100%', 
                                                                                'margin-top': '-2%',
                                                                                'z-index': '999',
                                                                                'padding-left': '-10px', 
                                                                                    # 'max-width': 'calc(52vw)',
                                                                                },
                                                                    layout={'name':'circle','animate': False, 'fit':True },
                                                                    stylesheet=get_stylesheet()),
                                                                    kt_class_legend("kt2"), kt_not_analysed_note("kt2"),
                                                                    ], 
                                                                    style={'border-right': '3px solid #B85042',
                                                                            'width': '50%'}),
                                                                    dbc.Col([
                                                                            dbc.Toast(
                                                                                [
                                                                                # both intervention files together, with one "i" explaining them
                                                                                html.Div([html.Span('Intervention files', className='kt-files-title'),
                                                                                          kt_info_button("intervention_files", "detailed")],
                                                                                         className='kt-files-head'),
                                                                                kt_fullname_upload("kt2"),
                                                                                dcc.Upload(
                                                                                            html.A('Upload a description of the interventions',
                                                                                                className = 'treat-instruct'),
                                                                                        id='treat-instruction-upload', 
                                                                                        multiple=False,
                                                                                        style={'display': 'inline-block', 
                                                                                            'font-size': '12px', }),
                                                                                # uploaded file: green with a tick (as the other uploads) and a Download button
                                                                                html.Div([
                                                                                    html.Span(id='treat-instruction-filename', className='ui-filename kt-upload-filename'),
                                                                                    html.Button('Download', id='treat-instruction-download', n_clicks=0,
                                                                                                className='kt-file-download', style={'display': 'none'},
                                                                                                title='Download the uploaded description of the interventions'),
                                                                                    dcc.Download(id='treat-instruction-download-file'),
                                                                                ], className='kt-upload-file-row'),
                                                                                # instructions as a red-orange note; hidden once descriptions are uploaded
                                                                                # (toggle_treat_instruction_note in pages/knowledge_translation.py)
                                                                                html.Div([html.Span("i", className="ui-note-icon"),
                                                                                          html.Span('First, upload a CSV file with two columns: one for the intervention '
                                                                                                    'name (column "treatment") and one for its description (column "description").')],
                                                                                         id='treat-instruct-span', className="results-prompt kt-select-prompt"),
                                                                                ],
                                                                                style={
                                                                                    'justify-items': 'center',
                                                                                    'align-items': 'center',
                                                                                    'text-align': 'center',
                                                                                    'font-weight': 'bold'
                                                                                }, id='toast_upload',
                                                                            ),
                                                                            # legend of the full names: under the intervention files
                                                                            kt_names_legend("kt2"),
                                                                            html.Span([],id='trigger_info')],
                                                                            # files at the top, then the names legend, then the selection info
                                                                            className='kt-files-col',
                                                                            style={'width': '50%'})
                                                                        ]),
                                                                    ], className='tab3_col')               
                                                                    ], className='row_skt'),

                                            dbc.Row([
                                                dbc.Col(dbc.Toast(
                                                                    [html.Span('Overall info', className='study_design'),
                                                                     html.Span(className='skt_span1', id="kt_numstudies2"),
                                                                    html.Span(className='skt_span1', id="kt_int2"),
                                                                    html.Span(className='skt_span1',id="kt_par2"), 
                                                                    # html.Span(className='skt_span1',id="kt_com"),
                                                                    html.Span( className='skt_span1', id="kt_com_direct"),
                                                                    html.Span( className='skt_span1', id="kt_com_indirect"),
                                                                    html.Span(className='skt_span1', id="kt_tau2_2"),  # network heterogeneity (tau2)
                                                                    html.Span(className='skt_span1', id="kt_global_incons2"),
                                                                    ], className='skt_studyinfo',headerClassName='headtab1'), style={'width':'35%'}),
                                                dbc.Col(dbc.Toast(
                                                                    [
                                                                    html.Div([html.Span('Potential effect modifiers', className='study_design'),
                                                                                       dcc.RadioItems(id='kt_mod_stat2', options=[{'label': 'Mean', 'value': 'mean'}, {'label': 'Median', 'value': 'median'}],
                                                                                                      value='mean', inline=True, persistence=True, persistence_type='local',
                                                                                                      className='kt-mod-stat')],
                                                                                      className='kt-mod-head'),
                                                                              html.Span('✎ Click a name to rename it', className='kt-edit-hint kt-mod-hint'),
                                                                    # html.Span('Mean age: 45.3',className='skt_span1'),
                                                                    # html.Span('Mean male percentage: 43.4%',className='skt_span1'),
                                                                    dbc.Col(id='kt_modifiers_info2'),
                                                                    html.Button('Transitivity assessment', id='trans_button',className='sub-button',
                                                                                                style={'color': 'rgb(118 135 123)',
                                                                                                        'background-color':'#dedecf',
                                                                                                        'display': 'inline-block',
                                                                                                        'justify-self':'center',
                                                                                                        'border': 'unset',
                                                                                                        'padding': '4px'}),
                                                                    ], className='skt_studyinfo',headerClassName='headtab1', bodyClassName='bodytab2'), style={'width':'15%','margin-left': '1%'}),
                    
                                                model_transitivity,
                                                html.Div(modal_kt2, style={'display': 'inline-block', 'font-size': '11px'}),
                                                html.Div(modal_edges_kt2, style={'display': 'inline-block', 'font-size': '11px'}),                                  

                                                    
                                                                
                                                                ], className='row_skt'),
                                            
                                            # options for the forest plots of the nested tables: own card under the boxes above
                                            dbc.Row([
                                                html.Div([
                                                    html.Div(html.Span('Options for the forest plots in the table', className='study_design'), className='kt-options-title'),
                                                    html.Div([
                                                        html.Div([
                                                            html.Div([html.Span('Smallest worthwhile difference', className='kt-option-head'),
                                                                      kt_info_button("swd", "options")], className='kt-option-label'),
                                                            dcc.Input(id="range_lower", type="text", name='risk', value=None,  # (per outcome: set when the table is built)
                                                                      placeholder="e.g. 0.2", className='kt-scale-input'),
                                                        ], className='kt-option'),
                                                        html.Div([
                                                            html.Div([html.Span('Scale of the forest plots', className='kt-option-head'),
                                                                      kt_info_button("scale", "options")], className='kt-option-label'),
                                                            html.Div([
                                                                html.Label([html.Span('from', className='kt-scale-label'),
                                                                            dcc.Input(id='kt_scale_lower', type='text', placeholder='auto', persistence=True, persistence_type="local",
                                                                                      debounce=True, className='kt-scale-input')]),
                                                                html.Label([html.Span('to', className='kt-scale-label'),
                                                                            dcc.Input(id='kt_scale_upper', type='text', placeholder='auto', persistence=True, persistence_type="local",
                                                                                      debounce=True, className='kt-scale-input')]),
                                                            ], className='kt-scale-row'),
                                                        ], className='kt-option'),
                                                        html.Div([
                                                            html.Span('Size of points and lines', className='kt-option-head'),
                                                            # applied in the browser (polishMiniForest, assets/dashAgGridComponentFunctions.js)
                                                            dcc.Dropdown(id='kt_forest_scale',
                                                                         options=[{"label": f"{p}%", "value": p / 100} for p in (50, 75, 100, 125, 150, 200)],
                                                                         value=1, clearable=False, searchable=False,
                                                                         persistence=True, persistence_type="local",
                                                                         className='ui-dropdown kt-forest-scale'),
                                                            dcc.Store(id='kt_forest_scale_applied'),
                                                        ], className='kt-option'),
                                                        html.Div([
                                                            html.Span('Add to the forest plots', className='kt-option-head'),
                                                            dcc.Checklist(options=options_effects, value=['PI', 'direct', 'indirect'], persistence=True, persistence_type="local",
                                                                          id='checklist_effects', className='kt-option-checks',
                                                                          inline=True),
                                                        ], className='kt-option'),
                                                    ], className='kt-options-grid'),
                                                ], className='kt-options-card'),
                                            ], className='row_skt kt-options-row'),

                                            dbc.Row([
                                                    dbc.Col([
                                                             dcc.Store(id="detail-status",data={}),
                                                             kt_table_info("table_detailed", "Detailed report table", extra=("table_nested", "Nested tables")),
                                                             grid, 
                                                             model_skt_stand1,
                                                             model_incons,
                                                             model_forest_big,
                                                             model_skt_stand2,
                                                             ],className='skt_col2', id = 'grid_type'),
                                                                    ],className='skt_rowtable'),
                                            html.Br(), html.Br(),
                                            dbc.Row()
                                            ]),
                                            html.Div()  # (expert committee list removed; the collaborators are on the About page) 
                                            ], style={'display':'block'}), 
                                                                    ], id='sky_expert_page')


###################################################################################################################################################################
####################################################################################################################################################################
OPTIONS = [{'label': '{}'.format(col), 'value': col} for col in ['age', 'male_percentage']]
# Transitivity window: same controls, plot and texts as the "Transitivity assessment" box of the
# Results page (figure: tools/functions_boxplots.py). Styles: .kt-trans-* in assets/kt.css.
model_transitivity = dbc.Modal(
    [
        dbc.ModalHeader(
            html.Div(
                [
                    html.Span("NMA-KIT", className="ui-eyebrow"),
                    html.H2("Transitivity assessment", className="nma-modal-title"),
                ]
            )
        ),
        dbc.ModalBody(
            [
                html.Div(
                    [
                        html.Label(
                            [
                                html.Span("Choose effect modifier:", className="kt-trans-label"),
                                dcc.Dropdown(id="ddskt-trans", options=[], clearable=True, placeholder="",
                                             className="ui-dropdown kt-trans-select"),
                            ],
                            className="kt-trans-field",
                        ),
                        html.Div(
                            [
                                two_way("box_kt_scatter", "Box plot", "Scatter plot", value=False, persistence=False),  # choice between two options
                            ],
                            className="kt-trans-switch",
                        ),
                    ],
                    className="kt-trans-controls",
                ),
                dcc.Graph(
                    id="boxplot_skt",
                    className="kt-trans-graph",
                    config=graph_config("transitivity", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': True, 'colorbarPosition': True, 'colorbarTitleText': True, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True}),
                ),
            ]
        ),
        dbc.ModalFooter(
            [
                panel_action("/assets/icons/download.png", "Download", "kt-trans-download"),
                zoom_buttons("#boxplot_skt"),
                html.Button("Close", id="close_trans", n_clicks=0, className="ui-button"),
            ]
        ),
    ],
    id="modal_transitivity",
    size="xl",
    is_open=False,
    scrollable=True,
    centered=True,
    modal_class_name="nma-modal kt-trans-modal",
)


model_ranking = dbc.Modal(
                        [dbc.ModalHeader(dbc.ModalTitle("Ranking (P-scores)", id="kt_rank_title")),
                         dbc.ModalBody([
                                  html.Div([graph_download_button("#tab-rank1", "ranking_heatmap"), zoom_buttons("#tab-rank1")], className="kt-graph-tools"),
                                  html.Div([dcc.Loading(
                                         dcc.Graph(
                                             id='tab-rank1',
                                            #  figure = __ranking_plot_skt(),
                                             style={'height': '99%',
                                                    'max-height': 'calc(51vh)',
                                                    'width': '100%',
                                                    'margin-top': '5%',
                                                    # 'max-width': 'calc(52vw)'
                                                    },
                                             config=graph_config("ranking_heatmap", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': True, 'colorbarPosition': True, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True})), style={'display':'grid', 'justify-content':'center'})
                    ], style={'margin-top':'-30px', 
                              'height':'500px',
                              })]),
                         dbc.ModalFooter(dbc.Button( "Close", id="close_rank", className="ms-auto", n_clicks=0)),
                    ],id="modal_ranking", size='lg',is_open=False, scrollable=True,contentClassName="trans_content", modal_class_name="nma-modal kt-window")

# ranking for two outcomes (KIT summary): P-scores of two outcomes against each other, as on the Results page
model_ranking2 = dbc.Modal(
    [
        dbc.ModalHeader(dbc.ModalTitle("Ranking for two outcomes")),
        dbc.ModalBody([
            html.Div([
                html.Div([html.Label("Horizontal axis", className="kt-control-title"),
                          dcc.Dropdown(id="kt_rank2_out1", options=[], clearable=False, searchable=False,
                                       className="ui-dropdown kt-outcome-select")], className="kt-outcome-field"),
                html.Div([html.Label("Vertical axis", className="kt-control-title"),
                          dcc.Dropdown(id="kt_rank2_out2", options=[], clearable=False, searchable=False,
                                       className="ui-dropdown kt-outcome-select")], className="kt-outcome-field"),
            ], className="kt-rank2-select"),
            html.Div([graph_download_button("#tab-rank2", "ranking_two_outcomes"), zoom_buttons("#tab-rank2")],
                     className="kt-graph-tools"),
            dcc.Loading(dcc.Graph(id="tab-rank2", style={"height": "60vh", "width": "100%"},
                                  config=graph_config("ranking_two_outcomes"))),
        ]),
        dbc.ModalFooter(dbc.Button("Close", id="close_rank2", className="ms-auto", n_clicks=0)),
    ],
    id="modal_ranking2", size="lg", is_open=False, scrollable=True,
    modal_class_name="nma-modal kt-window",
)


model_skt_compare_simple = dbc.Modal(
    [
        dbc.ModalHeader([html.P("")],className="skt_info_head_simple", id='modal_info_head'),
        
        dbc.ModalBody(
            [
                # First row for the risk input
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                dbc.Row([html.Span(
                                    [html.P("")], 
                                    className="abvalue_simple",
                                    id='enter_label'
                                ),
                                dcc.Input(
                                    id="simple_abvalue",
                                    type="text",
                                    name="risk",
                                    value="20",
                                    placeholder="e.g. 20", 
                                    style={"width": "80px", "margin-left": "15px"}
                                )]),
                                html.Span(
                                    [html.P("The risk of comparator ranges from 10 per 1000 to 30 per 1000 in the dataset.")], 
                                    className="abvalue_range", id='risk_range'
                                ),
                                html.Br(),
                            ]
                        ),
                    ], id='risk_input_row',
                ),

                # Second row for displaying other information
                dbc.Row(
                    [
                        dbc.Col(style={'margin-right': '20px'}, id= 'text_info_col'),
                        dbc.Col([html.Div([graph_download_button("#barplot_compare", "comparison"), zoom_buttons("#barplot_compare"),
                                           # the risks as bars, or as dots (one dot = one person in 1000)
                                           two_way("kt_modal_chart_style", "Bars", "Dots", persistence=True)],
                                          className="kt-graph-tools kt-chart-style-tools"),
                                 dcc.Loading(
                                    html.Div([
                                        dcc.Graph(
                                            id='barplot_compare',
                                            style={'width':'100%'},
                                            config=graph_config("comparison", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': False, 'colorbarPosition': False, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True}))], style={'width':'100%'})
                                             )], id = 'barchart-col'),  # Empty column for alignment
                    ], 
                    style={'display': 'grid', 
                           'grid-template-columns': '1fr 1fr', 
                           'align-items': 'center', 'border-bottom': '2px solid green'}
                ),
                
                dbc.Row([html.Span("Study Information", 
                                    className="studyinfo_simple"),
                                    html.Div([table_download_button("kt_study_table_download"), dcc.Download(id="kt_study_table_file")],
                                             className="kt-table-tools"),
                                    modal_compare_grid],
                        style={'width':'95%', 'justify-self':'center',
                               'justify-content':'center'}),
            ],
            className="skt_info_body_simple",
        ),
        
        # Modal footer with close button
        dbc.ModalFooter(
            dbc.Button(
                "Close", 
                id="close_compare_simple", 
                className="ms-auto", 
                n_clicks=0
            ),
            className="skt_info_close_simple",
        ),
    ],
    id="skt_modal_compare_simple",  # Corrected id for typo
    is_open=False,
    scrollable=True,
    contentClassName="skt_modal_simple",
    modal_class_name="nma-modal kt-window",  # same window style as the rest of the app
)


# click a p-value (consistency) in a nested table: direct and indirect estimates of the comparison with the
# range of equivalence (kt_incons_plot in pages/knowledge_translation.py)
model_incons = dbc.Modal(
    [
        dbc.ModalHeader(dbc.ModalTitle("Direct and indirect evidence", id="kt_incons_title")),
        dbc.ModalBody([
            html.P(id="kt_incons_text", className="kt-pairwise-het"),
            html.Div([graph_download_button("#kt-incons-fig", "direct_indirect"), zoom_buttons("#kt-incons-fig")],
                     className="kt-graph-tools"),
            dcc.Loading(dcc.Graph(id="kt-incons-fig", style={"width": "100%"},
                                  config=graph_config("direct_indirect", editable=True, edits={"titleText": False, "axisTitleText": True, "annotationText": True,
                                  # the range of equivalence (blue band) is set in Options, not moved here
                                  "shapePosition": False}))),
        ]),
        dbc.ModalFooter(dbc.Button("Close", id="close_incons", className="ms-auto", n_clicks=0)),
    ],
    id="modal_incons", size="lg", is_open=False, scrollable=True, centered=True,
    modal_class_name="nma-modal kt-window",
)


# "Enlarge" button of a forest plot cell in a nested table: the plot in a large window with the values of the
# network (mixed), direct and indirect estimates (kt_forest_big in pages/knowledge_translation.py)
model_forest_big = dbc.Modal(
    [
        dbc.ModalHeader(dbc.ModalTitle("Forest plot", id="kt_forest_big_title")),
        dbc.ModalBody([
            html.P(id="kt_forest_big_text", className="kt-pairwise-het"),
            html.Div([graph_download_button("#kt-forest-big-fig", "forest_plot"), zoom_buttons("#kt-forest-big-fig")],
                     className="kt-graph-tools"),
            dcc.Loading(dcc.Graph(id="kt-forest-big-fig", style={"width": "100%"},
                                  config=graph_config("forest_plot", editable=True, edits={"titleText": False, "axisTitleText": True, "annotationText": True,
                                  # the range of equivalence (blue band) is set in Options, not moved here
                                  "shapePosition": False}))),
        ]),
        dbc.ModalFooter(dbc.Button("Close", id="close_forest_big", className="ms-auto", n_clicks=0)),
        dcc.Store(id="kt_forest_big_REQ"),  # the clicked cell (set in the browser)
    ],
    id="modal_forest_big", size="lg", is_open=False, scrollable=True, centered=True,
    modal_class_name="nma-modal kt-window",
)


model_skt_stand1 = dbc.Modal(
                        [dbc.ModalHeader("Pairwise Forest Plot",className='forest_head'),
                            dbc.ModalBody([
                                # heterogeneity of this pairwise meta-analysis (tau2, I2)
                                html.P(id='kt_pairwise_het', className='kt-pairwise-het'),
                                html.Div([graph_download_button("#forest-fig-pairwise", "pairwise_forest_plot"), zoom_buttons("#forest-fig-pairwise")], className="kt-graph-tools"),
                                dcc.Loading(
                                    html.Div([
                                        dcc.Graph(
                                            id='forest-fig-pairwise',
                                            style={'height': '99%',
                                                'max-height': 'calc(52vw)',
                                                'width': '99%',
                                                'max-width': 'calc(52vw)'},
                                            config=graph_config("pairwise_forest_plot", editable=True, edits={'annotationPosition': True, 'annotationTail': True, 'annotationText': True, 'axisTitleText': False, 'colorbarPosition': False, 'colorbarTitleText': False, 'titleText': False, 'legendPosition': True, 'legendText': True, 'shapePosition': True}))], 
                                                style={'height': '450px'})
                                                ),],className='forest_body'),
                            dbc.ModalFooter(dbc.Button( "Close", id="close_forest", className="ms-auto", n_clicks=0), className='forest_close'),
                    ],id="modal_forest", is_open=False, scrollable=True, size="xl",
                        contentClassName="forest_content", modal_class_name="nma-modal kt-window")

model_skt_stand2 = dbc.Modal(
        [dbc.ModalHeader("Comparison details",className='skt_info_head'),
            dbc.ModalBody(
                [
                html.Span('',className='skt_span_info', id = 'treat_comp'),
                html.Span('',className='skt_span_info', id = 'num_RCT'),
                html.Span('',className='skt_span_info', id = 'num_sample'), 
                html.Span('', className='skt_span_info', id = 'mean_modif'),
                ],className='skt_info_body'),
            dbc.ModalFooter(dbc.Button( "Close", id="close_compare", className="ms-auto", n_clicks=0), className='skt_info_close'),
    ],id="skt_modal_copareinfo", is_open=False, scrollable=True, size="lg",  # (it was the narrow default)
    contentClassName="forest_content", modal_class_name="nma-modal kt-window kt-compare-info")
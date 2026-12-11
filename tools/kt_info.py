"""Info ("i") buttons and the info window of the NMA-KIT page, the same as on the Results page:
a coral "i" button opens one shared window (title, explanation, Close button).
Tables have one "i" button each, explaining all their columns.
Styles: .nma-help-button / .nma-help-modal in assets/theme.css.
The window is filled by open_kt_info in pages/knowledge_translation.py."""

import dash_bootstrap_components as dbc
from dash import html


def kt_info_button(key, place):
    """Coral "i" button (same as the Results boxes) opening the info window for KT_INFO[key]
    or KT_TABLE_INFO[key]. place makes the id unique (the same info appears in both reports)."""
    return html.Button(
        "i",
        id={"type": "kt-info-button", "index": f"{key}@{place}"},
        n_clicks=0,
        className="nma-help-button kt-info-button",
        title="More information",
    )


# one shared window, like panel_info_modal on the Results page
kt_info_modal = dbc.Modal(
    [
        dbc.ModalHeader(
            html.Div(
                [
                    html.Span("Help", className="ui-eyebrow"),
                    html.H2("", id="kt-info-title", className="nma-modal-title"),
                ]
            )
        ),
        dbc.ModalBody(id="kt-info-body"),
        dbc.ModalFooter(html.Button("Close", id="kt-info-close", n_clicks=0, className="ui-button")),
    ],
    id="kt-info-modal",
    is_open=False,
    scrollable=True,
    centered=True,
    modal_class_name="nma-modal nma-help-modal",
)


# target id -> (title, paragraphs)
KT_INFO = {
    "title": ("Project title",
              "The title of your network meta-analysis, as entered in the Setup page (Project details).",
              "To change it, edit it there."),
    "picos": ("PICOS",
              "A short description of the review question: Population, Interventions, Comparators, "
              "Outcomes and Study designs.",
              "The box is editable: type your text and click Save to keep it."),
    "diagram": ("Network graph",
                "Each node is an intervention and each edge a comparison with direct evidence; thicker "
                "edges mean more studies.",
                "Click a node to see every comparison with that intervention in the KIT summary table, or an edge to see "
                "that comparison; hold Shift to select several (several nodes: the comparisons between them), "
                "and click the white space to reset. Use Graph Options to change the layout, sizes "
                "and colours."),
    "diagram_detailed": ("Network graph",
                         "Each node is an intervention and each edge a comparison with direct evidence; thicker "
                         "edges mean more studies.",
                         "Click a node to see, next to the graph, the number of trials with that intervention and its "
                         "description (once a description of the interventions is uploaded). Click an edge to see "
                         "the number of trials and participants of that comparison and the mean of the potential effect "
                         "modifiers in its studies. Click the white space to reset.",
                         "Use Graph Options to change the layout, sizes and colours, and + / − to zoom."),
    "intervention_files": ("Intervention files",
                           "Full intervention names: a CSV file with two columns, \"abbreviation\" (the intervention "
                           "names as they appear in your dataset and in the network graph, e.g. PBO) and \"fullname\" "
                           "(e.g. Placebo). Once uploaded, the NMA-KIT tables show the full names, and a legend "
                           "(next to the network graph) lists every abbreviation with its full name.",
                           "Description of the interventions (Detailed report): a CSV file with two columns, "
                           "\"treatment\" (the intervention names as in your dataset) and \"description\" (e.g. dose, "
                           "route of administration, schedule). Once uploaded, click a node of the network graph to read "
                           "the description of that intervention.",
                           "Both files are optional and are kept with the project (Save/Load Project). Uploading a new "
                           "file replaces the previous one; the Download button next to the file name gives it back."),
    "chatbot": ("Ask Dr.Bot",
                "A chatbot powered by the LLaMA language model that answers practical questions about the "
                "interventions, for example on dosing or side effects.",
                "Its answers are generated automatically and can be wrong: check them against reliable sources."),
    # detailed report table (main rows)
    "how_detailed": ("How to use this table",
                     "Each row is one intervention, used as the comparator. Click 'Show comparisons' next to "
                     "it to open a nested table with every other intervention compared with it.",
                     "Cells with a pencil (✎) can be edited: click once and type. The risk you enter updates "
                     "the nested table."),
    # how to change the tables themselves (all NMA-KIT tables)
    "how_columns": ("Columns: width, order, hide",
                    "Width: drag the right edge of a column title to make the column wider or narrower.",
                    "Order: drag a column title to another place in the table.",
                    "Hide: drag a column title out of the table, or open ⋮ (column options) > Columns and "
                    "untick it; tick it again there to bring it back.",
                    "⋮ (column options) also lets you pin a column to the left or right, sort and filter, "
                    "and reset the columns."),
    "how_rows": ("Rows: change the order",
                 "In the nested tables, click and hold a row and drag it up or down to change the order of "
                 "the interventions (hold Ctrl/Cmd or Shift to select and move several rows)."),
    "Reference": ("Comparator",
                  "The intervention that the others are compared with in the nested table of this row."),
    "pscore": ("Ranking (P-scores)",
               "A number between 0 and 1: how likely this intervention is to be better than the others for "
               "this outcome, averaged over all of them. Higher means better ranked (1 = best in every "
               "comparison, 0 = worst).",
               "P-scores do not show how large the differences are or how certain they are: read them "
               "together with the effect estimates and the confidence rating."),
    "risk_range": ("Risk range in the data",
                   "The lowest to the highest risk per 1000 observed with this intervention in the study arms "
                   "of your dataset (binary outcomes only).",
                   "Use it as a guide when you enter a value in 'Risk per 1000'."),
    "risk": ("Risk per 1000",
             "The expected risk of the outcome with the comparator, as people out of 1000 "
             "(e.g. enter 200 if 20% are expected to have the outcome).",
             "When you enter it, the nested table shows absolute effects: how many more or fewer people per "
             "1000 have the outcome with each other intervention."),
    "rationality": ("Rationale for the specified risk",
                    "Where the risk you entered comes from, for example the control arms of the trials, a "
                    "cohort study or national statistics, so that readers can judge it."),
    "Scale_lower": ("Scale lower / upper (forest plots)",
                    "The left and right ends of the x-axis of the forest plots in this row's nested table, "
                    "for example to make the plots of different rows comparable.",
                    "Leave them empty for an automatic range."),
    "Scale_upper": ("Upper limit of the forest plots",
                    "The right end of the x-axis of the forest plots in the nested table. Leave it empty for an "
                    "automatic range."),
    # Options box
    "swd": ("Smallest worthwhile difference",
            "The smallest difference in effect that patients and clinicians would consider important. It sets "
            "the range of equivalence, shown as the blue band in the forest plots of the nested tables: "
            "effects inside it are too small to matter.",
            "Ratio measures (OR, RR, HR): enter the relative change as a proportion between 0 and 1. 0.2 (a 20% "
            "change) gives a band from 1 \u2212 0.2 = 0.80 to 1 / 0.80 = 1.25; 0.1 gives 0.90 to 1.11.",
            "Differences (MD, SMD): enter the difference on the scale of the outcome. 0.5 gives a band from "
            "\u22120.5 to 0.5.",
            "The CINeMA evaluation uses the same value. In the CINeMA software the threshold is entered as the "
            "ratio itself (e.g. 1.25 or 0.8); here enter 0.2 for that band.",
            "If a smallest worthwhile difference is set for the outcome in the CINeMA evaluation, it is used here "
            "by default (when the page opens or the outcome changes); a value typed here applies until then.",
            "Hover over the band to see its limits."),
    "scale": ("Scale of the forest plots",
              "The left (from) and right (to) ends of the x-axis of the forest plots in all nested tables, "
              "for example to make them easier to compare. For ratios (RR, OR) both values must be above 0.",
              "Leave them empty for an automatic range."),
    # nested table
    "how_nested": ("How to read the nested table",
                   "It opens under a row with 'Show comparisons'. Each line compares one intervention "
                   "(Intervention) with the comparator of that row; each forest plot shows its own scale.",
                   "Drag a forest plot left or right to see the rest of it; double-click it to go back.",
                   "Use the Options box above the table to add prediction intervals, direct and indirect "
                   "estimates, to set the smallest worthwhile difference and the scale of the forest plots."),
    "Treatment": ("Intervention",
                  "The intervention compared with the comparator of the row."),
    "mixed": ("Mixed effect (95% CI)",
              "The network meta-analysis estimate, combining direct and indirect evidence, of the intervention "
              "compared with the comparator, with its 95% confidence interval.",
              "Shown in red when the confidence interval excludes no effect (1 for ratios such as RR and OR, "
              "0 for differences)."),
    "ab_difference": ("Absolute difference",
                      "How many more (+) or fewer (−) people per 1000 have the outcome with the intervention than "
                      "with the comparator.",
                      "It appears once you enter a value in 'Risk per 1000' for the comparator."),
    "Graph": ("Forest plot",
              "Teal square and dark line: the mixed (network) estimate with its 95% confidence interval. "
              "Light red-orange band: the 95% prediction interval (where the effect of a new study is "
              "expected). Dark and light grey squares: the direct and the indirect estimates.",
              "Blue band: the range of equivalence, set by 'the smallest worthwhile difference' in the "
              "Options box; effects inside it are too small to matter. Grey vertical line: no effect.",
              "Each plot shows its own scale. To see a part that is outside the plot, click and drag the plot "
              "left or right; double-click it to bring it back. The mouse wheel still scrolls the page and "
              "the table.",
              "To change the scale or the size of the points and lines of all the plots, use the Options box "
              "above the table. Hover over a plot for details."),
    "direct": ("Direct effect (95% CI)",
               "The estimate from the studies that compared the two interventions head-to-head; empty when "
               "there is no such study.",
               "Click a value to open the pairwise forest plot of these studies."),
    "indirect": ("Indirect effect (95% CI)",
                 "The estimate from the rest of the network only, through common comparators."),
    "pvalue": ("p-value (Consistency)",
               "Tests whether the direct and the indirect estimates agree (split of direct and indirect evidence). "
               "A small p-value "
               "(e.g. below 0.05) suggests they disagree for this comparison: interpret the mixed estimate "
               "with caution and look for reasons (e.g. differences in effect modifiers).",
               "Click a p-value to see the direct and the indirect estimates of the comparison in a forest plot, "
               "with the range of equivalence."),
    "Certainty": ("Confidence rating",
                  "The CINeMA rating of the confidence in this result: high, moderate, low or very low.",
                  "Hover over a cell to see the reasons for downgrading. This needs the CINeMA report for the "
                  "outcome (CINeMA page)."),
    "Comments": ("Comments",
                 "Editable: add your notes or interpretation for each comparison."),
    # KIT summary table
    "switch": ("Swap intervention and comparator",
               "Click the switch icon in a row to swap the intervention and the comparator; the effect is then "
               "shown in the opposite direction."),
    "effect": ("Relative effect",
               "The relative effect, with its 95% confidence interval, of the intervention compared with the "
               "comparator for this outcome.",
               "Click a cell to open detailed and study-level information for the comparison."),
    "Certainty_out": ("Confidence rating",
                      "The CINeMA rating for this comparison and outcome (high, moderate, low or very low).",
                      "Hover over a cell to see the details for each domain."),
}

# one "i" per table: all its column explanations together
KT_TABLE_INFO = {
    "table_detailed": ("Detailed report table", [
        ("", ["how_detailed"]),
        ("Working with the table", ["how_columns"]),
        ("Columns", ["Reference", "pscore", "risk_range", "risk", "rationality"]),
    ]),
    "table_nested": ("Nested tables", [
        ("", ["how_nested"]),
        ("Working with the table", ["how_columns", "how_rows"]),
        ("Columns", ["Treatment", "mixed", "ab_difference", "Graph", "direct", "indirect", "pvalue",
                     "Certainty", "Comments"]),
    ]),
    "table_summary": ("KIT summary table", [
        ("Working with the table", ["how_columns"]),
        ("Columns", ["switch", "effect", "Certainty_out"]),
    ]),
}


def __section(title, *body):
    return html.Div([html.H3(title, className="nma-help-section-title"), *body], className="nma-help-section")


def kt_info_content(key):
    """(title, children) of the info window for an "i" button (key or "key@place")."""
    key, _, place = key.partition("@")
    if key == "diagram":
        # each report's own explanation: KIT summary (the graph filters the table) / Detailed report (the graph
        # shows information next to it)
        return KT_INFO["diagram_detailed" if "advanced" in place else "diagram"][0], \
            [html.P(p) for p in KT_INFO["diagram_detailed" if "advanced" in place else "diagram"][1:]]
    if key in KT_TABLE_INFO:
        title, groups = KT_TABLE_INFO[key]
        children = []
        for group_title, columns in groups:
            if group_title:
                children.append(html.H3(group_title, className="kt-info-group-title"))
            for col in columns:
                col_title, *paragraphs = KT_INFO[col]
                children.append(__section(col_title, *[html.P(p) for p in paragraphs]))
        return title, children
    title, *paragraphs = KT_INFO[key]
    return title, [html.P(p) for p in paragraphs]

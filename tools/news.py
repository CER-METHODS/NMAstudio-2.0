"""The news of NMAstudio by month (page News & Contact, pages/contact.py): the major changes for the users only. To add
news, add an item at the end of the last month of NEWS (or a new month after it): a title and one or two sentences,
optionally a link ("link": url, "link_text": its text). They are written here from the oldest to the newest and shown
from the newest to the oldest (months and items); when there are many months, the earliest ones are under "Older
news"."""

NEWS = [
    {"month": "2026-11", "items": [
        {"title": "A new look",
         "text": "Redesigned pages throughout, with a new home page and an About page."},
        {"title": "Time-to-event outcomes",
         "text": "Inverse-variance data can include time-to-event outcomes (hazard ratios)."},
        {"title": "NMA-KIT reports as PDF",
         "text": "The detailed report and the KIT summary can be downloaded as PDF files."},
        {"title": "Update data import",
         "text": "Outcomes, variables and effect modifiers can be added to the imported data, without starting the "
                 "import again."},
        {"title": "Rankograms",
         "text": "The probability of each rank of the interventions, added in the Ranking results."},
    ]},
    {"month": "2026-12", "items": [
        {"title": "Import existing results",
         "text": "Results of an analysis run outside NMAstudio can be imported to use Results, CINeMA and NMA-KIT."},
        {"title": "Full CINeMA evaluation",
         "text": "All six CINeMA domains can be evaluated in NMAstudio, including reporting bias with the ROB-MEN "
                 "tool."},
        {"title": "Set up analysis",
         "text": "A new page to choose the analysis of each outcome: effect measure, synthesis model, common or "
                 "random effects, handling of studies with zero events, method to evaluate inconsistency and "
                 "ranking; networks that are not connected can be analysed one part at a time."},
        {"title": "R editor",
         "text": "The data import and the analysis can also be specified using R code, and \u201cSee R code\u201d "
                 "gives the code of the analysis run."},
        {"title": "Tutorial videos",
         "text": "A short video has been added for every page."},
        {"title": "Data from more than one file",
         "text": "The data can be imported from several files, each in its own format (e.g. the outcomes in one file "
                 "and the effect modifiers in another), matched by study ID and intervention name."},
        {"title": "Data editor",
         "text": "The data can be checked and changed in NMAstudio, in a table or using R code: intervention names "
                 "and study IDs that are possibly the same are pointed out, and the changes are listed in "
                 "\u201cSee R code\u201d."},
    ]},
]

SHOWN = 4   # the latest months shown (the earlier ones under "Older news")

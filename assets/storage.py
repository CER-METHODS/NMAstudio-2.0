######SESSION AND LOCALSTORAGE INITIALIZATION#######

# from assets.modal_values import *
from dash import dcc
from assets.psoriasisDemo import PSORIASIS_DATA
import pandas as pd
import json

# Default consistency data for tab initialization
CONSISTENCY_DATA = pd.read_csv("db/consistency/consistency.csv")

# from collections import OrderedDict
import datetime, uuid
from dash.dependencies import Output, State

SESSION_PICKLE = {"wait": False}
get_new_session_id = lambda: uuid.uuid4().__str__()
SESSION_TYPE = (
    "local"  # localStorage - data persists across page refresh and browser close
)

TODAY = str(datetime.datetime.today().date())

# All state should be described here and the respect this dict
#
# ============================================================================
# STORAGE SCHEMA DOCUMENTATION - Version 2.0 (List Format)
# ============================================================================
#
# Single-data storage (raw_data_STORAGE, net_data_STORAGE):
#   raw_data_STORAGE = {
#       "data": <json_string>  # DataFrame.to_json(orient="split")
#   }
#
#   net_data_STORAGE = {
#       "data": <json_string>,      # REQUIRED: DataFrame.to_json(orient="split")
#       "elements_out1": <list>,    # Optional: Network elements for outcome 1
#       "elements_out2": <list>,    # Optional: Network elements for outcome 2
#       "n_classes": <int>          # Optional: Number of RoB classes
#   }
#
# Multi-outcome storage (forest_data_STORAGE, ranking_data_STORAGE, etc.):
#   forest_data_STORAGE = [
#       <json_string_outcome1>,  # DataFrame.to_json(orient="split")
#       <json_string_outcome2>,  # DataFrame.to_json(orient="split")
#       <json_string_outcome3>,  # DataFrame.to_json(orient="split")
#   ]
#
# Effect modifiers:
#   effect_modifiers_STORAGE = ["age", "weight", "male"]  # List of modifier names
#
# Access pattern:
#   from tools.utils import get_net_data_json
#
#   # Single data:
#   json_str = get_net_data_json(net_data_STORAGE)
#   df = pd.read_json(json_str, orient="split")
#
#   # Multi-outcome (list format):
#   json_str = forest_data_STORAGE[outcome_index]  # outcome_index = 0, 1, 2, ...
#   df = pd.read_json(json_str, orient="split")
#
# ============================================================================
#
STORAGE_SCHEMA = {
    "nmastudio-version": "version",
    "raw_data_STORAGE": "dict",
    "net_data_STORAGE": "dict",
    "league_table_data_STORAGE": "dict",  # Dict with "data" (list of JSON strings) and "primary_outcomes" metadata
    "consistency_data_STORAGE": "list",
    "forest_data_STORAGE": "list",
    "forest_data_prws_STORAGE": "list",
    "ranking_data_STORAGE": "list",
    "funnel_data_STORAGE": "list",
    "net_split_data_STORAGE": "list",
    "net_split_ALL_data_STORAGE": "list",
    "results_ready_STORAGE": "bl",
    "effect_modifiers_STORAGE": "list",  # List of effect modifier names
    "R_errors_STORAGE": "dict",
    "number_outcomes_STORAGE": "int",  # Integer: number of outcomes (e.g., 3)
    "outcome_names_STORAGE": "list",  # List of outcome names (e.g., ["PASI90", "SAE", "AE"])
    "cinema_net_data_STORAGE": "list",  # List of CINeMA data JSON strings (one per outcome)
    "cinema_net_data_STORAGE2": "list",  # CINeMA data for "both outcomes" league table [outcome1_json, outcome2_json]
    "cinema_filename_STORAGE": "list",  # List of CINeMA filenames (one per outcome)
    "protocol_link_STORAGE": "strng",  # Protocol link URL
    "publication_link_STORAGE": "strng",  # Link of the published review (added in NMA-KIT), if published
    "project_title_STORAGE": "strng",  # Project title
    "picos_text_STORAGE": "strng",  # PICOS textarea content
    "treat_fullname_STORAGE": "list",  # Treatment full names data (list of records)
    "treat_fullname_filename_STORAGE": "strng",  # Uploaded filename for treatment full names
    "treat_instruction_STORAGE": "list",  # Treatment instructions data (list of records)
    "treat_instruction_filename_STORAGE": "strng",  # Uploaded filename for treatment instructions
    # the choices of the last import (Setup, "Submit and setup analysis"): format, columns, outcomes, effect
    # modifiers... used by "Import additional data" (Results) to reopen Setup with them filled in
    "import_settings_STORAGE": "dict",
    # where the results come from: {} = the analysis of NMAstudio; uploaded results (Setup, "Import existing results"):
    # {"results": "uploaded", "ranking": {k: score type}, "consistency": {k: "uploaded" |
    # "nmastudio" | "none"}, "pairwise": bool, "rankograms": bool, "failed": [...]}
    "results_source_STORAGE": "dict",
    # CINeMA evaluation in NMAstudio (pages/CINeMA.py): {"contrib": {"<outcome>|<method>": {"fp": data fingerprint,
    # "rows": [{"comparison": "A:B", "low": %, "moderate": %, "high": %, "nr": %}]}}, "method": "shortestpath" |
    # "randomwalk" (whole evaluation), "sl": {"<outcome>": {"rule": "majority" | "average" | "highest" | None,
    # "overrides": {"A:B": 1|2|3}}}, "swd": {"<outcome>": smallest worthwhile difference set in the evaluation},
    # "kt_swd": {"<outcome>": the one typed in NMA-KIT}} (each page uses the other's as its default)
    "cinema_eval_STORAGE": "dict",
    # the analysis options chosen on Set up analysis (pages/setup_analysis.py): {"framework": "frequentist" (netmeta) |
    # "bayesian" (gemtc)}; more options to come
    "analysis_settings_STORAGE": "dict",
}

EMPTY_STORAGE = {
    "nmastudio-version": "2.0",
    "raw_data_STORAGE": {},
    "net_data_STORAGE": {},
    "league_table_data_STORAGE": {
        "data": [],
        "compared_outcomes": {"indices": [], "names": [], "league_table": None},
    },
    "consistency_data_STORAGE": [],
    "forest_data_STORAGE": [],
    "forest_data_prws_STORAGE": [],
    "ranking_data_STORAGE": [],
    "funnel_data_STORAGE": [],
    "net_split_data_STORAGE": [],
    "net_split_ALL_data_STORAGE": [],
    "results_ready_STORAGE": False,
    "effect_modifiers_STORAGE": [],
    "R_errors_STORAGE": {},
    "number_outcomes_STORAGE": 0,  # Integer: number of outcomes
    "outcome_names_STORAGE": [],  # List of outcome names
    "cinema_net_data_STORAGE": [],  # List of CINeMA data JSON strings (one per outcome)
    "cinema_net_data_STORAGE2": [],  # CINeMA data for "both outcomes" league table
    "cinema_filename_STORAGE": [],  # Uploaded filename for treatment full names
    "protocol_link_STORAGE": "",  # Protocol link URL
    "publication_link_STORAGE": "",  # Link of the published review (NMA-KIT)
    "project_title_STORAGE": "",  # Project title
    "picos_text_STORAGE": "",  # PICOS textarea content
    "treat_fullname_STORAGE": [],  # Treatment full names data
    "treat_fullname_filename_STORAGE": "",  # Uploaded filename for treatment full names
    "treat_instruction_STORAGE": [],  # Treatment instructions data
    "treat_instruction_filename_STORAGE": "",  # Uploaded filename for treatment instructions
    "import_settings_STORAGE": {},  # choices of the last import (see STORAGE_SCHEMA)
    "results_source_STORAGE": {},  # {} = results of NMAstudio (see STORAGE_SCHEMA)
    "cinema_eval_STORAGE": {},  # CINeMA evaluation in NMAstudio (see STORAGE_SCHEMA)
    "analysis_settings_STORAGE": {},  # options of Set up analysis (see STORAGE_SCHEMA); {} = the defaults
}


STORAGE_KEYS = list(STORAGE_SCHEMA.keys())

STORAGESTATE = [State(id, "data") for id in list(STORAGE_SCHEMA.keys())]

# They are located in the dcc.store object in the browser
STORAGEOUTPUT = [
    Output(id, "data", allow_duplicate=True) for id in list(STORAGE_SCHEMA.keys())
]


def __get_state_of(stid):
    STKEYS = [id for id in list(STORAGE_SCHEMA.keys())]
    return STKEYS.index(stid)


def storage_keys():
    return list(STORAGE_SCHEMA.keys())


# get initial type of storage value
def init_type(stkey):
    match STORAGE_SCHEMA[stkey]:
        case "dict":
            stype = dict()
        case "list":
            stype = list()
        case "bl":
            stype = False
        case "int":
            stype = 0
        case "strng":
            stype = "Nothing"
        case "version":
            stype = "2.0"
        case _:
            stype = dict()
    return stype


# Update dcc.Store (it is a list)
def __empty_project():
    return [
        dcc.Store(id="nmastudio-version", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="raw_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="net_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="league_table_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="consistency_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="forest_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="forest_data_prws_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="ranking_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="funnel_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="net_split_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(
            id="net_split_ALL_data_STORAGE", data=None, storage_type=SESSION_TYPE
        ),
        dcc.Store(id="results_ready_STORAGE", data=False, storage_type=SESSION_TYPE),
        dcc.Store(id="effect_modifiers_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="R_errors_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="number_outcomes_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="outcome_names_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="cinema_net_data_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="cinema_net_data_STORAGE2", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="cinema_filename_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="protocol_link_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="publication_link_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="project_title_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="picos_text_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="treat_fullname_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="treat_fullname_filename_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="treat_instruction_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="treat_instruction_filename_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="import_settings_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="results_source_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="cinema_eval_STORAGE", data=None, storage_type=SESSION_TYPE),
        dcc.Store(id="analysis_settings_STORAGE", data=None, storage_type=SESSION_TYPE),
    ]


# Project must be already jsonified
def __load_project(storagium, prjct):
    strg = [prjct.get(label) for label in list(STORAGE_SCHEMA.keys())]
    return strg


# Storage as list passed from State
def __storage_to_dict(storagium):
    return dict(zip(STORAGE_KEYS, storagium))


# Start with empty storage
STORAGE = __empty_project()

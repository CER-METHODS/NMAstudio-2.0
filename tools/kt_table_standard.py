import dash_ag_grid as dag
from tools.utils import fit_header_widths
import os
import pandas as pd
import itertools
import numpy as np
import dash_iconify
import json
import dash_ag_grid as dag
import os
# Get AG Grid license key with fallback for development
AG_GRID_KEY = os.environ.get("AG_GRID_KEY", "")


# Empty placeholder DataFrames for initial layout
# Real data will be populated from STORAGE via callbacks
df = pd.DataFrame(
    {
        "Treatment": [],
        "Reference": [],
        "RR": [],
        "CI_lower": [],
        "CI_upper": [],
        "RR_out2": [],
        "CI_lower_out2": [],
        "CI_upper_out2": [],
        "Certainty_out1": [],
        "Certainty_out2": [],
        "switch": [],
        "index": [],
    }
)

# data = pd.read_csv('db/skt/skt_df_two.csv')
# df = pd.DataFrame(data)
# df["index"] = df.index
# treat_list = np.unique(df.Treatment).tolist()

# combinations = list(itertools.combinations(treat_list, 2))

# treatment = []
# comparator =[]

# for pair in combinations:
#     treatment.append(pair[0])
#     comparator.append(pair[1])

# treat_compare = pd.DataFrame({
#     'treatment': treatment,
#     'comparator': comparator
# })



# df['switch']=np.nan
# df = np.round(df,2)

# df['RR'] = df.apply(lambda row: f"{row['RR']}\n({row['CI_lower']} to {row['CI_upper']})", axis=1)

# df['RR_out2'] = df.apply(lambda row: f"{row['RR_out2']}\n({row['CI_lower_out2']} to {row['CI_upper_out2']})", axis=1)


df_origin = df.copy()

style_certainty = {
    "white-space": "pre",
    "display": "grid",
    "text-align": "center",
    "alignItems": "center",
    "border-left": "solid 0.8px",
}

ColumnDefs_treat_compare = [
   
    {"headerName": "Intervention", 
     "field": "Treatment",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     'cellStyle': {
      #   'background-color': '#a6d4a6bd',
      #   'color':'#04800f',
        'font-weight':'bold'
        }
     },
    
     {"headerName": "Switch", 
      "suppressHeaderMenuButton": True,
     "field": "switch",
     "editable": False,
     "resizable": False,
     "headerComponent": "HeaderWithIcon", 
     "cellRenderer": "DMC_Button",
     "cellRendererParams": {
            # "variant": "text",
            "icon": "subway:round-arrow-3",  # Use 'icon' instead of 'leftIcon' or 'rightIcon'
            "color": "#1f8a8a",
        },
     'cellStyle': {
        'background-color': 'white',
        'white-space': 'pre',
        }
     },

    {"headerName": "Comparator", 
     "field": "Reference",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     'cellStyle': {
      #   'background-color': '#ffc1078a',
      #   'color':'#04800f',
        'white-space': 'pre',
        'font-weight':'bold',
        'border-right': 'solid 0.8px'
        }
     },
     {
        'headerName': 'Pasi90',
        'headerClass': 'center-aligned-group-header',
        "resizable": False,
        'suppressStickyLabel': True,
        'children': [
            {'field': 'RR', 
             'headerName': 'RR',
             "headerComponent": "HeaderWithIcon", 
             "suppressHeaderMenuButton": True},
            # {'field': 'ab_out1', 'headerName': 'Absoute',
            #  'cellStyle': {'line-height': 'normal'}
            #  },
            {'field': 'Certainty_out1',
             "suppressHeaderMenuButton": True, 
             'headerName': 'Confidence\nrating',
             "resizable": False,
             "headerComponent": "HeaderWithIcon",
             "tooltipField": 'Certainty_out1',
             "tooltipComponentParams": { "color": '#d8f0d3'},
             "tooltipComponent": "CustomTooltip2",
             'cellStyle':{
                        "styleConditions": [
                        {"condition": "params.value == 'High'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},   
                        {"condition": "params.value == 'Low'", "style": {"backgroundColor": "#B85042", **style_certainty}},
                        {"condition": "params.value == 'Very low' || params.value == 'Very Low' || params.value == 'very low'", "style": {"backgroundColor": "#c4473a", "color": "#ffffff", **style_certainty}},  # very low: clearly darker than low
                        {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},       
                    ]}
             },
        ]
    },
    {
        'headerName': 'SAE',
        'headerClass': 'center-aligned-group-header',
        "resizable": False,
        'suppressStickyLabel': True,
        'children': [
            {'field': 'RR_out2', 
             'headerName': 'RR',
             "headerComponent": "HeaderWithIcon",
             "suppressHeaderMenuButton": True},
            # {'field': 'ab_out2', 'headerName': 'Absoute',
            #  'cellStyle': {'line-height': 'normal'}},
            {'field':'Certainty_out2', 
             "suppressHeaderMenuButton": True,
             'headerName': 'Certainty',
             "headerComponent": "HeaderWithIcon",
             "tooltipField": 'Certainty_out2',
             "tooltipComponentParams": { "color": '#d8f0d3'},
             "tooltipComponent": "CustomTooltip3",
              'cellStyle':{
                        "styleConditions": [
                        {"condition": "params.value == 'High'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},   
                        {"condition": "params.value == 'Low'", "style": {"backgroundColor": "#B85042", **style_certainty}},
                        {"condition": "params.value == 'Very low' || params.value == 'Very Low' || params.value == 'very low'", "style": {"backgroundColor": "#c4473a", "color": "#ffffff", **style_certainty}},  # very low: clearly darker than low
                        {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},       
                    ]}
             },
        ]
    },
]

treat_compare_grid = dag.AgGrid(
    id="grid_treat_compare",
    className="ag-theme-alpine color-fonts",
    enableEnterpriseModules=True,
    licenseKey=os.environ["AG_GRID_KEY"],
    columnDefs=fit_header_widths(ColumnDefs_treat_compare),
    rowData = df.to_dict("records"),
    dangerously_allow_code=True,
    dashGridOptions = {"rowHeight": 60,
                       "domLayout": "autoHeight",
                       "skipHeaderOnAutoSize": False,
                       },
    defaultColDef={
                    'filter':False,
                    'suppressHeaderMenuButton': True,
                    "floatingFilter": False,
                    "resizable": True,
                    # Use flex to make columns expand to fill available width
                    "flex": 1,
                    "minWidth": 80,
                    "wrapText": True, 
                    # 'autoHeight': True,
                    "enableRowGroup": False,
                    "enableValue": False,
                    "enablePivot": False,
                    'cellStyle': {'white-space': 'pre',
                                  'display': 'grid',
                                  'text-align': 'center',
                                  'align-items': 'center',
                                  'line-height': 'normal'
                                  },
                    "animateRows": False,
                    # "tooltipComponent": "CustomTooltip"
                    },
    # use column flex sizing instead of sizeToFit so columns always fill width
    
    getRowId='params.data.index', 
    # (no "sizeToFit": it squeezed the effect columns and cut the numbers; the starting widths are set by
    #  _kt_summary_widths in pages/knowledge_translation.py) 
    style={ 
           "width": "100%",
           "maxHeight": "1000px",   # set your max
            "overflowY": "auto",    # enable scrolling
            "overflowX": "auto", 
        #    'height':f'{45.5 *30}px'
           }
)
############################# Modal Grid ####################################################

# Empty placeholder DataFrame for modal grid
# Real data will be populated from STORAGE via callbacks
filtered_df = pd.DataFrame(
    {
        "studlab": [],
        "RR_ci": [],
        "sample_size": [],
        "age": [],
        "bmi": [],
        "weight": [],
        "bias": [],
        "link": [],
        "ntc": [],
    }
)

modal_treat_compare = [
   
    {"headerName": "Study", 
     "field": "studlab",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
    #  "cellRenderer": "StudyLink",
     },
     
   #   {"headerName": "NTC", 
   #   "field": "ntc",
   #   "suppressHeaderMenuButton": True,
   #   "editable": False,
   #   "resizable": False,
   #   'cellStyle': {
   #      'background-color': '#ffecb3',
   #      }
   #   },

     {"headerName": "RR", 
     "field": "RR_ci",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     },
     
     {"headerName": "Sample size", 
     "field": "study_size",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     },

     {"headerName": "Age", 
     "field": "age",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     },

     {"headerName": "BMI", 
     "field": "bmi",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     },

     {"headerName": "Weight", 
     "field": "weight",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     },
     
     {"headerName": "Risk of bias", 
     "field": "bias",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     'cellStyle':{
                "styleConditions": [
                {"condition": "params.value == 'High'", "style": {"backgroundColor": "#B85042", **style_certainty}},   
                {"condition": "params.value == 'Low'", "style": {"backgroundColor": "rgb(90, 164, 105)", **style_certainty}},
                {"condition": "params.value == 'Moderate'", "style": {"backgroundColor": "rgb(248, 212, 157)", **style_certainty}},       
                    ]}
     },
]



modal_compare_grid = dag.AgGrid(
    id="modal_treat_compare",
    # className="ag-theme-alpine color-fonts",
    enableEnterpriseModules=True,
    licenseKey=os.environ["AG_GRID_KEY"],
    columnDefs=fit_header_widths(modal_treat_compare),
    rowData = filtered_df.to_dict("records"),
    dangerously_allow_code=True,
    dashGridOptions = {"rowHeight": 60,
                       # empty when no study compares the two interventions head-to-head
                       "overlayNoRowsTemplate": "No study compares these two interventions directly."},
    suppressDragLeaveHidesColumns=False,
    defaultColDef={
                    'filter':True,
                    "floatingFilter": False,
                    "resizable": False,
                    "wrapText": True, 
                    # 'autoHeight': True,
                    "enableRowGroup": False,
                    "enableValue": False,
                    "enablePivot": False,
                    'cellStyle': {'white-space': 'pre',
                                  'display': 'grid',
                                  'text-align': 'center',
                                  'align-items': 'center',
                                  'line-height': 'normal'
                                  },
                    "animateRows": False,
                    # "tooltipComponent": "CustomTooltip"
                    },
    # columnSize="autoSize", 
    # one row per study and comparison (a multi-arm study has several rows in "All studies")
    getRowId="params.data.studlab + '|' + params.data.treat1 + '|' + params.data.treat2", 
    style={ 
        # "width": "100%",
        #    'height':f'{45.5 *30}px'
           }
)





############################# Full names Grid ####################################################
# data_fullname = pd.read_csv('db/skt/fullname.csv')
# fullname_df = pd.DataFrame(data_fullname)

fullname_df = pd.DataFrame(
    {
        "abbreviation": [],
        "fullname": [],
    }
)

modal_fullname_column = [
   
     {"headerName": "Abbreviation", 
     "field": "abbreviation",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     'cellStyle': {
        'background-color': '#ffecb3',
        }
     },

     {"headerName": "Full Name", 
     "field": "fullname",
     "suppressHeaderMenuButton": True,
     "editable": False,
     "resizable": False,
     'cellStyle': {
        'background-color': '#ffecb3',
        }
     }
]


modal_fullname_grid = dag.AgGrid(
    id="modal_fullname",
    # className="ag-theme-alpine color-fonts",
    enableEnterpriseModules=True,
    licenseKey=os.environ["AG_GRID_KEY"],
    columnDefs=fit_header_widths(modal_fullname_column),
    rowData = fullname_df.to_dict("records"),
    dangerously_allow_code=True,
    dashGridOptions = {"rowHeight": 60},
    suppressDragLeaveHidesColumns=False,
    defaultColDef={
                    'filter':True,
                    "floatingFilter": False,
                    "resizable": False,
                    "wrapText": True, 
                    "flex": 1,
                    # 'autoHeight': True,
                    "enableRowGroup": False,
                    "enableValue": False,
                    "enablePivot": False,
                    'cellStyle': {'white-space': 'pre',
                                  'display': 'grid',
                                  'text-align': 'center',
                                  'align-items': 'center',
                                  'line-height': 'normal'
                                  },
                    "animateRows": False,
                    # "tooltipComponent": "CustomTooltip"
                    },
    columnSize="sizeToFit",  
    getRowId='params.data.studlab', 
    style={ 
        # "width": "100%",
        #    'height':f'{45.5 *30}px'
           }
)




# "See all studies" window (tools/layouts_KT.py model_all_studies): every study of the network for one outcome
all_studies_grid = dag.AgGrid(
    id="kt_all_studies_grid",
    enableEnterpriseModules=True,
    licenseKey=os.environ["AG_GRID_KEY"],
    columnDefs=[],
    rowData=[],
    dangerously_allow_code=True,
    dashGridOptions={"rowHeight": 56, "overlayNoRowsTemplate": "No study reports this outcome."},
    defaultColDef={
        "filter": True,
        "sortable": True,
        "wrapText": True,
        "cellStyle": {"white-space": "pre", "display": "grid", "text-align": "center",
                      "align-items": "center", "line-height": "normal"},
    },
    getRowId="params.data.studlab + '|' + params.data.treat1 + '|' + params.data.treat2",
    style={"height": "65vh", "width": "100%"},
)

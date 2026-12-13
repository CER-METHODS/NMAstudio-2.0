# import pandas as pd
# from pandas.api.types import is_numeric_dtype
# import numpy as np
# import dash_bootstrap_components as dbc
# from dash import html


# def get_skt_elements():
#     df = pd.read_csv("db/psoriasis_wide_complete1.csv")
#     num_classes = None
#     i = 0
#     df = df.dropna(subset=[f"TE{i + 1}", f"seTE{i + 1}"])
#     if "treat1_class" and "treat2_class" in df.columns:
#         df_treat = pd.concat([df.treat1.dropna(), df.treat2.dropna()]).reset_index(
#             drop=True
#         )
#         df_class = pd.concat(
#             [df.treat1_class.dropna(), df.treat2_class.dropna()]
#         ).reset_index(drop=True)
#         long_df_class = pd.concat([df_treat, df_class], axis=1).reset_index(drop=True)
#         long_df_class = long_df_class.rename(
#             {long_df_class.columns[0]: "treat", long_df_class.columns[1]: "class"},
#             axis="columns",
#         )
#         if not is_numeric_dtype(long_df_class.columns[1]):
#             long_df_class["class_codes"] = (
#                 long_df_class["class"].astype("category").cat.codes
#             )
#             long_df_class = long_df_class.rename(
#                 {
#                     long_df_class.columns[0]: "treat",
#                     long_df_class.columns[1]: "class_names",
#                     long_df_class.columns[2]: "class",
#                 },
#                 axis="columns",
#             )
#         all_nodes_class = (
#             long_df_class.drop_duplicates()
#             .sort_values(by="treat")
#             .reset_index(drop=True)
#         )
#         num_classes = all_nodes_class["class"].max() + 1
#     sorted_edges = np.sort(df[["treat1", "treat2"]], axis=1)  ## removes directionality
#     df.loc[:, ["treat1", "treat2"]] = sorted_edges
#     edges = df.groupby(["treat1", "treat2"])[f"TE{i + 1}"].count().reset_index()
#     df_n1g = df.rename(columns={"treat1": "treat", f"n1{i + 1}": "n"}).groupby(
#         ["treat"]
#     )
#     df_n2g = df.rename(columns={"treat2": "treat", f"n2{i + 1}": "n"}).groupby(
#         ["treat"]
#     )
#     df_n1, df_n2 = df_n1g.n.sum(), df_n2g.n.sum()
#     all_nodes_sized = df_n1.add(df_n2, fill_value=0)
#     df_n1, df_n2 = df_n1g.rob.value_counts(), df_n2g.rob.value_counts()
#     all_nodes_robs = (
#         df_n1.add(df_n2, fill_value=0).rename(("count")).unstack("rob", fill_value=0)
#     )
#     all_nodes_sized = pd.concat([all_nodes_sized, all_nodes_robs], axis=1).reset_index()

#     if isinstance(all_nodes_sized.columns[2], str):
#         for c in {"1", "2", "3"}.difference(all_nodes_sized):
#             all_nodes_sized[c] = 0
#     elif all_nodes_sized.columns[2] in {1, 2, 3}:
#         for c in {1, 2, 3}.difference(all_nodes_sized):
#             all_nodes_sized[c] = 0
#     elif all_nodes_sized.columns[2] in {1.0, 2.0, 3.0}:
#         for c in {1.0, 2.0, 3.0}.difference(all_nodes_sized):
#             all_nodes_sized[c] = 0

#     all_nodes_robs.drop(
#         columns=[
#             col
#             for col in all_nodes_robs
#             if col not in [1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
#         ],
#         inplace=True,
#     )
#     all_nodes_sized.drop(
#         columns=[
#             col
#             for col in all_nodes_sized
#             if col not in ["treat", "n", "class", 1.0, 2.0, 3.0, 1, 2, 3, "1", "2", "3"]
#         ],
#         inplace=True,
#     )
#     # all_nodes_sized['n_2'] = all_nodes_sized['n']
#     min_size = min(all_nodes_sized["n"])
#     max_size = max(all_nodes_sized["n"])

#     # Calculate the range of 'size'
#     size_range = (max_size - min_size)
    
#     # Normalize the values in 'size' to the range of 10 to 60
  
#     normalized_size = [(s - min_size) / size_range for s in all_nodes_sized.n]
    
#     number = [int(n * 60) + 20 for n in normalized_size]
#     all_nodes_sized["n_2"] = number

#     cy_edges = [
#         {
#             "data": {
#                 "source": source,
#                 "target": target,
#                 "weight": weight * 1
#                 if (len(edges) < 100 and len(edges) > 13)
#                 else weight * 0.75
#                 if len(edges) < 13
#                 else weight * 0.7,
#                 "weight_lab": weight,
#             }
#         }
#         for source, target, weight in edges.values
#     ]
#     # max_trsfrmd_size_nodes = np.sqrt(all_nodes_sized.iloc[:,1].max()) / 70
#     # node_size = float(node_size) if node_size is not None else 0

#     cy_nodes = [
#         {
#             "data": {
#                 "id": target,
#                 "label": target,
#                 "classes": "genesis",
#                 "size": n2,
#                 #   'size': np.power(size,1/4)*8 /( max_trsfrmd_size_nodes-node_size),
#                 "pie1": r1 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
#                 "pie2": r2 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
#                 "pie3": r3 / (r1 + r2 + r3) if not r1 + r2 + r3 == 0 else None,
#             },
#         }
#         for target, size, r1, r2, r3, n2 in all_nodes_sized.values
#     ]

#     return cy_edges + cy_nodes


# def skt_stylesheet(
#     node_size=False,
#     classes=False,
#     edg_col="grey",
#     nd_col="#50a37c",
#     edge_size=False,
#     pie=False,
#     edg_lbl=False,
#     nodes_opacity=1,
#     edges_opacity=0.77,
#     label_size=False,
# ):
#     cmaps_class = ["#50a37c"]
#     default_stylesheet = [
#         {
#             "selector": "node",
#             "style": {
#                 "opacity": nodes_opacity,
#                 "backgroundColor": nd_col,
#                 "node-text-rotation": "autorotate",
#                 "line-color": "black",
#                 "label": "data(label)",
#                 "shape": "circle",
#                 "color": "black",  # "#1b242b"
#                 "font-size": label_size,
#                 "width": 30,
#                 "height": 30,
#                 #    'position':'data(position)'
#             },
#         },
#         {
#             "selector": "edge",
#             "style": {
#                 "curve-style": "bezier",
#                 "width": "data(weight)",
#                 "line-color": edg_col,
#                 "opacity": edges_opacity,
#             },
#         },
#     ]

#     if classes:
#         # default_stylesheet[0]['style'].update({"shape": "triangle"})
#         list_classes = [
#             {
#                 "selector": "." + f"{x}",
#                 "style": {
#                     "backgroundColor": f"{x}",
#                 },
#             }
#             for x in cmaps_class
#         ]
#         for x in list_classes:
#             default_stylesheet.append(x)
#     # if node_size: default_stylesheet[0]['style'].update({"width": "data(size)", "height": "data(size)"})
#     if node_size:
#         default_stylesheet[0]["style"].update(
#             {"width": "data(size)", "height": "data(size)"}
#         )
#     if edge_size:
#         default_stylesheet[1]["style"].update({"width": None})
#     # if edg_col:   default_stylesheet[1]['style'].update({'line-color': edg_col})
#     if edg_lbl:
#         default_stylesheet[1]["style"].update({"label": "data(weight_lab)"})
#     if pie:
#         default_stylesheet[0]["style"].update(
#             {
#                 "pie1BackgroundColor": "#E8747C",
#                 "pie-1-background-size": "mapData(pie3, 0, 1, 0, 100)",
#                 "pie2BackgroundColor": "#f8d49d",  #'#74CBE8',
#                 "pie-2-background-size": "mapData(pie2, 0, 1, 0, 100)",
#                 "pie3BackgroundColor": "#5aa469",
#                 "pie-3-background-size": "mapData(pie1, 0, 1, 0, 100)",
#             }
#         )
#     return default_stylesheet


# def __generate_skt_stylesheet(
#     node,
#     slct_nodesdata,
#     elements,
#     slct_edgedata,
#     dd_nclr=None,
#     dd_eclr=None,
#     custom_nd_clr=None,
#     custom_edg_clr=None,
#     dd_nds=None,
#     dd_egs=None,
# ):
#     """Generate stylesheet for Advanced SKT cytoscape network.

#     Args:
#         node: Tapped node data
#         slct_nodesdata: Selected nodes data
#         elements: Cytoscape elements
#         slct_edgedata: Selected edges data
#         dd_nclr: Node color dropdown value (Default, Risk of Bias, By class, etc.)
#         dd_eclr: Edge color dropdown value
#         custom_nd_clr: Custom node color input
#         custom_edg_clr: Custom edge color input
#         dd_nds: Node size dropdown value (Default, Tot randomized)
#         dd_egs: Edge size dropdown value (Number of studies, No size)

#     Returns:
#         stylesheet: Cytoscape stylesheet
#     """
#     # Default node color
#     DFLT_ND_CLR = "#50a37c"

#     # Apply custom colors if set
#     nodes_color = (
#         (custom_nd_clr or DFLT_ND_CLR)
#         if dd_nclr and dd_nclr != "Default"
#         else DFLT_ND_CLR
#     )
#     edges_color = (
#         (custom_edg_clr or "grey") if dd_eclr and dd_eclr != "Default" else "grey"
#     )

#     # Node and edge size settings
#     node_size = dd_nds or "Default"
#     node_size = node_size == "Tot randomized"
#     edge_size = dd_egs or "Number of studies"
#     edge_size = edge_size == "No size"

#     # Special display modes
#     pie = dd_nclr == "Risk of Bias" if dd_nclr else False
#     cls = dd_nclr == "By class" if dd_nclr else False
#     edg_lbl = dd_eclr == "Add label" if dd_eclr else False

#     FOLLOWER_COLOR, FOLLOWING_COLOR = DFLT_ND_CLR, DFLT_ND_CLR

#     # Build stylesheet using skt_stylesheet helper
#     stylesheet = skt_stylesheet(
#         node_size=node_size,
#         edge_size=edge_size,
#         pie=pie,
#         classes=cls,
#         edg_lbl=edg_lbl,
#         edg_col=edges_color,
#         nd_col=nodes_color,
#         label_size=None,
#     )

#     edgedata = [el["data"] for el in elements if "target" in el["data"].keys()]
#     all_nodes_id = [
#         el["data"]["id"] for el in elements if "target" not in el["data"].keys()
#     ]

#     if slct_nodesdata:
#         selected_nodes_id = [d["id"] for d in slct_nodesdata]
#         all_slct_src_trgt = list(
#             {
#                 e["source"]
#                 for e in edgedata
#                 if e["source"] in selected_nodes_id or e["target"] in selected_nodes_id
#             }
#             | {
#                 e["target"]
#                 for e in edgedata
#                 if e["source"] in selected_nodes_id or e["target"] in selected_nodes_id
#             }
#         )

#         stylesheet = (
#             skt_stylesheet(
#                 node_size=node_size,
#                 edge_size=edge_size,
#                 pie=pie,
#                 classes=cls,
#                 edg_lbl=edg_lbl,
#                 edg_col=edges_color,
#                 nd_col=nodes_color,
#                 nodes_opacity=0.2,
#                 edges_opacity=0.1,
#                 label_size=None,
#             )
#             + [
#                 {
#                     "selector": 'node[id = "{}"]'.format(id),
#                     "style": {
#                         "border-color": "#751225",
#                         "border-width": 5,
#                         "border-opacity": 1,
#                         "opacity": 1,
#                     },
#                 }
#                 for id in selected_nodes_id
#             ]
#             + [
#                 {
#                     "selector": 'edge[id= "{}"]'.format(edge["id"]),
#                     "style": {"opacity": 1, "line-color": edges_color, "z-index": 5000},
#                 }
#                 for edge in edgedata
#                 if edge["source"] in selected_nodes_id
#                 or edge["target"] in selected_nodes_id
#             ]
#             + [
#                 {"selector": 'node[id = "{}"]'.format(id), "style": {"opacity": 1}}
#                 for id in all_nodes_id
#                 if id not in slct_nodesdata and id in all_slct_src_trgt
#             ]
#         )

#     if slct_edgedata:
#         selected_edge_id = [d["id"] for d in slct_edgedata]

#         stylesheet = skt_stylesheet(
#             node_size=node_size,
#             edge_size=edge_size,
#             pie=pie,
#             classes=cls,
#             edg_lbl=edg_lbl,
#             edg_col=edges_color,
#             nd_col=nodes_color,
#             label_size=None,
#         ) + [
#             {
#                 "selector": 'edge[id= "{}"]'.format(id),
#                 "style": {
#                     "opacity": 1,
#                     "line-color": "rgb(165, 74, 97)",
#                     "z-index": 5000,
#                 },
#             }
#             for id in selected_edge_id
#         ]

#     return stylesheet


# def __generate_skt_stylesheet2(node, slct_nodesdata, elements, slct_edgedata):
#     nodes_color = "#50a37c"
#     edges_color = "grey"

#     label_size = None

#     FOLLOWER_COLOR, FOLLOWING_COLOR = "#50a37c", "#50a37c"
#     stylesheet = skt_stylesheet()
#     edgedata = [el["data"] for el in elements if "target" in el["data"].keys()]
#     all_nodes_id = [
#         el["data"]["id"] for el in elements if "target" not in el["data"].keys()
#     ]
#     # text = dbc.Toast([
#     #     html.Span('Click a node to get the information of the corresponding treatment')],
#     #     style={'justify-items': 'center', 'aligin-items': 'center','text-align':'center'}
#     #     )

#     if slct_nodesdata:
#         selected_nodes_id = [d["id"] for d in slct_nodesdata]
#         # treat_select = selected_nodes_id[0]
#         # treat_info = html.Span(treat_select,
#         #                        style={'display': 'grid',
#         #                               'text-align': 'center',
#         #                               'font-weight': 'bold'})
#         # treat_describ = html.Span("ETA (Efalizumab) was a medication for moderate to severe plaque psoriasis, withdrawn in 2009 due to risks like progressive multifocal leukoencephalopathy (PML). It was contraindicated for patients with weakened immune systems or active infections and was administered via weekly injections. ETA is no longer prescribed due to these severe risks.",
#         #                           style={'display': 'grid', 'margin':'2%'}
#         #                           )
#         # text = dbc.Toast([treat_info, treat_describ])
#         all_slct_src_trgt = list(
#             {
#                 e["source"]
#                 for e in edgedata
#                 if e["source"] in selected_nodes_id or e["target"] in selected_nodes_id
#             }
#             | {
#                 e["target"]
#                 for e in edgedata
#                 if e["source"] in selected_nodes_id or e["target"] in selected_nodes_id
#             }
#         )

#         stylesheet = (
#             skt_stylesheet(
#                 edg_col=edges_color,
#                 nd_col=nodes_color,
#                 nodes_opacity=0.2,
#                 edges_opacity=0.1,
#             )
#             + [
#                 {
#                     "selector": 'node[id = "{}"]'.format(id),
#                     "style": {
#                         "border-color": "#751225",
#                         "border-width": 5,
#                         "border-opacity": 1,
#                         "opacity": 1,
#                     },
#                 }
#                 for id in selected_nodes_id
#             ]
#             + [
#                 {
#                     "selector": 'edge[id= "{}"]'.format(edge["id"]),
#                     "style": {"opacity": 1, "line-color": edges_color, "z-index": 5000},
#                 }
#                 for edge in edgedata
#                 if edge["source"] in selected_nodes_id
#                 or edge["target"] in selected_nodes_id
#             ]
#             + [
#                 {"selector": 'node[id = "{}"]'.format(id), "style": {"opacity": 1}}
#                 for id in all_nodes_id
#                 if id not in slct_nodesdata and id in all_slct_src_trgt
#             ]
#         )

#     if slct_edgedata:
#         selected_edge_id = [d["id"] for d in slct_edgedata]

#         stylesheet = skt_stylesheet(
#             edg_col=edges_color, nd_col=nodes_color, label_size=label_size
#         ) + [
#             {
#                 "selector": 'edge[id= "{}"]'.format(id),
#                 "style": {
#                     "opacity": 1,
#                     "line-color": "rgb(165, 74, 97)",
#                     "z-index": 5000,
#                 },
#             }
#             for id in selected_edge_id
#         ]

#     return stylesheet

import pandas as pd
from pandas.api.types import is_numeric_dtype
import numpy as np
import dash_bootstrap_components as dbc, dash_html_components as html
import dash
from assets.COLORS import *
from assets.cytoscape_styleesheeet import get_stylesheet

def get_skt_elements(net_data, out_idx, opts=None):
    """The NMA-KIT network graph of outcome out_idx. opts (the options of the analysis run): the parts of the
    network the analysis did not use greyed (tools/utils.graph_rows, as the Results graph)."""
    from tools.utils import graph_rows, mark_not_analysed
    df = net_data.copy()
    num_classes = None
    i= int(out_idx) if out_idx is not None else 0
    has, marks = graph_rows(df, i, opts)
    df = df[has].copy()
    if "treat1_class" and "treat2_class" in df.columns:
        df_treat = pd.concat([df.treat1.dropna(), df.treat2.dropna()]).reset_index(drop=True)
        df_class = pd.concat([df.treat1_class.dropna(), df.treat2_class.dropna()]).reset_index(drop=True)
        long_df_class = pd.concat([df_treat,df_class], axis=1).reset_index(drop=True)
        long_df_class = long_df_class.rename({long_df_class.columns[0]: 'treat', long_df_class.columns[1]: 'class'}, axis='columns')
        if not is_numeric_dtype(long_df_class.columns[1]):
            long_df_class["class_codes"] = long_df_class['class'].astype("category").cat.codes
            long_df_class = long_df_class.rename({long_df_class.columns[0]: 'treat', long_df_class.columns[1]: 'class_names',
                                                  long_df_class.columns[2]: 'class'},
                                                  axis='columns')
        all_nodes_class = long_df_class.drop_duplicates().sort_values(by='treat').reset_index(drop=True)
        num_classes = all_nodes_class['class'].max()+1 
    sorted_edges = np.sort(df[['treat1', 'treat2']], axis=1)  ## removes directionality
    df.loc[:,['treat1', 'treat2']] = sorted_edges  
    edges = df.groupby(['treat1', 'treat2'])[f"TE{i+1}"].count().reset_index()
    df_n1g = df.rename(columns={'treat1': 'treat', f'n1{i+1}': 'n'}).groupby(['treat'])
    df_n2g = df.rename(columns={'treat2': 'treat', f'n2{i+1}': 'n'}).groupby(['treat'])
    df_n1, df_n2 = df_n1g.n.sum(), df_n2g.n.sum()
    all_nodes_sized = df_n1.add(df_n2, fill_value=0)
    
    # Handle rob columns safely
    if 'rob' in df.columns:
        n1 = df_n1g['rob'].value_counts().unstack(fill_value=0)
        n2 = df_n2g['rob'].value_counts().unstack(fill_value=0)
        # Align indices before adding
        all_idx = all_nodes_sized.index
        n1 = n1.reindex(all_idx, fill_value=0)
        n2 = n2.reindex(all_idx, fill_value=0)
        all_nodes_robs = n1.add(n2, fill_value=0)
    else:
        all_nodes_robs = pd.DataFrame(index=all_nodes_sized.index)
    
    # Build the combined DataFrame properly
    all_nodes_sized = all_nodes_sized.reset_index()
    all_nodes_sized.columns = ['treat', 'n']
    
    if not all_nodes_robs.empty:
        all_nodes_robs = all_nodes_robs.reset_index(drop=True)
        all_nodes_sized = pd.concat([all_nodes_sized, all_nodes_robs], axis=1)

    # Ensure rob columns exist (1, 2, 3 for low, unclear, high risk)
    for c in [1, 2, 3, 1.0, 2.0, 3.0, '1', '2', '3']:
        pass  # Check handled below
    
    # Normalize column check - find which format is used
    existing_cols = set(all_nodes_sized.columns)
    if not any(c in existing_cols for c in [1, 2, 3, 1.0, 2.0, 3.0, '1', '2', '3']):
        # No rob columns exist, add them as zeros
        all_nodes_sized[1] = 0
        all_nodes_sized[2] = 0
        all_nodes_sized[3] = 0
    else:
        # Add missing rob columns based on existing format
        if any(isinstance(c, str) for c in existing_cols if c in ['1', '2', '3']):
            for c in ['1', '2', '3']:
                if c not in all_nodes_sized.columns:
                    all_nodes_sized[c] = 0
        elif any(isinstance(c, float) for c in existing_cols if c in [1.0, 2.0, 3.0]):
            for c in [1.0, 2.0, 3.0]:
                if c not in all_nodes_sized.columns:
                    all_nodes_sized[c] = 0
        else:
            for c in [1, 2, 3]:
                if c not in all_nodes_sized.columns:
                    all_nodes_sized[c] = 0

    # Keep only relevant columns
    keep_cols = ['treat', 'n']
    rob_cols = [c for c in all_nodes_sized.columns if c in [1.0, 2.0, 3.0, 1, 2, 3, '1', '2', '3']]
    keep_cols.extend(rob_cols)
    all_nodes_sized = all_nodes_sized[keep_cols]
    
    # Normalize node sizes
    min_size = min(all_nodes_sized['n'])
    max_size = max(all_nodes_sized['n'])
    size_range = (max_size - min_size) if (max_size - min_size) > 0 else 1
    normalized_size = [(s - min_size) / size_range for s in all_nodes_sized.n]
    number = [int(n * 60) + 20 for n in normalized_size]
    all_nodes_sized['n_2'] = number

    cy_edges = [{'data': {'source': source, 'target': target,
                          'weight': weight * 1 if (len(edges)<100 and len(edges)>13) else weight * 0.75 if len(edges)<13  else weight * 0.7,
                          'weight_lab': weight}}
                for source, target, weight in edges.values]

    # Build cy_nodes - handle variable number of rob columns
    cy_nodes = []
    for row in all_nodes_sized.itertuples(index=False):
        target = row[0]  # treat
        size = row[1]    # n
        n2 = row[-1]     # n_2 (last column)
        
        # Get rob values (columns 2, 3, 4 are the rob columns)
        r1 = row[2] if len(row) > 3 else 0
        r2 = row[3] if len(row) > 4 else 0
        r3 = row[4] if len(row) > 5 else 0
        
        total_rob = r1 + r2 + r3
        cy_nodes.append({
            "data": {
                "id": target,
                "label": target,
                'classes': 'genesis',
                'size': n2,
                'pie1': r1 / total_rob if total_rob > 0 else None,
                'pie2': r2 / total_rob if total_rob > 0 else None,
                'pie3': r3 / total_rob if total_rob > 0 else None
            }
        })

    # intervention classes (for "Grouping by class" and its legend): the same as the Results graph
    # (tools/utils.py get_network_new; the class columns are treat_class1 / treat_class2)
    if "treat_class1" in net_data.columns and "treat_class2" in net_data.columns:
        try:
            from tools.utils import get_network_new
            by_id = {el["data"]["id"]: el for el in get_network_new(net_data, i, opts) if "source" not in el.get("data", {})}
            for node in cy_nodes:
                ref = by_id.get(node["data"]["id"])
                if ref and ref.get("classes"):
                    node["classes"] = ref["classes"]
                    for key in ("n_class", "class_name"):
                        if key in ref["data"]:
                            node["data"][key] = ref["data"][key]
        except Exception as e:  # the graph is still shown, without classes
            print(f"[KT graph] classes: {type(e).__name__}: {e}")

    mark_not_analysed(cy_edges, cy_nodes, marks)
    return cy_edges + cy_nodes




def skt_stylesheet(node_size=False, classes=False, edg_col= 'grey', nd_col='#50a37c', edge_size=False,
                   pie=False, edg_lbl=False, nodes_opacity=1, edges_opacity=0.77,label_size=False):
    cmaps_class = ['#50a37c']
    default_stylesheet = [
        {"selector": 'node',
         'style': {"opacity": nodes_opacity,
                   'background-color': nd_col,
                   'node-text-rotation': 'autorotate',
                   'line-color':'black',
                   'label': "data(label)",
                   'shape':'circle',
                   'color': "black", #"#1b242b"
                   'font-size': label_size,
                   'width':30,
                   'height':30
                #    'position':'data(position)'

                   },
         },
        {"selector": 'edge',
         'style': {"curve-style": "bezier",
                   'width': 'data(weight)',
                   'line-color': edg_col,
                    "opacity": edges_opacity}}]
   

    if classes:
       # default_stylesheet[0]['style'].update({"shape": "triangle"})
       list_classes = [{'selector': '.' + f'{x}',
                        'style': {'background-color': f'{x}',
                                  }} for x in cmaps_class]
       for x in list_classes:
           default_stylesheet.append(x)
    # if node_size: default_stylesheet[0]['style'].update({"width": "data(size)", "height": "data(size)"})
    if node_size: default_stylesheet[0]['style'].update({"width": "data(size)", "height": "data(size)"})
    if edge_size: default_stylesheet[1]['style'].update({"width": None})
    # if edg_col:   default_stylesheet[1]['style'].update({'line-color': edg_col})
    if edg_lbl:   default_stylesheet[1]['style'].update({'label': 'data(weight_lab)'})
    if pie:       default_stylesheet[0]['style'].update({
                                               'pie-1-background-color': '#E8747C',
                                               'pie-1-background-size': 'mapData(pie3, 0, 1, 0, 100)',
                                               'pie-2-background-color': '#f8d49d', #'#74CBE8',
                                               'pie-2-background-size': 'mapData(pie2, 0, 1, 0, 100)',
                                               'pie-3-background-color': '#5aa469',
                                               'pie-3-background-size': 'mapData(pie1, 0, 1, 0, 100)',
         })
    return default_stylesheet




def __generate_skt_stylesheet(node, slct_nodesdata, elements, slct_edgedata,
                             dd_nclr, dd_eclr, custom_nd_clr, custom_edg_clr, dd_nds, dd_egs):

    # ---------- basic guards ----------
    if not isinstance(elements, list):
        elements = []

    nodes_color = (custom_nd_clr or DFLT_ND_CLR) if dd_nclr != 'Default' else DFLT_ND_CLR
    edges_color = (custom_edg_clr or 'grey') if dd_eclr != 'Default' else 'grey'

    node_size = dd_nds or 'Default'
    node_size = node_size == 'Tot randomized'

    edge_size = dd_egs or 'Number of studies'
    edge_size = edge_size == 'No size'

    pie = dd_nclr == 'Risk of Bias'
    cls = dd_nclr == 'By class'
    edg_lbl = dd_eclr == 'Add label'

    FOLLOWER_COLOR, FOLLOWING_COLOR = DFLT_ND_CLR, DFLT_ND_CLR

    # ---------- safe n_class detection ----------
    n_cls = 1
    if cls:
        for el in elements:
            if not isinstance(el, dict):
                continue
            data = el.get("data")
            if isinstance(data, dict) and "n_class" in data:
                n_cls = data.get("n_class", 1)
                break

    # ---------- base stylesheet ----------
    stylesheet = get_stylesheet(
        pie=pie,
        classes=cls,
        n_class=n_cls,
        edg_lbl=edg_lbl,
        edg_col=edges_color,
        nd_col=nodes_color,
        node_size=node_size,
        edge_size=edge_size,
        label_size=None
    )

    # ---------- safe edge + node extraction ----------
    edgedata = []
    all_nodes_id = []

    for el in elements:
        if not isinstance(el, dict):
            continue
        data = el.get("data")
        if not isinstance(data, dict):
            continue

        if "target" in data:
            edgedata.append(data)
        elif "id" in data:
            all_nodes_id.append(data["id"])

    # ---------- selected nodes ----------
    if slct_nodesdata:
        selected_nodes_id = [d.get("id") for d in slct_nodesdata if isinstance(d, dict) and "id" in d]

        all_slct_src_trgt = list(
            {e["source"] for e in edgedata
             if e.get("source") in selected_nodes_id or e.get("target") in selected_nodes_id}
            |
            {e["target"] for e in edgedata
             if e.get("source") in selected_nodes_id or e.get("target") in selected_nodes_id}
        )

        stylesheet = get_stylesheet(
            pie=pie,
            classes=cls,
            n_class=n_cls,
            edg_lbl=edg_lbl,
            edg_col=edges_color,
            nd_col=nodes_color,
            node_size=node_size,
            nodes_opacity=0.2,
            edges_opacity=0.1,
            label_size=None
        ) + [
            {
                "selector": f'node[id = "{id}"]',
                "style": {
                    "border-color": "#751225",
                    "border-width": 5,
                    "border-opacity": 1,
                    "opacity": 1
                }
            }
            for id in selected_nodes_id if id is not None
        ] + [
            {
                "selector": f'edge[id = "{edge.get("id")}"]',
                "style": {
                    "opacity": 1,
                    "line-color": edges_color,
                    "z-index": 5000
                }
            }
            for edge in edgedata
            if edge.get("source") in selected_nodes_id or edge.get("target") in selected_nodes_id
        ] + [
            {
                "selector": f'node[id = "{id}"]',
                "style": {"opacity": 1}
            }
            for id in all_nodes_id
            if id not in selected_nodes_id and id in all_slct_src_trgt
        ]

    # ---------- selected edges ----------
    if slct_edgedata:
        selected_edge_id = [
            d.get("id") for d in slct_edgedata
            if isinstance(d, dict) and "id" in d
        ]

        stylesheet = get_stylesheet(
            pie=pie,
            classes=cls,
            n_class=n_cls,
            edg_lbl=edg_lbl,
            edg_col=edges_color,
            nd_col=nodes_color,
            node_size=node_size,
            label_size=None
        ) + [
            {
                "selector": f'edge[id = "{id}"]',
                "style": {
                    "opacity": 1,
                    "line-color": 'rgb(165, 74, 97)',
                    "z-index": 5000
                }
            }
            for id in selected_edge_id if id is not None
        ]

    return stylesheet



def __generate_skt_stylesheet2(node, slct_nodesdata, elements, slct_edgedata):

    nodes_color = '#50a37c'
    edges_color = 'grey'
   
    label_size=None

    FOLLOWER_COLOR, FOLLOWING_COLOR = '#50a37c', '#50a37c'
    stylesheet = skt_stylesheet()
    edgedata = [el['data'] for el in elements if 'target' in el['data'].keys()]
    all_nodes_id = [el['data']['id'] for el in elements if 'target' not in el['data'].keys()]
    # text = dbc.Toast([
    #     html.Span('Click a node to get the information of the corresponding treatment')],
    #     style={'justify-items': 'center', 'aligin-items': 'center','text-align':'center'}
    #     )

    if slct_nodesdata:
        selected_nodes_id = [d['id'] for d in slct_nodesdata]
        # treat_select = selected_nodes_id[0]
        # treat_info = html.Span(treat_select, 
        #                        style={'display': 'grid', 
        #                               'text-align': 'center',
        #                               'font-weight': 'bold'})
        # treat_describ = html.Span("ETA (Efalizumab) was a medication for moderate to severe plaque psoriasis, withdrawn in 2009 due to risks like progressive multifocal leukoencephalopathy (PML). It was contraindicated for patients with weakened immune systems or active infections and was administered via weekly injections. ETA is no longer prescribed due to these severe risks.",
        #                           style={'display': 'grid', 'margin':'2%'}
        #                           )
        # text = dbc.Toast([treat_info, treat_describ])
        all_slct_src_trgt = list({e['source'] for e in edgedata if e['source'] in selected_nodes_id
                                  or e['target'] in selected_nodes_id}
                                 | {e['target'] for e in edgedata if e['source'] in selected_nodes_id
                                    or e['target'] in selected_nodes_id})

        stylesheet = skt_stylesheet(edg_col=edges_color,
                                    nd_col=nodes_color,
                                    nodes_opacity=0.2, edges_opacity=0.1) + [
                         {"selector": 'node[id = "{}"]'.format(id),
                          "style": {"border-color": "#751225", "border-width": 5, "border-opacity": 1,
                                    "opacity": 1}}
                         for id in selected_nodes_id] + [
                         {"selector": 'edge[id= "{}"]'.format(edge['id']),
                          "style": {'opacity': 1,  "line-color": edges_color,
                                    'z-index': 5000}} for edge in edgedata if edge['source'] in selected_nodes_id
                                                                              or edge['target'] in selected_nodes_id] + [
                         {"selector": 'node[id = "{}"]'.format(id),
                          "style": {"opacity": 1}}
                         for id in all_nodes_id if id not in slct_nodesdata and id in all_slct_src_trgt]

    if slct_edgedata:
        selected_edge_id = [d['id'] for d in slct_edgedata]

        stylesheet = skt_stylesheet(edg_col=edges_color,
                                    nd_col=nodes_color, label_size=label_size) + [
                            {"selector": 'edge[id= "{}"]'.format(id),
                            "style": {'opacity': 1,  "line-color": 'rgb(165, 74, 97)',
                                    'z-index': 5000}} for id in selected_edge_id]


    return stylesheet
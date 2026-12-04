"""Network graph options kept across pages and shared by all network graphs (Results and both NMA-KIT graphs).

Each graph keeps its "Graph Options" choices in hidden holders (layout name, node size, node colour, edge
size, edge colour, custom colours) and two fields (font size, node & edge size). Every change is saved in
one app-wide store (graph_settings_STORAGE, app.py); when a page with a graph opens, its holders are set
from that store. So a change made in one graph (e.g. a layout chosen on Results) is used by the others,
also after changing page or reloading. The positions of dragged nodes are kept the same way by
assets/graph_memory.js.
"""

from dash import Input, Output, State, callback, no_update

# setting -> (component property)
SETTINGS = {
    "layout": "children",
    "node_size": "children",
    "node_colour": "children",
    "edge_size": "children",
    "edge_colour": "children",
    "node_colour_custom": "value",
    "edge_colour_custom": "value",
    "font_size": "value",
    "size_scale": "value",
}


def results_holders():
    return {
        "layout": "graph-layout-dropdown", "node_size": "dd_nds", "node_colour": "dd_nclr",
        "edge_size": "dd_egs", "edge_colour": "dd_eclr", "node_colour_custom": "node_color_input",
        "edge_colour_custom": "edge_color_input", "font_size": "label_size_input", "size_scale": "size_scale_input",
    }


def kt_holders(prefix):
    return {
        "layout": f"{prefix}-graph-layout-dropdown", "node_size": f"{prefix}_nds", "node_colour": f"{prefix}_nclr",
        "edge_size": f"{prefix}_egs", "edge_colour": f"{prefix}_eclr", "node_colour_custom": f"node_color_input_{prefix}",
        "edge_colour_custom": f"edge_color_input_{prefix}", "font_size": f"{prefix}_label_size_input",
        "size_scale": f"{prefix}_size_scale",
    }


def register_graph_settings(graph_id, holders):
    """Save the graph's options when they change, and set them from the store when the graph appears."""
    keys = list(SETTINGS)

    @callback(
        Output("graph_settings_STORAGE", "data", allow_duplicate=True),
        [Input(holders[k], SETTINGS[k]) for k in keys],
        State("graph_settings_STORAGE", "data"),
        prevent_initial_call=True,
    )
    def _save(*args):
        values, stored = args[:-1], args[-1]
        new = dict(stored or {})
        new.update(dict(zip(keys, values)))
        if new == (stored or {}):
            return no_update
        return new

    @callback(
        [Output(holders[k], SETTINGS[k], allow_duplicate=True) for k in keys],
        Input(graph_id, "id"),  # the graph appears (page opened)
        State("graph_settings_STORAGE", "data"),
        prevent_initial_call="initial_duplicate",
    )
    def _restore(_id, stored):
        stored = stored if isinstance(stored, dict) else {}
        return [stored[k] if k in stored and stored[k] is not None else no_update for k in keys]


def register_graph_sync(holders_a, holders_b):
    """Two graphs on the same page (NMA-KIT summary and detailed report): a change of the options of one is
    made in the other at once (the store above only sets them when a page opens)."""
    from dash import ctx
    keys = list(SETTINGS)
    comps = [(holders_a[k], SETTINGS[k]) for k in keys] + [(holders_b[k], SETTINGS[k]) for k in keys]

    @callback(
        [Output(c, p, allow_duplicate=True) for c, p in comps],
        [Input(c, p) for c, p in comps],
        prevent_initial_call=True,
    )
    def _sync(*values):
        n = len(keys)
        out = [no_update] * (2 * n)
        changed = set(ctx.triggered_prop_ids.values())  # several at once after "Reset graph"
        for i, (c, _p) in enumerate(comps):
            if c not in changed:
                continue
            j = i + n if i < n else i - n  # the same setting of the other graph
            if comps[j][0] in changed:
                continue  # both set at once (page opened: both from the store)
            if values[j] != values[i]:
                out[j] = values[i]
        return out

"""Small reusable UI pieces in the modern theme (styles: assets/theme.css)."""

from dash import html


def empty_state(eyebrow, title, text, steps=None, button_label="Go to Setup", button_href="/setup"):
    """Centered message card shown when a page has nothing to display yet.

    steps: optional list of short strings, shown as a numbered "how to get here" list.
    """
    children = [
        html.Span(eyebrow, className="ui-eyebrow"),
        html.H2(title, className="ui-heading"),
        html.P(text, className="ui-intro"),
    ]
    if steps:
        children.append(
            html.Ol([html.Li(step) for step in steps], className="ui-empty-steps")
        )
    children.append(
        html.Div(
            html.A(button_label, href=button_href, className="ui-button"),
            className="ui-empty-actions",
        )
    )
    return html.Div(html.Div(children, className="ui-empty-card"), className="ui-empty-state")


def panel_action(icon, label, elem_id, style=None):
    """Labelled action button (download / expand / reduce) used in the Results boxes and on the
    NMA-KIT page. Callbacks show/hide these by setting `display` on the outer link, so the icon
    and label sit in an inner span. Styles: .panel-action in assets/results.css."""
    return html.A(
        html.Span([html.Img(src=icon, alt=""), html.Span(label)], className="panel-action-inner"),
        id=elem_id,
        className="panel-action",
        role="button",
        **({"style": style} if style else {}),
    )


# ---------- one toolbar for every figure (Results boxes, NMA-KIT, pop-up windows) ----------
# Buttons kept: download as PNG (white background, assets/results_figures.js), zoom (drag), zoom in,
# zoom out, reset view; double-click also resets. The other Plotly tools are removed everywhere.
GRAPH_MODEBAR_REMOVE = [
    "pan2d", "select2d", "lasso2d", "autoScale2d", "toggleSpikelines",
    "hoverClosestCartesian", "hoverCompareCartesian", "toggleHover", "resetViews",
    "sendDataToCloud", "zoom3d", "pan3d", "orbitRotation", "tableRotation",
    "resetCameraDefault3d", "resetCameraLastSave3d", "hoverClosest3d",
]


def graph_config(filename, editable=False, edits=None):
    """dcc.Graph config used by every figure of the app (same toolbar and download everywhere)."""
    cfg = {
        "displayModeBar": False,             # no Plotly toolbar: Download and +/- buttons next to the graph
        "displaylogo": False,
        "scrollZoom": False,                 # the mouse wheel scrolls the page
        "doubleClick": "reset",
        "modeBarButtonsToRemove": GRAPH_MODEBAR_REMOVE,
        "toImageButtonOptions": {"format": "png", "filename": filename, "scale": 3},
    }
    if editable:
        cfg["editable"] = True
        if edits:
            cfg["edits"] = edits
    return cfg


# ---------- the same graph buttons everywhere: one Download + zoom in / zoom out ----------
# (Plotly's own toolbar is switched off in graph_config; the buttons work through
#  assets/graph_tools.js, which finds the graph from the data-* attributes)
def zoom_buttons(target):
    """"+" / "−" buttons zooming a graph. target: "box" (the graphs of the box the buttons are in) or a
    CSS selector of the graph (a Plotly graph or a network graph)."""
    attrs = {"data-zoom-target": target}
    return html.Span(
        [
            html.Button("+", type="button", className="panel-action panel-zoom", title="Zoom in",
                        **{"data-zoom": "in"}, **attrs),
            html.Button("−", type="button", className="panel-action panel-zoom", title="Zoom out",
                        **{"data-zoom": "out"}, **attrs),
        ],
        className="panel-zoom-group",
        **{"data-zoom-group": target},
    )


def graph_download_button(target, filename):
    """"Download" button (same look as the other Download buttons) for one Plotly graph: PNG, white
    background. target: CSS selector of the graph."""
    return html.A(
        html.Span([html.Img(src="/assets/icons/download.png", alt=""), html.Span("Download")],
                  className="panel-action-inner"),
        className="panel-action", role="button", title="Download the graph (PNG)",
        **{"data-download-target": target, "data-download-name": filename},
    )


# ---------- choice between two options (e.g. Box plot / Scatter plot): one segmented control everywhere ----------
# Same look as the Mean / Median choice of NMA-KIT (.nma-seg in assets/theme.css). The value is False for the
# first option and True for the second, as with the switches it replaces, so the callbacks do not change.
def two_way(elem_id, left, right, value=False, persistence=False, disabled_right=False):
    from dash import dcc
    return dcc.RadioItems(
        id=elem_id,
        options=[{"label": left, "value": False}, {"label": right, "value": True, "disabled": disabled_right}],
        value=value,
        inline=True,
        className="nma-seg",
        **({"persistence": True, "persistence_type": "local"} if persistence else {}),
    )

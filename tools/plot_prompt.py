"""Shared look for the messages shown inside empty graphs ("click a node to see ...").

Use as the style of a Plotly annotation:  {"text": prompt_text("..."), **PROMPT_STYLE, ...}
Same red-orange as the notes elsewhere in the app (see .ui-note in assets/theme.css).
"""

PROMPT_STYLE = {
    "font": {"size": 15, "color": "#1d2b3a",
             "family": '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'},
    "bgcolor": "#fdeee9",
    "bordercolor": "#f2836b",
    "borderwidth": 1.5,
    "borderpad": 16,
    "align": "center",
    # shown on the page as a funnel-style note (assets/results_figures.js); this box is the fallback
    "name": "nma-prompt",
}


def prompt_text(text):
    """Message with a leading info symbol, in the colour of the app's info icons."""
    return '<span style="color:#f2836b"><b>ⓘ</b></span>  ' + text


def empty_prompt_figure(text):
    """Blank figure (no axes) showing only the prompt, for graphs with nothing selected yet."""
    import plotly.graph_objects as go

    fig = go.Figure()
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        margin=dict(l=20, r=20, t=20, b=20),
        annotations=[{"text": prompt_text(text), **PROMPT_STYLE,
                      "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5, "showarrow": False}],
    )
    return fig

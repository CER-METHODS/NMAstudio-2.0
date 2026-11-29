import dash_bootstrap_components as dbc
from dash import Input, Output, State, html, dcc


def __info_modal(infoid, infotitle, infotxt, direction="right"):
    """Info button ("i", same look as the notes on the setup page) that opens an explanation window.
    Styles: .nma-help-button and .nma-help-modal in assets/theme.css.
    Component ids (open-body-*, close-body-*, modal-body-*) are used by callbacks."""
    infomodal = html.Div(
        [
            html.Button(
                "i",
                id=f"open-body-{infoid}",
                n_clicks=0,
                className="nma-help-button",
                title="More information",
            ),
            dbc.Modal(
                [
                    dbc.ModalHeader(
                        html.Div(
                            [
                                html.Span("Help", className="ui-eyebrow"),
                                html.H2(infotitle, className="nma-modal-title"),
                            ]
                        )
                    ),
                    dbc.ModalBody(infotxt),
                    dbc.ModalFooter(
                        html.Button(
                            "Close",
                            id=f"close-body-{infoid}",
                            className="ui-button",
                            n_clicks=0,
                        )
                    ),
                ],
                id=f"modal-body-{infoid}",
                scrollable=True,
                centered=True,
                is_open=False,
                modal_class_name="nma-modal nma-help-modal",
            ),
        ],
        # no float: the button stays next to the item it explains (direction kept for compatibility)
        className="nma-help",
        style={"display": "inline-flex", "alignItems": "center", "verticalAlign": "middle"},
    )
    return infomodal


# Keep the old function name for backward compatibility
def InfoModal(infoid, infotitle, infotxt):
    return __info_modal(infoid, infotitle, infotxt)

import dash_bootstrap_components as dbc
import dash_daq as daq
from dash import Input, Output, State, html, dcc, clientside_callback
# from assets.Tabs.saveload_modal_button import saveload_modal

NMASTUDIO_LOGO = "/assets/logos/NMAstudio_bold.png"
NMA_KIT_LOGO = "/assets/logos/nma_kit_logo.png"  # shown in the header on the NMA-KIT page
CRESS_LOGO = "/assets/logos/CRESS_logo.png"
UP_LOGO = "/assets/logos/logo_universite_paris.jpg"


def __nav_link(label, href, link_id=None, active="exact"):
    kwargs = {"id": link_id} if link_id else {}
    return dbc.NavLink(
        label,
        href=href,
        external_link=True,
        active=active,  # adds the "active" class on the current page ("partial": also its sub-pages)
        className="nma-header-link",
        **kwargs,
    )


def Navbar():
    """App header: logo on the left, page links on the right.
    Styles: assets/header.css (colours from assets/theme.css)."""
    return html.Header(
        [
            html.Div(
                [
                    html.A(
                        html.Div(
                            html.Img(src=NMASTUDIO_LOGO, className="nma-header-logo-img", alt="NMAstudio",
                                     id="nma-header-logo"),
                            className="namstudio-logo nma-header-logo",
                        ),
                        href="/",
                        title="NMAstudio home",
                    ),
                    # NMA-KIT and About pages only: the NMA-KIT logo to the right of NMAstudio's (an image, not a link)
                    html.Img(alt="NMA-KIT", id="nma-header-kit-logo", **{"data-src": NMA_KIT_LOGO},   # (loaded when shown: lazy_images.js)
                             className="nma-header-kit-logo", style={"display": "none"}),
                ],
                className="nma-header-logos",
            ),
            # Browser compatibility warning - shown to non-Chrome users
            # The browser-warning.js script in assets/ will show this for non-Chrome browsers
            html.Div(
                [
                    html.Span("Warning: ", style={"fontWeight": "bold"}),
                    html.Span(
                        "For the best experience, please use Google Chrome. "
                        "Some features may not work properly in other browsers (Firefox, Safari, Edge)."
                    ),
                ],
                id="browser-warning",
                className="browser-warning",
                style={"display": "none"},  # shown by browser-warning.js
            ),
            html.Nav(
                [
                    __nav_link("Home", "/"),
                    __nav_link("Setup", "/setup"),
                    __nav_link("Results", "/results"),
                    # /cinema, or the evaluation page once an evaluation exists (nav_cinema_link below)
                    __nav_link("CINeMA", "/cinema", link_id="nav_cinema", active="partial"),
                    __nav_link("NMA-KIT", "/knowledge-translation", link_id="skt_button"),
                    __nav_link("About", "/about"),
                    __nav_link("News & Contact", "/contact"),
                ],
                className="nma-header-nav",
            ),
        ],
        className="nma-header",
    )


# the header logos: NMAstudio's on every page (link to Home), larger on Home only (class "is-compact" on
# the other pages, assets/header.css); on the NMA-KIT and About pages also NMA-KIT's on its right
clientside_callback(
    """
    function(path) {
        path = path || '/';
        // NMA-KIT logo next to NMAstudio's: on the NMA-KIT and About pages
        var kit = path.indexOf('/knowledge-translation') === 0 || path.indexOf('/about') === 0;
        var home = path === '/' || path === '';
        return [kit ? {} : {display: 'none'}, 'nma-header-logo-img' + (home ? '' : ' is-compact')];
    }
    """,
    Output("nma-header-kit-logo", "style"),
    Output("nma-header-logo", "className"),
    Input("url", "pathname"),
)


# The CINeMA link: straight to the evaluation page (/cinema/evaluation) once a CINeMA evaluation has been made in
# NMAstudio, else the CINeMA page (where the reports can also be uploaded; "Back to CINeMA options" still leads there).
# Shown as the current page on both.
from dash import callback


@callback(
    Output("nav_cinema", "href"),
    Output("nav_cinema", "active"),
    Input("url", "pathname"),
    Input("cinema_eval_STORAGE", "data"),
)
def nav_cinema_link(pathname, cinema):
    done = False
    if isinstance(cinema, dict):
        done = bool(cinema.get("split") or cinema.get("est") or cinema.get("rb") or cinema.get("report")
                    or cinema.get("swd") or any((cinema.get(d) or {}) for d in ("sl", "ind", "imp", "het", "inc")))
    return ("/cinema/evaluation" if done else "/cinema"), str(pathname or "").startswith("/cinema")

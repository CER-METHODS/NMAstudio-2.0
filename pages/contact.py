"""News & Contact page (/contact): the news of NMAstudio (tools/news.py), then a form whose message is opened in the
user's email program (mailto:) to the address below, or copied to the clipboard; nothing is sent or stored by
NMAstudio (clientside callbacks only).
Styles: assets/contact.css (shared pieces from assets/theme.css)."""

import dash
from dash import html, dcc, Input, Output, State, clientside_callback

dash.register_page(__name__, path="/contact", name="News & Contact")

CONTACT_EMAIL = "anna.chaimani@medisin.uio.no"

SUBJECTS = [
    "Bug identified",
    "New feature suggestion",
    "Problem with the data import",
    "Collaboration or training",
    "Other",
]


def _news():
    """The news by month, from the newest to the oldest (tools/news.py)."""
    import datetime
    from tools.news import NEWS, SHOWN

    def month(m):
        try:
            when = datetime.date.fromisoformat(m["month"] + "-01").strftime("%B %Y")
        except (KeyError, ValueError):
            when = str(m.get("month", ""))
        items = []
        for n in m.get("items") or []:
            link = ([" ", html.A(n.get("link_text") or "More", href=n["link"], target="_blank",
                                 className="news-link")] if n.get("link") else [])
            items.append(html.Li([html.B(n.get("title", "")), html.Span([n.get("text", "")] + link)],
                                 className="news-item"))
        return html.Div([html.H4(when, className="news-month"), html.Ul(items, className="news-list")],
                        className="news-block")
    # (from the newest to the oldest: the months, and the items of each month, written from the oldest in NEWS)
    months = [dict(m, items=list(reversed(m.get("items") or [])))
              for m in sorted(NEWS, key=lambda m: m.get("month", ""), reverse=True)]
    if not months:
        return None
    shown, older = months[:SHOWN], months[SHOWN:]
    return html.Div([
        html.H3("What's new", className="news-heading"),
        *[month(m) for m in shown],
        html.Details([html.Summary("Older news"), *[month(m) for m in older]], className="news-older")
        if older else None,
    ], className="ui-card news-card")


def _field(label, control, required=False, hint=None):
    return html.Div(
        [html.Label([label] + ([html.Span(" *", className="ui-required", title="Required")] if required else []),
                    className="contact-label")]
        + [control]
        + ([html.Div(hint, className="contact-hint")] if hint else []),
        className="contact-field",
    )


layout = html.Div(
    [
        html.Div(
            html.Div(
                [
                    html.Span("News & Contact", className="ui-eyebrow"),
                    html.H2("News and contact", className="ui-heading"),
                    html.P("What is new in NMAstudio, and how to reach us: found a bug, have an idea for a new "
                           "feature or a question about NMAstudio or NMA-KIT? The form below opens a new email in "
                           "your email program with your message, ready to send.", className="ui-intro"),
                ],
                className="ui-hero-text",
            ),
            className="ui-hero ui-hero-compact",
        ),
        _news(),
        html.Div(
            [
                html.H3("Contact us", className="news-heading"),
                _field("Subject", dcc.Dropdown(id="contact_subject",
                                               options=[{"label": s, "value": s} for s in SUBJECTS],
                                               value=None, placeholder="Choose a subject...", clearable=False,
                                               searchable=False, className="ui-dropdown contact-subject"),
                       required=True),
                # "Other": what it is about (shown with Other only)
                html.Div(_field("Please specify", dcc.Input(id="contact_other", type="text",
                                                            placeholder="What is your message about?",
                                                            className="ui-input contact-input"), required=True),
                         id="contact_other_row", style={"display": "none"}),
                html.Div([
                    _field("Your name", dcc.Input(id="contact_name", type="text", placeholder="Name",
                                                  className="ui-input contact-input"), required=True),
                    _field("Your email", dcc.Input(id="contact_email", type="email", placeholder="name@example.org",
                                                   className="ui-input contact-input"), required=True),
                ], className="contact-row"),
                _field("Message", dcc.Textarea(id="contact_message", className="contact-message",
                                               placeholder="Describe the bug (what you did, what you expected, what "
                                                           "happened) or your suggestion."),
                       required=True),
                html.Div([
                    html.Button("Open and send", id="contact_send", n_clicks=0,
                                className="ui-button ui-button-accent"),
                    html.Button("Copy message", id="contact_copy", n_clicks=0, className="ui-button-secondary"),
                ], className="contact-buttons"),
                html.Div(id="contact_status", className="contact-status"),
            ],
            className="ui-card contact-card",
        ),
        dcc.Store(id="contact_to", data=CONTACT_EMAIL),
    ],
    className="nma-modern nma-contact",
)


# the message: opened in the email program (mailto:), or copied; the subject and the message are required
clientside_callback(
    """
    function(nSend, nCopy, subject, name, email, message, to, other) {
        var ctx = window.dash_clientside.callback_context;
        if (!ctx.triggered.length || !ctx.triggered[0].value) { return window.dash_clientside.no_update; }
        var trig = ctx.triggered[0].prop_id.split('.')[0];
        var missing = [];
        if (!subject) { missing.push('a subject'); }
        if (subject === 'Other' && !(other || '').trim()) { missing.push('what your message is about'); }
        if (!(name || '').trim()) { missing.push('your name'); }
        if (!(email || '').trim()) { missing.push('your email'); }
        if (!(message || '').trim()) { missing.push('your message'); }
        if (missing.length) {
            return 'Please give ' + missing.join(', ').replace(/, ([^,]*)$/, ' and $1') + '.';
        }
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
            return 'Please check your email address (e.g. name@example.org).';
        }
        var body = (message || '').trim() + '\\n\\n--\\n' + ((name || '').trim() || '') +
                   ((email || '').trim() ? ' <' + email.trim() + '>' : '') + '\\nSent from the NMAstudio contact page';
        var title = 'NMAstudio: ' + subject + (subject === 'Other' ? ' \u2013 ' + other.trim() : '');
        if (trig === 'contact_copy') {
            var text = 'To: ' + to + '\\nSubject: ' + title + '\\n\\n' + body;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text);
                return 'The message is copied: paste it in a new email to ' + to + '.';
            }
            return 'Copying is not available in this browser: select the message above and copy it.';
        }
        var url = 'mailto:' + to + '?subject=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(body);
        if (url.length > 1900) {
            return 'The message is too long to be opened in your email program: use “Copy message” and ' +
                   'paste it in a new email to ' + to + '.';
        }
        window.location.href = url;
        return 'Your email program opens with the message: check it and click Send. (If nothing opens, use ' +
               '“Copy message”.)';
    }
    """,
    Output("contact_status", "children"),
    Input("contact_send", "n_clicks"),
    Input("contact_copy", "n_clicks"),
    State("contact_subject", "value"),
    State("contact_name", "value"),
    State("contact_email", "value"),
    State("contact_message", "value"),
    State("contact_to", "data"),
    State("contact_other", "value"),
    prevent_initial_call=True,
)


# "Other": the field to say what the message is about
clientside_callback(
    """
    function(subject) {
        return subject === 'Other' ? {} : {display: 'none'};
    }
    """,
    Output("contact_other_row", "style"),
    Input("contact_subject", "value"),
)

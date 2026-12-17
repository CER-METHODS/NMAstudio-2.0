"""Waiting for R: the message "your analysis is waiting" in the analysis window.

The R session of an app process is shared by every user, one computation at a time (tools/utils.R_LOCK). When a
request of a user has to wait for the computation of another user, R_LOCK writes a file here (mark) and removes it
when the request gets R (unmark). The analysis window polls (analysis_queue_poll) and shows a message while there is
such a file for the user.

- The user is told apart by the cookie nma_cid (set by assets/client_id.js).
- The files are in a folder (BASE), so that every process of the app (gunicorn workers) sees them; files of processes
  that do not exist any more are ignored and removed.
"""

import os
import re
import tempfile
import threading
import time

from dash import Input, Output, State, callback, html, no_update

BASE = os.path.join(os.environ.get("NMASTUDIO_SIDDE_DIR") or tempfile.gettempdir(), "nmastudio_rqueue")
_CID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def client_id():
    """The id of the user's browser (cookie nma_cid), or None (no request, e.g. at start-up, or no cookie)."""
    try:
        from flask import has_request_context, request
        if not has_request_context():
            return None
        cid = request.cookies.get("nma_cid") or ""
    except (ImportError, RuntimeError):
        return None
    return cid if _CID.match(cid) else None


def mark(cid):
    """The request of user cid waits for R: its file (removed by unmark), with the time it started to wait and the
    number of users ahead of it (update)."""
    try:
        os.makedirs(BASE, exist_ok=True)
        path = os.path.join(BASE, f"{cid}.{os.getpid()}.{threading.get_ident()}")
        with open(path, "w") as f:
            f.write(str(time.time()))
        return path
    except OSError:
        return None


def update(path, ahead):
    """The number of users ahead of the waiting request (written by R_LOCK each time the queue moves)."""
    try:
        with open(path) as f:
            since = f.read().split()[0]
        with open(path, "w") as f:
            f.write(f"{since} {int(ahead)}")
    except (OSError, IndexError, ValueError):
        pass


def unmark(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def waiting_info(cid):
    """The oldest waiting request of user cid: (when it started to wait (time.time()), the number of users ahead of it
    or None), or (None, None) when the user is not waiting."""
    if not cid:
        return None, None
    best = (None, None)
    try:
        names = os.listdir(BASE)
    except OSError:
        return best
    for name in names:
        parts = name.split(".")
        if len(parts) != 3 or parts[0] != cid:
            continue
        path = os.path.join(BASE, name)
        if not parts[1].isdigit() or not _alive(int(parts[1])):
            unmark(path)
            continue
        try:
            with open(path) as f:
                vals = f.read().split()
            t = float(vals[0]) if vals else os.path.getmtime(path)
            ahead = int(vals[1]) if len(vals) > 1 else None
        except (OSError, ValueError):
            continue
        if best[0] is None or t < best[0]:
            best = (t, ahead)
    return best


def waiting_since(cid):
    """When the oldest waiting request of user cid started to wait (time.time()), or None."""
    return waiting_info(cid)[0]


# ---------- the analysis window ----------

@callback(
    Output("analysis_queue_poll", "disabled"),
    Input("modal_data_checks", "is_open"),
)
def queue_poll_on(is_open):
    return not is_open


@callback(
    Output("analysis_queue_note", "children"),
    Input("analysis_queue_poll", "n_intervals"),
    Input("modal_data_checks", "is_open"),
    State("analysis_queue_note", "children"),
)
def queue_note(_n, is_open, shown):
    since, ahead = waiting_info(client_id()) if is_open else (None, None)
    if since is None:
        return None if shown else no_update
    minutes = int((time.time() - since) // 60)
    so_far = f" (waiting for {minutes} min)" if minutes >= 1 else ""
    if ahead and ahead > 1:
        text = (f"Other analyses are running on the server: {ahead} are ahead of yours{so_far}. Your analysis is in "
                "the queue (first come, first served) and will continue automatically when its turn comes; please "
                "keep this window open.")
    else:
        text = (f"Another analysis is running on the server{so_far}. Your analysis is next in the queue and will "
                "continue automatically as soon as that has finished; please keep this window open.")
    return html.Div([html.Span("i", className="ui-note-icon"), html.Div(text, className="sidde-text")],
                    className="ui-note sidde-status nma-queue-note")

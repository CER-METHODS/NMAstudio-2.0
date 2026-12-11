"""Split of direct and indirect evidence by SIDDE in its own R process.

SIDDE refits the network meta-analysis for every design and can take very long (hours for networks with many
designs). The R session of the app is shared by every user (tools/utils.R_LOCK), so "Run analysis" does not run it:
it shows no split of direct and indirect evidence for the outcome (R nma_split with split_defer), and SIDDE is started here in a separate
Rscript process (R_Codes/sidde_job.R). The Results page shows "SIDDE running..." and the tables of direct and indirect evidence are put
in net_split_data_STORAGE / net_split_ALL_data_STORAGE when it has finished.

- One SIDDE job runs on the server at a time (MAX_RUNNING); the others wait.
- After the time limit chosen on Set up analysis (15-30 minutes) the user is asked: keep waiting (up to HARD_LIMIT
  minutes), back-calculation (not for Mantel-Haenszel / NCH), or no split of direct and indirect evidence.
- Jobs nobody polls any more (page closed, project reset) are stopped after STALE seconds.

Store sidde_jobs_STORAGE: {"fp": data fingerprint, "jobs": {outcome index: {"id", "name", "mh", "limit", "state",
"elapsed", "msg"}}}; state: "queued" | "running" | "ask" | "timeout" | "backcalc" | "done" | "none" | "error".
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

import pandas as pd
from dash import ALL, Input, Output, State, callback, ctx, html, no_update
from dash.exceptions import PreventUpdate

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(APP_DIR, "R_Codes", "sidde_job.R")
MAX_RUNNING = 1          # SIDDE jobs running at the same time on the server
HARD_LIMIT = 30          # minutes: SIDDE is never run longer
STALE = 120              # seconds without a poll: the job is stopped
LIMITS = (15, 20, 25, 30)
MINUTE = float(os.environ.get("NMASTUDIO_SIDDE_MINUTE", 60))   # seconds in a minute (shorter only for testing)
DEFAULT_LIMIT = 15

_JOBS = {}
_LOCK = threading.Lock()
_R = {}


def fingerprint(net_data):
    """A key of the data analysed (the results of a job are kept only for these data)."""
    nd = net_data if isinstance(net_data, dict) else {}
    return hashlib.md5(str(nd.get("data") or "").encode("utf-8")).hexdigest()[:12]


def _rscript():
    """Rscript of the R used by the app, with its library paths (netmeta of the app)."""
    if not _R:
        import rpy2.robjects as ro
        from tools.utils import R_LOCK
        with R_LOCK:
            _R["bin"] = str(ro.r('file.path(R.home("bin"), "Rscript")')[0])
            _R["libs"] = str(ro.r('paste(.libPaths(), collapse = .Platform$path.sep)')[0])
    return _R["bin"], _R["libs"]


def _start(job):
    rscript, libs = _rscript()
    env = dict(os.environ, R_LIBS=libs)
    log = open(os.path.join(job["dir"], "log.txt"), "w")
    job["proc"] = subprocess.Popen([rscript, SCRIPT, job["dir"], APP_DIR], stdout=log, stderr=subprocess.STDOUT,
                                   env=env, cwd=APP_DIR)
    job["started"] = time.time()
    job["state"] = "running" if job["mode"] == "sidde" else "backcalc"


def _stop(job):
    p = job.get("proc")
    if p is not None and p.poll() is None:
        try:
            p.kill()
        except OSError:
            pass


def _drop(job_id):
    job = _JOBS.pop(job_id, None)
    if job:
        _stop(job)
        shutil.rmtree(job["dir"], ignore_errors=True)


def _refresh(job):
    """The state of a job from its process."""
    if job["state"] not in ("running", "ask", "backcalc"):
        return
    p = job.get("proc")
    if p is None:
        return
    if p.poll() is None:
        elapsed = time.time() - job["started"]
        if elapsed > HARD_LIMIT * MINUTE + 120:      # (R stops SIDDE itself at HARD_LIMIT; this one is a safeguard)
            _stop(job)
            job["state"] = "timeout"
        elif job["state"] == "running" and elapsed > job["ask_after"] * MINUTE:
            job["state"] = "ask"
        return
    try:
        txt = open(os.path.join(job["dir"], "status")).read().strip()
    except OSError:
        txt = "error the R process stopped"
    if txt == "done":
        job["state"] = "done"
    elif txt == "timeout":
        job["state"] = "timeout"
    else:
        job["state"], job["msg"] = "error", txt[6:].strip()[:200]


def _schedule():
    now = time.time()
    for jid, job in list(_JOBS.items()):
        if now - job["last_poll"] > STALE:
            _drop(jid)
    for job in _JOBS.values():
        _refresh(job)
    running = sum(1 for j in _JOBS.values() if j["state"] in ("running", "ask") and j["mode"] == "sidde")
    for job in sorted(_JOBS.values(), key=lambda j: j["created"]):
        if job["state"] == "queued" and (job["mode"] != "sidde" or running < MAX_RUNNING):
            _start(job)
            if job["mode"] == "sidde":
                running += 1


def submit(df, i, opts, mode="sidde", ask_after=DEFAULT_LIMIT, method=None):
    """A job for outcome i of the data df (the data of the analysis), with the options of the outcome; returns its
    id. mode "backcalc": back-calculation (SIDE) (after SIDDE took too long), started at once."""
    from tools.utils import _process_rob_column
    d = tempfile.mkdtemp(prefix="nmastudio_sidde_")
    _process_rob_column(df).reset_index(drop=True).to_csv(os.path.join(d, "data.csv"), index=False)
    opts = {k: str(v) for k, v in (opts or {}).items() if v not in (None, "") and k != "split_defer"}
    with open(os.path.join(d, "job.json"), "w") as f:
        json.dump({"i": int(i), "opts": opts, "mode": mode, "limit": HARD_LIMIT * MINUTE,
                   "method": method or "Back-calculation (SIDDE took too long)"}, f)
    jid = uuid.uuid4().hex[:12]
    now = time.time()
    with _LOCK:
        _JOBS[jid] = {"id": jid, "dir": d, "mode": mode, "state": "queued", "created": now, "last_poll": now,
                      "ask_after": min(max(int(ask_after or DEFAULT_LIMIT), LIMITS[0]), HARD_LIMIT), "msg": ""}
        _schedule()
    return jid


def status(jid):
    """{"state", "elapsed" (seconds), "msg"} of a job ("unknown": no longer there)."""
    with _LOCK:
        job = _JOBS.get(jid)
        if job is None:
            return {"state": "unknown", "elapsed": 0, "msg": ""}
        job["last_poll"] = time.time()
        _schedule()
        started = job.get("started")
        return {"state": job["state"], "elapsed": int(time.time() - started) if started else 0, "msg": job["msg"]}


def keep_alive(jid):
    with _LOCK:
        if jid in _JOBS:
            _JOBS[jid]["last_poll"] = time.time()


def keep_waiting(jid):
    """The user keeps waiting: SIDDE goes on up to HARD_LIMIT minutes."""
    with _LOCK:
        job = _JOBS.get(jid)
        if job and job["state"] == "ask":
            job["ask_after"] = HARD_LIMIT + 10   # (asked again only when R stops it at HARD_LIMIT)
            job["state"] = "running"


def result(jid):
    """The tables of direct and indirect evidence of a finished job (as JSON, orient split), and the job removed."""
    with _LOCK:
        job = _JOBS.get(jid)
        if job is None:
            return None
        try:
            ns = pd.read_csv(os.path.join(job["dir"], "netsplit.csv"))
            ns_all = pd.read_csv(os.path.join(job["dir"], "netsplit_all.csv"))
        except (OSError, ValueError):
            return None
        finally:
            _drop(jid)
    return ns.to_json(orient="split"), ns_all.to_json(orient="split")


def cancel(jid):
    with _LOCK:
        _drop(jid)


# ---------- the store and the messages ----------

def _relabel(netsplit_all_json, method):
    """The method written in the table of all comparisons (no split of direct and indirect evidence)."""
    try:
        df = pd.read_json(netsplit_all_json, orient="split")
    except (ValueError, TypeError):
        return netsplit_all_json
    df["split_method"] = method
    return df.to_json(orient="split")


def pending(store):
    return any((j or {}).get("state") in ("queued", "running", "ask", "timeout", "backcalc")
               for j in ((store or {}).get("jobs") or {}).values())


def _box(content, warning=False):
    """A message as the other info / warning boxes of the pages (ui-note; with "!" for the question)."""
    return html.Div([html.Span("!" if warning else "i",
                               className="ui-note-icon" + (" nma-warning-icon" if warning else "")),
                     html.Div(content, className="sidde-text")],
                    className="ui-note sidde-status" + (" nma-warning-note" if warning else ""))


def status_children(store, buttons=True):
    """The messages of the SIDDE jobs (Results: with the question after the time limit; NMA-KIT: without)."""
    out = []
    for k, job in sorted(((store or {}).get("jobs") or {}).items(), key=lambda kv: int(kv[0])):
        state, name = job.get("state"), job.get("name") or f"Outcome {int(k) + 1}"
        minutes = int((job.get("elapsed") or 0) // MINUTE)
        if state == "queued":
            text = (f"{name}: SIDDE is waiting (another SIDDE analysis is running on the server). The split of "
                    "direct and indirect evidence will be shown when it has finished.")
        elif state == "running":
            text = (f"{name}: SIDDE running ({minutes} min so far). The split of direct and indirect evidence will "
                    "be shown when it has finished.")
        elif state == "backcalc":
            text = f"{name}: the split of direct and indirect evidence by back-calculation (SIDE) is being computed…"
        elif state in ("ask", "timeout", "error"):
            if state == "ask":
                text = f"{name}: SIDDE has not finished after {job.get('limit')} minutes. What would you like to do?"
            elif state == "timeout":
                text = f"{name}: SIDDE did not finish within {HARD_LIMIT} minutes. What would you like to do?"
            else:
                text = f"{name}: SIDDE stopped with an error ({job.get('msg') or 'R'}). What would you like to do?"
            if not buttons:
                out.append(_box(text + " (answer on the Results page)", warning=True))
                continue
            choices = ([("wait", f"Keep waiting (up to {HARD_LIMIT} minutes)")] if state == "ask" else []) + (
                [] if job.get("mh") else [("backcalc", "Use back-calculation")]) + [("none", "No split of direct and indirect evidence")]
            out.append(_box([
                html.Span(text),
                html.Div([html.Button(lbl, id={"type": "sidde_decide", "k": str(k), "choice": c}, n_clicks=0,
                                      className="ui-button-secondary sidde-choice") for c, lbl in choices],
                         className="sidde-choices"),
            ], warning=True))
            continue
        else:
            continue
        out.append(_box(text))
    return out


@callback(
    Output("sidde_jobs_STORAGE", "data", allow_duplicate=True),
    Output("net_split_data_STORAGE", "data", allow_duplicate=True),
    Output("net_split_ALL_data_STORAGE", "data", allow_duplicate=True),
    Output("sidde_poll", "disabled", allow_duplicate=True),
    Input("sidde_poll", "n_intervals"),
    State("sidde_jobs_STORAGE", "data"),
    State("net_split_data_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    prevent_initial_call=True,
)
def sidde_poll(_n, store, netsplit, netsplit_all, net_data):
    """The SIDDE jobs: their state; the tables of those finished put in the stores."""
    if not pending(store):
        return no_update, no_update, no_update, True
    store = json.loads(json.dumps(store))
    jobs = store.get("jobs") or {}
    if store.get("fp") != fingerprint(net_data):        # other data now (project reset, new import)
        for job in jobs.values():
            cancel(job.get("id"))
        return {}, no_update, no_update, True
    netsplit, netsplit_all = list(netsplit or []), list(netsplit_all or [])
    tables_changed = False
    for k, job in jobs.items():
        if job.get("state") not in ("queued", "running", "ask", "timeout", "backcalc"):
            continue
        st = status(job["id"])
        job["elapsed"], job["msg"] = st["elapsed"], st["msg"]
        if st["state"] == "done":
            res = result(job["id"])
            i = int(k)
            if res and i < len(netsplit) and i < len(netsplit_all):
                netsplit[i], netsplit_all[i] = res
                tables_changed = True
                job["state"] = "done"
            else:
                job["state"] = "error"
        elif st["state"] == "unknown":
            job["state"] = "error"
            job["msg"] = "the job was stopped"
        else:
            job["state"] = st["state"]
    return (store, netsplit if tables_changed else no_update, netsplit_all if tables_changed else no_update,
            not pending(store))


@callback(
    Output("sidde_poll", "disabled"),
    Input("sidde_jobs_STORAGE", "data"),
)
def sidde_poll_on(store):
    """Polling while a job is not finished (also when the page is opened again)."""
    return not pending(store)


@callback(
    Output("sidde_jobs_STORAGE", "data", allow_duplicate=True),
    Output("net_split_ALL_data_STORAGE", "data", allow_duplicate=True),
    Input({"type": "sidde_decide", "k": ALL, "choice": ALL}, "n_clicks"),
    State("sidde_jobs_STORAGE", "data"),
    State("net_split_ALL_data_STORAGE", "data"),
    State("net_data_STORAGE", "data"),
    State("analysis_settings_STORAGE", "data"),
    prevent_initial_call=True,
)
def sidde_decide(clicks, store, netsplit_all, net_data, settings):
    """The answer after the time limit: keep waiting, back-calculation (a short job), or no split of direct and indirect evidence."""
    t = ctx.triggered_id
    if not isinstance(t, dict) or not any(clicks or []):
        raise PreventUpdate
    store = json.loads(json.dumps(store or {}))
    k, choice = str(t["k"]), t["choice"]
    job = (store.get("jobs") or {}).get(k)
    if not job:
        raise PreventUpdate
    if choice == "wait":
        keep_waiting(job["id"])
        job["state"] = "running"
        return store, no_update
    cancel(job["id"])
    if choice == "none":
        job["state"] = "none"
        lst = list(netsplit_all or [])
        i = int(k)
        if i < len(lst):
            lst[i] = _relabel(lst[i], "none (SIDDE took too long)")
        return store, lst
    # back-calculation: the model fitted again in its own process (a few seconds)
    from tools.utils import get_net_data_json
    from tools.analysis_options import options_for
    df = pd.read_json(get_net_data_json(net_data), orient="split")
    opts = options_for(settings, df, int(k))
    opts["split"] = "Back-calculation"
    job["id"] = submit(df, int(k), opts, mode="backcalc")
    job["state"] = "backcalc"
    return store, no_update

"""Split of direct and indirect evidence by SIDDE in its own R process.

SIDDE refits the network meta-analysis for every design and can take very long (hours for networks with many
designs). The R session of the app is shared by every user (tools/utils.R_LOCK), so "Run analysis" does not run it:
it shows no split of direct and indirect evidence for the outcome (R nma_split with split_defer), and SIDDE is started here in a separate
Rscript process (R_Codes/sidde_job.R). The Results page shows "SIDDE running..." and the tables of direct and indirect evidence are put
in net_split_data_STORAGE / net_split_ALL_data_STORAGE when it has finished.

- One SIDDE job runs on the server at a time (MAX_RUNNING); the others wait.
- After the time limit chosen on Set up analysis (15-60 minutes) the user is asked: keep waiting (up to HARD_LIMIT
  minutes), back-calculation (not for Mantel-Haenszel / NCH), or no split of direct and indirect evidence.
- Jobs nobody polls any more (page closed, project reset) are stopped after STALE seconds.
- The jobs are kept in files (BASE), so that every process of the app (gunicorn workers) sees them.

Store sidde_jobs_STORAGE: {"fp": data fingerprint, "jobs": {outcome index: {"id", "name", "mh", "limit", "state",
"elapsed", "msg"}}}; state: "queued" | "running" | "ask" | "timeout" | "backcalc" | "done" | "none" | "error".
"""
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager

import pandas as pd
from dash import ALL, Input, Output, State, callback, ctx, html, no_update
from dash.exceptions import PreventUpdate

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(APP_DIR, "R_Codes", "sidde_job.R")
MAX_RUNNING = 1          # SIDDE jobs running at the same time on the server
HARD_LIMIT = 60          # minutes: SIDDE is never run longer
STALE = 600              # seconds without a poll (page closed, project reset): the job is stopped
LIMITS = (15, 20, 25, 30, 45, 60)
MINUTE = float(os.environ.get("NMASTUDIO_SIDDE_MINUTE", 60))   # seconds in a minute (shorter only for testing)
DEFAULT_LIMIT = 15

# The jobs are kept in files (one directory each: the data, the options, meta.json with the state, the time of the
# last poll, the files written by R), not in the memory of a process: the app may run in several processes (gunicorn
# workers), and a poll may reach another process than the one that started the job, or a restarted one. A file lock
# keeps "one SIDDE job at a time" across the processes.
BASE = os.environ.get("NMASTUDIO_SIDDE_DIR") or os.path.join(tempfile.gettempdir(), "nmastudio_sidde")
_PROCS = {}   # (the processes started by this process: waited for, so that they do not stay as zombies)
_R = {}


def fingerprint(net_data):
    """A key of the data analysed (the results of a job are kept only for these data)."""
    nd = net_data if isinstance(net_data, dict) else {}
    return hashlib.md5(str(nd.get("data") or "").encode("utf-8")).hexdigest()[:12]


@contextmanager
def _locked():
    os.makedirs(BASE, exist_ok=True)
    with open(os.path.join(BASE, ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _dir(jid):
    return os.path.join(BASE, str(jid or "").replace("/", "").replace(".", "") or "_")


def _read(jid):
    try:
        with open(os.path.join(_dir(jid), "meta.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write(jid, meta):
    path = os.path.join(_dir(jid), "meta.json")
    with open(path + ".tmp", "w") as f:
        json.dump(meta, f)
    os.replace(path + ".tmp", path)


def _touch(jid):
    """The time of the last poll of the job (its file "poll")."""
    try:
        with open(os.path.join(_dir(jid), "poll"), "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def _last_poll(jid):
    try:
        return os.path.getmtime(os.path.join(_dir(jid), "poll"))
    except OSError:
        return 0


def _alive(pid):
    """The R process still running (not ended, not a zombie)."""
    if not pid:
        return False
    for p in list(_PROCS.values()):   # (reap those of this process)
        p.poll()
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError):
        return False
    try:
        with open(f"/proc/{int(pid)}/stat") as f:          # (Linux: a zombie is not running)
            return f.read().split(") ", 1)[1][:1] != "Z"
    except (OSError, IndexError):
        return True


def _kill(meta):
    pid = (meta or {}).get("pid")
    if pid and _alive(pid):
        try:
            os.killpg(int(pid), signal.SIGKILL)   # (the R process and its children, started in their own group)
        except OSError:
            try:
                os.kill(int(pid), signal.SIGKILL)
            except OSError:
                pass


def _rscript():
    """Rscript of the R used by the app, with its library paths (netmeta of the app); kept in BASE for the other
    processes (which need not ask their R session, possibly busy)."""
    if not _R:
        path = os.path.join(BASE, ".rscript.json")
        try:
            with open(path) as f:
                _R.update(json.load(f))
        except (OSError, ValueError):
            import rpy2.robjects as ro
            from tools.utils import R_LOCK
            with R_LOCK:
                _R["bin"] = str(ro.r('file.path(R.home("bin"), "Rscript")')[0])
                _R["libs"] = str(ro.r('paste(.libPaths(), collapse = .Platform$path.sep)')[0])
            try:
                with open(path, "w") as f:
                    json.dump(_R, f)
            except OSError:
                pass
    return _R["bin"], _R["libs"]


def _start(jid, meta):
    rscript, libs = _rscript()
    d = _dir(jid)
    log = open(os.path.join(d, "log.txt"), "w")
    p = subprocess.Popen([rscript, SCRIPT, d, APP_DIR], stdout=log, stderr=subprocess.STDOUT,
                         env=dict(os.environ, R_LIBS=libs), cwd=APP_DIR, start_new_session=True)
    _PROCS[jid] = p
    meta.update(pid=p.pid, started=time.time(), state="running" if meta["mode"] == "sidde" else "backcalc")
    _write(jid, meta)


def _drop(jid):
    _kill(_read(jid))
    _PROCS.pop(jid, None)
    shutil.rmtree(_dir(jid), ignore_errors=True)


def _refresh(jid, meta):
    """The state of a job from its R process and the files it wrote."""
    if meta["state"] not in ("running", "ask", "backcalc"):
        return
    d = _dir(jid)
    txt = None
    if os.path.exists(os.path.join(d, "status")):
        try:
            txt = open(os.path.join(d, "status")).read().strip()
        except OSError:
            txt = None
    if txt is None and _alive(meta.get("pid")):
        elapsed = time.time() - (meta.get("started") or time.time())
        if elapsed > HARD_LIMIT * MINUTE + 120:      # (R stops SIDDE itself at HARD_LIMIT; this one is a safeguard)
            _kill(meta)
            meta["state"] = "timeout"
        elif (meta["state"] == "running" and meta["ask_after"] < HARD_LIMIT   # (at HARD_LIMIT: R stops it, no question)
              and elapsed > meta["ask_after"] * MINUTE):
            meta["state"] = "ask"
        else:
            return
    elif txt == "done":
        meta["state"] = "done"
    elif txt == "timeout":
        meta["state"] = "timeout"
    else:
        meta["state"], meta["msg"] = "error", ((txt or "")[6:].strip() or "the R process stopped")[:200]
    _write(jid, meta)


def _schedule():
    """(With the lock.) The states of the jobs; the jobs nobody polls stopped; the next ones started."""
    if not os.path.isdir(BASE):
        return
    now = time.time()
    jobs = []
    for jid in os.listdir(BASE):
        meta = _read(jid) if not jid.startswith(".") else None
        if meta is None:
            continue
        if now - _last_poll(jid) > STALE:
            _drop(jid)
            continue
        _refresh(jid, meta)
        jobs.append((jid, meta))
    running = sum(1 for _, m in jobs if m["state"] in ("running", "ask") and m["mode"] == "sidde")
    for jid, meta in sorted(jobs, key=lambda jm: jm[1]["created"]):
        if meta["state"] == "queued" and (meta["mode"] != "sidde" or running < MAX_RUNNING):
            _start(jid, meta)
            if meta["mode"] == "sidde":
                running += 1


def submit(df, i, opts, mode="sidde", ask_after=DEFAULT_LIMIT, method=None):
    """A job for outcome i of the data df (the data of the analysis), with the options of the outcome; returns its
    id. mode "backcalc": back-calculation (SIDE) (after SIDDE took too long), started at once."""
    from tools.utils import _process_rob_column
    jid = uuid.uuid4().hex[:12]
    d = _dir(jid)
    os.makedirs(d, exist_ok=True)
    _process_rob_column(df).reset_index(drop=True).to_csv(os.path.join(d, "data.csv"), index=False)
    opts = {k: str(v) for k, v in (opts or {}).items() if v not in (None, "") and k != "split_defer"}
    with open(os.path.join(d, "job.json"), "w") as f:
        json.dump({"i": int(i), "opts": opts, "mode": mode, "limit": HARD_LIMIT * MINUTE,
                   "method": method or "Back-calculation (SIDDE took too long)"}, f)
    _touch(jid)
    with _locked():
        _write(jid, {"id": jid, "mode": mode, "state": "queued", "created": time.time(), "pid": None,
                     "started": None, "ask_after": min(max(int(ask_after or DEFAULT_LIMIT), LIMITS[0]), HARD_LIMIT),
                     "msg": ""})
        _schedule()
    return jid


def status(jid):
    """{"state", "elapsed" (seconds), "msg"} of a job ("unknown": no longer there)."""
    with _locked():
        if _read(jid) is None:
            return {"state": "unknown", "elapsed": 0, "msg": ""}
        _touch(jid)
        _schedule()
        meta = _read(jid)
        if meta is None:
            return {"state": "unknown", "elapsed": 0, "msg": ""}
        started = meta.get("started")
        return {"state": meta["state"], "elapsed": int(time.time() - started) if started else 0,
                "msg": meta.get("msg") or ""}


def keep_waiting(jid):
    """The user keeps waiting: SIDDE goes on up to HARD_LIMIT minutes."""
    with _locked():
        meta = _read(jid)
        if meta and meta["state"] == "ask":
            meta.update(ask_after=HARD_LIMIT + 10, state="running")   # (asked again only when R stops it)
            _write(jid, meta)


def result(jid):
    """The tables of direct and indirect evidence of a finished job (as JSON, orient split), and the job removed."""
    with _locked():
        if _read(jid) is None:
            return None
        try:
            ns = pd.read_csv(os.path.join(_dir(jid), "netsplit.csv"))
            ns_all = pd.read_csv(os.path.join(_dir(jid), "netsplit_all.csv"))
        except (OSError, ValueError):
            return None
        finally:
            _drop(jid)
    return ns.to_json(orient="split"), ns_all.to_json(orient="split")


def cancel(jid):
    if not jid:
        return
    with _locked():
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

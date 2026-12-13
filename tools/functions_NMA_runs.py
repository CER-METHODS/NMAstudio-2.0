from tools.analysis_options import options_for
from tools.utils import *
import dash
from dash import html
import traceback


def __modal_submit_checks_DATACHECKS(
    modal_data_checks_is_open, num_outcomes, net_data_STORAGE, outcome_names=None, analysis_settings=None
):
    """Message of the data checks (tools.utils.data_checks): warnings about data left out of the analysis, and
    notes for information."""
    if not modal_data_checks_is_open:
        return None, ""
    try:
        data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")
        # (the network chosen on Set up analysis for an outcome whose network is not connected)
        subnets = {}
        for k in range(int(num_outcomes or 0)):
            try:
                sub = options_for(analysis_settings, data, k).get("subnet")
            except Exception:
                sub = None
            if sub:
                subnets[k] = sub
        warnings, notes = data_checks(data, num_outcomes, outcome_names, subnets)
    except Exception as e:
        return html.P("\u274c" + f" Failed to load or check data: {str(e)}", className="data-checks-error"), \
            "__Para_Done__"
    head = (html.P("\u2713 Data checks passed.", className="data-checks-ok") if not warnings else
            html.P("\u26a0 Please check:", className="data-checks-warn"))
    body = [head]
    if warnings:
        body.append(html.Ul([html.Li(w) for w in warnings], className="data-checks-list"))
    if notes:
        body.append(html.Ul([html.Li(t) for t in notes], className="data-checks-list data-checks-notes"))
    return html.Div(body, className="data-checks"), "__Para_Done__"


def __modal_submit_checks_NMA_new(
    modal_data_checks_is_open, num_outcome, net_data_STORAGE, forest_data_STORAGE, analysis_settings=None
):
    if modal_data_checks_is_open:
        net_data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")
        num_outcome = int(num_outcome)
        try:
            user_elements_STORAGE = [[] for _ in range(num_outcome)]
            NMA_data = [[] for _ in range(num_outcome)]
            for i in range(num_outcome):
                user_elements_STORAGE[i] = get_network_new(df=net_data, i=i)
                # net_data.to_csv('db/test_net_data.csv', encoding='utf-8')
                # the options of Set up analysis, resolved for the outcome's data
                NMA_data[i] = run_network_meta_analysis(net_data, i, options_for(analysis_settings, net_data, i))
            forest_data_STORAGE = [df.to_json(orient="split") for df in NMA_data]
            # user_elements_STORAGE = [df.to_json(orient='split') for df in user_elements_STORAGE]

            return (
                False,
                "",
                html.P(
                    "\u2713" + " Network meta-analysis run successfully.",
                    style={"color": "green"},
                ),
                "__Para_Done__",
                forest_data_STORAGE,
            )

        except Exception as Rconsole_error_nma:
            return (
                True,
                str(Rconsole_error_nma),
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                forest_data_STORAGE,
            )

    else:
        return False, "", None, "", forest_data_STORAGE


def __modal_submit_checks_PAIRWISE_new(
    nma_data_ts,
    num_outcome,
    modal_data_checks_is_open,
    net_data_STORAGE,
    forest_data_prws_STORAGE,
    analysis_settings=None,
):
    if modal_data_checks_is_open:
        data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")
        num_outcome = int(num_outcome)

        try:
            PAIRWISE_data = [[] for _ in range(num_outcome)]

            for i in range(num_outcome):
                # (the options of Set up analysis: the zero-event handling of binary outcomes)
                PAIRWISE_data[i] = run_pairwise_MA(data, i, options_for(analysis_settings, data, i))

            forest_data_prws_STORAGE = [
                df.to_json(orient="split") for df in PAIRWISE_data
            ]

            return (
                False,
                "",
                html.P(
                    "\u2713" + " Pairwise meta-analysis run successfully.",
                    style={"color": "green"},
                ),
                "__Para_Done__",
                forest_data_prws_STORAGE,
            )

        except Exception as Rconsole_error_pw:
            return (
                True,
                str(Rconsole_error_pw),
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                forest_data_prws_STORAGE,
            )

    else:
        return False, "", None, "", forest_data_prws_STORAGE


def __modal_submit_checks_LT(
    pw_data_ts,
    modal_data_checks_is_open,
    net_data_STORAGE,
    LEAGUETABLE_data,
    ranking_data,
    consistency_data,
    net_split_data,
    net_split_data2,
    netsplit_all,
    netsplit_all2,
    dataselectors,
):
    """produce new league table from R"""
    if modal_data_checks_is_open:
        data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")

        try:
            LEAGUETABLE_OUTS = (
                generate_league_table(data, outcome2=False)
                if "TE2" not in data.columns
                or dataselectors[1] not in ["MD", "SMD", "ROM", "OR", "RR", "RD", "HR"]
                else generate_league_table(data, outcome2=True)
            )

            if "TE2" not in data.columns or dataselectors[1] not in [
                "MD",
                "SMD",
                "OR",
                "RR",
                "HR",
            ]:
                (
                    LEAGUETABLE_data,
                    ranking_data,
                    consistency_data,
                    net_split_data,
                    netsplit_all,
                ) = [f.to_json(orient="split") for f in LEAGUETABLE_OUTS]
                net_split_data2 = {}
                netsplit_all2 = {}
            else:
                (
                    LEAGUETABLE_data,
                    ranking_data,
                    consistency_data,
                    net_split_data,
                    net_split_data2,
                    netsplit_all,
                    netsplit_all2,
                ) = [f.to_json(orient="split") for f in LEAGUETABLE_OUTS]

            return (
                False,
                "",
                html.P(
                    "\u2713"
                    + " Successfully generated league table, consistency tables, ranking data.",
                    style={"color": "green"},
                ),
                "__Para_Done__",
                LEAGUETABLE_data,
                ranking_data,
                consistency_data,
                net_split_data,
                net_split_data2,
                netsplit_all,
                netsplit_all2,
            )
        except Exception as Rconsole_error_league:
            # Convert exception to string to avoid JSON serialization issues
            error_msg = str(Rconsole_error_league)
            return (
                True,
                error_msg,
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                LEAGUETABLE_data,
                ranking_data,
                consistency_data,
                net_split_data,
                net_split_data2,
                netsplit_all,
                netsplit_all2,
            )
    else:
        net_split_data2 = {}
        netsplit_all2 = {}
        return (
            False,
            "",
            None,
            "",
            LEAGUETABLE_data,
            ranking_data,
            consistency_data,
            net_split_data,
            net_split_data2,
            netsplit_all,
            netsplit_all2,
        )


def __modal_submit_checks_LT_new(
    pw_data_ts,
    num_outcome,
    modal_data_checks_is_open,
    net_data_STORAGE,
    LEAGUETABLE_data,
    ranking_data,
    consistency_data,
    net_split_data,
    netsplit_all,
    outcome_idx,
    outcome_names=None,
    analysis_settings=None,
    old_sidde_jobs=None,
):
    """produce new league table from R

    Args:
        outcome_names: List of outcome names from outcome_names_STORAGE
    """
    if modal_data_checks_is_open:
        if len(outcome_idx) == 0:
            # none chosen: the first two outcomes (one outcome: no combined table)
            outcome_idx1 = 0
            outcome_idx2 = 1 if int(num_outcome or 0) >= 2 else 0
        elif (
            len(outcome_idx) > 0
            and outcome_idx[0] is not None
            and len(outcome_idx[0]) == 2
        ):
            # If outcome_idx exists, is non-empty, and contains two values in its first element
            outcome_idx1 = outcome_idx[0][0]
            outcome_idx2 = outcome_idx[0][1]
        else:
            # "Skip" (or not two outcomes chosen): the first two outcomes (one outcome: no combined table)
            outcome_idx1 = 0
            outcome_idx2 = 1 if int(num_outcome or 0) >= 2 else 0

        # Ensure outcome indices are plain integers (not numpy/pandas types)
        outcome_idx1 = int(outcome_idx1) if outcome_idx1 is not None else 0
        outcome_idx2 = int(outcome_idx2) if outcome_idx2 is not None else 0
        # (outcomes no longer analysed, e.g. skipped on Set up analysis: the first two)
        n_out = int(num_outcome or 0)
        if outcome_idx1 >= n_out or outcome_idx2 >= n_out:
            outcome_idx1, outcome_idx2 = 0, (1 if n_out >= 2 else 0)

        data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")
        num_outcome = int(num_outcome)

        try:
            LEAGUETABLE_OUTS = [[] for _ in range(num_outcome)]
            league_table_list = [[] for _ in range(num_outcome + 1)]
            ranking_data = [[] for _ in range(num_outcome)]
            consistency_data = [[] for _ in range(num_outcome)]
            net_split_data = [[] for _ in range(num_outcome)]
            netsplit_all = [[] for _ in range(num_outcome)]

            # SIDDE: in its own R process (tools/sidde_jobs.py), no node-splitting until it has finished; the jobs of
            # the analysis run before are stopped
            from tools import sidde_jobs
            from tools.analysis_options import used_settings
            for job in ((old_sidde_jobs or {}).get("jobs") or {}).values():
                sidde_jobs.cancel((job or {}).get("id"))
            limits = (used_settings(analysis_settings) or {}).get("sidde_limit") or {}
            jobs = {}
            split_notes = []
            for i in range(num_outcome):
                opts = options_for(analysis_settings, data, i)
                sidde = opts.get("split") == "SIDDE" or opts.get("model") in ("MH", "NCH")
                LEAGUETABLE_OUTS[i] = generate_league_table(data, i, dict(opts, split_defer="TRUE") if sidde else opts)
                if sidde:
                    name = (outcome_names[i] if outcome_names and i < len(outcome_names) else f"Outcome {i + 1}")
                    limit = int(limits.get(str(i)) or sidde_jobs.DEFAULT_LIMIT)
                    jobs[str(i)] = {"id": sidde_jobs.submit(data, i, opts, ask_after=limit), "name": name,
                                    "mh": opts.get("model") in ("MH", "NCH"), "limit": limit, "state": "queued",
                                    "elapsed": 0, "msg": ""}
                    split_notes.append(f"{name}: the split of direct and indirect evidence using the SIDDE method runs in the "
                                       "background; it "
                                       "will be shown in Results when it has finished.")
                (
                    league_table_list[i],
                    ranking_data[i],
                    consistency_data[i],
                    net_split_data[i],
                    netsplit_all[i],
                ) = [f.to_json(orient="split") for f in LEAGUETABLE_OUTS[i]]
            sidde_store = {"fp": sidde_jobs.fingerprint(net_data_STORAGE), "jobs": jobs} if jobs else {}

            LEAGUETABLE_both = (
                generate_league_table_both(data, outcome_idx1, outcome_idx2,
                                           options_for(analysis_settings, data, outcome_idx1),
                                           options_for(analysis_settings, data, outcome_idx2))
                if outcome_idx1 != outcome_idx2
                else pd.DataFrame()
            )
            # LEAGUETABLE_both.to_csv('leaguw_test.csv')
            league_table_both_json = LEAGUETABLE_both.to_json(orient="split")

            # Get compared outcome names from outcome_names_STORAGE
            compared_outcome_names = []
            if outcome_names and isinstance(outcome_names, list):
                if outcome_idx1 < len(outcome_names):
                    compared_outcome_names.append(outcome_names[outcome_idx1])
                if outcome_idx2 < len(outcome_names) and outcome_idx1 != outcome_idx2:
                    compared_outcome_names.append(outcome_names[outcome_idx2])

            # Build league_table_data dict with data and compared_outcomes metadata
            # The "both outcomes" league table is stored in compared_outcomes, not in data list
            LEAGUETABLE_data = {
                "data": league_table_list[:-1],  # Exclude the last item (both outcomes)
                "compared_outcomes": {
                    "indices": [outcome_idx1, outcome_idx2]
                    if outcome_idx1 != outcome_idx2
                    else [outcome_idx1],
                    "names": compared_outcome_names,
                    "league_table": league_table_both_json,
                },
            }

            # merged_ranking_data = pd.read_json(ranking_data[0], orient='split')
            # for i, json_path in enumerate(ranking_data[1:], start=2):
            #     df = pd.read_json(json_path, orient='split')
            #     # Rename the pscore column to pscorei, where i is the loop index
            #     df = df.rename(columns={'pscore': f'pscore{i+1}'})
            #     merged_ranking_data = pd.merge(merged_ranking_data, df, on='treatment', how='outer')

            # merged_ranking_data = merged_ranking_data.rename(columns={'pscore': 'pscore1'})
            # merged_ranking_data = merged_ranking_data.to_json(orient='split')

            return (
                False,
                "",
                html.Div([html.P(
                    "\u2713"
                    + " Successfully generated league table, consistency tables, ranking data.",
                    style={"color": "green"},
                )] + [html.P(n, className="data-checks-note") for n in split_notes]),
                "__Para_Done__",
                LEAGUETABLE_data,
                ranking_data,
                consistency_data,
                net_split_data,
                netsplit_all,
                sidde_store,
            )
        except Exception as Rconsole_error_league:
            # Convert exception to string to avoid JSON serialization issues
            error_msg = str(Rconsole_error_league)
            # Print full traceback for debugging
            print(f"=== LEAGUE TABLE ERROR ===")
            print(f"Error type: {type(Rconsole_error_league).__name__}")
            print(f"Error message: {error_msg}")
            traceback.print_exc()
            print(f"=== END ERROR ===")
            return (
                True,
                error_msg,
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                LEAGUETABLE_data,
                ranking_data,
                consistency_data,
                net_split_data,
                netsplit_all,
                dash.no_update,
            )
    else:
        return (
            False,
            "",
            None,
            "",
            LEAGUETABLE_data,
            ranking_data,
            consistency_data,
            net_split_data,
            netsplit_all,
            dash.no_update,
        )


def __modal_submit_checks_FUNNEL(
    lt_data_ts, modal_data_checks_is_open, net_data_STORAGE, FUNNEL_data, FUNNEL_data2
):
    if modal_data_checks_is_open:
        try:
            data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")
            FUNNEL_data = generate_funnel_data(data)
            FUNNEL_data = FUNNEL_data.to_json(orient="split")

            if "TE2" in data.columns:
                data_out2 = data.drop(["TE", "seTE", "n1", "n2"], axis=1)
                data_out2 = data_out2.rename(
                    columns={"TE2": "TE", "seTE2": "seTE", "n2.1": "n1", "n2.2": "n2"}
                )
                FUNNEL_data2 = generate_funnel_data(data_out2)
                FUNNEL_data2 = FUNNEL_data2.to_json(orient="split")

            return (
                False,
                "",
                html.P(
                    "\u2713" + " Successfully generated funnel plot data.",
                    style={"color": "green"},
                ),
                "__Para_Done__",
                FUNNEL_data,
                FUNNEL_data2,
            )
        except Exception as Rconsole_error_funnel:
            return (
                True,
                str(Rconsole_error_funnel),
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                FUNNEL_data,
                FUNNEL_data2,
            )

    else:
        return False, "", None, "", FUNNEL_data, FUNNEL_data2


def __modal_submit_checks_FUNNEL_new(
    lt_data_ts, num_outcome, modal_data_checks_is_open, net_data_STORAGE, FUNNEL_data, analysis_settings=None
):
    funnel_data_before = FUNNEL_data
    if modal_data_checks_is_open:
        num_outcome = int(num_outcome)
        try:
            FUNNEL_data = [[] for _ in range(num_outcome)]
            data = pd.read_json(get_net_data_json(net_data_STORAGE), orient="split")

            for i in range(num_outcome):
                FUNNEL_data[i] = generate_funnel_data(data, i, options_for(analysis_settings, data, i))

            FUNNEL_data = [df.to_json(orient="split") for df in FUNNEL_data]

            return (
                False,
                "",
                html.P(
                    "\u2713" + " Successfully generated funnel plot data.",
                    style={"color": "green"},
                ),
                "__Para_Done__",
                FUNNEL_data,
            )

        except Exception as Rconsole_error_funnel:
            print("=== FUNNEL PLOT ERROR ===")
            traceback.print_exc()
            return (
                True,
                str(Rconsole_error_funnel),
                html.P(
                    "\u274c"
                    + " An error occurred when computing analyses in R: check your data",
                    style={"color": "red"},
                ),
                "__Para_Done__",
                # (the results made before the error are tables, not JSON: the stored funnel data are kept)
                funnel_data_before,
            )

    else:
        return False, "", None, "", FUNNEL_data

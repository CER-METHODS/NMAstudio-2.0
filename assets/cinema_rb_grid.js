/*
 * CINeMA evaluation in NMAstudio, reporting bias (ROB-MEN, tools/cinema_rb_ui.py): choices of the dropdown cells of
 * the two tables, which depend on the row (the two interventions of the comparison / estimate).
 */
var dagfuncs = window.dashAgGridFunctions = window.dashAgGridFunctions || {};

// guiding question 2 answered "Yes": which intervention the missing results favour
dagfuncs.rbFavValues = function (params) {
    return {values: ['', params.data.t1, params.data.t2]};
};

// across-study assessment (publication bias)
dagfuncs.rbAcrossValues = function (params) {
    return {values: ['', 'No bias detected', 'Suspected bias favouring ' + params.data.t1,
                     'Suspected bias favouring ' + params.data.t2]};
};

// ROB-MEN table: evaluation of the contribution from evidence with suspected bias
dagfuncs.rbContrValues = function (params) {
    return {values: ['Proposed', 'No substantial contribution from bias', 'Substantial contribution from bias balanced',
                     'Substantial contribution from bias favouring ' + params.data.t1,
                     'Substantial contribution from bias favouring ' + params.data.t2]};
};

// ROB-MEN table: small-study effects
dagfuncs.rbSseValues = function (params) {
    return {values: ['Proposed', 'No evidence of small-study effects',
                     'Evidence of small-study effects favouring ' + params.data.t1,
                     'Evidence of small-study effects favouring ' + params.data.t2]};
};

// ROB-MEN table: overall risk of bias
dagfuncs.rbOverallValues = function () {
    return {values: ['By the rule', 'Low risk', 'Some concerns', 'High risk']};
};

// ROB-MEN table: the network estimate (dark) and the meta-regression estimate at the smallest variance (light) as two
// small intervals on a common axis, with the line of no effect (grey) when it is in range
var dagcomponentfuncs = window.dashAgGridComponentFunctions = window.dashAgGridComponentFunctions || {};
dagcomponentfuncs.RbIntervals = function (props) {
    var v = props.value || {};
    var h = React.createElement;
    if (!v.nma && !v.nmr) { return h('span', {style: {color: '#9aa6b1'}}, '–'); }
    var tr = function (x) { return v.log ? Math.log(x) : x; };
    // the axis follows the two intervals (very wide ones are cut at 4 times the network interval on each side);
    // the line of no effect only when it falls inside
    var vals = [];
    [v.nma, v.nmr].forEach(function (t) { if (t) { vals.push(tr(t[1]), tr(t[2])); } });
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    if (v.nma) {
        var w = Math.max(tr(v.nma[2]) - tr(v.nma[1]), 1e-6);
        lo = Math.max(lo, tr(v.nma[1]) - 4 * w); hi = Math.min(hi, tr(v.nma[2]) + 4 * w);
    }
    var pad = (hi - lo) * 0.08 || 0.1;
    lo -= pad; hi += pad;
    var clip = function (x) { return Math.max(lo, Math.min(hi, x)); };
    var W = 130, X = function (x) { return 4 + (W - 8) * (clip(tr(x)) - lo) / (hi - lo); };
    var nullIn = tr(v.null) >= lo && tr(v.null) <= hi;
    var row = function (t, y, colour) {
        if (!t) { return null; }
        return h('g', {key: y},
            h('line', {x1: X(t[1]), x2: X(t[2]), y1: y, y2: y, stroke: colour, strokeWidth: 2}),
            h('rect', {x: X(t[0]) - 3, y: y - 3, width: 6, height: 6, fill: colour}));
    };
    return h('svg', {width: W, height: 26, style: {display: 'block'}},
        nullIn ? h('line', {x1: X(v.null), x2: X(v.null), y1: 1, y2: 25, stroke: '#b8c3cc', strokeWidth: 1}) : null,
        row(v.nma, 8, '#1d2b3a'), row(v.nmr, 19, '#8fb7c9'));
};

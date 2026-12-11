

var dagfuncs = window.dashAgGridFunctions = window.dashAgGridFunctions || {};

// NMA-KIT: an intervention abbreviation shown with its full name, once the full names are uploaded
// (window.ktFullNames is set in pages/knowledge_translation.py): the full name, or the name as in the data.
dagfuncs.ktName = function (value) {
    if (value === null || value === undefined) { return value; }
    const map = window.ktFullNames || {};
    return map[String(value).trim()] || value;
};

dagfuncs.rowSpan = function (params) {
    var Ref = params.data ? params.data.Reference : undefined;

    if (Ref !== '') {
        // have selected in column ref of height of 2*lenth rows
        return 10;
        
    } else {
        // all other rows should be just normal
        return 0;
    }
}



// var dagcomponentfuncs = window.dashAgGridComponentFunctions = window.dashAgGridComponentFunctions || {};

// dagcomponentfuncs.DCC_GraphClickData = function (props) {
//     const {setData} = props;
//     function setProps() {
//         const graphProps = arguments[0];
//         if (graphProps['clickData']) {
//             setData(graphProps);
//         }
//     }
//     return React.createElement(window.dash_core_components.Graph, {
//         figure: props.value,
//         setProps,
//         style: {height: '100%'},
//         config: {displayModeBar: false},
//     });
// };

var dagcomponentfuncs = window.dashAgGridComponentFunctions = window.dashAgGridComponentFunctions || {};

// NMA-KIT nested tables: small forest plots in the cells get the app's colours (made in several
// Python functions; restyled here in one place). Range of equivalence: soft blue; line of no effect:
// grey; estimates: ink, prediction intervals: red-orange; markers centred in the row.
function polishMiniForest(fig) {
    try {
        const f = JSON.parse(JSON.stringify(fig));
        const COLORS = {black: '#1d2b3a', red: '#e8684a', green: '#5b6b7b'};
        const recolor = (c) => (typeof c === 'string' && COLORS[c.toLowerCase()]) || c;
        const layout = f.layout || {};
        (layout.shapes || []).forEach((sh) => {
            if (sh.type === 'rect') { sh.fillcolor = '#6fa8dc'; sh.opacity = 0.28; }  // range of equivalence: soft blue
            if (sh.type === 'line') { sh.line = Object.assign({}, sh.line, {color: '#8a99a8', width: 1.2, dash: 'solid'}); }
        });
        let data = f.data || [];
        const firstY = (data.find((t) => Array.isArray(t.y) && typeof t.y[0] === 'string') || {}).y;
        // same look as the forest plots of the Results page (tools/forest_plot_builder.py):
        // mixed estimate = teal square + dark CI line (no caps); prediction interval = light
        // red-orange band behind it; direct / indirect estimates = grey squares
        const kind = (t) => {
            const c = String((t.marker && t.marker.color) || (t.error_x && t.error_x.color) || '').toLowerCase();
            if (c === 'red') { return 'pi'; }
            if (c === '#707b7c') { return 'direct'; }
            if (c === '#abb2b9') { return 'indirect'; }
            if (c === 'black') { return 'mixed'; }
            return '';
        };
        // "Size of points and lines" in the Options box (window.ktForestScale, set by a clientside callback)
        const sc = Number(window.ktForestScale) > 0 ? Number(window.ktForestScale) : 1;
        data.forEach((t) => {
            const k = kind(t);
            if (k === 'pi') {
                t.marker = Object.assign({}, t.marker, {size: 0, opacity: 0});
                t.error_x = Object.assign({}, t.error_x, {color: '#f6c4b7', thickness: 8 * sc, width: 0});
            } else if (k === 'mixed') {
                t.marker = Object.assign({}, t.marker, {symbol: 'square', size: 9 * sc, color: '#1f8a8a', line: {color: '#156b6c', width: 1}});
                t.error_x = Object.assign({}, t.error_x, {color: '#1d2b3a', thickness: 1.8 * sc, width: 0});
            } else if (k === 'direct' || k === 'indirect') {
                const g = k === 'direct' ? '#5b6b7b' : '#a3b0bc';
                t.marker = Object.assign({}, t.marker, {symbol: 'square', size: 7 * sc, color: g});
                t.error_x = Object.assign({}, t.error_x, {color: g, thickness: 1.4 * sc, width: 0});
            } else {
                if (t.marker) { t.marker.color = recolor(t.marker.color); }
                if (t.error_x) { t.error_x.color = recolor(t.error_x.color); t.error_x.thickness = 1.6; t.error_x.width = 0; }
            }
            // invisible "range of equivalence" hover helper: same row as the estimates (keeps them centred)
            if (firstY && typeof t.hovertemplate === 'string' && t.hovertemplate.indexOf('Range of equivalence') >= 0) {
                t.y = t.x.map(() => firstY[0]);
                // the pop-up shows both limits of the range
                const xs = (t.x || []).map(Number).filter((v) => isFinite(v)).sort((a, b) => a - b);
                if (xs.length >= 2) {
                    const f = (v) => (Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(2));
                    t.hovertemplate = '<b>Range of equivalence</b><br>from ' + f(xs[0]) + ' to ' + f(xs[xs.length - 1]) + '<extra></extra>';
                }
                t.hoverlabel = {bgcolor: '#e3eefa', bordercolor: '#6fa8dc', font: {color: '#1d2b3a'}};
            }
        });
        data = data.filter((t) => kind(t) === 'pi').concat(data.filter((t) => kind(t) !== 'pi'));
        f.data = data;
        // every forest-plot cell shows its own scale (tick labels under the plot)
        const isPlot = data.some((t) => Array.isArray(t.x) && t.x.length && kind(t));
        if (isPlot && layout.xaxis) {
            const xa = layout.xaxis;
            const log = xa.type === 'log';
            const rng = Array.isArray(xa.range) ? xa.range.map(Number) : null;
            let ticks = null;
            if (log && rng && rng.every(isFinite)) {
                const lo = Math.pow(10, rng[0]), hi = Math.pow(10, rng[1]);
                // ticks over a wide span (not only the visible range), so they follow the plot when it is
                // dragged left or right; the density is chosen from what is visible at first
                const all = [];
                for (let e = -4; e <= 4; e++) { [1, 2, 5].forEach((m) => all.push(m * Math.pow(10, e))); }
                const visible = all.filter((t) => t >= lo && t <= hi).length;
                ticks = visible > 7 ? all.filter((t) => Number.isInteger(Math.round(Math.log10(t) * 1e6) / 1e6)) : all;
            }
            Object.assign(xa, {
                visible: true, showticklabels: true, ticks: 'outside', ticklen: 3, showline: true,
                linecolor: '#c9d3dc', tickcolor: '#c9d3dc', showgrid: false, zeroline: false,
                tickfont: {color: '#5b6b7b', size: 10, family: 'Inter, sans-serif'},
            });
            if (ticks) { xa.tickmode = 'array'; xa.tickvals = ticks; xa.ticktext = ticks.map((t) => String(+t.toPrecision(3))); }
            layout.xaxis_visible = undefined;
            layout.xaxis_showticklabels = undefined;
            // an interval wider than the scale: a small arrow at the edge where it continues
            if (rng && rng.every(isFinite)) {
                const loB = log ? Math.pow(10, rng[0]) : rng[0], hiB = log ? Math.pow(10, rng[1]) : rng[1];
                const pad = log ? 1.02 : (hiB - loB) * 0.01;
                const arrows = [];
                data.forEach((t) => {
                    const k = kind(t);
                    if (!k || !t.error_x || !Array.isArray(t.x) || t.x[0] == null) { return; }
                    const x = Number(t.x[0]);
                    const up = x + Number((t.error_x.array || [0])[0] || 0);
                    const lo = x - Number((t.error_x.arrayminus || t.error_x.array || [0])[0] || 0);
                    const colour = k === 'pi' ? '#e8684a' : (t.error_x.color || '#1d2b3a');
                    const y = Array.isArray(t.y) ? t.y[0] : t.y;
                    if (lo < loB) { arrows.push({x: log ? loB * pad : loB + pad, y: y, symbol: 'triangle-left', colour: colour}); }
                    if (up > hiB) { arrows.push({x: log ? hiB / pad : hiB - pad, y: y, symbol: 'triangle-right', colour: colour}); }
                });
                arrows.forEach((a) => data.push({
                    type: 'scatter', mode: 'markers', x: [a.x], y: [a.y], hoverinfo: 'skip', showlegend: false,
                    marker: {symbol: a.symbol, size: 9 * sc, color: a.colour}, name: 'continues',
                }));
            }
            layout.margin = Object.assign({}, layout.margin, {b: 24, t: 6});
            layout.height = 92;  // the row is 96px: the axis labels are never cut
            // drag left / right to see the rest of the plot (double-click: back to the start);
            // the rows (y axis) stay fixed
            xa.fixedrange = false;
            layout.yaxis = Object.assign({}, layout.yaxis, {fixedrange: true});
            layout.dragmode = 'pan';
        }
        ['xaxis', 'yaxis'].forEach((ax) => {
            if (layout[ax] && layout[ax].visible !== false) {
                layout[ax].linecolor = '#c9d3dc';
                layout[ax].tickcolor = '#c9d3dc';
                layout[ax].tickfont = {color: '#5b6b7b', size: 11, family: 'Inter, sans-serif'};
            }
        });
        layout.font = Object.assign({family: 'Inter, sans-serif'}, layout.font || {});
        f.layout = layout;
        return f;
    } catch (e) {
        return fig;
    }
}

dagcomponentfuncs.DCC_GraphClickData = function (props) {
    const { setData, value } = props;
    
    // Check if the value is a figure (you may need to adjust this condition)
    const isFigure = typeof value === 'object' && value.hasOwnProperty('data') && value.hasOwnProperty('layout');
    
    // If it's a figure, render the graph; otherwise, render the cell value
    // dragging inside the plot moves it left / right; it must not start AG Grid's row dragging
    // (rowDragEntireRow in the nested tables), so the press stops at the plot (native listener: AG Grid
    // listens on the row, before React's own handlers would run)
    const boxRef = React.useRef(null);
    React.useEffect(() => {
        const el = boxRef.current;
        if (!el) { return undefined; }
        const stop = (e) => e.stopPropagation();
        el.addEventListener('mousedown', stop);
        el.addEventListener('touchstart', stop, {passive: true});
        el.addEventListener('dragstart', stop);
        return () => {
            el.removeEventListener('mousedown', stop);
            el.removeEventListener('touchstart', stop);
            el.removeEventListener('dragstart', stop);
        };
    }, [isFigure]);

    if (isFigure) {
        return React.createElement(
            "div",
            {ref: boxRef, className: "kt-forest-pan", style: {height: '100%'},
             title: "Drag left or right to see the rest of the plot; double-click to reset"},
            React.createElement(window.dash_core_components.Graph, {
                figure: polishMiniForest(value),
                setProps: (graphProps) => {
                    if (graphProps['clickData']) {
                        setData(graphProps);
                    }
                },
                style: { height: '100%' },
                // wheel stays for scrolling the page / table (no wheel zoom)
                config: { displayModeBar: false, scrollZoom: false, doubleClick: 'reset', showAxisDragHandles: false },
            }),
            // "Enlarge": the plot in a large window with the values of the estimates. The click goes on to
            // AG Grid (cellClicked); the time marks it as this button, not a click in the plot
            // (pages/knowledge_translation.py: kt_forest_big)
            props.data && props.data.Treatment ? React.createElement("button", {
                key: "big", type: "button", className: "kt-forest-expand",
                title: "Enlarge: the forest plot with the values of the estimates",
                "aria-label": "Enlarge the forest plot",
                onClick: () => { window.__ktForestExpandAt = Date.now(); },
            }, "\u2922") : null
        );
    } else {
        return String(value);
    }
};





// // NMA-KIT: tooltip of a confidence rating (CINeMA): the rating and the six domains, in the app's
// colours (styles: .kt-tip in assets/kt.css). CustomTooltip: KIT summary (one column per outcome);
// CustomTooltip2: nested tables of the Detailed report.
function ktCinemaTooltip(certainty, domains) {
    const level = (v) => {
        const t = String(v || '').toLowerCase();
        if (t.indexOf('major') >= 0 || t.indexOf('high risk') >= 0) { return 'major'; }
        if (t.indexOf('some') >= 0 || t.indexOf('suspected') >= 0) { return 'some'; }
        if (t.indexOf('no ') >= 0 || t === 'no concerns' || t.indexOf('low risk') >= 0) { return 'none'; }
        return 'unknown';
    };
    const rating = String(certainty || 'Not available');
    const ratingClass = 'kt-tip-rating kt-tip-rating-' + rating.toLowerCase().replace(/\s+/g, '-');
    return React.createElement('div', {className: 'kt-tip'}, [
        React.createElement('div', {key: 'head', className: 'kt-tip-head'}, [
            React.createElement('span', {key: 't', className: 'kt-tip-title'}, 'Confidence rating'),
            React.createElement('span', {key: 'r', className: ratingClass}, rating),
        ]),
        React.createElement('div', {key: 'sub', className: 'kt-tip-sub'}, 'CINeMA domains'),
        React.createElement('div', {key: 'list', className: 'kt-tip-list'},
            domains.map(([label, value]) => React.createElement('div', {key: label, className: 'kt-tip-row'}, [
                React.createElement('span', {key: 'l', className: 'kt-tip-label'}, label),
                React.createElement('span', {key: 'v', className: 'kt-tip-level kt-tip-level-' + level(value)},
                    value == null || value === '' ? '–' : String(value)),
            ]))
        ),
    ]);
}

dagcomponentfuncs.CustomTooltip = function (props) {
    const i = props.outcomeIndex || 1;
    const d = props.data || {};
    return ktCinemaTooltip(d[`Certainty_out${i}`], [
        ['Within-study bias', d[`within_study_out${i}`]],
        ['Reporting bias', d[`reporting_out${i}`]],
        ['Indirectness', d[`indirectness_out${i}`]],
        ['Imprecision', d[`imprecision_out${i}`]],
        ['Heterogeneity', d[`heterogeneity_out${i}`]],
        ['Incoherence', d[`incoherence_out${i}`]],
    ]);
};

function getBackgroundColorForCertainty(certainty) {
    switch (certainty) {
        case 'Very low':
        case 'Very Low':
            return '#c4473a';
        case 'Low':
            return '#B85042';
        case 'Moderate':
            return 'rgb(248, 212, 157)';
        case 'High':
            return 'rgb(90, 164, 105)';
        default:
            return 'lightgrey';
    }
};


dagcomponentfuncs.CustomTooltip2 = function (props) {
    const d = props.data || {};
    return ktCinemaTooltip(d.Certainty, [
        ['Within-study bias', d.within_study],
        ['Reporting bias', d.reporting],
        ['Indirectness', d.indirectness],
        ['Imprecision', d.imprecision],
        ['Heterogeneity', d.heterogeneity],
        ['Incoherence', d.incoherence],
    ]);
};

function getBackgroundColorForCertainty(certainty) {
    switch (certainty) {
        case 'Very low':
        case 'Very Low':
            return '#c4473a';
        case 'Low':
            return '#B85042';
        case 'Moderate':
            return 'rgb(248, 212, 157)';
        case 'High':
            return 'rgb(90, 164, 105)';
        default:
            return 'lightgrey'; // Default background color
    }
};



// dagcomponentfuncs.CustomTooltip2 = function (props) {
//     const certainty = props.data.Certainty_out1;
//     const withinstudy = props.data.within_study_out1;
//     const reporting = props.data.reporting_out1;
//     const indirectness = props.data.indirectness_out1;
//     const imprecision = props.data.imprecision_out1;
//     const heterogeneity = props.data.heterogeneity_out1;
//     const incoherence = props.data.incoherence_out1;


//     const backgroundColor = getBackgroundColorForCertainty(certainty);

//     const info = [
//         React.createElement('h4', {}, "Certainty of evidence: " + certainty),
//         React.createElement('div', { style: { marginBottom: 8 } }, ''),
//         React.createElement('div', {}, 'Within-study bias: '+ withinstudy),
//         React.createElement('div', {}, 'Reporting bias: '+reporting),
//         React.createElement('div', {}, 'Indirectness: '+indirectness),
//         React.createElement('div', {}, 'Imprecision: '+imprecision),
//         React.createElement('div', {}, 'Heterogeneity: '+heterogeneity),
//         React.createElement('div', {}, 'Incoherence: '+incoherence),

//     ];

//     return React.createElement(
//         'div',
//         {
//             style: {
//                 border: '1pt solid white',
//                 backgroundColor: backgroundColor,
//                 padding: 10,
//                 lineHeight: '20px',
//             },
//         },
//         info
//     );
// };


// dagcomponentfuncs.CustomTooltip3 = function (props) {
//     const certainty = props.data.Certainty_out2;
//     const withinstudy = props.data.within_study_out2;
//     const reporting = props.data.reporting_out2;
//     const indirectness = props.data.indirectness_out2;
//     const imprecision = props.data.imprecision_out2;
//     const heterogeneity = props.data.heterogeneity_out2;
//     const incoherence = props.data.incoherence_out2;


//     const backgroundColor = getBackgroundColorForCertainty(certainty);

//     const info = [
//         React.createElement('h4', {}, "Certainty of evidence: " + certainty),
//         React.createElement('div', { style: { marginBottom: 8 } }, ''),
//         React.createElement('div', {}, 'Within-study bias: '+ withinstudy),
//         React.createElement('div', {}, 'Reporting bias: '+reporting),
//         React.createElement('div', {}, 'Indirectness: '+indirectness),
//         React.createElement('div', {}, 'Imprecision: '+imprecision),
//         React.createElement('div', {}, 'Heterogeneity: '+heterogeneity),
//         React.createElement('div', {}, 'Incoherence: '+incoherence),

//     ];

//     return React.createElement(
//         'div',
//         {
//             style: {
//                 border: '1pt solid white',
//                 backgroundColor: backgroundColor,
//                 padding: 10,
//                 lineHeight: '20px',
//             },
//         },
//         info
//     );
// };





function getBackgroundColorForCertainty(certainty) {
    switch (certainty) {
        case 'Very low':
        case 'Very Low':
            return '#c4473a';
        case 'Low':
            return '#B85042';
        case 'Moderate':
            return 'rgb(248, 212, 157)';
        case 'High':
            return 'rgb(90, 164, 105)';
        default:
            return 'lightgrey'; // Default background color
    }
};


dagcomponentfuncs.DMC_Button = function (props) {
    var { setData, data } = props;

    function onClick() {
        const temp = structuredClone(data);

        // swap treatment and reference
        props.node.data.Treatment = temp.Reference;
        props.node.data.Reference = temp.Treatment;

        data = props.node.data;

        // find all outcomes: RR_outX, OR_outX, HR_outX, ROM_outX (ratios), MD_outX, SMD_outX, RD_outX (differences)
        const outcomes = [];
        Object.keys(data).forEach(k => {
            const m = k.match(/^(RR|OR|HR|ROM|MD|SMD|RD)_out(\d+)$/);
            if (m) outcomes.push({ type: m[1], index: m[2] });
        });

        outcomes.forEach(({ type, index }) => {
            const valKey = `${type}_out${index}`;
            const loKey = `CI_lower_out${index}`;
            const hiKey = `CI_upper_out${index}`;
            const labelKey = `${type}_out${index}_label`;

            let main = parseFloat(data[valKey]);
            let lo = parseFloat(data[loKey]);
            let hi = parseFloat(data[hiKey]);

            if (type === "RR" || type === "OR" || type === "HR" || type === "ROM") {
                // invert (the lower limit becomes 1 / the upper one)
                const newLo = 1 / hi;
                const newHi = 1 / lo;
                main = 1 / main;
                lo = newLo;
                hi = newHi;
            } else {
                // flip sign MD / SMD / RD
                const newLo = -hi;
                const newHi = -lo;
                main = -main;
                lo = newLo;
                hi = newHi;
            }

            // apply updates directly to row data
            props.node.data[valKey] = main;
            props.node.data[loKey] = lo;
            props.node.data[hiKey] = hi;

            props.node.data[labelKey] =
                `${main.toFixed(2)} \n(${lo.toFixed(2)}, ${hi.toFixed(2)})`;

            // absolute differences ("Absolute differences" view): the other direction was computed with
            // the table (tools/skt_data_helpers.py add_absolute_labels)
            const absKey = `abs_out${index}_label`;
            if (absKey in data && (absKey + '_swap') in data) {
                const t = data[absKey];
                props.node.data[absKey] = data[absKey + '_swap'];
                props.node.data[absKey + '_swap'] = t;
            }
        });

        // refresh the grid row
        props.api.refreshCells({ rowNodes: [props.node], force: true });

        setData();
    }

    // icon as before
    let icon;
    if (props.icon) {
        icon = React.createElement(window.dash_iconify.DashIconify, {
            icon: props.icon,
            style: { color: props.color, fontSize: "24px" }
        });
    }

    return React.createElement(
        "div",
        {
            onClick,
            style: {
                background: "none",
                border: "none",
                cursor: "pointer",
                display: "flex",
                justifyContent: "center",
                alignItems: "center"
            }
        },
        icon
    );
};




// dagcomponentfuncs.StudyLink = function (props) {
//     return React.createElement(
//         'a',
//         {
//             href: props.node.data.link,
//             target: "_blank"
//         },
//         props.value
//     );
// };


dagcomponentfuncs.StudyLink = function (props) {
    return React.createElement(
        'a',
        {
            href: props.node.data.link,
            target: "_blank",
            style: {
                color: 'gray',
                textDecoration: 'none'
            },
            onMouseEnter: (e) => e.target.style.color = 'green',
            onMouseLeave: (e) => e.target.style.color = 'gray'
        },
        props.value
    );
};





// Keep AG Grid column menu available: add a small menu button that calls
// the grid-provided `showColumnMenu` function with the clicked element.
// dagcomponentfuncs.HeaderWithIcon = function (props) {
//     const [hover, setHover] = React.useState(false);
//     const iconId = "info-icon-" + props.column.colId;
//     // small menu button handler — AG Grid expects the target element to anchor the menu
//     function onMenuClick(e) {
//         if (typeof props.showColumnMenu === 'function') {
//             // use the currentTarget so AG Grid anchors correctly
//             props.showColumnMenu(e.currentTarget);
//             e.stopPropagation();
//         }
//     }

//     return React.createElement(
//         "div",
//         {
//             style: {
//                 display: "flex",
//                 alignItems: "center",
//                 gap: "6px",
//                 paddingRight: "4px",
//                 width: '100%',
//                 boxSizing: 'border-box'
//             }
//         },
//         [
//             React.createElement("span", { key: "label", style: { flex: 1, textAlign: 'center' } }, props.displayName),
//             React.createElement(
//                 "span",
//                 {
//                     key: "info",
//                     id: iconId,
//                     onMouseEnter: () => setHover(true),
//                     onMouseLeave: () => setHover(false),
//                     style: {
//                         cursor: "pointer",
//                         fontSize: "16px",
//                         color: hover ? "rgb(228, 28, 2)" : "rgb(184, 80, 67)",
//                         fontWeight: hover ? "bolder" : "bold",
//                         marginLeft: "4px"
//                     },
//                 },
//                 "ⓘ"
//             ),
//             // Menu button: only render when the grid/column allows it. AG Grid
//             // columns can set `suppressHeaderMenuButton: true` (or the grid-level
//             // default can be set). If suppression is requested, do not render
//             // the menu button here so the header stays clean.
//             (props.suppressHeaderMenuButton ? null : React.createElement(
//                 "span",
//                 {
//                     key: "menu",
//                     className: "ag-header-icon ag-header-cell-menu-button",
//                     title: "Column menu",
//                     onClick: onMenuClick,
//                     style: {
//                         cursor: 'pointer',
//                         padding: '0 6px',
//                         fontSize: '14px',
//                         color: '#666'
//                     }
//                 },
//                 "⋮"
//             ))
//         ]
//     );
// };


dagcomponentfuncs.HeaderWithIcon = function (props) {
    const [hover, setHover] = React.useState(false);
    const iconId = "info-icon-" + props.column.colId;

    // optional "+" / "−" (headerComponentParams.domainCols): shows / hides the CINeMA domain columns next to
    // a confidence rating (tools/skt_data_helpers.py cinema_domain_columns)
    const domainCols = Array.isArray(props.domainCols) ? props.domainCols : null;
    const domainsVisible = () => {
        if (!domainCols || !props.api || !props.api.getColumn) { return false; }
        const c = props.api.getColumn(domainCols[0]);
        return !!(c && c.isVisible());
    };
    const [domainsShown, setDomainsShown] = React.useState(domainsVisible());
    function toggleDomains(e) {
        e.stopPropagation();
        e.preventDefault();
        const show = !domainsVisible();
        if (props.api && props.api.setColumnsVisible) {
            props.api.setColumnsVisible(domainCols, show);
        } else if (props.columnApi && props.columnApi.setColumnsVisible) {
            props.columnApi.setColumnsVisible(domainCols, show);
        }
        setDomainsShown(show);
    }

    // Function to open column menu (AG Grid standard)
    function onMenuClick(e) {
        if (typeof props.showColumnMenu === 'function') {
            props.showColumnMenu(e.currentTarget);
            e.stopPropagation();
        }
    }

    // (column widths are set in Python: fit_header_widths in tools/utils.py; users can resize them)

    function infoButton() {
        return React.createElement(
            "button",
            {
                key: "info",
                type: "button",
                className: "nma-help-button kt-info-button kt-header-info",
                title: "More information",
                onMouseDown: (e) => e.stopPropagation(),
                onClick: (e) => {
                    e.stopPropagation();
                    e.preventDefault();
                    if (window.dash_clientside && window.dash_clientside.set_props) {
                        window.dash_clientside.set_props("kt_header_info", {data: {key: props.infoKey, t: Date.now()}});
                    }
                },
            },
            "i"
        );
    }

    return React.createElement(
        "div",
        {
            style: {
                display: "flex",
                alignItems: "center",
                gap: "6px",
                paddingRight: "4px",
                boxSizing: 'border-box',
                width: 'auto',  // allow container to fit content
            }
        },
        [
            // the "i" before the title (headerComponentParams.infoLeft): the title stays in the middle
            (props.infoKey && props.infoLeft ? infoButton() : null),

            // Header label
            React.createElement(
                "span",
                {
                    key: "label",
                    style: Object.assign({
                        textAlign: 'center',
                        whiteSpace: 'pre', 
                    }, props.infoLeft ? {flex: '1 1 auto'} : {})
                },
                props.displayName
            ),

            (domainCols ? React.createElement(
                "button",
                {
                    key: "domains",
                    type: "button",
                    className: "kt-domain-toggle" + (domainsShown ? " is-open" : ""),
                    title: domainsShown ? "Hide the CINeMA domains" : "Show the CINeMA domains of the confidence ratings",
                    onMouseDown: (e) => e.stopPropagation(),
                    onClick: toggleDomains,
                },
                domainsShown ? "\u2212" : "+"
            ) : null),

            // optional "i" (headerComponentParams.infoKey): opens the NMA-KIT info window for that key
            // (kt_header_info store -> open_kt_info in pages/knowledge_translation.py)
            (props.infoKey && !props.infoLeft ? infoButton() : null),

            // Menu button (optional, based on AG Grid suppressHeaderMenuButton)
            (!props.suppressHeaderMenuButton ? React.createElement(
                "span",
                {
                    key: "menu",
                    className: "ag-header-icon ag-header-cell-menu-button",
                    title: "Column menu",
                    onClick: onMenuClick,
                    style: {
                        cursor: 'pointer',
                        padding: '0 6px',
                        fontSize: '14px',
                        color: '#666'
                    }
                },
                "⋮"
            ) : null)
        ]
    );
};



// NMA-KIT Detailed report: reference treatment + a clear button that opens / closes its nested
// table (instead of AG Grid's small arrow). Used as cellRenderer "NestedToggle" in
// tools/skt_data_helpers.py. Styles: .kt-nested-* in assets/kt.css.
dagcomponentfuncs.NestedToggle = function (props) {
    const node = props.node;
    const [open, setOpen] = React.useState(!!(node && node.expanded));

    React.useEffect(() => {
        if (!node) { return undefined; }
        const update = () => setOpen(!!node.expanded);
        node.addEventListener('expandedChanged', update);
        return () => node.removeEventListener('expandedChanged', update);
    }, [node]);

    if (!node || node.detail) {
        return props.valueFormatted || props.value;
    }

    return React.createElement(
        "div",
        { className: "kt-nested-cell" },
        [
            React.createElement("span", { key: "name", className: "kt-nested-name" }, props.valueFormatted || props.value),
            React.createElement(
                "button",
                {
                    key: "toggle",
                    type: "button",
                    className: "kt-nested-toggle" + (open ? " is-open" : ""),
                    title: open
                        ? "Hide the comparisons with " + props.value
                        : "Show every intervention compared with " + props.value,
                    onClick: (e) => { e.stopPropagation(); node.setExpanded(!node.expanded); },
                },
                [
                    React.createElement("span", { key: "label" }, open ? "Hide comparisons" : "Show comparisons"),
                    React.createElement("span", { key: "icon", className: "kt-nested-icon", "aria-hidden": "true" }, open ? "▴" : "▾"),
                ]
            ),
        ]
    );
};

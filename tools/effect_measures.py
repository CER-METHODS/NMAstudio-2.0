"""The effect measures of NMAstudio, in one place: which are ratios (analysed on the log scale, shown on a log axis,
null value 1) and which are differences (null value 0). Keep in step with RATIO_MEASURES in R_Codes/all_R_functions.R.

Binary outcomes: odds ratio (OR), risk ratio (RR), risk difference (RD).
Continuous outcomes: mean difference (MD), standardised mean difference (SMD, Cohen's d as computed by meta::pairwise),
ratio of means (ROM).
Time to event (effect estimates only): hazard ratio (HR).
"""

RATIO_MEASURES = ("OR", "RR", "HR", "ROM")
DIFFERENCE_MEASURES = ("MD", "SMD", "RD")
BINARY_MEASURES = ("OR", "RR", "RD")
CONTINUOUS_MEASURES = ("MD", "SMD", "ROM")

MEASURE_NAMES = {
    "OR": "Odds ratio (OR)",
    "RR": "Risk ratio (RR)",
    "RD": "Risk difference (RD)",
    "MD": "Mean difference (MD)",
    "SMD": "Standardised mean difference (SMD, Cohen's d)",
    "ROM": "Ratio of means (ROM)",
    "HR": "Hazard ratio (HR)",
}


def is_ratio(sm):
    """True for ratio measures (log scale, null value 1)."""
    return str(sm or "").strip().upper() in RATIO_MEASURES


def null_value(sm):
    """The value of no effect: 1 for ratios, 0 for differences."""
    return 1.0 if is_ratio(sm) else 0.0


def is_binary(sm):
    return str(sm or "").strip().upper() in BINARY_MEASURES

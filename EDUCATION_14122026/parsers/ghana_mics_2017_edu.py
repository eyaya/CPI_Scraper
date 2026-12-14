"""Ghana MICS 2017/18 final report (GSS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_mics_2017_final_report.pdf, GSS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the shared MICS
reader (rotated tables turned upright). Fieldwork 15 October 2017 - 15 January
2018 -> period 2017, reference_period "2017/18".

Tables (MICS6 Learning chapter + literacy), all background characteristics as
printed; Male | Female | Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  % literate, women / men 15-49 (the distribution's header is
                     too garbled in the PDF to assign its 8 / 7 columns safely, so
                     only the published total percentage literate is emitted)
  LN.1.1   attendance to early childhood education, children 36-59 months (LN.1)
  LN.1.2   participation rate in organised learning (adjusted NAR, SDG 4.2.2),
           children age 5 at the start of the school year, + distribution
  LN.2.3   primary: adjusted NAR (LN.5a), % attending ECE, out-of-school rate
           (LN.6a), children of primary school age 6-11
  LN.2.4   lower secondary: adjusted NAR, % attending primary, out-of-school rate,
           age 12-14
  LN.2.6   upper secondary: adjusted NAR, % attending lower secondary / primary,
           out-of-school rate, age 15-17
  LN.2.7   gross intake rate to the last grade (primary, lower secondary),
           completion rates (primary, lower secondary, upper secondary),
           effective transition rate to lower secondary -- each with its own
           population column
  LN.2.8   gender parity indices of the adjusted NARs (primary, lower, upper
           secondary). Its girls/boys/total NAR columns are NOT emitted: they
           repeat LN.2.3/2.4/2.6 under the same key, and LN.2.8 prints lower
           secondary as 39.5 where LN.2.4 prints 39.7 (and 36.2 vs 36.6 for
           boys) -- the source tables are kept, the restatement is not.
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by sex
           (the summary indicator only; the component tasks are not schema topics)

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 primary school entry, LN.2.5
age for grade, LN.3.x support for learning (no schema topic); TC.10.x (early
learning materials).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Ghana MICS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017/18"

HEADINGS = {
    "mother's education": "education",
    "age at beginning of school year": "age",
    "school attendance": "school_attendance",
}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-14 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (15-17 years)"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    """Columns for Male | Female | Total blocks of `width` numbers each.
    fields: [(offset in block, topic, level, category)]; the block's last
    number is its "Number of children"."""
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"

SPECS = [
    # 8 distribution columns, Total, % literate, N
    TableSpec("SR.6.1W", "Literacy (women)", 11, [ecol(9, "literacy_rate", base=10)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # 7 distribution columns, Total, % literate, N
    TableSpec("SR.6.1M", "Literacy (Men)", 10, [ecol(8, "literacy_rate", base=9)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    # Attending ECE, Attending primary, Not attending, Total, adjusted NAR, N
    TableSpec("LN.1.2", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance",
                    category="Not attending early childhood education or primary school", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    # per sex: adjusted NAR, % attending ECE, % out of school, N
    TableSpec("LN.2.3", "Primary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    # per sex: adjusted NAR, % attending primary, % out of school, N
    TableSpec("LN.2.4", "Lower secondary school attendance and out of school adolescents", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    # per sex: adjusted NAR, % attending lower secondary, % attending primary, % out of school, N
    TableSpec("LN.2.6", "Upper secondary school attendance and out of school youth", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    # GIR primary, N | primary completion, N | transition, N | GIR lower sec, N |
    # lower sec completion, N | upper sec completion, N
    TableSpec("LN.2.7", "Gross intake, completion and effective transition rates", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of lower secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    # per level: girls, boys, total adjusted NAR, GPI
    TableSpec("LN.2.8", "Parity indices", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
    # per sex: read 90% words, 3 literal, 2 inferential, foundational, N; then total block
    # with "% book not available in appropriate language" before N
    TableSpec("LN.4.1", "Reading skills", 16,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=15)],
              population="Children age 7-14 years", age_group="7-14"),
    # per sex: number reading, discrimination, addition, pattern, foundational, N
    TableSpec("LN.4.2", "Numeracy skills", 18,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=17)],
              population="Children age 7-14 years", age_group="7-14"),
]

# Added 2026-12-12: school readiness (LN.2.1: % of children attending the first
# grade of primary school who attended pre-school / early childhood education
# the previous year) and primary school entry (LN.2.2: net intake rate to grade
# 1). Two columns each: the percentage and its unweighted / weighted N.
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age"
SPECS += [
    TableSpec("LN.2.1", "School readiness", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("LN.2.2", "Primary school entry", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY),
]


# Misprinted lines as extracted -> as meant. Typography only; no figure is changed.
FIXES = {
    "LN.2.7": {
        # a stray copy of Urban's upper-secondary completion rate (61.4, printed in
        # the Urban row) lands on the Region heading line of the rotated page
        "Region 61.4": "Region",
        # the wrapped "DK/Miss- / ing" label leaves the row's last cell ("-") on
        # the second label line: rejoined as one row
        "DK/Miss-": "DK/Missing * * * 26 * 2 * 7 0 - 0 -",
        "* * * 26 * 2 * 7 0 - 0": None,
        "ing -": None,
    },
    "LN.2.8": {
        # a trailing "Parity indices" block (wealth Poorest/Richest and area
        # Rural/Urban ratios, SDG 4.5.1): not gender parity, no schema topic
        "Parity indices": None,
        "Wealth": None,
        "Poorest/Richest1 0.7 0.7 0.7 na 0.4 0.3 0.3 na 0.1 0.2 0.2 na": None,
        "Area": None,
        "Rural/Urban2 0.9 0.9 0.9 na 0.7 0.7 0.7 na 0.4 0.4 0.4 na": None,
    },
    "LN.4.1": {
        # all cells suppressed; the PDF drops two '*' in the male block and glues
        # two in the total block
        "SSS/SHS/ Secondary * * 34 * * * * 9 * * * * ** 43":
            "SSS/SHS/ Secondary * * * * 34 * * * * 9 * * * * * 43",
        # no children, no figures (and no count printed for the total block)
        "Higher - - - - 0 - - - - 0 - - - - -": None,
    },
}


# The engine reads a digit glued to a letter as a footnote mark, so the grade
# labels "P1".."P6" (LN.4.1, and "P1" in LN.4.2) would all come out as "P" and
# collide. SUBS spaces them ("P 1") so the digit survives; RELABEL restores the
# printed spelling, and repairs footnote digits glued to a label ("15-241" =
# 15-24 + footnote 1).
SUBS = [(r"^P([1-6]) (?=[\d.*(-])", r"P \1 ")]
RELABEL = {
    "SR.6.1W": {"15-241": "15-24"},
    "SR.6.1M": {"15-241": "15-24"},
    "LN.4.1": {"7-82": "7-8", "P2-33": "P2-3", **{f"P {g}": f"P{g}" for g in range(1, 7)}},
    "LN.4.2": {"7-82": "7-8", "P 2-3 3": "P 2-3", "P 1": "P1"},
}


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      fixes=FIXES, relabel=RELABEL, subs=SUBS)


PARSERS = {"ghana_mics_2017_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_mics_2017_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 65.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 79.4,
    ("early_learning_participation", "pre_primary", _ECE36): 70.9,
    ("early_learning_participation", "pre_primary", _ECE5): 88.1,
    ("adjusted_net_attendance_rate", "primary", _PRI): 80.8,
    ("out_of_school_rate", "primary", _PRI): 6.5,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 39.7,
    ("out_of_school_rate", "lower_secondary", _LSEC): 6.9,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 19.6,
    ("out_of_school_rate", "upper_secondary", _USEC): 24.9,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 99.2,
    ("completion_rate", "primary", "Children age 14-16 years"): 71.0,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 47.4,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 47.4,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.03,
    ("foundational_reading", "all", "Children age 7-14 years"): 21.4,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 15.7,
    ("school_readiness", "primary", _READY): 90.8,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 48.3,
}

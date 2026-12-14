"""Nigeria MICS 2021 survey findings report (NBS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_mics_2021_final_report.pdf; UNICEF's MICS copy via Wayback, labelled
fallback -- see indicators/health/sources/nigeria_mics_2021.yaml), read in
place through `discover: shared_copy` with the shared MICS reader. Fieldwork
2021 -> period 2021.

Tables (MICS6 Learning chapter + literacy), all background characteristics as
printed (geopolitical zones; the 36 states + FCT as `region`); Male | Female |
Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy distribution by highest level attended (None,
                     Primary, Junior / Senior secondary each split literate /
                     illiterate; Higher/tertiary; Missing/DK literate /
                     illiterate) + total % literate, women / men 15-49
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted NAR, SDG 4.2.2),
           children age 5 at the start of the school year, + distribution
  LN.2.3   primary (6-11): adjusted NAR, % attending ECE, out-of-school rate
  LN.2.4   junior secondary (12-14): adjusted NAR, % attending primary, OOS
  LN.2.6   senior secondary (15-17): adjusted NAR, % attending junior
           secondary / primary, OOS
  LN.2.7   gross intake to the last grade (primary, junior secondary),
           completion rates (primary 14-16, lower secondary 17-19, upper
           secondary 20-22), effective transition rate -- each with its own
           population; "na" for mother's education where not applicable
  LN.2.8   gender parity indices of the adjusted NARs only (its NAR columns
           restate LN.2.3/2.4/2.6)
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by sex,
           + the gender parity index printed in the total block

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 primary entry, LN.2.5 age
for grade, LN.3.x support for learning, reading/numeracy component tasks and
"book not available in appropriate language" (no schema topic).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Nigeria MICS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

HEADINGS = {
    "states": "region", "state": "region", "geopolitical zone": "zone",
    "education/ mother's education": "education",
    "education/mother's education": "education",
    "mother's education": "education",
    "age at beginning of school year": "age",
    "school attendance": "school_attendance",
}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of junior secondary school age at the beginning of the school year (12-14 years)"
_USEC = "Children of senior secondary school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance rate, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))

_LIT_CATS = ["None, literate", "None, illiterate", "Primary, literate", "Primary, illiterate",
             "Junior secondary, literate", "Junior secondary, illiterate",
             "Senior secondary, literate", "Senior secondary, illiterate", "Higher/tertiary",
             "Missing/DK, literate", "Missing/DK, illiterate"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    # 11 distribution columns, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=13) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(12, "literacy_rate", base=13))
    return TableSpec(table, title, 14, cols, population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1W", "Literacy (women)", "female", "Women age 15-49"),
    _literacy("SR.6.1M", "Literacy (men)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary education", base=5),
               ecol(2, "current_attendance",
                    category="Not attending any level of education (out of school)", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "School attendance among children of primary school age", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "School attendance among children of lower secondary school age", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    TableSpec("LN.2.6", "School attendance among children of upper secondary school age", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Junior secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    TableSpec("LN.2.7", "Gross intake, completion and effective transition rates", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of junior secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Parity indices", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="junior secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="senior secondary"))],
              population="(per column)"),
    # male: read90, 3 literal, 2 infer, foundational, N | female: same |
    # total: read90, literal, infer, foundational, GPI, % book n/a, N
    TableSpec("LN.4.1", "Foundational reading skills", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14 years")],
              population="Children age 7-14 years", age_group="7-14"),
    # male: number reading, discrimination, addition, pattern, foundational, N |
    # female: same | total: 4 tasks, foundational, GPI, N
    TableSpec("LN.4.2", "Foundational numeracy skills", 19,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=18),
               ecol(17, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational numeracy skills, children age 7-14 years")],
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

END_PATTERNS = [r"^P a g e\s*\|"]
RELABEL: dict = {}
# A "Parity indices" block (poorest/richest, rural/urban and difficulty ratios,
# SDG 4.5.1) is printed inside LN.2.8, LN.4.1 and LN.4.2: not gender parity, no
# schema topic -- its lines are dropped (the "Area" / "Functional difficulties"
# heading it leaves behind then carries no rows). No figure is changed.
FIXES = {
    "LN.2.8": {
        "Parity indices": None, "Wealth": None,
        "Poorest/Richest1 0.44 0.45 0.45 0.98 0.18 0.18 0.18 1.00 0.16 0.18 0.17 na": None,
        "Rural/Urban2 1.39 1.35 1.37 1.03 1.94 1.89 1.91 1.02 1.84 1.73 1.79 na": None,
    },
    "LN.4.1": {
        "Parity indices": None, "Wealth": None,
        "Poorest/Richest7 0.09 0.08 0.08 0.08 na 0.06 0.05 0.06 0.05 na 0.08 0.07 0.07 0.06 na na na": None,
        "Rural/Urban8 0.33 0.32 0.31 0.30 na 0.31 0.29 0.29 0.28 na 0.32 0.30 0.30 0.29 na na na": None,
        "Difficulties/No difficulties9 0.60 0.57 0.59 0.58 na 0.63 0.61 0.63 0.61 na 0.61 0.59 0.61 0.59 na na na": None,
    },
    "LN.4.2": {
        "Parity indices": None,
        "Poorest/Richest7 0.14 0.14 0.20 0.14 0.08 na 0.12 0.13 0.17 0.14 0.07 na 0.13 0.14 0.18 0.14 0.08 na na": None,
        "Rural/Urban8 0.42 0.44 0.48 0.44 0.33 na 0.40 0.40 0.47 0.40 0.30 na 0.41 0.42 0.47 0.42 0.31 na na": None,
        "Difficulties/No difficulties9 0.64 0.71 0.73 0.76 0.60 na 0.68 0.70 0.71 0.77 0.60 na 0.66 0.70 0.72 0.77 0.60 na na": None,
    },
}
# Typography only (as the health module's page normalisation): "(*)" =
# suppressed (fewer than 25 unweighted cases), read as "*"; a continuation
# page's title "Table X: ... (Continued)" -> the reader's form "Table X (cont'd)"
# (LN.1.2 wraps its "(Continued)" onto the next line).
SUBS = [
    (r"(?<= )\(\*\)", "*"),
    (r"^(Table [A-Z]{2}\.\d+(?:\.\d+)*[A-Z]?):.*\(Continued\)\s*$", r"\1 (cont'd)"),
    (r"^(Table LN\.1\.2): Participation rate in organised learning, one year before the official$",
     r"\1 (cont'd)"),
    # footnote marks glued to a row label (the engine would misread the label
    # or the digits): "Total1,4", "15-241", "7-82,5", "Primary 2-33,6", "6A"/"6B"
    (r"^Total1,4 ", "Total "),
    (r"^15-241 ", "15-24 "),
    (r"^7-82,5 ", "7-8 "),
    (r"^Primary 2-33,6 ", "Primary 2-3 "),
    (r"^6[AB] ", "6 "),
]


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      fixes=FIXES, relabel=RELABEL, subs=SUBS, end_patterns=END_PATTERNS)


PARSERS = {"nigeria_mics_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_mics_2021_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 42.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 55.2,
    ("literacy_status", "all", "Women age 15-49", "female", "None, illiterate"): 26.3,
    ("early_learning_participation", "pre_primary", _ECE36): 37.8,
    ("early_learning_participation", "pre_primary", _ECE5): 63.2,
    ("adjusted_net_attendance_rate", "primary", _PRI): 68.4,
    ("out_of_school_rate", "primary", _PRI): 25.6,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 47.6,
    ("out_of_school_rate", "lower_secondary", _LSEC): 24.9,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 46.7,
    ("out_of_school_rate", "upper_secondary", _USEC): 34.3,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 66.2,
    ("completion_rate", "primary", "Children age 14-16 years"): 73.1,
    ("transition_rate", "lower_secondary",
     "Children who were in the last grade of primary school the previous year and are not "
     "repeating that grade in the current school year"): 84.0,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 67.7,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 53.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.99,
    ("gender_parity_index", "upper_secondary", _GPI.format(lvl="senior secondary")): 1.11,
    ("foundational_reading", "all", "Children age 7-14 years"): 26.8,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 25.3,
    ("school_readiness", "primary", _READY): 51.3,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 42.8,
}

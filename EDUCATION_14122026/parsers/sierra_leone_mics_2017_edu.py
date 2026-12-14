"""Sierra Leone MICS 2017 survey findings report (Stats SL) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Sierra_Leone/sierra_leone_mics_2017_final_report.pdf, Stats SL's own file via
its Wayback `id_` capture), read in place through `discover: shared_copy`.
Pages are normalised with the HEALTH module's own page reader
(indicators.health.parsers.sierra_leone_mics_2017._pages: "(*)" cells as "*",
wrapped row labels rejoined), then read with the shared MICS engine through the
education helper. Fieldwork 2017 -> period 2017.

Tables (MICS6 Learning chapter + literacy), all background characteristics as
printed (4 regions -- the pre-2017 provinces -- as `region`, 14 districts as
`district`); Male | Female | Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy distribution by highest level attended (Pre-primary
                     or none / Primary each split literate / illiterate; Junior
                     secondary; Senior secondary or higher; Missing) + % literate
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted NAR), age 5
  LN.2.3   primary (6-11): adjusted NAR, % not attending school or ECE,
           % attending ECE, out-of-school rate
  LN.2.4   lower secondary (12-14): adjusted NAR, % attending primary, OOS
  LN.2.6   upper secondary (15-17): adjusted NAR, % attending lower secondary /
           primary, OOS
  LN.2.7   gross intake to the last grade, completion and effective transition
           rates, each with its own population
  LN.2.8   gender parity indices of the adjusted NARs only
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by sex

NOT IN THIS ROUND: LN.2.1/2.2/2.5, LN.3.x, reading/numeracy component tasks;
the wealth / area / orphanhood parity ratios printed under LN.2.8 (dropped).
"""
from __future__ import annotations

from indicators.health.parsers import sierra_leone_mics_2017 as _h

from . import _survey_edu as _se
from ._survey_edu import TableSpec, ecol

SURVEY = "Sierra Leone MICS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017"

HEADINGS = {**_h.HEADINGS, "region": "region", "district": "district",
            "mother's education": "education", "school attendance": "school_attendance",
            # LN.4.2 misprints the heading ("ifficulties"); mapped as printed
            "mother's functional ifficulties": "mother_functional_difficulty"}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-14 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))
_LIT_CATS = ["Pre-primary or none, literate", "Pre-primary or none, illiterate",
             "Primary, literate", "Primary, illiterate", "Junior secondary",
             "Senior secondary or higher", "Missing"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    # 7 distribution columns, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="15-49")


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
                    category="Not attending an early childhood education programme or primary education",
                    base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    # per sex: adjusted NAR, % not attending school or ECE, % attending ECE, OOS, N
    TableSpec("LN.2.3", "Primary school attendance and out of school children", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all",
                           "Not attending school or early childhood education"),
                          (2, "current_attendance", "all", "Early childhood education"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Lower secondary school attendance and out of school adolescents", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    TableSpec("LN.2.6", "Upper secondary school attendance and out of school youth", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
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
                    population="Children of the official age for the last grade of lower secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Parity indices", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
    # per sex: read 90%, 3 literal, 2 inferential, foundational, N; total block
    # adds "% book not available in appropriate language" before N
    TableSpec("LN.4.1", "Reading skills", 16,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=15)],
              population="Children age 7-14 years", age_group="7-14"),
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

# The wealth / area / orphanhood parity ratios printed after LN.2.8's rows
# (SDG 4.5.1, no schema topic) are dropped; the "Area" heading they leave
# behind then carries no rows. No figure is changed.
FIXES = {
    "LN.2.8": {
        "Parity indices": None, "Wealth": None,
        "Poorest/Richest1 0.75 0.67 0.70 na 0.21 0.16 0.19 na 0.07 0.08 0.07 na": None,
        "Rural/Urban2 0.86 0.80 0.83 na 0.33 0.33 0.33 na 0.17 0.25 0.21 na": None,
        "Orphanhood": None,
        "Orphans/non-orphans 1.01 0.73 0.88 na 0.91 0.93 0.92 na 0.73 0.67 0.71 na": None,
        # Mother's education "No information" prints 8 of 12 cells and
        # "Missing/DK" 10: the upper-secondary block of the first matches LN.2.6,
        # but its first block matches neither LN.2.3 nor LN.2.4, so no GPI can
        # be placed with confidence -- both rows are withheld.
        "No informationA 49.3 100.0 76.2 0.49 31.0 37.0 33.5 0.84": None,
        "Missing/DK 100.0 35.2 57.4 2.84 0.0 0.0 0.0 0.0 0.0 0.0": None,
    },
    "LN.4.2": {
        # the school-attendance row label "Early childhood / education" wraps
        # around its numbers line: rejoined as one row
        "Early childhood": "Early childhood education (22.8) (31.8) (19.0) (0.0) (0.0) 29 "
                           "(6.2) (0.0) (0.0) (0.0) (0.0) 37 13.4 13.8 8.2 0.0 0.0 66",
        "(22.8) (31.8) (19.0) (0.0) (0.0) 29 (6.2) (0.0) (0.0) (0.0) (0.0) 37 13.4 13.8 8.2 0.0 0.0 66": None,
        "education": None,
        # labels centred around their numbers line ("Pre-primary or" / numbers /
        # "none"): rejoined as one row each
        "Pre-primary or": None, "none": None,
        "29.5 29.1 19.4 25.8 9.9 5,433 28.4 27.7 18.2 23.3 8.8 5,059 29.0 28.4 18.8 24.6 9.4 10,492":
            "Pre-primary or none 29.5 29.1 19.4 25.8 9.9 5,433 28.4 27.7 18.2 23.3 8.8 5,059 "
            "29.0 28.4 18.8 24.6 9.4 10,492",
        "Senior Secondary": None, "or Higher": None,
        "57.7 62.5 38.2 50.6 26.5 779 56.8 58.5 38.4 48.4 25.5 916 57.2 60.4 38.3 49.4 25.9 1,694":
            "Senior Secondary or Higher 57.7 62.5 38.2 50.6 26.5 779 56.8 58.5 38.4 48.4 25.5 916 "
            "57.2 60.4 38.3 49.4 25.9 1,694",
        "Has functional": None, "Has no functional": None, "difficulty": None,
        "29.8 31.8 21.8 28.3 12.0 1,777 30.7 30.6 19.7 31.4 11.4 1,712 30.2 31.2 20.8 29.9 11.7 3,488":
            "Has functional difficulty 29.8 31.8 21.8 28.3 12.0 1,777 30.7 30.6 19.7 31.4 11.4 1,712 "
            "30.2 31.2 20.8 29.9 11.7 3,488",
        "36.1 36.9 23.6 30.4 13.2 5,909 34.7 34.7 23.8 27.5 11.5 5,830 35.4 35.8 23.7 29.0 12.4 11,739":
            "Has no functional difficulty 36.1 36.9 23.6 30.4 13.2 5,909 34.7 34.7 23.8 27.5 11.5 5,830 "
            "35.4 35.8 23.7 29.0 12.4 11,739",
        "48.5 46.5 30.0 34.3 19.2 867 32.0 34.0 19.6 30.1 8.1 749 40.9 40.7 25.2 32.4 14.0 1,616":
            "Has functional difficulty 48.5 46.5 30.0 34.3 19.2 867 32.0 34.0 19.6 30.1 8.1 749 "
            "40.9 40.7 25.2 32.4 14.0 1,616",
        "32.7 34.5 22.9 29.5 12.1 4,816 33.4 32.9 23.1 28.0 11.6 4,642 33.0 33.7 23.0 28.8 11.9 9,458":
            "Has no functional difficulty 32.7 34.5 22.9 29.5 12.1 4,816 33.4 32.9 23.1 28.0 11.6 4,642 "
            "33.0 33.7 23.0 28.8 11.9 9,458",
        # junior-secondary grades repeat the primary grade labels: named by level
        "Grade 1 87.0 77.5 57.2 63.4 43.9 385 77.0 68.2 58.8 64.2 39.7 310 82.5 73.3 57.9 63.8 42.0 694":
            "JSS Grade 1 87.0 77.5 57.2 63.4 43.9 385 77.0 68.2 58.8 64.2 39.7 310 82.5 73.3 57.9 63.8 42.0 694",
        "Grade 2 92.5 84.6 58.7 71.0 46.7 278 88.2 81.4 52.3 58.4 36.3 217 90.6 83.2 55.9 65.5 42.1 496":
            "JSS Grade 2 92.5 84.6 58.7 71.0 46.7 278 88.2 81.4 52.3 58.4 36.3 217 90.6 83.2 55.9 65.5 42.1 496",
        "Grade 3 98.4 88.7 64.4 58.5 48.0 100 100.0 91.7 75.2 55.8 39.8 112 99.2 90.3 70.1 57.1 43.7 212":
            "JSS Grade 3 98.4 88.7 64.4 58.5 48.0 100 100.0 91.7 75.2 55.8 39.8 112 99.2 90.3 70.1 57.1 43.7 212",
    },
    "SR.6.1W": {
        # the women's table prints no "Functional difficulties" heading (SUBS
        # inserts it, as the men's table prints it); the centred labels are
        # rejoined onto their numbers lines
        "Has functional": None, "Has no functional": None, "difficulty": None,
        "0.1 50.6 0.4 11.3 15.0 22.7 0.0 100.0 38.1 15,430":
            "Has no functional difficulty 0.1 50.6 0.4 11.3 15.0 22.7 0.0 100.0 38.1 15,430",
    },
    "LN.4.1": {
        "Grade 1 83.2 79.3 78.7 72.4 385 62.1 52.3 52.6 43.7 310 73.8 67.3 67.0 59.6 5.1 694":
            "JSS Grade 1 83.2 79.3 78.7 72.4 385 62.1 52.3 52.6 43.7 310 73.8 67.3 67.0 59.6 5.1 694",
        "Grade 2 78.9 69.0 74.9 66.4 278 76.2 80.1 76.4 63.4 217 77.7 73.9 75.6 65.1 3.2 496":
            "JSS Grade 2 78.9 69.0 74.9 66.4 278 76.2 80.1 76.4 63.4 217 77.7 73.9 75.6 65.1 3.2 496",
        "Grade 3 96.4 90.1 94.2 86.5 100 98.0 97.5 88.2 85.8 112 97.2 94.0 91.1 86.1 0.0 212":
            "JSS Grade 3 96.4 90.1 94.2 86.5 100 98.0 97.5 88.2 85.8 112 97.2 94.0 91.1 86.1 0.0 212",
        # The four mother's-education rows are CORRUPT in the PDF itself: each
        # female block ends in a repeat of its first percentage where the count
        # belongs (5,433 / 31.6) and the total block is shifted. Withheld.
        "Pre-primary or none 34.3 16.6 15.5 12.5 5,433 31.6 16.0 15.1 11.5 31.6 0.2 0.0 0.0 0.0 0.0 2,414": None,
        "Primary 41.7 23.2 22.8 19.8 835 38.1 22.9 19.2 15.3 38.1 33.0 16.3 15.3 12.0 23.7 10,492": None,
        "Junior Secondary 51.8 33.3 32.1 27.4 634 51.9 21.5 22.3 15.1 51.9 39.8 23.0 20.9 17.5 24.4 1,739": None,
        "Senior Secondary or Higher 60.7 42.0 36.6 34.4 779 61.9 44.2 43.0 37.2 61.9 51.9 27.2 27.1 21.1 15.0 1,297": None,
    },
}
# Footnote marks glued to a row label: "South≠" (a region flag), "Total1",
# "Grade 2-33" (Grade 2-3 + footnote 3); a stray backtick before one heading.
SUBS = [(r"^South≠ ", "South "), (r"^Total1 ", "Total "), (r"^Grade 2-33 ", "Grade 2-3 "),
        (r"^15-241 ", "15-24 "),
        (r"^`(Mother.s functional difficulties)$", r"\1"),
        # SR.6.1W: insert the heading the women's table does not print, before
        # its "Has functional difficulty" row (anchored on that row's figures)
        (r"^(0\.0 63\.2 0\.5 15\.1 9\.0 12\.2 0\.0 100\.0 21\.7 208)$",
         "Functional difficulties (age 18-49 years)\nHas functional difficulty \\1")]
RELABEL: dict = {}


def parse(local_path: str):
    pages = _se._apply_subs(_h._pages(local_path), SUBS)
    recs = _se._relabel(_se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, FIXES,
                                     _h.END_PATTERNS), RELABEL)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"sierra_leone_mics_2017_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sierra_Leone/sierra_leone_mics_2017_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 41.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 58.3,
    ("early_learning_participation", "pre_primary", _ECE36): 11.5,
    ("early_learning_participation", "pre_primary", _ECE5): 63.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 81.8,
    ("out_of_school_rate", "primary", _PRI): 18.1,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 36.2,
    ("out_of_school_rate", "lower_secondary", _LSEC): 19.0,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 28.6,
    ("out_of_school_rate", "upper_secondary", _USEC): 36.0,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 84.9,
    ("completion_rate", "primary", "Children age 14-16 years"): 64.2,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 44.2,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 21.7,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.07,
    ("foundational_reading", "all", "Children age 7-14 years"): 16.0,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 12.2,
    ("school_readiness", "primary", _READY): 12.9,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 62.7,
}

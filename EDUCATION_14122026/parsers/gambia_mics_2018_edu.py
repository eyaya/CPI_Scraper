"""The Gambia MICS 2018 survey findings report (GBoS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gambia/
gambia_mics_2018_final_report.pdf, GBoS's own file), read in place through
`discover: shared_copy`. Pages are normalised with the HEALTH module's own page
reader (indicators.health.parsers.gambia_mics_2018._pages: wrapped labels
rejoined, running footer ends a table), then read with the shared MICS engine
through the education helper. Fieldwork 2018 -> period 2018.

Tables (MICS6 Learning chapter + literacy), all background characteristics as
printed (8 Local Government Areas as `region`); Male | Female | Total column
blocks read as sex. Official ages: primary 7-12, lower secondary 13-15, upper
secondary 16-18:
  SR.6.1W / SR.6.1M  literacy distribution by highest level attended (Pre-primary
                     or none / Primary each split literate / illiterate;
                     Secondary+) + % literate, women / men 15-49
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted NAR), children one
           year younger than the official entry age of 7 (the caption's
           definition; the N column header prints the MICS template's "age 5")
  LN.2.3 / LN.2.4 / LN.2.6  adjusted NAR, attendance at other levels and
           out-of-school rates by sex
  LN.2.7   gross intake to the last grade, completion (primary 15-17, lower
           secondary 18-20, upper secondary 21-23) and effective transition
  LN.2.8   gender parity indices of the adjusted NARs only
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by sex

NOT IN THIS ROUND: LN.2.1/2.2/2.5, LN.3.x, reading/numeracy component tasks;
the wealth / area parity ratios printed under LN.2.8 (dropped).
"""
from __future__ import annotations

from indicators.health.parsers import gambia_mics_2018 as _h

from . import _survey_edu as _se
from ._survey_edu import TableSpec, ecol

SURVEY = "Gambia MICS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

HEADINGS = {**_h.HEADINGS, "lga": "region", "local government area": "region",
            "mother's education": "education", "school attendance": "school_attendance"}

_ECE36 = "Children age 36-59 months"
_ECE6 = ("Children one year younger than the official primary school entry age (7 years) "
         "at the beginning of the school year")
_PRI = "Children of primary school age at the beginning of the school year (7-12 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (13-15 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (16-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))
_LIT_CATS = ["Pre-primary or none, literate", "Pre-primary or none, illiterate",
             "Primary, literate", "Primary, illiterate", "Secondary+"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    # 5 distribution columns, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49")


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
              population=_ECE6, age_group="6"),
    TableSpec("LN.2.3", "Primary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="7-12"),
    TableSpec("LN.2.4", "Lower secondary school attendance and out of school adolescents", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="13-15"),
    TableSpec("LN.2.6", "Upper secondary school attendance and out of school youth", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="16-18"),
    TableSpec("LN.2.7", "Gross intake, completion and effective transition rates", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 15-17 years", age_group="15-17"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of lower secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 18-20 years", age_group="18-20"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 21-23 years", age_group="21-23")],
              population="(per column)"),
    TableSpec("LN.2.8", "Parity indices", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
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
_ENTRY = "Children of primary school entry age (7 years)"
SPECS += [
    TableSpec("LN.2.1", "School readiness", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("LN.2.2", "Primary school entry", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY, age_group="7"),
]

FIXES = {
    "LN.2.8": {
        "Parity indices": None, "Wealth": None,
        "Poorest/Richest1 0.74 0.77 0.75 na 0.48 0.43 0.46 na 0.25 0.30 0.27 na": None,
        "Rural/Urban2 0.84 0.90 0.86 na 0.57 0.66 0.61 na 0.37 0.43 0.40 na": None,
    },
    # LN.4.x: labels printed centred around their numbers line are rejoined; a
    # count the extraction moved off its row is put back in its column (each
    # checked against the sum of its parts, e.g. Grade 7-9 boys 167+146+37 = 350,
    # mother's education 8,292+1,684+2,827+9 = 12,812 ~ 12,813); an all-empty
    # block (no children) is printed blank and read as "-".
    "LN.4.1": {
        "Early childhood": None, "education": None,
        "(0.0) (0.0) (0.0) (0.0) 177 0.0 0.0 0.0 0.0 202 0.0 0.0 0.0 0.0 20.6 379":
            "Early childhood education (0.0) (0.0) (0.0) (0.0) 177 0.0 0.0 0.0 0.0 202 0.0 0.0 0.0 0.0 20.6 379",
        "Grade 2-3 3 8.1 6.8 6.5 3.8 1,700 8.2 9.4 7.4 6.3 2,123 8.1 8.2 7.0 5.2 20.2 3,823":
            "Grade 2-3 8.1 6.8 6.5 3.8 1,700 8.2 9.4 7.4 6.3 2,123 8.1 8.2 7.0 5.2 20.2 3,823",
        "Lower": None, "secondary": None,
        "65.3 68.2 62.6 54.3 399 71.8 70.3 70.5 62.6 706 69.5 69.5 67.7 59.6 5.6 1,105":
            "Lower secondary 65.3 68.2 62.6 54.3 399 71.8 70.3 70.5 62.6 706 69.5 69.5 67.7 59.6 5.6 1,105",
        "Upper": None, "secondary +": None,
        "(*) * * * 19 * * * * 0 * * * * * 19": "Upper secondary + * * * * 19 * * * * 0 * * * * * 19",
        "Pre-primary or": None, "none": None,
        "13.0 10.4 11.1 8.5 3,692 17.1 14.2 13.8 10.7 4,600 15.3 12.5 12.6 9.7 29.3 8,292":
            "Pre-primary or none 13.0 10.4 11.1 8.5 3,692 17.1 14.2 13.8 10.7 4,600 15.3 12.5 12.6 9.7 29.3 8,292",
        "2,827": None,
        "Secondary+ 24.1 23.7 22.4 17.9 1,247 28.2 27.1 25.9 22.8 1,581 26.4 25.6 24.4 20.7 19.3":
            "Secondary+ 24.1 23.7 22.4 17.9 1,247 28.2 27.1 25.9 22.8 1,581 26.4 25.6 24.4 20.7 19.3 2,827",
        "Has functional": None, "difficulty": None,
        "13.6 14.9 17.9 10.8 729 9.2 5.2 7.9 2.3 617 11.6 10.5 13.3 6.9 22.7 1,346":
            "Has functional difficulty 13.6 14.9 17.9 10.8 729 9.2 5.2 7.9 2.3 617 11.6 10.5 13.3 6.9 22.7 1,346",
    },
    "LN.4.2": {
        "Early childhood": None, "education": None,
        "0.0 6.8 0.0 0.0 0.0 177 0.0 9.4 9.6 0.0 0.0 185 0.0 8.1 4.9 0.0 0.0 362":
            "Early childhood education 0.0 6.8 0.0 0.0 0.0 177 0.0 9.4 9.6 0.0 0.0 185 0.0 8.1 4.9 0.0 0.0 362",
        "Lower": None, "secondary 350": None,
        "76.8 83.2 71.3 41.8 30.2 87.2 91.1 73.9 45.6 38.1 647 83.6 88.3 73.0 44.3 35.3 997":
            "Lower secondary 76.8 83.2 71.3 41.8 30.2 350 87.2 91.1 73.9 45.6 38.1 647 "
            "83.6 88.3 73.0 44.3 35.3 997",
        "167": None,
        "Grade 7 78.4 83.5 64.7 40.8 30.3 92.0 92.0 70.3 45.7 40.3 358 87.7 89.3 68.6 44.2 37.1 524":
            "Grade 7 78.4 83.5 64.7 40.8 30.3 167 92.0 92.0 70.3 45.7 40.3 358 87.7 89.3 68.6 44.2 37.1 524",
        "Upper": None, "secondary": None,
        "(*) * * * * 19 0 * * * * * 19": "Upper secondary * * * * * 19 - - - - - 0 * * * * * 19",
        "Pre-primary or": None, "none": None,
        "31.5 37.3 27.0 8.7 5.2 3,540 32.2 35.8 29.9 11.7 9.4 4,316 31.9 36.5 28.6 10.4 7.5 7,856":
            "Pre-primary or none 31.5 37.3 27.0 8.7 5.2 3,540 32.2 35.8 29.9 11.7 9.4 4,316 "
            "31.9 36.5 28.6 10.4 7.5 7,856",
        "Has functional": None, "difficulty": None,
        "29.7 37.8 35.5 17.1 7.0 682 20.9 30.4 25.6 10.6 8.0 597 25.6 34.3 30.9 14.0 7.5 1,278":
            "Has functional difficulty 29.7 37.8 35.5 17.1 7.0 682 20.9 30.4 25.6 10.6 8.0 597 "
            "25.6 34.3 30.9 14.0 7.5 1,278",
        "34.2 29.8 28.9 10.9 4.9 141 8.8 32.4 9.6 3.0 1.7 140 21.5 31.1 19.3 6.9 3.3 281":
            "Has functional difficulty 34.2 29.8 28.9 10.9 4.9 141 8.8 32.4 9.6 3.0 1.7 140 "
            "21.5 31.1 19.3 6.9 3.3 281",
    },
}
# Typography: footnote digits glued to labels ("Total1", "Total3", "15-241");
# a bare "Total" word in a column header (SR.6.1's "Total percentage literate"
# printed on two lines), which the reader would take for the Total row;
SUBS = [(r"^Total[13] ", "Total "), (r"^Grade 2-33 ", "Grade 2-3 "), (r"^15-241 ", "15-24 "), (r"^Total$", "(total column)"),
        # the literacy chapter's running footer "Sample coverage and characteristics of
        # respondents| page 40" contains "characteris", the reader's header marker
        (r"^Sample coverage and characteristics of respondents\|", "Sample coverage of respondents|")]
RELABEL: dict = {}


def parse(local_path: str):
    pages = _se._apply_subs(_h._pages(local_path), SUBS)
    recs = _se._relabel(_se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, FIXES,
                                     _h.END_PATTERNS), RELABEL)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"gambia_mics_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gambia/gambia_mics_2018_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 48.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 63.4,
    ("early_learning_participation", "pre_primary", _ECE36): 23.8,
    ("early_learning_participation", "pre_primary", _ECE6): 74.6,
    ("adjusted_net_attendance_rate", "primary", _PRI): 78.1,
    ("out_of_school_rate", "primary", _PRI): 18.4,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 44.2,
    ("out_of_school_rate", "lower_secondary", _LSEC): 26.2,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 30.7,
    ("out_of_school_rate", "upper_secondary", _USEC): 40.5,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 65.8,
    ("completion_rate", "primary", "Children age 15-17 years"): 65.5,
    ("transition_rate", "lower_secondary",
     "Children who were in the last grade of primary school the previous year and are not "
     "repeating that grade in the current school year"): 96.7,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 45.8,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 29.2,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.06,
    ("gender_parity_index", "lower_secondary", _GPI.format(lvl="lower secondary")): 1.30,
    ("foundational_reading", "all", "Children age 7-14 years"): 12.4,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 8.6,
    ("school_readiness", "primary", _READY): 69.0,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 58.2,
}

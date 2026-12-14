"""Lesotho MICS 2018 survey findings report (BoS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Lesotho/
lesotho_mics_2018_final_report.pdf, UNICEF's MICS copy -- the labelled
fallback, as health), read in place through `discover: shared_copy` with the
shared MICS reader. Fieldwork July - November 2018 -> period 2018.

Tables (MICS6 Learning chapter + literacy), every background characteristic as
printed; Male | Female | Total column blocks are read as sex. Ecological zones
(Lowlands, Foothills, Mountain(s), Senqu River Valley) are breakdown `zone` --
including in LN.4.1/4.2, which head them "Region".
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (primary or none:
                     literate / illiterate, secondary, higher, missing) + % literate
                     (incl. the 15-24 youth row, MICS SR.2)
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted NAR), age 5
  LN.2.3   primary (6-12): adjusted NAR, % attending ECE, out-of-school rate
  LN.2.4CS secondary (13-17, a Lesotho-specific table): adjusted NAR, % attending
           primary, out-of-school rate
  LN.2.4   lower secondary (13-15): adjusted NAR, % attending primary, out of school
  LN.2.6   upper secondary (16-17): adjusted NAR, % attending lower secondary /
           primary, out-of-school rate
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           (primary 15-17, lower secondary 18-20, upper secondary 20-22),
           effective transition to lower secondary
  LN.2.8   gender parity indices of the adjusted NARs (its NAR columns restate
           LN.2.3/2.4/2.6 and are not emitted; its trailing wealth / area /
           orphanhood parity block is not a schema topic)
  LN.4.1 / LN.4.2  foundational reading (English or Sesotho) / numeracy, 7-14

Withheld rows (FIXES, no figure changed):
* LN.2.7 "No information" under mother's education: its lower-secondary gross
  intake rate is printed 387.1 (on 42 cases), beyond any percent range the schema
  accepts, and the rest of the row restates the Total for children whose mother
  is not in the household; the whole row is not emitted.
* LN.4.2 "Lowlands": the PDF splits the row over two lines with the female and
  total blocks FIRST and a six-number block after; whether that block is the
  male one cannot be told from the text (both orders reproduce the Total), so
  the row is not emitted. The other split rows (Urban, Rural, Mountain, 8,
  Grade 2, ECE) wrap the male block first and are rejoined.

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 entry, LN.2.5 age for grade,
LN.3.x support for learning, LN.4.1E / LN.4.1S (single-language reading).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Lesotho MICS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

HEADINGS = {
    "ecological zone": "zone",
    "region": "zone",
    "orphanhood status": "orphanhood",
    "orphan hood status": "orphanhood",
    "main language spoken at home": "language",
    "main language used by teacher when teaching": "teaching_language",
}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-17 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (13-15 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (16-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


_LIT = ["Primary or none: literate", "Primary or none: illiterate", "Secondary", "Higher"]

SPECS = [
    # Lit, Illit, Secondary, Higher, Missing, Total, % literate, N
    TableSpec("SR.6.1W", "Literacy (women)", 8,
              [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
              + [ecol(4, "literacy_status", category="Missing", base=7),
                 ecol(6, "literacy_rate", base=7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # Lit, Illit, Secondary, Higher, Total, % literate, N
    TableSpec("SR.6.1M", "Literacy (men)", 7,
              [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
              + [ecol(5, "literacy_rate", base=6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance",
                    category="Not attending early childhood education or primary school", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Primary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-12"),
    TableSpec("LN.2.4CS", "Secondary school attendance and out of school adolescents", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="13-17"),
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
              population=_USEC, age_group="16-17"),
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
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Parity indices", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
    TableSpec("LN.4.1", "Reading skills (English or Sesotho)", 16,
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

FIXES = {
    "LN.2.7": {
        "No informationB na 0 80.4 481 62.1 57 387.1 42 44.3 2011 31.8 1842": None,
    },
    "LN.2.8": {
        "Parity indices": None,
        "Wealth": None,
        "Poorest/Richest1 0.99 0.93 0.96 na 0.43 0.30 0.37 na 0.54 0.20 0.36 na": None,
        ("Area", 2): None,          # the 2nd "Area" (the 1st heads Urban/Rural)
        "Rural/Urban2 1.02 0.98 1.00 na 0.78 0.56 0.67 na 0.81 0.53 0.66 na": None,
        "Orphan hood": None,
        "Orphans/non-orphans 0.98 0.98 0.98 na 0.80 0.49 0.72 na 0.75 0.84 0.78 na": None,
    },
    "LN.4.2": {
        "Urban 74.5 75.4 42.9 28.4 21.0 732":
            "Urban 74.5 75.4 42.9 28.4 21.0 732 80.2 78.8 47.6 25.4 19.4 852 77.6 77.2 45.4 26.8 20.2 1584",
        "80.2 78.8 47.6 25.4 19.4 852 77.6 77.2 45.4 26.8 20.2 1584": None,
        "Rural 51.1 54.0 33.5 15.3 9.0 1675":
            "Rural 51.1 54.0 33.5 15.3 9.0 1675 64.3 64.5 40.3 21.1 16.3 1531 57.4 59.0 36.7 18.1 12.5 3206",
        "64.3 64.5 40.3 21.1 16.3 1531 57.4 59.0 36.7 18.1 12.5 3206": None,
        "Lowlands 73.4 72.1 43.8 24.6 18.6 1528 70.0 69.5 41.6 24.0 17.0 2991": None,
        "66.5 66.8 39.2 23.4 15.3 1463": None,
        "Mountain 41.3 45.4 28.8 10.4 6.9 479":
            "Mountain 41.3 45.4 28.8 10.4 6.9 479 63.3 64.0 41.9 15.9 13.4 437 51.8 54.3 35.1 13.0 10.0 915",
        "63.3 64.0 41.9 15.9 13.4 437 51.8 54.3 35.1 13.0 10.0 915": None,
        "8 35.4 42.4 21.0 3.4 1.9 332":
            "8 35.4 42.4 21.0 3.4 1.9 332 57.5 60.7 34.2 6.7 4.1 302 45.9 51.1 27.3 4.9 2.9 635",
        "57.5 60.7 34.2 6.7 4.1 302 45.9 51.1 27.3 4.9 2.9 635": None,
        # ("(*)" already read as "*", see SUBS) the male count wraps to the next line
        "ECE * * * * * * * * * * 0 * * * * * 9":
            "ECE * * * * * 9 * * * * * 0 * * * * * 9",
        "9": None,
        "Grade 2 12.8 29.3 13.7 1.3 0.0 329":
            "Grade 2 12.8 29.3 13.7 1.3 0.0 329 14.6 27.2 19.9 1.1 0.1 306 13.7 28.3 16.7 1.2 0.1 635",
        "14.6 27.2 19.9 1.1 0.1 306 13.7 28.3 16.7 1.2 0.1 635": None,
    },
}

# The footnotes say "... in the background characteristic(s) of ...": the MICS
# reader takes the first line containing "characteris" as the column-header
# line, and this report prints no "Background characteristics" header, so the
# footnote would be taken for it and every row above it skipped. Reworded in
# the footnote only (no figure, no row label touched).
SUBS = [(r"^(Mother's functional difficulties)[^\w\s]+$", r"\1"),
        (r"background characteristics? (?=of )", "breakdown "),
        # the chapter footer "Sample coverage and characteristics of respondents"
        (r"and characteristics of respondents(?= \|)", "and respondents"),
        # suppressed cells print "(*)"; the reader knows the plain "*"
        (r"\(\*\)", "*")]
RELABEL = {
    "SR.6.1W": {"15-241": "15-24"},
    "SR.6.1M": {"15-241": "15-24"},
    "LN.4.1": {"7-82": "7-8", "Grade 2-33": "Grade 2-3"},
    "LN.4.2": {"7-82": "7-8", "Grade 2-33": "Grade 2-3"},
}


# The running footer of the Learning chapter ends a page with no footnote.
ENDS = [r"^Learn \| page \d+"]


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      fixes=FIXES, relabel=RELABEL, subs=SUBS, end_patterns=ENDS)


PARSERS = {"lesotho_mics_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Lesotho/lesotho_mics_2018_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 92.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 75.9,
    ("early_learning_participation", "pre_primary", _ECE36): 45.8,
    ("early_learning_participation", "pre_primary", _ECE5): 84.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 96.6,
    ("out_of_school_rate", "primary", _PRI): 2.7,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 56.1,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 54.5,
    ("out_of_school_rate", "lower_secondary", _LSEC): 14.1,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 22.1,
    ("out_of_school_rate", "upper_secondary", _USEC): 35.6,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 105.4,
    ("completion_rate", "primary", "Children age 15-17 years"): 79.9,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 44.3,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 31.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.01,
    ("gender_parity_index", "lower_secondary", _GPI.format(lvl="lower secondary")): 1.58,
    ("foundational_reading", "all", "Children age 7-14 years"): 44.2,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 15.0,
}

"""Zimbabwe MICS 2019 survey findings report (ZIMSTAT) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_mics_2019_final_report.pdf, ZIMSTAT's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Fieldwork January -
April 2019 -> period 2019.

Pages are read with the health module's normaliser (zimbabwe_mics_2019._pages:
the report separates thousands with a space, "10 129", joined by the reader's
word-spacing rule; "(Continued)" titles, "(*)" cells, footnote letters on
headings). Tables, all background characteristics as printed; Male | Female |
Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (pre-primary or
                     none / primary, each literate | illiterate; secondary; higher)
                     + total % literate
  LN.1.1   early childhood education attendance, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR), age 5
  LN.2.3   primary (6-12): adjusted NAR, % attending ECE, out-of-school rate
  LN.2.4   lower secondary (13-16): adjusted NAR, % attending primary, out of school
  LN.2.6   upper secondary: adjusted NAR, % attending lower secondary / primary,
           out of school (the report prints no upper-secondary age range)
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           rates (primary 15-17, lower secondary 19-21, upper secondary 21-23),
           effective transition to lower secondary
  LN.2.8   gender parity indices of the adjusted NARs (its girls/boys/total NAR
           columns restate LN.2.3/2.4/2.6 and are not emitted)
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by sex,
           + their gender parity index

WITHHELD: LN.2.7's "No information" mother's-education row (corrupt in the PDF:
it repeats the national lower/upper secondary completion figures).

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 entry, LN.2.5 age for grade,
LN.3.x support for learning (no schema topic); reading/numeracy component tasks.
"""
from __future__ import annotations

from indicators.health.parsers.zimbabwe_mics_2019 import END_PATTERNS, _pages
from indicators.health.parsers.zimbabwe_mics_2019 import HEADINGS as _H, WRAPPED as _W

from ._survey_edu import TableSpec, _apply_subs, _records, _relabel, ecol, to_education

# Learning-chapter group headings beyond the health round's; some wrap over two lines.
HEADINGS = {**_H,
            "mother's functional difficulties (age 18-49 years)": "mother_functional_difficulty",
            "child's functional difficulties (age 5-17 years)": "child_functional_difficulty",
            "child's functional difficulties (age 2-17 years)": "child_functional_difficulty"}
WRAPPED = set(_W) | {"mother's functional difficulties (age 18-49",
                     "child's functional difficulties (age 5-17",
                     "child's functional difficulties (age 2-17"}

SURVEY = "Zimbabwe MICS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-12 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (13-16 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SKILLS = "Children age 7-14 years"
_LIT = ["Pre-primary or none, literate", "Pre-primary or none, illiterate",
        "Primary, literate", "Primary, illiterate", "Secondary", "Higher"]
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49")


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
    TableSpec("LN.2.3", "Primary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-12"),
    TableSpec("LN.2.4", "Lower secondary school attendance and out of school adolescents", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="13-16"),
    TableSpec("LN.2.6", "Upper secondary school attendance and out of school youth", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC),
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
                    population="Adolescents age 19-21 years", age_group="19-21"),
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
    # male: 90% words, literal, inferential, foundational, N | female: same |
    # total: same 4, GPI, % book not available in appropriate language, N
    TableSpec("LN.4.1", "Reading skills", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14")],
              population=_SKILLS, age_group="7-14"),
    # male: 4 tasks, foundational, N | female: same | total: 4 tasks, foundational, GPI, N
    TableSpec("LN.4.2", "Numeracy skills", 19,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=18),
               ecol(17, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational numeracy skills, children age 7-14")],
              population=_SKILLS, age_group="7-14"),
]

# Misprinted lines as extracted -> as meant. Typography only; no figure is changed.
FIXES: dict = {
    "SR.6.1M": {
        # "Bulawayo" is printed below its own numbers: rejoined
        "0.0 0.8 5.1 3.1 68.6 22.5 100.0 96.2 219": "Bulawayo 0.0 0.8 5.1 3.1 68.6 22.5 100.0 96.2 219",
        "Bulawayo": None,
    },
    "LN.4.2": {
        # the wrapped label "Early childhood / education" sits around its numbers,
        # and the total block prints no GPI cell for it (absent, not zero)
        "Early childhood * * * * * 34 * * * * * 38 0.0 0.0 0.0 0.0 0.0 72":
            "Early childhood education * * * * * 34 * * * * * 38 0.0 0.0 0.0 0.0 0.0 na 72",
        "education": None,
    },
}
# Footnote marks glued to a Total label ("Total1,4" in LN.4.x, "Total3" in
# LN.2.8) hide it from the engine's Total rule.
SUBS: list = [(r"^Total(?:1,4|3) ", "Total ")]
# LN.1.2 ends with a "Parity indices" block (female/male, poorest/richest,
# rural/urban ratios to one decimal): the table is read up to it, not into it.
# The Learning chapter's running footer is lower-case ("LEARN | page 203").
_END = END_PATTERNS + [r"^Parity indices$", r"^\S.*\|\s*page\s+\d+$"]
RELABEL: dict = {}


def parse(local_path: str):
    pages = _apply_subs(_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "mics", HEADINGS, WRAPPED, FIXES, _END), RELABEL)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")
    # LN.2.7's "No information" (mother's education) row is corrupt in the PDF:
    # its lower/upper secondary completion cells repeat the national Total
    # (54.0 on 2,233; 15.3 on 1,954) where every other mother's-education row
    # prints "na", and its primary completion is printed "86" without a decimal.
    # The whole row is withheld (it also carries a GIR of 371.2 on 46 cases).
    bad = (df["table_ref"] == "Table LN.2.7") & (df["characteristic"] == "No information")
    return df.loc[~bad].reset_index(drop=True)


PARSERS = {"zimbabwe_mics_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_mics_2019_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 92.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 89.4,
    ("early_learning_participation", "pre_primary", _ECE36): 28.4,
    ("early_learning_participation", "pre_primary", _ECE5): 81.0,
    ("adjusted_net_attendance_rate", "primary", _PRI): 90.5,
    ("out_of_school_rate", "primary", _PRI): 4.7,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 59.5,
    ("out_of_school_rate", "lower_secondary", _LSEC): 23.6,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 8.5,
    ("out_of_school_rate", "upper_secondary", _USEC): 70.3,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 92.8,
    ("completion_rate", "primary", "Children age 15-17 years"): 88.8,
    ("completion_rate", "lower_secondary", "Adolescents age 19-21 years"): 54.0,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 15.3,
    ("gender_parity_index", "lower_secondary", _GPI.format(lvl="lower secondary")): 1.19,
    ("foundational_reading", "all", _SKILLS): 44.4,
    ("foundational_numeracy", "all", _SKILLS): 24.6,
}

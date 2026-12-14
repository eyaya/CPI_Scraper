"""Eswatini MICS 2021-22 survey findings report (CSO) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eswatini/
eswatini_mics_2021_final_report.pdf, UNICEF's MICS copy -- the labelled
fallback, as health), read in place through `discover: shared_copy` with the
shared MICS reader. Fieldwork 2021-2022 -> period 2021, reference_period
"2021/22". The four regions are breakdown `region`.

Tables (MICS6 Learning chapter + literacy), every background characteristic as
printed; Male | Female | Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (pre-primary or
                     none / primary: literate, illiterate; secondary or higher;
                     vocational: literate, illiterate) + % literate
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted), age 5
  LN.2.3   primary (6-12): adjusted NAR, % attending ECE, out-of-school rate
  LN.2.4   lower secondary (13-15): adjusted NAR, % attending primary, out of school
  LN.2.6   upper secondary (16-17): adjusted NAR, % attending lower secondary /
           primary, out-of-school rate
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           (primary 15-17, lower secondary 18-20, upper secondary 20-22),
           effective transition to lower secondary
  LN.2.8   gender parity indices of the adjusted NARs (its ANAR columns restate
           LN.2.3/2.4/2.6 and are not emitted)
  LN.4.1 / LN.4.2  foundational reading (English or Siswati) / numeracy, 7-14, by
           sex, + the gender parity index printed in the Total block

Page preparation in this module (no figure changed):
* LN.4.1 / LN.4.2 are split by COLUMNS across pages under ONE title: Male |
  Female blocks on the first pages, the Total block (with GPI and, for reading,
  "book not available") on the next. The Total-block pages are re-titled
  "LN.4.1T" / "LN.4.2T" so each part is read with its own spec; their rows
  carry table_ref "Table LN.4.1" / "LN.4.2" again.
* Several tables close with a "Parity indices" block (wealth / area /
  functioning ratios, SDG 4.5.1, no schema topic): cut from "Parity indices" to
  the footnotes.
* Footnotes / footer containing "characteristic(s) of" are reworded (the MICS
  reader would take them for the column-header line); "(*)" suppressed cells
  are read as "*", "_" (no cases) as "-"; footnote letters spaced after a group
  heading ("Mother's education C,D") are dropped.

NOT IN THIS ROUND: LN.2.1 readiness, LN.2.2 entry, LN.2.5 age for grade, LN.3.x
parental involvement / learning environment / Covid-19 tables, LN.4.CS1/CS2
(single-language reading), LN.5.x school information.
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mics

from . import _survey_edu as _edu
from ._survey_edu import TableSpec, ecol

SURVEY = "Eswatini MICS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021/22"

HEADINGS = {
    "school management": "school_management",
    "country of schooling": "country_of_schooling",
    "age at beginning of school": "age",
    "mother's functional": "mother_functional_difficulty",
}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-12 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (13-15 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (16-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance rate, {lvl} school age"
_C714 = "Children age 7-14 years"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


_LIT = ["Pre-primary or none: literate", "Pre-primary or none: illiterate",
        "Primary: literate", "Primary: illiterate", "Secondary or higher",
        "Vocational: literate", "Vocational: illiterate"]


def _literacy(table, title, sex, pop):
    # 7 distribution columns, Total, % literate, N
    return TableSpec(table, title, 10,
                     [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT)]
                     + [ecol(8, "literacy_rate", base=9)],
                     population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1W", "Literacy (women)", "female", "Women age 15-49"),
    _literacy("SR.6.1M", "Literacy (men)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance", category="Not attending any level of education", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "School attendance among children of primary school age", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-12"),
    TableSpec("LN.2.4", "School attendance among children of lower secondary school age", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="13-15"),
    TableSpec("LN.2.6", "School attendance among children of upper secondary school age", 15,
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
    # Male | Female: 90% words, 3 literal, 2 inferential, foundational, N
    TableSpec("LN.4.1", "Foundational reading skills", 10,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female")],
              population=_C714, age_group="7-14"),
    # Total: 90% words, 3 literal, 2 inferential, foundational, GPI, book n/a, N
    TableSpec("LN.4.1T", "Foundational reading skills", 7,
              [ecol(3, "foundational_reading", base=6),
               ecol(4, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14 years")],
              population=_C714, age_group="7-14"),
    # Male | Female: number reading, discrimination, addition, pattern, foundational, N
    TableSpec("LN.4.2", "Foundational numeracy skills", 12,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female")],
              population=_C714, age_group="7-14"),
    # Total: 5 tasks, GPI, N
    TableSpec("LN.4.2T", "Foundational numeracy skills", 7,
              [ecol(4, "foundational_numeracy", base=6),
               ecol(5, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational numeracy skills, children age 7-14 years")],
              population=_C714, age_group="7-14"),
]

SUBS = [
    (r"background characteristics? (?=of )", "breakdown "),
    (r"and characteristics of respondents(?= \|)", "and respondents"),
    (r"\(\*\)", "*"),
    (r"(?<=\s)_(?=\s|$)", "-"),
    (r"^((?:Mother's|Child's|School|Country)[A-Za-z'’ ]*[a-z]) [A-F](?:,[A-F])*$", r"\1"),
    (r"^Total\d+(?:,\d+)+ ", "Total "),       # "Total1,4" (footnotes 1 and 4)
    (r"^(difficulties) [A-F]$", r"\1"),
]
RELABEL = {
    "SR.6.1W": {"15-241": "15-24"},
    "SR.6.1M": {"15-241": "15-24"},
    "LN.4.1": {"7-82,5": "7-8", "Grade 2-33": "Grade 2-3", "6B": "6"},
    "LN.4.1T": {"7-82,5": "7-8", "Grade 2-33": "Grade 2-3", "6B": "6"},
    "LN.4.2": {"7-82,5": "7-8", "Grade 2-33": "Grade 2-3", "6A": "6"},
    "LN.4.2T": {"7-82,5": "7-8", "Grade 2-33": "Grade 2-3", "6A": "6"},
}
ENDS = [r"^Learn \| page \d+"]

_LN4 = re.compile(r"^Table (LN\.4\.[12]): ")
_FOOT = re.compile(r"^\d+ MICS indicator|^[A-F] |^\(|^na: ")


_WRAP_HEAD = re.compile(r"^(Has (?:no )?functional|Pre-primary or) (?=[\d(*-])")


def _rejoin(pg):
    """A label wrapped BELOW its numbers ("Has no functional 0.6 ... 1,354" /
    "difficulty", "Pre-primary or (7.7) ... 58" / "none"): the tail word is put
    back after the label part."""
    out = []
    for line in pg:
        if line in ("difficulty", "none") and out and _WRAP_HEAD.match(out[-1]):
            out[-1] = _WRAP_HEAD.sub(lambda m: f"{m.group(1)} {line} ", out[-1])
            continue
        out.append(line)
    return out


def _prepare(pages):
    out = []
    for pg in pages:
        pg = _rejoin(list(pg))
        if pg and _LN4.match(pg[0]) and not any(l.startswith("Male Female") for l in pg[:6]):
            pg[0] = _LN4.sub(lambda m: f"Table {m.group(1)}T: ", pg[0])
        if "Parity indices" in pg and pg[0].startswith("Table LN."):
            i = pg.index("Parity indices")
            j = next((k for k in range(i + 1, len(pg)) if _FOOT.match(pg[k])), len(pg))
            pg = pg[:i] + pg[j:]
        out.append(pg)
    return out


def parse(local_path: str):
    pages = _edu._apply_subs(_mics.read_mics_pages(local_path), SUBS)
    pages = _prepare(pages)
    recs = _edu._relabel(_edu._records(pages, SPECS, "mics", HEADINGS, None, None, ENDS), RELABEL)
    df = _edu.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")
    df["table_ref"] = df["table_ref"].str.replace(r"(LN\.4\.[12])T$", r"\1", regex=True)
    return df


PARSERS = {"eswatini_mics_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eswatini/eswatini_mics_2021_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 93.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 89.0,
    ("early_learning_participation", "pre_primary", _ECE36): 9.3,
    ("early_learning_participation", "pre_primary", _ECE5): 79.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 94.6,
    ("out_of_school_rate", "primary", _PRI): 4.4,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 50.8,
    ("out_of_school_rate", "lower_secondary", _LSEC): 6.4,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 28.9,
    ("out_of_school_rate", "upper_secondary", _USEC): 15.3,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 122.7,
    ("completion_rate", "primary", "Children age 15-17 years"): 79.7,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 57.3,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 36.5,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.00,
    ("gender_parity_index", "upper_secondary", _GPI.format(lvl="upper secondary")): 1.64,
    ("foundational_reading", "all", _C714): 49.2,
    ("foundational_reading", "all", _C714, "female"): 56.6,
    ("foundational_numeracy", "all", _C714): 28.9,
    ("foundational_numeracy", "all", _C714, "male"): 26.5,
}

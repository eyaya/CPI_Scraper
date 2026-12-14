"""Eswatini (Swaziland) MICS 2014 final report (CSO) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eswatini/
eswatini_mics_2014_final_report.pdf, the CSO's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the shared MICS
reader. Fieldwork 2014 -> period 2014. The four regions are breakdown `region`.

Tables (MICS5), every background characteristic as printed; Male | Female |
Total column blocks are read as sex:
  CD.1     attendance to early childhood education, children 36-59 months
  ED.1 / ED.1M  literacy of young women / men 15-24 (% literate; the "% not
           known" column is not a schema topic)
  ED.4     primary (6-12): adjusted NAR, % not attending school or preschool, %
           attending preschool, out-of-school rate
  ED.5     secondary (13-17): adjusted NAR, % attending primary, out-of-school rate
  ED.6     survival rate to the last grade of primary (% of grade-1 entrants who
           reach grade 6; the grade-to-grade promotion columns are not emitted)
  ED.7     the "primary school completion rate" of MICS5 (indicator 7.7) -- by the
           report's own definition "the ratio of the total number of students,
           regardless of age, entering the last grade of primary school for the
           first time, to the number of children of the primary graduation age",
           i.e. a gross intake ratio to the last grade, and filed as such (it
           reaches 110.3 for the fourth quintile); transition rate and effective
           transition rate to secondary (two populations)
  ED.8     gender parity indices of the adjusted NARs (its girls / boys ANAR
           columns restate ED.4 / ED.5 and are not emitted)

Page preparation (no figure changed): ED.4 / ED.5 / ED.6 run onto a next page
that prints no title or "(cont'd)" line -- one is inserted so the wealth rows
are read; the label "Cannot be determined" (footnote a: children 15+ whose
mother is not in the household) is printed with the footnote letter glued
("determineda") and, in ED.8, wrapped around its numbers -- rejoined.

NOT IN THIS ROUND: ED.2 school readiness, ED.3 primary entry, ED.9 (girls'
share of the out-of-school population -- no schema topic).
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mics

from . import _survey_edu as _edu
from ._survey_edu import TableSpec, ecol

SURVEY = "Eswatini MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

HEADINGS = {"age of child": "age", "education": "education"}

_ECE36 = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (6-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("CD.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.1", "Literacy (young women)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Literacy (young men)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    # per sex: ANAR, not attending school or preschool, attending preschool, out of school, N
    TableSpec("ED.4", "Primary school attendance and out of school children", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or preschool"),
                          (2, "current_attendance", "all", "Attending preschool"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-12"),
    # per sex: ANAR, attending primary, out of school, N
    TableSpec("ED.5", "Secondary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="13-17"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 7,
              [ecol(6, "survival_rate", "primary")],
              population="Children entering the first grade of primary school"),
    # completion (GIR, see docstring), N, transition, N, effective transition, N
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of primary school graduation age"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year"),
               # worded so it differs from the line above within the first 50
               # characters (the series_id slug length)
               ecol(4, "transition_rate", "secondary", base=5,
                    population="Non-repeaters: children who were in the last grade of primary school "
                               "the previous year and are not repeating that grade in the current "
                               "school year")],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [(r"^Cannot be determineda(?= |$)", "Cannot be determined"),
        (r"\(\*\)", "*")]          # suppressed cells print "(*)"

_TITLE = re.compile(r"^Table (ED\.\d+M?): ")


def _prepare(pages):
    out, last = [], None
    for pg in pages:
        pg = list(pg)
        body = [l for l in pg if not l.startswith("Page|")]
        titles = [_TITLE.match(l).group(1) for l in pg if _TITLE.match(l)]
        if last and not titles and body and body[0] == "Wealth index quintile":
            pg.insert(pg.index(body[0]), f"Table {last} (cont'd)")
            last = None
        else:
            last = titles[-1] if titles else None
        # ED.8: "Cannot be" / numbers / "determineda" -> one row
        k = 0
        while k < len(pg) - 2:
            if pg[k] == "Cannot be" and pg[k + 2] in ("determineda", "determined"):
                pg[k:k + 3] = [f"Cannot be determined {pg[k + 1]}"]
            k += 1
        out.append(pg)
    return out


def parse(local_path: str):
    pages = _prepare(_edu._apply_subs(_mics.read_mics_pages(local_path), SUBS))
    recs = _edu._relabel(_edu._records(pages, SPECS, "mics", HEADINGS, None, None, None), None)
    return _edu.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"eswatini_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eswatini/eswatini_mics_2014_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 29.5,
    ("literacy_rate", "all", "Women age 15-24", "female"): 95.3,
    ("literacy_rate", "all", "Men age 15-24", "male"): 92.1,
    ("adjusted_net_attendance_rate", "primary", _PRI): 97.7,
    ("out_of_school_rate", "primary", _PRI): 2.1,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 50.4,
    ("out_of_school_rate", "secondary", _SEC): 9.5,
    ("survival_rate", "primary", "Children entering the first grade of primary school"): 92.9,
    ("gross_intake_ratio_last_grade", "primary", "Children of primary school graduation age"): 90.9,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 85.5,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.01,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.19,
}

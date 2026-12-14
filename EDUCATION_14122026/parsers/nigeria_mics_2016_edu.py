"""Nigeria MICS 2016-17 (MICS5) survey findings report (NBS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_mics_2016_final_report.pdf -- NBS's own file, nigerianstat.gov.ng
download 630), read in place through `discover: shared_copy`. Fieldwork
Sep 2016 - Jan 2017 -> period 2016, reference period "2016/17".

Pages are normalised by the health round's own reader (indicators.health.
parsers.nigeria_mics_2016._pages: continuation titles, wrapped labels,
suppressed-cell typography); a Total row reprinted on a continuation page is
kept once after checking both printings agree (the health round's
_dedupe_totals). Typography only (SUBS): a count printed with a stray trailing
point ("209." in ED.4, Kwara) is read as the integer it is. No figure is changed.

School system (report): primary ages 6-11 (6 grades), secondary 12-17.
Tables (MICS5 Education chapter), all background characteristics as printed
(six geopolitical zones as `zone`, the 36 states + FCT as `region`):
  ED.1 / ED.1M  literacy of young women / men 15-24 (% literate)
  ED.4   primary (6-11): adjusted NAR, % not attending school or pre-school,
         % attending pre-school, out-of-school rate, by sex
  ED.5   secondary (12-17): adjusted NAR, % attending primary, OOS, by sex
  ED.6   survival rate to the last grade of primary (grade 6) of those who
         enter grade 1 (grade-to-grade promotion columns not emitted)
  ED.7   primary school completion rate (MICS5 definition: pupils in the last
         grade, excluding repeaters, over children of completion age -- can
         exceed 100), transition and effective transition rates to secondary

NOT IN THIS ROUND: ED.8 (gender parity) is misprinted in the PDF -- cells are
missing from most rows ("North Central 67.5 72.0 0.9 51.2 1.0") and the values
are rounded to one decimal, so no column can be placed; it is not read. ED.2
school readiness, ED.3 net intake, ED.9 out-of-school parity (no schema
topic); the "% not known" column of ED.1/ED.1M.
"""
from __future__ import annotations

from indicators.education.parsers import _survey_edu as _se
from indicators.education.parsers._survey_edu import TableSpec, ecol
from indicators.health.parsers import nigeria_mics_2016 as _h

SURVEY = "Nigeria MICS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016/17"

HEADINGS = {**_h.HEADINGS, "goepolitical zone": "zone", "geopolitical zones": "zone",
            "wealth index quintile": "wealth_quintile"}

_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-17 years)"
_SURV = "Children entering the first grade of primary school (survival to the last grade, grade 6)"
_COMP = "Children of primary school completion age (MICS5 definition)"
_TR = "Simple transition: children in the last grade of primary school the previous year"
_ETR = ("Effective transition: children in the last grade of primary school the previous year, "
        "not repeating that grade in the current school year")
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # % literate, % not known, N
    TableSpec("ED.1", "Literacy (young women)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Literacy (young men)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    TableSpec("ED.4", "Primary school attendance and out of school children", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or pre-school"),
                          (2, "current_attendance", "all", "Pre-school"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Secondary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-17"),
    # grade 1->2 ... grade 5->6 promotion (5 columns), % reaching grade 6 of those entering grade 1
    TableSpec("ED.6", "Children reaching last grade of primary school", 6,
              [ecol(5, "survival_rate", "primary", population=_SURV)], population="(per column)"),
    # completion rate, N | transition, N | effective transition, N
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMP),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR),
               ecol(4, "transition_rate", "secondary", base=5, population=_ETR)],
              population="(per column)"),
]

# Added 2026-12-12: school readiness (ED.2: % of children attending the first
# grade of primary school who attended pre-school the previous year) and
# primary school entry (ED.3: net intake rate to grade 1). Two columns each:
# the percentage and its N.
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age"
SPECS += [
    TableSpec("ED.2", "School readiness", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("ED.3", "Primary school entry", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY),
]

SUBS = [(r"(?<=\s)(\d+)\.(?=\s)", r"\1")]


# ED.3's continuation page (states) repeats the Total row with an unrounded
# weighted base ("6,467.80" against "6,468"); the repeat is dropped.
_FIXES = {"ED.3": {"Total 39.4 6,467.80": None}}


def parse(local_path: str):
    pages = _se._apply_subs(_h._pages(local_path), SUBS)
    recs = _se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, _FIXES, _h.END_PATTERNS)
    recs = _se._relabel(_h._dedupe_totals(recs), None)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"nigeria_mics_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_mics_2016_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 59.3,
    ("literacy_rate", "all", "Men age 15-24", "male"): 70.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 60.9,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 62.6,
    ("out_of_school_rate", "primary", _PRI): 27.2,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 46.9,
    ("out_of_school_rate", "secondary", _SEC): 25.8,
    ("survival_rate", "primary", _SURV): 94.1,
    ("completion_rate", "primary", _COMP): 63.0,
    ("transition_rate", "secondary", _TR): 49.0,
    ("transition_rate", "secondary", _ETR): 66.9,
    ("school_readiness", "primary", _READY): 39.2,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 39.4,
}

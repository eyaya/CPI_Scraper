"""Nigeria MICS 2011 (MICS4) main report (NBS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_mics_2011_final_report.pdf -- NBS's own file, nigerianstat.gov.ng
download 145), read in place through `discover: shared_copy`. Fieldwork
Feb-Mar 2011 -> period 2011.

Pages are normalised by the health round's own reader (indicators.health.
parsers.nigeria_mics_2011._pages: continuation titles, labels wrapped around
their numbers, suppressed-cell typography); a row reprinted on a continuation
page is kept once after checking both printings agree (the health round's
_dedupe_totals). MICS4 prints the Total row LAST.

School system (report): primary ages 6-11 (6 grades), secondary 12-17.
Tables (MICS4 Education chapter), all background characteristics as printed
(36 states + FCT as `region`, six geopolitical zones as `zone`):
  ED.1   literacy of young women 15-24 (% literate)
  ED.4   primary (6-11) adjusted NAR by sex
  ED.5   secondary (12-17) adjusted NAR and % attending primary, by sex
  ED.6   survival rate to the last grade of primary (grade 6) of those who
         enter grade 1 (promotion columns not emitted)
  ED.7   primary school completion rate (MICS4 definition: pupils in the last
         grade over children of completion age -- can exceed 100) and
         transition rate to secondary
  ED.8   gender parity indices of the primary / secondary adjusted NARs

NOT IN THIS ROUND: ED.2 school readiness and ED.3 net intake (no schema
topic); the "% not known" column of ED.1; see FIXES for rows withheld.
"""
from __future__ import annotations

from indicators.education.parsers import _survey_edu as _se
from indicators.education.parsers._survey_edu import TableSpec, ecol
from indicators.health.parsers import nigeria_mics_2011 as _h

SURVEY = "Nigeria MICS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

HEADINGS = {**_h.HEADINGS, "geo-political zone": "zone", "geopolitical zone": "zone",
            "state": "region", "wealth index quintile": "wealth_quintile",
            "area of residence": "residence", "age in years": "age",
            "education": "education", "mother's education": "education"}

_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-17 years)"
_SURV = "Children entering the first grade of primary school (survival to the last grade, grade 6)"
_COMP = "Children of primary school completion age (MICS4 definition)"
_TR = "Simple transition: children in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # % literate, % not known, N
    TableSpec("ED.1", "Literacy among young women", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    # per sex: NAR, N
    TableSpec("ED.4", "Primary school attendance", 6,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    # per sex: NAR, % attending primary, N
    TableSpec("ED.5", "Secondary school attendance", 9,
              _by_sex(3, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school")]),
              population=_SEC, age_group="12-17"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 6,
              [ecol(5, "survival_rate", "primary", population=_SURV)], population="(per column)"),
    # completion, N | transition, N
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 4,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMP),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
              population="(per column)"),
    # girls, boys, GPI primary | girls, boys, GPI secondary
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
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

FIXES = {
    # ED.6: the heading "Wealth index quintile" is broken over two lines with a
    # row of six 100.0s between them whose label is not printed; read as is it
    # becomes a row "Wealth index quintile" and files the five quintiles under
    # the mother's-education group. The heading is rejoined and the unlabelled
    # row is not emitted.
    "ED.6": {"Wealth index": "Wealth index quintile",
             "100.0 100.0 100.0 100.0 100.0 100.0": None,
             "quintile": None},
    # "Mother not in household": the two printings contradict each other --
    # ED.5 gives girls' secondary NAR 1.7 (N 366) and boys' 69.3 (N 3), ED.8
    # gives girls 26.0 and boys 59.9 (and a primary boys' NAR of 100.0) -- so
    # the row is withheld from both tables.
    "ED.5": {"Mother not in": None, "69.3 30.7 3 1.7 1.0 366 2.2 1.2 369": None,
             "household": None},
    "ED.8": {"Mother not in household 14.1 100.0 .14 26.0 59.9 .43": None},
}
SUBS: list = []


def parse(local_path: str):
    pages = _se._apply_subs(_h._pages(local_path), SUBS)
    recs = _se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, FIXES, _h.END_PATTERNS)
    recs = _se._relabel(_h._dedupe_totals(recs), None)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"nigeria_mics_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_mics_2011_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 65.6,
    ("adjusted_net_attendance_rate", "primary", _PRI): 70.1,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 72.0,
    ("survival_rate", "primary", _SURV): 96.5,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 54.2,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 20.8,
    ("completion_rate", "primary", _COMP): 73.4,
    ("transition_rate", "secondary", _TR): 70.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.94,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.00,
    ("school_readiness", "primary", _READY): 44.8,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 43.8,
}

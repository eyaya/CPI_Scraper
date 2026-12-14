"""Malawi MICS 2013-14 (MDG Endline Survey 2014, NSO) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_mics_2013_final_report.pdf, NSO's own file via Wayback; provenance in
the health descriptor), read in place through `discover: shared_copy`.
Fieldwork Dec 2013 - Apr 2014 -> period 2013, reference_period "2013/14".
Pages are read with the health module's normaliser (malawi_mics_2013._pages).

MICS5 ED tables (Total printed first; every background characteristic as printed):
  ED.1 / ED.1M  literacy rate of young women / young men, age 15-24
  ED.4  primary: adjusted net attendance ratio and out-of-school rate (6-13),
        by sex (Male | Female | Total blocks)
  ED.5  secondary: adjusted net attendance ratio and out-of-school rate (14-17),
        by sex
  ED.6  survival to the last class of primary (percent of class-1 entrants who
        reach class 8)
  ED.7  "primary school completion rate" -- MICS5 defines it as children
        attending the last class (excluding repeaters) over the population of
        primary completion age, i.e. a GROSS INTAKE RATIO to the last grade (it
        reaches 146.8 for 'Higher'), so it is filed as
        gross_intake_ratio_last_grade; transition and effective transition rate
        to secondary school
  ED.8  gender parity indices of the primary / secondary adjusted NAR (GPI columns
        only; the girls' / boys' NARs restate ED.4 / ED.5)

APPENDIX G re-tabulates ED.4-ED.8 on ISCED 2011 levels (primary ages 6-11,
secondary 12-17, survival to class 6); those are different quantities from the
national-level tables and are read too, with "ISCED" in the population and
"(Appendix G, ISCED)" in table_ref. The two runs share titles, so the pages are
split at the Appendix G heading before each set is located.

NOT IN THIS ROUND: ED.2 school readiness and ED.3 net intake rate (not schema
topics), ED.9 (girls' share of the out-of-school population), the per-class
promotion probabilities of ED.6, the Appendix district tables, and the
"attending preschool" / "attending primary" components of ED.4 / ED.5.
"""
from __future__ import annotations

from indicators.health.parsers.malawi_mics_2013 import END_PATTERNS, HEADINGS, WRAPPED, _pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Malawi MICS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013/14"

_PRI = "Children of primary school age (6-13 years)"
_SEC = "Children of secondary school age (14-17 years)"
_SURV = "Children entering class 1 of primary school (percent who reach class 8)"
_GIR = ("Children of primary school completion age (MICS5 'primary school completion rate': "
        "pupils in the last class over the completion-age population)")
_TR = "Simple transition: children in the last class of primary school the previous year"
_ETR = ("Effective transition: children in the last class of primary school the previous year "
        "and not repeating that class in the current school year")


def _lit(table, title, sex, pop):
    return TableSpec(table, title, 3, [ecol(0, "literacy_rate", base=2)], population=pop,
                     sex=sex, age_group="15-24")


def _blocks(table, title, lvl, pop, width, oos, ages):
    """Male | Female | Total blocks: ANAR (0), out of school (oos), N (width-1)."""
    cols = []
    for b, sex in enumerate(("male", "female", None)):
        off = b * width
        cols += [ecol(off, "adjusted_net_attendance_rate", lvl, base=off + width - 1, sex=sex),
                 ecol(off + oos, "out_of_school_rate", lvl, base=off + width - 1, sex=sex)]
    return TableSpec(table, title, 3 * width, cols, population=pop, age_group=ages)


SPECS = [
    _lit("ED.1", "Literacy (young women)", "female", "Women age 15-24"),
    _lit("ED.1M", "Literacy (young men)", "male", "Men age 15-24"),
    _blocks("ED.4", "Primary school attendance and out of school children", "primary", _PRI, 5, 3, "6-13"),
    _blocks("ED.5", "Secondary school attendance and out of school children", "secondary", _SEC, 4, 2,
            "14-17"),
    TableSpec("ED.6", "Children reaching last class of primary school", 8,
              [ecol(7, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR),
               ecol(4, "transition_rate", "secondary", base=5, population=_ETR)],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary",
                    population="Ratio of girls' to boys' adjusted NAR, primary school (6-13 years)"),
               ecol(5, "gender_parity_index", "secondary",
                    population="Ratio of girls' to boys' adjusted NAR, secondary school (14-17 years)")],
              population="(per column)"),
]


# Appendix G re-tabulates ED.4-ED.8 on ISCED 2011 levels (primary = standards
# 1-6, ages 6-11; secondary ages 12-17): same titles, different quantities.
_IPRI = "Children of primary school age, ISCED 2011 (6-11 years)"
_ISEC = "Children of secondary school age, ISCED 2011 (12-17 years)"
_ISURV = "Children entering class 1 of primary school (percent who reach class 6, ISCED primary)"
_IGIR = ("Children of ISCED primary school completion age (MICS5 'primary school completion "
         "rate': pupils in the last ISCED primary class over the completion-age population)")
_ITR = "Simple transition (ISCED): children in the last class of ISCED primary the previous year"
_IETR = ("Effective transition (ISCED): children in the last class of ISCED primary the previous "
         "year and not repeating that class in the current school year")
ISCED_SPECS = [
    _blocks("ED.4", "Primary school attendance and out of school children", "primary", _IPRI, 5, 3, "6-11"),
    _blocks("ED.5", "Secondary school attendance and out of school children", "secondary", _ISEC, 4, 2,
            "12-17"),
    TableSpec("ED.6", "Children reaching last class of primary school", 9,
              [ecol(7, "survival_rate", "primary", population=_ISURV),
               ecol(8, "survival_rate", "primary", population=_SURV)], population="(per column)"),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_IGIR),
               ecol(2, "transition_rate", "secondary", base=3, population=_ITR),
               ecol(4, "transition_rate", "secondary", base=5, population=_IETR)],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary",
                    population="Ratio of girls' to boys' adjusted NAR, ISCED primary school (6-11 years)"),
               ecol(5, "gender_parity_index", "secondary",
                    population="Ratio of girls' to boys' adjusted NAR, ISCED secondary school (12-17 years)")],
              population="(per column)"),
]


_ISCED_DROP = {"Cannot be * * * *",
               "(86.0) (14.0) (0.0) (14.0) 25 20 (90.3) (9.7) (0.0) (10) 45",
               "determined"}


def parse(local_path: str):
    pages = _pages(local_path)
    g = next(i for i, pg in enumerate(pages) if any(l.startswith("Appendix G.") for l in pg[:3]))
    main = [pg if i < g else [] for i, pg in enumerate(pages)]
    # Appendix G ED.4 prints the "Cannot be determined" row in three broken
    # pieces whose cells cannot be assigned to blocks (the male N sits after the
    # female N): the row is withheld.
    # Appendix G ED.8 prints "." for the not-applicable primary cells of the
    # "Cannot be determined" row (children 15+, past primary age): read as "na".
    isced = [[l.replace(" . . . ", " na na na ") for l in pg if l not in _ISCED_DROP]
             if i >= g else [] for i, pg in enumerate(pages)]
    recs = _records(main, SPECS, "mics", HEADINGS, WRAPPED, None, END_PATTERNS)
    irecs = _records(isced, ISCED_SPECS, "mics", HEADINGS, WRAPPED, None, END_PATTERNS)
    # ED.6 (ISCED) restates the national survival to class 8 already read from
    # the main ED.6: keep the main table's figures only.
    irecs = [r for r in irecs if not (r["table_ref"] == "Table ED.6" and _SURV in r["topic"])]
    for r in irecs:
        r["table_ref"] += " (Appendix G, ISCED)"
    recs = _relabel(recs + irecs, None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"malawi_mics_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_mics_2013_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 72.4,
    ("literacy_rate", "all", "Men age 15-24", "male"): 77.8,
    ("adjusted_net_attendance_rate", "primary", _PRI): 93.6,
    ("out_of_school_rate", "primary", _PRI): 6.2,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 94.1,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 15.9,
    ("out_of_school_rate", "secondary", _SEC): 19.5,
    ("survival_rate", "primary", _SURV): 75.8,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 45.7,
    ("transition_rate", "secondary", _TR): 57.8,
    ("transition_rate", "secondary", _ETR): 79.6,
    ("gender_parity_index", "secondary",
     "Ratio of girls' to boys' adjusted NAR, secondary school (14-17 years)"): 1.22,
    ("adjusted_net_attendance_rate", "primary", _IPRI): 93.2,
    ("adjusted_net_attendance_rate", "secondary", _ISEC): 33.1,
    ("survival_rate", "primary", _ISURV): 87.8,
    ("gross_intake_ratio_last_grade", "primary", _IGIR): 86.5,
    ("transition_rate", "secondary", _IETR): 93.4,
}

"""Zimbabwe MICS 2014 final report (ZIMSTAT, MICS5) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_mics_2014_final_report.pdf, ZIMSTAT's own file via Wayback;
provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork Feb - Apr 2014 -> period 2014. Pages are
read with the health module's normaliser (zimbabwe_mics_2014._pages: space
thousands joined, province labels below their figures re-joined).

MICS5 ED tables (Total printed first; provinces as `region`, labels as printed):
  ED.1 / ED.1M  literacy rate of young women / young men, age 15-24
  ED.4  primary: adjusted NAR and out-of-school rate (6-12), by sex
  ED.5  LOWER secondary (13-16; compulsory cycle): adjusted NAR and
        out-of-school rate, by sex
  ED.6  survival: percent of grade-1 entrants who reach grade 7 (last primary grade)
  ED.7  "primary school completion rate" -- MICS5 gross definition (pupils in
        the last grade over the completion-age population; above 100 in four
        provinces), filed as gross_intake_ratio_last_grade; transition and
        effective transition rate to secondary school
  ED.8  GPI of the primary / lower-secondary adjusted NAR (GPI columns only)
APPENDIX B re-tabulates ED.5 and ED.8 for the FULL secondary cycle (lower and
upper, ages 13-18): different quantities, read too (population says "lower
and upper secondary", table_ref "(Appendix B)"). Main and appendix share
titles, so pages are split at the Appendix B heading.

ED.4, ED.5 and Appendix ED.5 run onto an UNTITLED next page (Mother's education
/ wealth rows; ages 17-18): that page is joined to the titled one before the
tables are read, replacing the page-number line that would end the table.

NOT IN THIS ROUND: ED.2 school readiness, ED.3 net intake rate (not schema
topics), ED.9 (girls' share of the out-of-school population), the grade-to-grade
promotion columns of ED.6, and the "attending preschool / primary" components
of ED.4 / ED.5.
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mr
from indicators.health.parsers.zimbabwe_mics_2014 import END_PATTERNS, HEADINGS, WRAPPED, _pages

from ._survey_edu import EDU_HEADINGS, TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Zimbabwe MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

_PRI = "Children of primary school age (6-12 years)"
_LSEC = "Children of lower secondary school age (13-16 years)"
_FSEC = "Children of secondary school age, lower and upper secondary (13-18 years)"
_SURV = "Children entering grade 1 of primary school (percent who reach grade 7)"
_GIR = ("Children of primary school completion age (MICS5 'primary school completion rate': "
        "pupils in the last grade over the completion-age population)")
_TR = "Simple transition: children in the last grade of primary school the previous year"
_ETR = ("Effective transition: children in the last grade of primary school the previous year "
        "and not repeating that grade in the current school year")


def _lit(table, title, sex, pop):
    return TableSpec(table, title, 3, [ecol(0, "literacy_rate", base=2)], population=pop,
                     sex=sex, age_group="15-24")


def _blocks(table, title, lvl, pop, width, oos, ages):
    cols = []
    for b, sex in enumerate(("male", "female", None)):
        off = b * width
        cols += [ecol(off, "adjusted_net_attendance_rate", lvl, base=off + width - 1, sex=sex),
                 ecol(off + oos, "out_of_school_rate", lvl, base=off + width - 1, sex=sex)]
    return TableSpec(table, title, 3 * width, cols, population=pop, age_group=ages)


def _gpi(sec_lvl, sec_pop):
    return TableSpec("ED.8", "Education gender parity", 6,
                     [ecol(2, "gender_parity_index", "primary",
                           population="Ratio of girls' to boys' adjusted NAR, primary school (6-12 years)"),
                      ecol(5, "gender_parity_index", sec_lvl, population=sec_pop)],
                     population="(per column)")


SPECS = [
    _lit("ED.1", "Literacy (young women)", "female", "Women age 15-24"),
    _lit("ED.1M", "Literacy (young men)", "male", "Men age 15-24"),
    _blocks("ED.4", "Primary school attendance and out of school children", "primary", _PRI, 5, 3, "6-12"),
    _blocks("ED.5", "Secondary school attendance and out of school children", "lower_secondary", _LSEC,
            4, 2, "13-16"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 7,
              [ecol(6, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR),
               ecol(4, "transition_rate", "secondary", base=5, population=_ETR)],
              population="(per column)"),
    _gpi("lower_secondary", "Ratio of girls' to boys' adjusted NAR, lower secondary school (13-16 years)"),
]
APPENDIX_SPECS = [
    _blocks("ED.5", "Secondary school attendance and out of school children", "secondary", _FSEC,
            4, 2, "13-18"),
    # the appendix's primary GPI restates the main ED.8: only its secondary GPI is read
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(5, "gender_parity_index", "secondary",
                    population="Ratio of girls' to boys' adjusted NAR, lower and upper secondary "
                               "school (13-18 years)")],
              population="(per column)"),
]

_HMAP = {**_mr.HEADINGS, **_mr.MICS_HEADINGS, **EDU_HEADINGS, **HEADINGS}
_ROW = re.compile(r"\s(?:[\d.,]+|\([\d.,]+\)|\*|-)$")


def _join_continuations(pages):
    """Join an untitled continuation page to the ED table page before it (the
    page-number line that ends the titled page is dropped)."""
    pages = [list(p) for p in pages]
    for i in range(len(pages) - 1):
        pg, nxt = pages[i], pages[i + 1]
        if not any(re.match(r"^Table ED\.\d+[A-Z]?:", l) for l in pg[:3]) or not nxt:
            continue
        if any(l.startswith(("Table ", "Figure ")) for l in nxt[:3]):
            continue
        first = nxt[0].strip()
        if not (_mr._norm_heading(first) in _HMAP or _ROW.search(first)):
            continue
        body = pg[:-1] if re.fullmatch(r"\d{1,3}", pg[-1].strip()) else pg
        pages[i] = body + nxt
        pages[i + 1] = []
    return pages


def _cannot_be_determined(pages):
    """The label "Cannot be determined" wraps AROUND its numbers ("Cannot be
    <numbers>" / "determined"): put the label back together on its row."""
    out = []
    for pg in pages:
        new = []
        for l in pg:
            if l.strip() == "determined" and new and new[-1].startswith("Cannot be "):
                new[-1] = "Cannot be determined " + new[-1][len("Cannot be "):]
                continue
            new.append(l)
        out.append(new)
    return out


def parse(local_path: str):
    pages = _cannot_be_determined(_join_continuations(_pages(local_path)))
    b = next(i for i, pg in enumerate(pages) if any(l.startswith("Appendix B.") for l in pg[:3]))
    main = [pg if i < b else [] for i, pg in enumerate(pages)]
    appx = [pg if i >= b else [] for i, pg in enumerate(pages)]
    recs = _records(main, SPECS, "mics", HEADINGS, WRAPPED, None, END_PATTERNS)
    arecs = _records(appx, APPENDIX_SPECS, "mics", HEADINGS, WRAPPED, None, END_PATTERNS)
    for r in arecs:
        r["table_ref"] += " (Appendix B)"
    recs = _relabel(recs + arecs, None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"zimbabwe_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_mics_2014_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 92.0,
    ("literacy_rate", "all", "Men age 15-24", "male"): 86.1,
    ("adjusted_net_attendance_rate", "primary", _PRI): 93.3,
    ("out_of_school_rate", "primary", _PRI): 6.6,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 54.9,
    ("out_of_school_rate", "lower_secondary", _LSEC): 20.6,
    ("adjusted_net_attendance_rate", "secondary", _FSEC): 47.7,
    ("survival_rate", "primary", _SURV): 90.7,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 98.9,
    ("transition_rate", "secondary", _TR): 78.9,
    ("transition_rate", "secondary", _ETR): 83.9,
    ("gender_parity_index", "lower_secondary",
     "Ratio of girls' to boys' adjusted NAR, lower secondary school (13-16 years)"): 1.18,
    ("gender_parity_index", "secondary",
     "Ratio of girls' to boys' adjusted NAR, lower and upper secondary school (13-18 years)"): 1.09,
}

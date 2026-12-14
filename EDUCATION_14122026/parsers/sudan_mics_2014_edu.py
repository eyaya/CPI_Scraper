"""Sudan MICS 2014 final report (CBS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Sudan/
sudan_mics_2014_final_report.pdf, CBS's own file via its Wayback `id_`
capture; English edition despite the Arabic file name), read in place through
`discover: shared_copy`. Fieldwork August - November 2014 -> period 2014.

CBS typeset the report outside the standard MICS template, so pages are
normalised exactly as the HEALTH module does (indicators.health.parsers.
sudan_mics_2014._pages, re-implemented here only to take THIS module's table
ids, reusing its regexes): the national row "Sudan" is the Total; a group
heading printed on the line of its first row ("State Northern 91.5 ...") is
split onto its own line; untitled continuation pages get the reader's
"(cont'd)" line; a title orphaned at the foot of a page (ED.7) moves to the
top of the page holding its body. No figure is changed.

School system (report text): primary entry at 6, 8 primary grades (ages 6-13),
secondary from 14, 3 grades (ages 14-16). Tables (MICS5 Education chapter), all
background characteristics as printed (18 states as `region`):
  ED.1   literacy of young women 15-24 (% literate)
  ED.4   primary (6-13): adjusted NAR, % not attending school or pre-school,
         % attending pre-school, out-of-school rate, by sex
  ED.5   secondary (14-16): adjusted NAR, % attending primary, OOS, by sex
  ED.6   survival rate to the last grade of primary (grade 8) of those who
         enter grade 1 (the grade-to-grade promotion columns are not emitted)
  ED.7   primary school completion rate (MICS5 definition: pupils in the last
         grade, excluding repeaters, over children of completion age -- it can
         exceed 100), transition and effective transition rates to secondary
  ED.8   gender parity indices of the primary / secondary adjusted NARs

NOT IN THIS ROUND: ED.2 school readiness, ED.3 net intake rate, ED.9 share of
girls among out-of-school children (no schema topic); ED.1's "% not known".
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mr
from indicators.health.parsers import sudan_mics_2014 as _h

from . import _survey_edu as _se
from ._survey_edu import TableSpec, ecol

SURVEY = "Sudan MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

HEADINGS = {**_h.HEADINGS, "state": "region", "wealth index": "wealth_quintile",
            "wealth index quintile": "wealth_quintile"}

_PRI = "Children of primary school age (6-13 years)"
_SEC = "Children of secondary school age (14-16 years)"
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
    TableSpec("ED.1", "Literacy (young women)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.4", "Primary school attendance and out of school children", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or pre-school"),
                          (2, "current_attendance", "all", "Pre-school"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-13"),
    TableSpec("ED.5", "Secondary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="14-16"),
    # grade 1->2 ... grade 7->8 promotion (7 columns), % reaching grade 8 of those entering grade 1
    TableSpec("ED.6", "Children reaching last grade of primary school", 8,
              [ecol(7, "survival_rate", "primary",
                    population="Children entering the first grade of primary school "
                               "(survival to the last grade, grade 8)")],
              population="(per column)"),
    # completion rate, N | transition, N | effective transition, N
    # (the two transition populations lead with "Simple" / "Effective" so their
    # series ids -- built from the first 50 characters -- stay distinct)
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of primary school completion age (MICS5 definition)"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Simple transition: children in the last grade of primary school the previous year"),
               ecol(4, "transition_rate", "secondary", base=5,
                    population="Effective transition: children in the last grade of primary school the previous year, "
                               "not repeating that grade in the current school year")],
              population="(per column)"),
    # girls, boys, GPI primary | girls, boys, GPI secondary
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]


def _pages(path: str) -> list[list[str]]:
    """The health module's page normalisation, for THIS module's table ids."""
    ids = {s.table for s in SPECS}
    pages = _move_orphan_titles(_mr.read_mics_pages(path))
    out, prev_head, prev_id = [], None, None
    for lines in pages:
        lines = [l.replace("\ufffd", "'").replace("’", "'") for l in lines]
        tid = next((m.group(1) for m in (_h._TITLE.match(l) for l in lines) if m), None)
        if tid is None and prev_id and prev_head and lines and lines[0].strip() in prev_head:
            lines = [f"Table {prev_id} (cont'd)"] + lines        # untitled continuation page
            cur = prev_id
        else:
            cur = tid if tid in ids else None
        new = []
        for l in lines:
            if cur and _h._is_row(l):
                l = re.sub(r"^Sudan(?= [\d(.*-])", "Total", l)
                l = _h._FRAG_ROW.sub("", l)
                for rx, head in _h._HEAD_ON_ROW:
                    if rx.match(l):
                        new.append(head)
                        l = rx.sub("", l)
                        break
            elif cur and _h._FRAG_LINE.match(l.strip()):
                continue
            new.append(l)
        out.append(new)
        if cur:
            if cur != prev_id or tid:
                k = next((i for i, l in enumerate(lines) if _h._TITLE.match(l) or "(cont'd)" in l), 0)
                prev_head = {l.strip() for l in lines[k + 1:k + 14] if not _h._is_row(l)}
            prev_id = cur
        else:
            prev_id, prev_head = None, None
    return out


FIXES: dict = {}
# ED.5 / ED.6 run straight into the chapter text (no footnote): the first
# sentence of that text ends the table.
END_PATTERNS = list(_h.END_PATTERNS) + [r"^The percentage of children entering first grade",
                                        r"^The primary school completion rate and transition rate"]
# ED.1's continuation page is not detected by the shared normalisation, so its
# "Wealth index quintile Poorest ..." keeps the heading on the row line: split.
SUBS = [(r"^Wealth index quintile (Poorest [\d.]+ [\d.]+ [\d,]+)$", "Wealth index quintile\n\\1")]
RELABEL: dict = {}


def _move_orphan_titles(pages: list[list[str]]) -> list[list[str]]:
    """A table title printed alone at the foot of a page whose body starts,
    untitled, on the next page (ED.7): the title line moves to the top of the
    next page so the reader finds the body under it."""
    ids = {s.table for s in SPECS}
    out = [list(p) for p in pages]
    for i in range(len(out) - 1):
        for j, l in enumerate(out[i]):
            m = _h._TITLE.match(l)
            if m and m.group(1) in ids and not any(_h._is_row(x) for x in out[i][j + 1:]):
                out[i + 1] = [l] + out[i + 1]
                out[i] = out[i][:j]
                break
    return out


def parse(local_path: str):
    pages = _se._apply_subs(_pages(local_path), SUBS)
    recs = _se._relabel(_se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, FIXES,
                                     END_PATTERNS), RELABEL)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"sudan_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sudan/sudan_mics_2014_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 59.8,
    ("adjusted_net_attendance_rate", "primary", _PRI): 76.4,
    ("out_of_school_rate", "primary", _PRI): 21.6,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 28.4,
    ("out_of_school_rate", "secondary", _SEC): 24.2,
    ("survival_rate", "primary", "Children entering the first grade of primary school "
                                 "(survival to the last grade, grade 8)"): 80.4,
    ("completion_rate", "primary", "Children of primary school completion age (MICS5 definition)"): 79.3,
    ("transition_rate", "secondary",
     "Simple transition: children in the last grade of primary school the previous year"): 90.7,
    ("transition_rate", "secondary",
     "Effective transition: children in the last grade of primary school the previous year, "
     "not repeating that grade in the current school year"): 97.9,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.98,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.07,
}

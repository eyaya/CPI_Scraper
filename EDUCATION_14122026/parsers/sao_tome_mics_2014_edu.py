"""São Tomé and Príncipe MICS 2014 final report (INE STP with UNICEF; English
edition) -> education rows. Fieldwork 2014 -> period 2014.

Source: INE's own copy of this report is no longer served (www.ine.st
/Documentacao/MICS V/ returns 404; Wayback holds only INE's biomarker and
key-findings files), so the final report is read from the co-publisher's copy
(UNICEF MICS repository, mics-surveys-prod) via its Wayback `id_` capture --
a labelled fallback. The four regions are breakdown `region`.

Tables (MICS5, every background characteristic as printed; Male | Female |
Total column blocks are read as sex), as for Eswatini MICS 2014:
  CD.1     attendance of early childhood education, children 36-59 months
  ED.1 / ED.1M  literacy of young women / men 15-24
  ED.2     school readiness: % of first-grade pupils who attended pre-school
           the previous year
  ED.3     net intake rate: % of children of primary entry age entering grade 1
  ED.4     primary (6-11): adjusted NAR, % not attending school or preschool, %
           attending preschool, out-of-school rate
  ED.5     secondary (12-16): adjusted NAR, % attending primary, out-of-school rate
  ED.6     survival rate to the last grade of primary (grade 6)
  ED.7     MICS5 "primary school completion rate" (a gross intake ratio to the
           last grade by the report's own definition -- 111.9 nationally) and
           transition / effective transition rates to secondary
  ED.8     gender parity indices of the adjusted NARs
Page preparation (no figure changed): table titles print their footnote
number glued to the title ("Table ED.1:87Literacy") -- the number is dropped;
"Cannot be determined" carries a glued footnote letter -- stripped; ED.8
prints indices below 1 without the leading zero (".76", read as 0.76 by the
shared reader) and is followed by running text containing "background
characteristics", reworded so it is not taken for the header line; ED.4-ED.6
continuation pages print no title -- one is inserted before the wealth rows.
NOT IN THIS ROUND: ED.9 (girls' share of the out-of-school population).
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mics

from . import _survey_edu as _edu
from ._survey_edu import TableSpec, ecol

SURVEY = "Sao Tome and Principe MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

HEADINGS = {"age of child": "age", "education": "education",
            "age at beginning of school year": "age"}

_ECE36 = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-16 years)"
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
    TableSpec("ED.2", "School readiness", 2, [ecol(0, "school_readiness", "primary", base=1)],
              population="Children attending the first grade of primary school"),
    TableSpec("ED.3", "Primary school entry", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)],
              population="Children of primary school entry age (6 years)", age_group="6"),
    TableSpec("ED.4", "Primary school attendance and out of school children", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or preschool"),
                          (2, "current_attendance", "all", "Attending preschool"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Secondary school attendance and out of school children", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-16"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 6,
              [ecol(5, "survival_rate", "primary")],
              population="Children entering the first grade of primary school"),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of primary school graduation age"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year"),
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

SUBS = [(r"^(Table (?:CD|ED)\.\d+M?):\d+", r"\1: "),
        (r"^Cannot be determined[a-c](?= |$)", "Cannot be determined"),
        (r"^Mother's education[a-c]$", "Mother's education"),
        # running text under ED.8 says "background characteristics", which the
        # reader would take for the table's header line -- reworded (text only)
        (r"^by background characteristics is problematical", "by background variables is problematical"),
        (r"\(\*\)", "*")]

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
        k = 0
        while k < len(pg) - 2:
            if pg[k] == "Cannot be" and pg[k + 2] in ("determineda", "determined", "determinedb"):
                pg[k:k + 3] = [f"Cannot be determined {pg[k + 1]}"]
            k += 1
        out.append(pg)
    return out


def parse(local_path: str):
    pages = _prepare(_edu._apply_subs(_mics.read_mics_pages(local_path), SUBS))
    recs = _edu._relabel(_edu._records(pages, SPECS, "mics", HEADINGS, None, None, None), None)
    return _edu.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"sao_tome_mics_2014_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Sao_Tome_and_Principe/stp_mics_2014_final_report_en.pdf"
CHECKS = {
    ("school_readiness", "primary", "Children attending the first grade of primary school"): 57.9,
    ("net_intake_rate_first_grade", "primary", "Children of primary school entry age (6 years)"): 77.1,
    ("early_learning_participation", "pre_primary", _ECE36): 36.4,
    ("literacy_rate", "all", "Women age 15-24", "female"): 89.6,
    ("literacy_rate", "all", "Men age 15-24", "male"): 87.5,
    ("adjusted_net_attendance_rate", "primary", _PRI): 94.1,
    ("out_of_school_rate", "primary", _PRI): 5.8,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 60.4,
    ("survival_rate", "primary", "Children entering the first grade of primary school"): 91.6,
    ("gross_intake_ratio_last_grade", "primary", "Children of primary school graduation age"): 111.9,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 53.7,
}

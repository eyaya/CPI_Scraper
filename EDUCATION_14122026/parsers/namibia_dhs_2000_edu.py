"""Namibia DHS 2000 final report (MoHSS with CBS, and ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Namibia/
namibia_dhs_2000_final_report.pdf, the DHS Program's copy FR141 -- the
labelled fallback, as health), read in place through `discover: shared_copy`.
Pages are read with the health module's reader (namibia_dhs_2000.read_pages:
rotated pages turned back, rule lines dropped), imported unchanged. Fieldwork
September - December 2000 -> period 2000. The 13 regions are breakdown
`region`, the four education directorates `directorate`.

Tables (DHS-4 layout, every background characteristic as printed):
  2.5.1 / 2.5.2  attainment of the de facto household population age 6+ (women /
                 men): 7-category distribution + median years
  2.6            NAR / GAR by sex, PRIMARY (7-13) and SECONDARY (14-18), de jure
                 population (no gender parity index printed)
  2.13.1 / 2.13.2  attainment of women 15-49 / men 15-59 in five categories
                 (incomplete / completed primary, incomplete / completed
                 secondary+) + median years
  2.14           literacy of women 15-49 and men 15-59 (side by side): distribution
                 only -- this round prints NO "percent literate" column, and the
                 rate is not derived
Typography in SUBS (no figure changed): the men's attainment Total row prints
two pairs of numbers glued ("25.29.6", "14.7100.0") and is split back into its
cells; "NA" (women have no 50-59 row) is read as not applicable.

NOT IN THIS ROUND: literacy rate (not printed), out-of-school, completion,
learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.namibia_dhs_2000 import read_pages

from . import _survey_edu as _edu
from ._survey_edu import TableSpec, ecol

SURVEY = "Namibia DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

HEADINGS = {"directorate": "directorate"}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary"]
_R_CATS = ["No education", "Incomplete primary", "Completed primary", "Incomplete secondary",
           "Completed secondary+"]
_LIT = ["Can read a whole sentence", "Can read part of a sentence", "Cannot read at all", "Missing"]
_PRI = "De jure household population of primary school age (7-13 years)"
_SEC = "De jure household population of secondary school age (14-18 years)"


def _hh(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, f"Educational attainment of household population: {who}", 10, cols,
                     population=pop, sex=sex, age_group="6+")


def _att(section, skip, pop, lvl, ages):
    return TableSpec("2.6", "School attendance ratios", 6,
                     [ecol(0, "net_attendance_ratio", lvl, sex="male"),
                      ecol(1, "net_attendance_ratio", lvl, sex="female"),
                      ecol(2, "net_attendance_ratio", lvl),
                      ecol(3, "gross_attendance_ratio", lvl, sex="male"),
                      ecol(4, "gross_attendance_ratio", lvl, sex="female"),
                      ecol(5, "gross_attendance_ratio", lvl)],
                     sections={section: pop}, skip_sections=(skip,), age_group=ages)


def _resp(table, sex, who, pop, age):
    # 5 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(_R_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=6))
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 8,
                     cols, population=pop, sex=sex, age_group=age)


SPECS = [
    _hh("2.5.1", "female", "women", "De facto female household population age 6 and over"),
    _hh("2.5.2", "male", "men", "De facto male household population age 6 and over"),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-13"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "14-18"),
    _resp("2.13.1", "female", "women", "Women age 15-49", "15-49"),
    _resp("2.13.2", "male", "men", "Men age 15-59", "15-59"),
    # Women: whole, part, cannot, missing, Total, N | Men: same
    TableSpec("2.14", "Literacy", 12,
              [ecol(i, "literacy_status", category=c, base=5, sex="female",
                    population="Women age 15-49", age_group="15-49") for i, c in enumerate(_LIT)]
              + [ecol(6 + i, "literacy_status", category=c, base=11, sex="male",
                      population="Men age 15-59", age_group="15-59") for i, c in enumerate(_LIT)],
              population="(per column)"),
]

SUBS = [
    (r"^Total 12\.8 25\.29\.6 37\.7 14\.7100\.0 ", "Total 12.8 25.2 9.6 37.7 14.7 100.0 "),
    (r"(?<=\s)NA(?=\s|$)", "na"),
    # a footnote's number printed on a line of its own ("1" / "The NAR ...")
    # opens the footnotes: marked as a note so the table ends there
    (r"^(\d)$", r"Note: \1"),
]


def parse(local_path: str):
    pages = _edu._apply_subs(read_pages(local_path), SUBS)
    recs = _edu._relabel(_edu._records(pages, SPECS, "dhs", HEADINGS, None, None, None), None)
    return _edu.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"namibia_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Namibia/namibia_dhs_2000_final_report.pdf"
CHECKS = {
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 4.8,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 4.3,
    ("net_attendance_ratio", "primary", _PRI): 86.2,
    ("gross_attendance_ratio", "primary", _PRI): 111.2,
    ("net_attendance_ratio", "secondary", _SEC): 43.0,
    ("gross_attendance_ratio", "secondary", _SEC): 65.6,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 9.5,
    ("attainment", "all", "Men age 15-59", "male", "Incomplete primary"): 25.2,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 7.2,
    ("literacy_status", "all", "Women age 15-49", "female", "Can read a whole sentence"): 78.5,
    ("literacy_status", "all", "Men age 15-59", "male", "Cannot read at all"): 13.2,
}

"""Somali Health and Demographic Survey 2020 report (Directorate of National Statistics) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Somalia/
somalia_shds_2020_final_report.pdf, the SNBS's own file), read in place through
`discover: shared_copy`. Fieldwork 2018-2019 -> period 2018, reference_period
"2018/19". DHS-model survey -> survey_type "dhs". Unlike most SHDS tables (read
by geometry in the health module because they leave cells blank), the three
education tables print every cell, so the shared DHS engine reads them (each
table's header end is its last header line: the "characteristics" stub sits
mid-header here).

Tables (all background characteristics as printed: residence Urban / Rural /
Nomadic, wealth quintile):
  2.4   net and gross attendance ratios by sex + gender parity indices, PRIMARY
        (age 6-13) and SECONDARY (age 14-18)
  3.2   attainment of ALL women 15-49 (not only the ever-married): distribution
        + median years completed
  3.3   literacy of all women 15-49: distribution + % literate

WITHHELD (internally inconsistent in the PDF): Table 2.4's PRIMARY gross
attendance ratio TOTAL column -- in every row it exceeds both the male and the
female GAR (national 41.2 / 37.4 / 43.9), which a total cannot; the male and
female GARs and the GPI (37.4/41.2 = 0.91, as printed) are consistent and kept.
NOT IN THIS ROUND: men's attainment/literacy (no men's questionnaire), out-of-
school, completion and learning outcomes (not tabulated).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "Somalia SHDS 2020"
PERIOD = "2018"
REFERENCE_PERIOD = "2018/19"

HEADINGS = {"type of residence": "residence", "wealth quintile": "wealth_quintile"}
WRAPPED = {"type of", "wealth"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "Higher education"]
_LIT_CATS = ["Higher education", "Can read a whole sentence", "Can read part of a sentence",
             "Cannot read at all", "No card with required language", "Blind/visually impaired"]
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


def _attendance(section, skip, pop, lvl, ages, gar_total=True):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gender_parity_index", lvl, population=_GPI.format(r="NAR", lvl=lvl, ages=ages)),
            ecol(4, "gross_attendance_ratio", lvl, sex="male"),
            ecol(5, "gross_attendance_ratio", lvl, sex="female")]
    if gar_total:
        cols.append(ecol(6, "gross_attendance_ratio", lvl))
    cols.append(ecol(7, "gender_parity_index", lvl, population=_GPI.format(r="GAR", lvl=lvl, ages=ages)))
    return TableSpec("2.4", "School attendance ratio", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=r"^Male Female Total Index")


SPECS = [
    _attendance("PRIMARY", "SECONDARY", _PRI, "primary", "6-13", gar_total=False),
    _attendance("SECONDARY", "PRIMARY", _SEC, "secondary", "14-18"),
    # 6 categories, Total, Median, Number
    TableSpec("3.2", "Educational attainment", 9,
              [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
              + [ecol(7, "median_years_schooling", base=8)],
              population="Women age 15-49", sex="female", age_group="15-49",
              header_end=r"^education primary primary"),
    # 6 categories, Total, % literate, Number
    TableSpec("3.3", "Literacy", 9,
              [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
              + [ecol(7, "literacy_rate", base=8)],
              population="Women age 15-49", sex="female", age_group="15-49",
              header_end=r"^education sentence sentence"),
]


def parse(local_path: str):
    return parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                     wrapped=WRAPPED)


PARSERS = {"somalia_shds_2020_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Somalia/somalia_shds_2020_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 22.0,
    ("gross_attendance_ratio", "primary", _PRI, "female"): 37.4,
    ("gender_parity_index", "primary", _GPI.format(r="GAR", lvl="primary", ages="6-13")): 0.91,
    ("net_attendance_ratio", "secondary", _SEC): 14.1,
    ("gross_attendance_ratio", "secondary", _SEC): 24.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 74.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 32.2,
}

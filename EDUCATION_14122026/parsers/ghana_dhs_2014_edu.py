"""Ghana DHS 2014 final report (GSS, GHS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_dhs_2014_final_report.pdf, GSS's own file via its Wayback `id_` capture),
read in place through `discover: shared_copy`. Fieldwork Sep-Dec 2014 ->
period 2014.

GSS's PDF draws its wide tables as ROTATED TEXT on portrait pages, so the pages
are read with the health module's own reader (ghana_dhs_2014._read_pages) and
handed to the shared engine; nothing else differs from the DHS-6 template.

Tables:
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6-category distribution + median years completed
  2.13             NAR / GAR by sex + gender parity indices, PRIMARY SCHOOL (6-11)
                   and SECONDARY SCHOOL (12-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.4.1 / 3.4.2    literacy of women / men 15-49: distribution + % literate
The men's tables close with "Total 15-49", "50-59", "Total 15-59": "Total 15-49"
is the Total, the extension rows are their own population "Men age 15-59".
Age rows include the printed "15-24" aggregate beside 15-19 / 20-24.

NOT IN THIS ROUND: Tables 3.3.1 / 3.3.2 (school attendance of women / men 15-24,
reasons for stopping school) -- the rotated pages lose several rows and the
header cannot be assigned, and the reasons are not a schema topic; organised
learning participation, out-of-school and completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.ghana_dhs_2014 import _read_pages

from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Ghana DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

HEADINGS: dict = {}
WRAPPED = {"middle/jss/"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


def _hh_attainment(table, sex, title, pop):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.13", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49", sections=_EXT if sex == "male" else None)


def _literacy(table, sex, who, pop):
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, f"Literacy: {who}", 8, cols, population=pop, sex=sex,
                     age_group="15-49", sections=_EXT if sex == "male" else None)


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.4.1", "female", "Women", "Women age 15-49"),
    _literacy("3.4.2", "male", "Men", "Men age 15-49"),
]

SUBS = [
    OMITTED_A,
    (r"^Total 15[–-]49 ", "Total "),
    (r"^(50[–-]59 (?:[\d.,]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total 15[–-]59 ", "Total "),
]


def parse(local_path: str):
    pages = _apply_subs(_read_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"ghana_dhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_dhs_2014_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 69.6,
    ("gross_attendance_ratio", "primary", _PRI): 99.1,
    ("net_attendance_ratio", "secondary", _SEC): 38.5,
    ("gross_attendance_ratio", "secondary", _SEC): 49.9,
    ("gender_parity_index", "secondary", _GPI.format(r="GAR", lvl="secondary", ages="12-17")): 0.89,
    ("median_years_schooling", "all", _HH_F, "female"): 4.4,
    ("median_years_schooling", "all", _HH_M, "male"): 5.9,
    ("attainment", "all", _HH_F, "female", "No education"): 26.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 19.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 9.4,
    ("literacy_rate", "all", "Women age 15-49", "female"): 67.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 82.2,
    ("literacy_rate", "all", "Men age 15-59", "male"): 81.2,
}

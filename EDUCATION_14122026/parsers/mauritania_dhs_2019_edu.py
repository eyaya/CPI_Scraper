"""Mauritania DHS 2019-21 final report (ONS/ANSADE, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Mauritania/mauritania_dhs_2019_21_final_report.pdf, ANSADE's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy` with the
health module's page reader. Fieldwork 2019-2021 -> period 2019,
reference_period "2019/21".

DHS-7 layout, French, every background characteristic as printed:
  2.12.1 / 2.12.2  attainment of the de facto household population age 6+
                   (female / male): 8-category distribution (with a national
                   category "Koranic school/Mahadra" between none and primary,
                   and "Don't know/missing") + median years
  2.13             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (7 categories incl. "Koranic
                   school/Mahadra only") + median years (+ men 15-59 rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed. "a" (median not computed) is not emitted.

NOT IN THIS ROUND: participation in organised learning (no such table),
out-of-school, completion and learning outcomes (not tabulated).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, MEN_SUBS, OMITTED_A, TableSpec, attendance, ecol, health_pages,
                          literacy, parse_pages, pri, sec)

SURVEY = "Mauritania DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019/21"
_PRI, _SEC = pri("6-11"), sec("12-18")
_CATS = ["No education", "Koranic school/Mahadra", "Some primary", "Completed primary",
         "Some secondary", "Completed secondary", "More than secondary"]


def _hh(table, sex, title, pop):
    # 7 categories, DK/missing, Total, N, median
    cols = [ecol(i, "attainment", category=c, base=9) for i, c in enumerate(_CATS)]
    cols += [ecol(7, "attainment", category="Don't know/missing", base=9),
             ecol(10, "median_years_schooling", base=9)]
    return TableSpec(table, title, 11, cols, population=pop, sex=sex, age_group="6+")


def _resp(table, title, sex, pop):
    # 7 categories ("Koranic school/Mahadra only"), Total, median, N
    cats = list(_CATS)
    cats[1] = "Koranic school/Mahadra only"
    cols = [ecol(i, "attainment", category=c, base=9) for i, c in enumerate(cats)]
    cols.append(ecol(8, "median_years_schooling", base=9))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    _hh("2.12.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    _hh("2.12.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    _resp("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    _resp("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
SUBS = [OMITTED_A, FOOTNOTE_A, (r"^Ensemble 15-49 ", "Ensemble "),
        (r"^(50-59 [\d.]+ )", r"EXTENDED MEN SAMPLE\nGroupe d’âges\n\1"),
        (r"^Ensemble 15-59 ", "Ensemble ")]


def parse(local_path: str):
    pages, mod = health_pages("mauritania_dhs_2019", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"mauritania_dhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mauritania/mauritania_dhs_2019_21_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 56.0,
    ("gross_attendance_ratio", "primary", _PRI): 81.4,
    ("net_attendance_ratio", "secondary", _SEC): 27.1,
    ("gross_attendance_ratio", "secondary", _SEC): 36.2,
    ("attainment", "all", "De facto female household population age 6 and over", "female",
     "Koranic school/Mahadra"): 29.1,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 0.9,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 1.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 9.4,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 3.7,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 8.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 57.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 73.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 72.3,
}

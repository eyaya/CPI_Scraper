"""Togo DHS 2013-14 final report (INSEED / DGSCN, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Togo/
togo_dhs_2013_final_report.pdf, INSEED's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the health
module's page reader. Fieldwork 2013-2014 -> period 2013, reference_period
"2013/14".

DHS-6 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2  attainment of the de facto household population age 6+
                 (female / male): 7-category distribution + median years
  2.10           NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49 (+ men 15-59 rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (+ men 15-59); the DHS-6 layout:
                 "secondary or higher" first, then reading ability of the rest, and a
                 "Missing" column

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Sans instruction" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-6).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, MEN_SUBS, TableSpec, attendance, ecol, health_pages,
                          hh_attainment, parse_pages, pri, resp_attainment, sec)

SURVEY = "Togo DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013/14"
_PRI, _SEC = pri("6-11"), sec("12-17")

# DHS-6 literacy: Secondary or higher, then (no education / primary) whole sentence,
# part, cannot read, no card, blind, MISSING; Total, % literate, N.
_LIT6 = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
         "Cannot read at all", "No card with required language", "Blind/visually impaired", "Missing"]


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT6)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.9.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.9.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-17"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49"),
]
SUBS = [FOOTNOTE_A] + [(p.replace("[–-]", "-"), r) for p, r in MEN_SUBS]


def parse(local_path: str):
    pages, mod = health_pages("togo_dhs_2013", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"togo_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Togo/togo_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 83.1,
    ("gross_attendance_ratio", "primary", _PRI): 123.7,
    ("net_attendance_ratio", "secondary", _SEC): 51.2,
    ("gross_attendance_ratio", "secondary", _SEC): 78.5,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 33.2,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 4.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 31.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 11.3,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 52.3,
    ("literacy_status", "all", "Women age 15-49", "female", "Secondary or higher"): 34.8,
}

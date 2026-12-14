"""Senegal DHS 2005 (EDS-IV, CRDH/ANSD with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2005_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader (lang fr). Fieldwork 2005 ->
period 2005.

DHS-5 layout, French, 11 administrative regions (as of 2005):
  2.4.1 / 2.4.2    attainment of the de facto household population age 6+ (men /
                   women): 6 levels + "NSP/ND"; no median column in this round
  2.5              NAR (M/F/total) and GAR (M/F/total) of the DE JURE household
                   population, PRIMAIRE (7-12) and SECONDAIRE (13-18) as the notes
                   print them, + ONE gender parity index -- of the GAR (note 3)
  3.3.1 / 3.3.2    attainment of women 15-49 / men 15-59 in three groups (no
                   education, primary, secondary or higher)
  3.4.1 / 3.4.2    literacy of women 15-49 / men 15-59: secondary+, whole
                   sentence, part, cannot read, no card; Total, N, % literate

NOT IN THIS ROUND: median years (not printed), early learning, out-of-school,
completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    TableSpec, ecol, health_pages, hh_attainment, parse_pages)

SURVEY = "Senegal DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"


def _attendance5(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec("2.5", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


_RESP3 = ["No education", "Primary", "Secondary or higher"]


def _resp3(table, title, sex, pop, ages):
    return TableSpec(table, title, 5,
                     [ecol(i, "attainment", category=c, base=4) for i, c in enumerate(_RESP3)],
                     population=pop, sex=sex, age_group=ages)


_LIT5 = ["Higher than secondary schooling", "Can read a whole sentence",
         "Can read part of a sentence", "Cannot read at all", "No card with required language"]


def _lit5(table, title, sex, pop, ages):
    # ... 5 categories, Total, N, % literate (rate AFTER the count in DHS-5)
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT5)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group=ages)


SPECS = [
    hh_attainment("2.4.1", "male", "Niveau d'instruction de la population des hommes",
                  "De facto male household population age 6 and over", ncols=9, dk=6, n=8,
                  median=None),
    hh_attainment("2.4.2", "female", "Niveau d'instruction de la population des femmes",
                  "De facto female household population age 6 and over", ncols=9, dk=6, n=8,
                  median=None),
    _attendance5("PRIMAIRE", "SECONDAIRE", _PRI, "primary", "7-12"),
    _attendance5("SECONDAIRE", "PRIMAIRE", _SEC, "secondary", "13-18"),
    _resp3("3.3.1", "Niveau d'instruction par caractéristiques sociodémographiques : Femmes",
           "female", "Women age 15-49", "15-49"),
    _resp3("3.3.2", "Niveau d'instruction par caractéristiques sociodémographiques : Hommes",
           "male", "Men age 15-59", "15-59"),
    _lit5("3.4.1", "Alphabétisation des femmes", "female", "Women age 15-49", "15-49"),
    _lit5("3.4.2", "Alphabétisation des hommes", "male", "Men age 15-59", "15-59"),
]
SUBS = [(r"^Note : \(fin du tableau\)$", "")]


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2005", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"senegal_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2005_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 57.5,
    ("gross_attendance_ratio", "primary", _PRI): 81.9,
    ("net_attendance_ratio", "secondary", _SEC): 17.7,
    ("gross_attendance_ratio", "secondary", _SEC): 26.4,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 49.3,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 59.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 59.6,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 43.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 34.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 53.5,
}

"""Burkina Faso DHS 2003 final report (EDSBF-III; INSD, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Burkina_Faso/burkina_faso_dhs_2003_final_report.pdf), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork 2003
-> period 2003.

DHS-4/5 layout, French, every background characteristic as printed:
  2.5.1 / 2.5.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories + "NSP/manquant"; no median.
                 The sixth category is headed "Secondaire ou plus" in the PDF,
                 but the six categories and NSP sum to 100 (79.3 + 11.4 + 3.8 +
                 4.4 + 0.5 + 0.3 + 0.2), so it is the category ABOVE completed
                 secondary, filed as "More than secondary"; the label is noted
  2.6            NAR / GAR by sex, ECOLE PRIMAIRE (7-12) and ECOLE SECONDAIRE
                 (13-18), for the DE JURE household population; ONE gender
                 parity index per level, defined by footnote 3 on the GROSS
                 attendance ratio
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-59 (6 categories; the men's
                 table is 15-59 throughout)
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-59: "secondary or higher",
                 whole sentence / part / cannot read at all, ND, % able to read

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucune instruction" = No education).

NOT IN THIS ROUND: median years of schooling (not printed); organised learning,
out-of-school, completion and learning outcomes (not tabulated).
"""
from __future__ import annotations

import dataclasses

from ._frwest_edu import ATT_CATS, TableSpec, ecol, health_pages, hh_attainment, parse_pages

SURVEY = "Burkina Faso DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "Not determined"]


def _attendance(section, skip, pop, lvl, ages):
    # NAR M F T | GAR M F T | GPI (of the GAR)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.6", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(table, sex, pop, ages):
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(ATT_CATS)]
    return TableSpec(table, "Niveau d'instruction par caractéristiques socio-démographiques", 8,
                     cols, population=pop, sex=sex, age_group=ages)


def _literacy(table, sex, pop, ages):
    # 5 categories, Total, N, % able to read
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, "Alphabétisation", 8, cols, population=pop, sex=sex, age_group=ages)


def _hh(table, sex, title, pop):
    spec = hh_attainment(table, sex, title, pop, ncols=9, dk=6, n=8, median=None)
    for c in spec.cols:                       # the 7th category is printed "NSP/manquant"
        if "Don't know" in c.topic:
            c.topic = c.topic.replace("Don't know", "Don't know/missing")
    return spec


SPECS = [
    _hh("2.5.1", "female", "Niveau d'instruction de la population des femmes",
        "De facto female household population age 6 and over"),
    _hh("2.5.2", "male", "Niveau d'instruction de la population des hommes",
        "De facto male household population age 6 and over"),
    _attendance("ECOLE PRIMAIRE", "ECOLE SECONDAIRE", _PRI, "primary", "7-12"),
    _attendance("ECOLE SECONDAIRE", "ECOLE PRIMAIRE", _SEC, "secondary", "13-18"),
    _resp("3.2.1", "female", "Women age 15-49", "15-49"),
    _resp("3.2.2", "male", "Men age 15-59", "15-59"),
    _literacy("3.3.1", "female", "Women age 15-49", "15-49"),
    _literacy("3.3.2", "male", "Men age 15-59", "15-59"),
]
SUBS = [(r"^\d (?:Y compris)", r"Note : \g<0>")]


# Header ends: 2.6 has a single "Caractéristique ..." header line; the other
# tables end on "socio-démographique ..." (hyphenated, which the engine's default
# pattern does not match).
SPECS = [dataclasses.replace(s, header_end=(r"^Caract[ée]ristique\b" if s.table == "2.6"
                                            else r"^socio-?d[ée]mographique\b"))
         for s in SPECS]


def parse(local_path: str):
    pages, mod = health_pages("burkina_faso_dhs_2003", local_path)
    specs = SPECS
    return parse_pages(pages, specs, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"burkina_faso_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burkina_Faso/burkina_faso_dhs_2003_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 31.8,
    ("gross_attendance_ratio", "primary", _PRI): 42.3,
    ("net_attendance_ratio", "secondary", _SEC): 10.7,
    ("gross_attendance_ratio", "secondary", _SEC): 15.5,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary", ages="13-18")): 0.79,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 79.3,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 69.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 80.3,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 65.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 15.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 31.5,
}

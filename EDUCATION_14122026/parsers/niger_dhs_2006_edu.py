"""Niger DHS-MICS 2006 final report (EDSN-MICS III; INS, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Niger/
niger_dhs_2006_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2006 -> period
2006.

DHS-5 layout, French, every background characteristic as printed:
  2.4.1 / 2.4.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories (no "don't know" column, no
                 median years printed)
  2.5            NAR / GAR by sex, NIVEAU PRIMAIRE (7-12) and NIVEAU SECONDAIRE
                 (13-19), for the DE JURE household population ("population (de
                 droit)"); ONE gender parity index per level, which footnote 3
                 defines on the GROSS attendance ratio
  3.3.1 / 3.3.2  attainment of women 15-49 / men 15-59 (DHS-5 four categories:
                 no education, primary, secondary, higher); the men's table is
                 15-59 throughout
  3.4.1 / 3.4.2  literacy of women 15-49 / men 15-59: "secondary or higher",
                 whole sentence / part / cannot read, no card in the required
                 language, and % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucune instruction" = No education).

NOT IN THIS ROUND: median years of schooling (not printed); participation in
organised learning, out-of-school, completion and learning outcomes (not
tabulated by DHS-5).
"""
from __future__ import annotations

import dataclasses

from ._frwest_edu import TableSpec, ecol, health_pages, hh_attainment, parse_pages

SURVEY = "Niger DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-19 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_CAT4 = ["No education", "Primary", "Secondary", "Higher"]
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language"]


def _attendance(section, skip, pop, lvl, ages):
    # NAR M F T | GAR M F T | GPI (of the GAR)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.5", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(table, title, sex, pop, ages):
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_CAT4)]
    return TableSpec(table, title, 6, cols, population=pop, sex=sex, age_group=ages)


def _literacy(table, title, sex, pop, ages):
    # 5 categories, Total, N, % literate
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group=ages)


SPECS = [
    hh_attainment("2.4.1", "female", "Niveau d'instruction de la population des femmes",
                  "De facto female household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    hh_attainment("2.4.2", "male", "Niveau d'instruction de la population des hommes",
                  "De facto male household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    _attendance("NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE", _PRI, "primary", "7-12"),
    _attendance("NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE", _SEC, "secondary", "13-19"),
    _resp("3.3.1", "Niveau d'instruction par caractéristiques sociodémographiques : femmes",
          "female", "Women age 15-49", "15-49"),
    _resp("3.3.2", "Niveau d'instruction par caractéristiques sociodémographiques : hommes",
          "male", "Men age 15-59", "15-59"),
    _literacy("3.4.1", "Alphabétisation des femmes", "female", "Women age 15-49", "15-49"),
    _literacy("3.4.2", "Alphabétisation des hommes", "male", "Men age 15-59", "15-59"),
]
# DHS-5 headers end on a line starting "Caractéristique" (no "sociodémographique"
# line), as in the health module (its _HDR)
SPECS = [dataclasses.replace(s, header_end=r"^Caract[ée]ristique\b") for s in SPECS]


HEADINGS = {"groupes d’âges": "age", "groupes d'âges": "age"}


def parse(local_path: str):
    pages, mod = health_pages("niger_dhs_2006", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=mod.WRAPPED)


PARSERS = {"niger_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Niger/niger_dhs_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 36.9,
    ("gross_attendance_ratio", "primary", _PRI): 46.6,
    ("net_attendance_ratio", "secondary", _SEC): 10.8,
    ("gross_attendance_ratio", "secondary", _SEC): 13.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="7-12")): 0.66,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 80.1,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 68.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 83.5,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 68.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 11.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 27.8,
}

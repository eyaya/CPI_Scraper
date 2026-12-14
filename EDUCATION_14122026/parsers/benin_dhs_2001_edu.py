"""Benin DHS 2001 final report (EDSB-II; INSAE, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_dhs_2001_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2001 -> period
2001.

DHS-4 layout, French, every background characteristic as printed. Both sexes
sit in ONE table, as sections, so each table is read with one spec per section:
  2.6   attainment of the de facto household population age 6+, MASCULIN /
        FÉMININ: 6 categories + "Ne sait pas/manquant" + median years
  2.7   NAR / GAR by sex, ÉCOLE PRIMAIRE (6-11) and ÉCOLE SECONDAIRE (12-18), for
        the DE JURE household population; ONE gender parity index per level,
        defined by footnote 3 on the GROSS attendance ratio, printed to one
        decimal
  3.2   attainment + median years, FEMMES 15-49 / HOMMES 15-64 (the men's rows
        run to 60-64 and the men's Total covers 15-64)
  3.4   literacy, FEMMES 15-49 / HOMMES 15-64: "secondary or higher", whole
        sentence / part / cannot read, no card in the appropriate language,
        missing, % literate

The départements are the six of 2001; "Ensemble Atlantique" is printed as the
aggregate of its sub-rows Atlantique and Littoral (Cotonou) and is kept as
printed, a region row of its own.

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucun niveau" = No education).

NOT IN THIS ROUND: organised learning, out-of-school, completion and learning
outcomes (not tabulated by DHS-4).
"""
from __future__ import annotations

import dataclasses

from ._frwest_edu import ATT_CATS, TableSpec, ecol, health_pages, hh_attainment, parse_pages

SURVEY = "Benin DHS 2001"
PERIOD = "2001"
REFERENCE_PERIOD = "2001"
_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_MEN = "Men age 15-64"
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Missing"]


def _hh(sex, section, skip, pop):
    s = hh_attainment("2.6", sex, "Niveau d’instruction de la population des ménages", pop)
    s.sections, s.skip_sections, s.population = {section: pop}, (skip,), None
    return s


def _attendance(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.7", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(sex, section, skip, pop, ages):
    # 6 categories, Total, N, median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec("3.2", "Niveau d’instruction par caractéristiques socio-démographiques", 9,
                     cols, sections={section: pop}, skip_sections=(skip,), sex=sex, age_group=ages)


def _literacy(sex, section, skip, pop, ages):
    # 6 categories, Total, N, % literate
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(8, "literacy_rate", base=7))
    return TableSpec("3.4", "Alphabétisation", 9, cols, sections={section: pop},
                     skip_sections=(skip,), sex=sex, age_group=ages)


SPECS = [
    _hh("male", "MASCULIN", "FÉMININ", "De facto male household population age 6 and over"),
    _hh("female", "FÉMININ", "MASCULIN", "De facto female household population age 6 and over"),
    _attendance("ÉCOLE PRIMAIRE", "ÉCOLE SECONDAIRE", _PRI, "primary", "6-11"),
    _attendance("ÉCOLE SECONDAIRE", "ÉCOLE PRIMAIRE", _SEC, "secondary", "12-18"),
    _resp("female", "FEMMES", "HOMMES", "Women age 15-49", "15-49"),
    _resp("male", "HOMMES", "FEMMES", _MEN, "15-64"),
    _literacy("female", "FEMMES", "HOMMES", "Women age 15-49", "15-49"),
    _literacy("male", "HOMMES", "FEMMES", _MEN, "15-64"),
]
# DHS-4 headers end on the hyphenated "socio-démographique ..." line
SPECS = [dataclasses.replace(s, header_end=r"^socio-?d[ée]mographique\b") for s in SPECS]
SUBS = [(r"^\d (?:Le CM2|La terminale|Comprend les)", r"Note : \g<0>")]


def parse(local_path: str):
    pages, mod = health_pages("benin_dhs_2001", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"benin_dhs_2001_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_dhs_2001_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 53.5,
    ("gross_attendance_ratio", "primary", _PRI): 79.3,
    ("net_attendance_ratio", "secondary", _SEC): 15.4,
    ("gross_attendance_ratio", "secondary", _SEC): 23.4,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="6-11")): 0.7,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 40.1,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 1.2,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 63.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 64.1,
    ("attainment", "all", _MEN, "male", "No education"): 39.9,
    ("median_years_schooling", "all", _MEN, "male"): 2.3,
    ("literacy_rate", "all", "Women age 15-49", "female"): 24.9,
    ("literacy_rate", "all", _MEN, "male"): 47.9,
}

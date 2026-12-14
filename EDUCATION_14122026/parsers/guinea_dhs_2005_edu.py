"""Guinea DHS 2005 final report (EDSG-III; DNS, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Guinea/
guinea_dhs_2005_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2005 -> period
2005.

DHS-5 layout, French, every background characteristic as printed:
  2.3.1 / 2.3.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories (no "don't know" column, no
                 median printed)
  2.4            NAR / GAR by sex, NIVEAU PRIMAIRE (6-11) and NIVEAU SECONDAIRE
                 (12-18), for the DE JURE household population; ONE gender
                 parity index per level, defined by footnote 3 on the GROSS
                 attendance ratio
  3.3.1 / 3.3.2  attainment of women 15-49 / men 15-59 (DHS-5 four categories);
                 the men's table is 15-59 throughout
  3.4.1 / 3.4.2  literacy of women 15-49 / men 15-59: "secondary or higher",
                 whole sentence / part / cannot read at all (Total includes the
                 undetermined), % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucune instruction" = No education).

Typography (no figure changed): the female household table prints its
"Ensemble" label on a line of its own above the numbers; the two are re-joined.

NOT IN THIS ROUND: median years of schooling (not printed); 2.9 school
attendance of orphans age 10-14 (child-protection cut, not an education
indicator here); organised learning, out-of-school, completion and learning
outcomes (not tabulated by DHS-5).
"""
from __future__ import annotations

import dataclasses
import re

from ._frwest_edu import TableSpec, _split_nums, ecol, health_pages, hh_attainment, parse_pages

SURVEY = "Guinea DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"
_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_CAT4 = ["No education", "Primary", "Secondary", "Higher"]
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all"]


def _attendance(section, skip, pop, lvl, ages):
    # NAR M F T | GAR M F T | GPI (of the GAR)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.4", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(table, title, sex, pop, ages):
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_CAT4)]
    return TableSpec(table, title, 6, cols, population=pop, sex=sex, age_group=ages)


def _literacy(table, title, sex, pop, ages):
    # 4 categories, Total, N, % literate
    cols = [ecol(i, "literacy_status", category=c, base=5) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=5))
    return TableSpec(table, title, 7, cols, population=pop, sex=sex, age_group=ages)


SPECS = [
    hh_attainment("2.3.1", "female", "Niveau d’instruction de la population des ménages – femmes",
                  "De facto female household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    hh_attainment("2.3.2", "male", "Niveau d’instruction de la population des ménages – hommes",
                  "De facto male household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    _attendance("NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE", _PRI, "primary", "6-11"),
    _attendance("NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE", _SEC, "secondary", "12-18"),
    _resp("3.3.1", "Niveau d’instruction par caractéristiques sociodémographiques - femmes",
          "female", "Women age 15-49", "15-49"),
    _resp("3.3.2", "Niveau d’instruction par caractéristiques sociodémographiques - hommes",
          "male", "Men age 15-59", "15-59"),
    _literacy("3.4.1", "Alphabétisation – femmes", "female", "Women age 15-49", "15-49"),
    _literacy("3.4.2", "Alphabétisation – hommes", "male", "Men age 15-59", "15-59"),
]
SUBS = [(r"^\d (?:Y compris|Correspond aux)", r"Note : \g<0>")]


def _join_total(pages):
    """'Ensemble' alone on a line, its numbers on the next: one row."""
    out = []
    for pg in pages:
        new, i = [], 0
        while i < len(pg):
            if pg[i].strip() == "Ensemble" and i + 1 < len(pg):
                txt, nums = _split_nums(pg[i + 1])
                if not txt and len(nums) >= 2:
                    new.append("Ensemble " + " ".join(nums))
                    i += 2
                    continue
            new.append(pg[i])
            i += 1
        out.append(new)
    return out


def parse(local_path: str):
    pages, mod = health_pages("guinea_dhs_2005", local_path)
    specs = SPECS
    if getattr(mod, "_HDR", None):
        specs = [dataclasses.replace(s, header_end=mod._HDR) for s in SPECS]
    return parse_pages(_join_total(pages), specs, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"guinea_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Guinea/guinea_dhs_2005_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 43.8,
    ("gross_attendance_ratio", "primary", _PRI): 72.1,
    ("net_attendance_ratio", "secondary", _SEC): 16.8,
    ("gross_attendance_ratio", "secondary", _SEC): 27.8,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary", ages="12-18")): 0.55,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 72.3,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 55.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 77.5,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 51.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 16.1,
    ("literacy_rate", "all", "Men age 15-59", "male"): 44.1,
}

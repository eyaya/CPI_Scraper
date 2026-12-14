"""Mauritania DHS 2000-01 final report (EDSM 2000-01; ONS, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Mauritania/mauritania_dhs_2000_final_report.pdf), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork
2000-2001 -> period 2000, reference_period "2000/01".

DHS-4 layout, French, every background characteristic as printed. Mauritania
prints its OWN category set (Koranic schooling and the Mahadra system), not the
DHS standard one, so `category` carries an English rendering of each printed
category, one to one:
  Aucun -> No education; Coranique seulement -> Koranic only; Primaire ->
  Primary; Secondaire 1er cycle -> Lower secondary (1st cycle); Secondaire 2nd
  cycle -> Upper secondary (2nd cycle); Supérieur -> Higher; ND -> Not determined
(the report's note: primary = the first 6 years of Mahadra, 1st cycle = Mahadra
years 7-9 + technical 1st cycle, 2nd cycle = Mahadra years 10+ + technical 2nd
cycle).

  2.4.1 / 2.4.2  attainment of the de facto household population age 6+
                 (female / male): 7 categories (no median printed)
  2.11           attainment of women 15-49 and men 15-59 side by side (women's
                 50-54 / 55-59 cells print "NA" and are not emitted)
  2.13           literacy of women 15-49 / men 15-59, as sections FEMMES /
                 HOMMES: secondary or higher, whole sentence / part / cannot
                 read, no card or ND (one printed column); this round prints NO
                 % literate column, and none is derived

NOT IN THIS ROUND: 2.5 "Taux de scolarisation" (% of the population age 6-24
attending school by age group, crossed with sex x residence columns and a
formal / Koranic split -- not a NAR/GAR, and the residence-by-column layout has
no schema place); 2.12 reasons for leaving school; median years (not printed);
organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

import dataclasses

from ._frwest_edu import TableSpec, ecol, health_pages, parse_pages

SURVEY = "Mauritania DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000/01"
_CATS = ["No education", "Koranic only", "Primary", "Lower secondary (1st cycle)",
         "Upper secondary (2nd cycle)", "Higher"]
_W, _M = "Women age 15-49", "Men age 15-59"
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language/not determined"]


def _hh(table, sex, title, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_CATS + ["Not determined"])]
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="6+")


def _resp():
    cols = [ecol(i, "attainment", category=c, base=7, sex="female", population=_W, age_group="15-49")
            for i, c in enumerate(_CATS)]
    cols += [ecol(8 + i, "attainment", category=c, base=15, sex="male", population=_M, age_group="15-59")
             for i, c in enumerate(_CATS)]
    return TableSpec("2.11", "Niveau d'instruction des femmes et des hommes enquêtés", 16, cols,
                     population="(per column)")


def _literacy(sex, section, skip, pop, ages):
    # 5 categories, Total, N (no % literate printed)
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    return TableSpec("2.13", "Alphabétisation", 7, cols, sections={section: pop},
                     skip_sections=(skip,), sex=sex, age_group=ages)


SPECS = [
    _hh("2.4.1", "female", "Niveau d'instruction de la population des femmes",
        "De facto female household population age 6 and over"),
    _hh("2.4.2", "male", "Niveau d'instruction de la population des hommes",
        "De facto male household population age 6 and over"),
    _resp(),
    _literacy("female", "FEMMES", "HOMMES", _W, "15-49"),
    _literacy("male", "HOMMES", "FEMMES", _M, "15-59"),
]
SPECS = [dataclasses.replace(s, header_end=r"^Caract[ée]ristique\b") for s in SPECS]
SUBS = [(r"^Ensemble des hommes ", "Ensemble "),
        (r"\bNA\b", "na")]


def _keep_men(pages):
    """The health page reader closes a table after each Total row ("Note : (fin du
    tableau)"); in 2.13 that falls between the FEMMES and HOMMES sections and would
    end the table before the men. Only a marker directly followed by "HOMMES" goes."""
    out = []
    for pg in pages:
        out.append([ln for i, ln in enumerate(pg)
                    if not (ln.startswith("Note : (fin du tableau)")
                            and i + 1 < len(pg) and pg[i + 1].strip() == "HOMMES")])
    return out


def parse(local_path: str):
    pages, mod = health_pages("mauritania_dhs_2000", local_path)
    return parse_pages(_keep_men(pages), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"mauritania_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mauritania/mauritania_dhs_2000_final_report.pdf"
CHECKS = {
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 32.9,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 23.8,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "Koranic only"): 23.4,
    ("attainment", "all", _W, "female", "No education"): 30.5,
    ("attainment", "all", _M, "male", "No education"): 21.2,
    ("attainment", "all", _M, "male", "Higher"): 5.5,
    ("literacy_status", "all", _W, "female", "Secondary or higher"): 14.9,
    ("literacy_status", "all", _M, "male", "Cannot read at all"): 34.9,
}

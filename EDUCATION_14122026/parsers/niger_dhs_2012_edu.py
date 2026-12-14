"""Niger DHS-MICS 2012 final report (EDSN-MICS IV; INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Niger/
niger_dhs_2012_final_report.pdf, INS's own file), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork 2012 ->
period 2012.

DHS-6 layout, French, every background characteristic as printed:
  2.8.1 / 2.8.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories + "NSP/ND" (don't know/missing)
                 + median years
  2.9            NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (7-12) and NIVEAU
                 SECONDAIRE (13-19)
  3.2.1 / 3.2.2  attainment of women / men 15-49 (6 categories + NSP/ND; this
                 round prints no median) (+ men 15-59 rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49, DHS-6 layout ("secondary or
                 higher" first, then reading ability of the rest, NSP/ND)
                 (+ men 15-59)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Sans instruction" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-6); 16.5 child labour and
school attendance (child protection, not an education indicator here).
"""
from __future__ import annotations

from ._frwest_edu import (ATT_CATS, MEN_SUBS, TableSpec, attendance, ecol, health_pages,
                          hh_attainment, parse_pages, pri, sec)

SURVEY = "Niger DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012"
_PRI, _SEC = pri("7-12"), sec("13-19")
_DK = "Don't know/missing"
_LIT6 = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
         "Cannot read at all", "No card with required language", "Blind/visually impaired", _DK]


def _resp(table, title, sex, pop):
    # 6 categories, NSP/ND, Total, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(ATT_CATS)]
    cols.append(ecol(6, "attainment", category=_DK, base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT6)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def _hh(table, sex, title, pop):
    spec = hh_attainment(table, sex, title, pop)
    for c in spec.cols:                      # the 7th category is printed "NSP/ND"
        if "Don't know" in c.topic:
            c.topic = c.topic.replace("Don't know", _DK)
    return spec


_HH = "Niveau d’instruction de la population des ménages: "
SPECS = [
    _hh("2.8.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    _hh("2.8.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.9", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.9", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-19"),
    _resp("3.2.1", "Niveau d’instruction: Femmes", "female", "Women age 15-49"),
    _resp("3.2.2", "Niveau d’instruction: Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation: Hommes", "male", "Men age 15-49"),
]
SUBS = [(p.replace("[–-]", "-"), r) for p, r in MEN_SUBS] + [
    # the literacy tables' footnote marker "1" is printed on a line of its own
    (r"^1$", "Note : 1"),
]


def parse(local_path: str):
    pages, mod = health_pages("niger_dhs_2012", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"niger_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Niger/niger_dhs_2012_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 48.7,
    ("gross_attendance_ratio", "primary", _PRI): 56.3,
    ("net_attendance_ratio", "secondary", _SEC): 17.4,
    ("gross_attendance_ratio", "secondary", _SEC): 22.2,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 72.6,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 60.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 80.0,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 59.5,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 62.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 14.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 41.7,
    ("literacy_rate", "all", "Men age 15-59", "male"): 39.4,
}

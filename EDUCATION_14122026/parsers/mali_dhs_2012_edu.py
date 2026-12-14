"""Mali DHS 2012-13 (EDSM-V, CPS/SSDSPF and INSTAT with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mali/
mali_dhs_2012_final_report.pdf, INSTAT's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2012-2013 -> period 2012, reference_period "2012/13".

DHS-6 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2    attainment of the de facto household population age 6+
                   (female / male): 6 levels + NSP/ND + median years
  2.10             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE and NIVEAU SECONDAIRE.
                   The footnote prints the template "(A-B ans)"; the ages 7-12 /
                   13-18 are those the chapter text states ("Au Mali, ces âges
                   sont fixés à 7-12 ans ... et 13-18 ans").
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59); no median column
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59): secondary+, whole
                   sentence, part, cannot read, no card, blind (+ NSP/ND for men);
                   Total, %, N

Residence prints Bamako / Autres villes / "Ensemble urbain" / Rural; the urban
total is a residence row, not the national row. The household tables' national
row is printed "Ensemble3" (footnote 3: incl. persons with age missing).

NOT IN THIS ROUND: early learning, out-of-school, completion, learning outcomes
(not tabulated); 16.5 child labour and school attendance (no schema topic).
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    ATT_CATS, MEN_SUBS, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import BLIND, NO_CARD, attain, literacy7

SURVEY = "Mali DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012/13"
_PRI, _SEC = pri("7-12"), sec("13-18")
_HH = "Niveau d’instruction de la population des ménages : "

SPECS = [
    attain("2.9.1", _HH + "Femme", "female", "De facto female household population age 6 and over",
           ATT_CATS, extra=("Don't know",), tail=("total", "n", "median"), age_group="6+"),
    attain("2.9.2", _HH + "Homme", "male", "De facto male household population age 6 and over",
           ATT_CATS, extra=("Don't know",), tail=("total", "n", "median"), age_group="6+",
           ext_sections=False),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-18"),
    attain("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49", ATT_CATS),
    attain("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49", ATT_CATS),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", (NO_CARD, BLIND)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (NO_CARD, BLIND, "Missing")),
]
SUBS = [(r"^Ensemble3 ", "Ensemble "),
        (r"^1 (Le taux net de fréquentation|C’est-à-dire les)", r"Note : 1 \1")] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("mali_dhs_2012", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"mali_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mali/mali_dhs_2012_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 50.7,
    ("gross_attendance_ratio", "primary", _PRI): 68.0,
    ("net_attendance_ratio", "secondary", _SEC): 30.7,
    ("gross_attendance_ratio", "secondary", _SEC): 44.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 66.6,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 56.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 75.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 60.7,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 62.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 20.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 38.1,
    ("literacy_rate", "all", "Men age 15-59", "male"): 36.9,
}

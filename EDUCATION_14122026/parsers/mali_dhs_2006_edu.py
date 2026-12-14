"""Mali DHS 2006 (EDSM-IV, CPS/MS and DNSI with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mali/
mali_dhs_2006_final_report.pdf, INSTAT's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2006 -> period 2006.

DHS-5 layout, French, every background characteristic as printed:
  2.4.1 / 2.4.2    attainment of the de facto household population age 6+
                   (female / male): 6 levels + NSP/ND; no median column
  2.5              NAR / GAR by sex + GPIs of the DE JURE household population,
                   NIVEAU PRIMAIRE (7-12) and NIVEAU SECONDAIRE (13-18), ages as
                   the table's notes print them
  3.3.1 / 3.3.2    attainment of women 15-49 / men 15-59 (the men's sample of this
                   round), 6 levels
  3.4.1 / 3.4.2    literacy of women 15-49 / men 15-59: secondary+, whole sentence,
                   part, cannot read, no card, visual problem, ND; Total, %, N

Residence prints Bamako / Autres Villes / "Ensemble urbain" / Rural; the urban
total is a residence row, not the national row.

NOT IN THIS ROUND: median years (not printed), early learning, out-of-school,
completion, learning outcomes; 16.5 attendance by orphanhood (no schema topic
beyond the NAR already read).
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    ATT_CATS, attendance, health_pages, parse_pages)
from indicators.education.parsers._senmali_edu import BLIND, NO_CARD, attain, literacy7

SURVEY = "Mali DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"

SPECS = [
    attain("2.4.1", "Niveau d'instruction de la population des femmes", "female",
           "De facto female household population age 6 and over", ATT_CATS,
           extra=("Don't know",), age_group="6+"),
    attain("2.4.2", "Niveau d'instruction de la population des hommes", "male",
           "De facto male household population age 6 and over", ATT_CATS,
           extra=("Don't know",), age_group="6+", ext_sections=False),
    attendance("2.5", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.5", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-18"),
    attain("3.3.1", "Niveau d'instruction des femmes", "female", "Women age 15-49", ATT_CATS),
    attain("3.3.2", "Niveau d'instruction des hommes", "male", "Men age 15-59", ATT_CATS,
           age_group="15-59", ext_sections=False),
    literacy7("3.4.1", "Alphabétisation des femmes", "female", "Women age 15-49",
              (NO_CARD, BLIND, "Missing")),
    literacy7("3.4.2", "Alphabétisation des hommes", "male", "Men age 15-59",
              (NO_CARD, BLIND, "Missing"), age_group="15-59"),
]
SPECS[-1].sections = None
# this round's last header line starts "Caractéristique ..." on its own (no
# "sociodémographique"), which the engine's default header_end does not match
for _s in SPECS:
    _s.header_end = _s.header_end + r"|^caract[ée]ristique\b"
SUBS = [(r"^([12]) (Le niveau (?:primaire|secondaire) comprend|Le taux (?:net|brut) de fréquentation|Correspond aux)",
         r"Note : \1 \2")]


def parse(local_path: str):
    pages, mod = health_pages("mali_dhs_2006", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"mali_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mali/mali_dhs_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 42.8,
    ("gross_attendance_ratio", "primary", _PRI): 59.7,
    ("net_attendance_ratio", "secondary", _SEC): 19.7,
    ("gross_attendance_ratio", "secondary", _SEC): 28.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 73.4,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 63.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 78.2,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 60.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 17.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 37.2,
}

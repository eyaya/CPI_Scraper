"""Guinea DHS-MICS 2012 final report (EDS-MICS 2012; INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Guinea/
guinea_dhs_2012_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2012 -> period
2012.

DHS-6 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories + "Ne sait pas/manquant" +
                 median years completed
  2.10           NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-18) (ages from footnote 1)
  3.2.1 / 3.2.2  attainment of women / men 15-49 + median years ("a" = not
                 computed, not emitted) (+ men 15-59 extension rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (+ men 15-59): "secondary or
                 higher", then whole sentence / part / cannot read, and % literate

LITERACY'S FIFTH CATEGORY IS NOT EMITTED: the header lists "Pas de carte dans
la langue", "Aveugle/malvoyant(e)" and "Manquant", but each row prints ONE value
for them (e.g. women Total 0.2), so which category it is cannot be read from
the text. The four unambiguous categories and the printed % literate are kept.

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Sans instruction" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-6).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, MEN_SUBS, OMITTED_A, TableSpec, attendance, ecol,
                          health_pages, hh_attainment, parse_pages, pri, resp_attainment, sec)

SURVEY = "Guinea DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012"
_PRI, _SEC = pri("6-11"), sec("12-18")
_LIT4 = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
         "Cannot read at all"]


def _literacy(table, title, sex, pop):
    # sec+, whole, part, cannot, [one unlabelled residual], Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT4)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


_HH = "Niveau d'instruction de la population des ménages: "
SPECS = [
    hh_attainment("2.9.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.9.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation: Hommes", "male", "Men age 15-49"),
]
SUBS = [OMITTED_A, FOOTNOTE_A] + [(p.replace("[–-]", "-"), r) for p, r in MEN_SUBS]


def parse(local_path: str):
    pages, mod = health_pages("guinea_dhs_2012", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"guinea_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Guinea/guinea_dhs_2012_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 48.5,
    ("gross_attendance_ratio", "primary", _PRI): 77.5,
    ("net_attendance_ratio", "secondary", _SEC): 21.2,
    ("gross_attendance_ratio", "secondary", _SEC): 34.1,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 65.1,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 47.4,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 0.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 67.0,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 40.2,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 23.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 54.4,
    ("literacy_rate", "all", "Men age 15-59", "male"): 51.8,
}

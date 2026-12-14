"""Côte d'Ivoire DHS-MICS 2011-12 final report (EDS-MICS 2011-2012; INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cote_dIvoire/cote_divoire_dhs_2011_final_report.pdf), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork
2011-2012 -> period 2011, reference_period "2011/12".

DHS-6 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories + "Ne sait pas/manquant" +
                 median years completed
  2.10           NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-17) (ages from footnote 1)
  3.2.1 / 3.2.2  attainment of women / men 15-49 + median years ("a" = not
                 computed, not emitted) (+ men 15-59 extension rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (+ men 15-59): "secondary or
                 higher", whole sentence / part / cannot read, ONE combined
                 residual column printed "Pas de carte dans la langue de
                 l'enquêté/Aveugle/Malvoyant/Manquant" (kept as one category),
                 and % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Sans instruction" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-6).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, OMITTED_A, TableSpec, attendance, ecol,
                          health_pages, hh_attainment, parse_pages, pri, resp_attainment, sec)

SURVEY = "Côte d'Ivoire DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011/12"
_PRI, _SEC = pri("6-11"), sec("12-17")
_LIT4 = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
         "Cannot read at all",
         "No card with required language/blind/visually impaired/missing"]


def _literacy(table, title, sex, pop):
    # sec+, whole, part, cannot, combined residual, Total, % literate, N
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
               _SEC, "secondary", "12-17"),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation: Hommes", "male", "Men age 15-49"),
]
# men's extension rows; the "50-59" rule only matches a row with 7-9 values (the
# men's attainment / literacy rows), never the household table's 10-value "50-59"
# age row, which the shared MEN_SUBS would also turn into a men's section
MEN = [(r"^Ensemble 15-49 ", "Ensemble "),
       (r"^(50-59(?: \S+){7,9})$", r"EXTENDED MEN SAMPLE\nÂge\n\1"),
       (r"^Ensemble 15-59 ", "Ensemble ")]
SUBS = [OMITTED_A, FOOTNOTE_A] + MEN + [
    # the median's footnote "a = sans objet parce que ..." (not the "non calculé" form)
    (r"^a = sans objet", r"Note : \g<0>"),
]


def parse(local_path: str):
    pages, mod = health_pages("cote_divoire_dhs_2011", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"cote_divoire_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cote_dIvoire/cote_divoire_dhs_2011_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 68.1,
    ("gross_attendance_ratio", "primary", _PRI): 95.2,
    ("net_attendance_ratio", "secondary", _SEC): 28.8,
    ("gross_attendance_ratio", "secondary", _SEC): 47.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 51.0,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 36.2,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 53.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 34.3,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 37.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 60.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 59.3,
    ("literacy_status", "all", "Women age 15-49", "female",
     "No card with required language/blind/visually impaired/missing"): 0.4,
}

"""Burkina Faso DHS-MICS 2010 final report (EDSBF-MICS IV; INSD, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Burkina_Faso/burkina_faso_dhs_2010_final_report.pdf), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork 2010
-> period 2010.

DHS-6 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2  attainment of the de facto household population age 6+
                 (female / male): 6 categories, Total (incl. undetermined, per
                 footnote 3); this round prints no "don't know" column and no
                 median years
  2.10           NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-18) (ages from footnote 1)
  3.2.1 / 3.2.2  attainment of women / men 15-49 (6 categories, no median)
                 (+ men 15-59 extension rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (+ men 15-59): "secondary or
                 higher", whole sentence / part / cannot read, ONE combined
                 column printed "Pas de carte dans la langue de l'enquêté(e)/
                 Aveugle/malvoyant/Manquant" (kept as one category), % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucun" = No education).

NOT IN THIS ROUND: median years of schooling (not printed); participation in
organised learning, out-of-school, completion and learning outcomes (not
tabulated by DHS-6).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, TableSpec, attendance, ecol, health_pages, hh_attainment,
                          parse_pages, pri, resp_attainment, sec)

SURVEY = "Burkina Faso DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"
_PRI, _SEC = pri("6-11"), sec("12-18")
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language/blind/visually impaired/missing"]


def _literacy(table, title, sex, pop):
    # sec+, whole, part, cannot, combined residual, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


_HH = "Niveau d'instruction de la population des ménages: "
SPECS = [
    hh_attainment("2.9.1", "female", _HH + "Femme", "De facto female household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    hh_attainment("2.9.2", "male", _HH + "Homme", "De facto male household population age 6 and over",
                  ncols=8, dk=None, n=7, median=None),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", "Women age 15-49",
                    ncols=8, median=None, n=7),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", "Men age 15-49",
                    ncols=8, median=None, n=7),
    _literacy("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation: Hommes", "male", "Men age 15-49"),
]
# men's extension rows: "50-59" with 7-9 values (men's attainment / literacy rows only)
SUBS = [FOOTNOTE_A,
        (r"^Ensemble 15-49 ", "Ensemble "),
        (r"^(50-59(?: \S+){7,9})$", r"EXTENDED MEN SAMPLE\nÂge\n\1"),
        (r"^Ensemble 15-59 ", "Ensemble "),
        # 3.3.2 prints no footnote: the running text that follows it ends the table
        (r"^Les proportions de femmes et d’hommes alphabétisés varient", r"Note : \g<0>")]


def parse(local_path: str):
    pages, mod = health_pages("burkina_faso_dhs_2010", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"burkina_faso_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burkina_Faso/burkina_faso_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 44.4,
    ("gross_attendance_ratio", "primary", _PRI): 64.9,
    ("net_attendance_ratio", "secondary", _SEC): 16.2,
    ("gross_attendance_ratio", "secondary", _SEC): 23.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 69.8,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 59.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 73.9,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 59.3,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 61.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 22.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 37.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 35.5,
}

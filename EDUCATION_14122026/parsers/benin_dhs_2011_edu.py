"""Benin DHS 2011-12 final report (EDSB-IV; INSAE, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_dhs_2011_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2011-2012 ->
period 2011, reference_period "2011/12".

DHS-6 layout, French, every background characteristic as printed:
  2.10.1 / 2.10.2  attainment of the de facto household population age 6+
                   (female / male): 6 categories + "Ne sait pas/manquant" +
                   median years completed
  2.11             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18) (ages from footnote 1)
  3.2.1 / 3.2.2    attainment of women / men 15-49 + median years; the men's
                   table extends to 15-64 ("Ensemble 15-49", "50-64",
                   "Ensemble 15-64"), read as population "Men age 15-64"
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-64): "secondary or
                   higher", whole sentence / part / cannot read, ONE combined
                   column printed "Pas de carte dans la langue de l'enquêté(e)/
                   Aveugle/malvoyant(e)" (kept as one category), % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucun" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-6).
"""
from __future__ import annotations

from ._frwest_edu import (ATT_CATS, FOOTNOTE_A, OMITTED_A, TableSpec, attendance, ecol,
                          health_pages, hh_attainment, parse_pages, pri, sec)

SURVEY = "Benin DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011/12"
_PRI, _SEC = pri("6-11"), sec("12-18")
_EXT = "Men age 15-64"
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language/blind/visually impaired"]


def _resp(table, title, sex, pop):
    # 6 categories, Total, median, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


def _literacy(table, title, sex, pop):
    # sec+, whole, part, cannot, combined residual, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


_HH = "Niveau d'instruction de la population des ménages: "
SPECS = [
    hh_attainment("2.10.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.10.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    _resp("3.2.1", "Niveau d'instruction: Femmes", "female", "Women age 15-49"),
    _resp("3.2.2", "Niveau d'instruction: Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49"),
    _literacy("3.3.2", "Alphabétisation: Hommes", "male", "Men age 15-49"),
]
# men's extension rows: "50-64" with 8-9 values (men's literacy / attainment rows
# only; household-table rows carry 10)
SUBS = [OMITTED_A, FOOTNOTE_A,
        (r"^Ensemble 15-49 ", "Ensemble "),
        (r"^(50-64(?: \S+){7,9})$", r"EXTENDED MEN SAMPLE\nÂge\n\1"),
        (r"^Ensemble 15-64 ", "Ensemble ")]


def parse(local_path: str):
    pages, mod = health_pages("benin_dhs_2011", local_path)
    df = parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                     headings=mod.HEADINGS, wrapped=mod.WRAPPED)
    df.loc[(df["population"] == _EXT) & (df["breakdown"] == "total"), "age_group"] = "15-64"
    return df


PARSERS = {"benin_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_dhs_2011_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 70.2,
    ("gross_attendance_ratio", "primary", _PRI): 97.0,
    ("net_attendance_ratio", "secondary", _SEC): 44.9,
    ("gross_attendance_ratio", "secondary", _SEC): 62.8,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 51.2,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 32.5,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 59.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 32.9,
    ("attainment", "all", _EXT, "male", "No education"): 36.6,
    ("median_years_schooling", "all", _EXT, "male"): 4.3,
    ("literacy_rate", "all", "Women age 15-49", "female"): 35.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 61.4,
    ("literacy_rate", "all", _EXT, "male"): 57.7,
}

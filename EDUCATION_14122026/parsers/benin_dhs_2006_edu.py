"""Benin DHS 2006 final report (EDSB-III; INSAE, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_dhs_2006_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2006 -> period
2006.

DHS-5 layout, French, every background characteristic as printed:
  2.3.1 / 2.3.2  attainment of the de facto household population age 6+
                 (female / male; both tables carry the same printed title):
                 6 categories, Total (incl. undetermined), median years; no
                 "don't know" column
  2.4            NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-18) (ages from footnote 1)
  3.2.1 / 3.2.2  attainment of women / men 15-49 (6 categories, no median); the
                 men's table extends to 15-64 ("Hommes 50-64", "Ensemble des
                 hommes 15-64"), read as population "Men age 15-64"
  3.4.1 / 3.4.2  literacy of women / men 15-49 (+ men 15-64): "secondary or
                 higher", whole sentence / part / cannot read, no card in the
                 required language, % literate

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Sans instruction" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-5).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, TableSpec, attendance, ecol, health_pages, hh_attainment,
                          parse_pages, pri, resp_attainment, sec)

SURVEY = "Benin DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"
_PRI, _SEC = pri("6-11"), sec("12-18")
_EXT = "Men age 15-64"
_LIT = ["Secondary or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language"]


def _literacy(table, title, sex, pop):
    # 5 categories, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


_HH = "Niveau d'instruction de la population des ménages"
_men = resp_attainment("3.2.2", "Niveau d'instruction : Hommes", "male", "Men age 15-49",
                       ncols=8, median=None, n=7)
_men.sections = {"EXTENDED MEN SAMPLE": _EXT}
SPECS = [
    hh_attainment("2.3.1", "female", _HH, "De facto female household population age 6 and over",
                  ncols=9, dk=None, n=7, median=8),
    hh_attainment("2.3.2", "male", _HH, "De facto male household population age 6 and over",
                  ncols=9, dk=None, n=7, median=8),
    attendance("2.4", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.4", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d'instruction : Femmes", "female", "Women age 15-49",
                    ncols=8, median=None, n=7),
    _men,
    _literacy("3.4.1", "Alphabétisation : Femmes", "female", "Women age 15-49"),
    _literacy("3.4.2", "Alphabétisation : Hommes", "male", "Men age 15-49"),
]
SUBS = [FOOTNOTE_A,
        (r"^Ensemble 15-49 ", "Ensemble "),
        (r"^Hommes (50-64 )", r"EXTENDED MEN SAMPLE\nÂge\n\1"),
        (r"^Ensemble des hommes 15-64 ", "Ensemble "),
        # literacy footnotes the engine's "1 Word" rule misses
        (r"^\d (?:Y compris|C'est-à-dire)", r"Note : \g<0>")]


def parse(local_path: str):
    pages, mod = health_pages("benin_dhs_2006", local_path)
    df = parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                     headings=mod.HEADINGS, wrapped=mod.WRAPPED)
    df.loc[(df["population"] == _EXT) & (df["breakdown"] == "total"), "age_group"] = "15-64"
    return df


PARSERS = {"benin_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_dhs_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 64.3,
    ("gross_attendance_ratio", "primary", _PRI): 88.2,
    ("net_attendance_ratio", "secondary", _SEC): 33.9,
    ("gross_attendance_ratio", "secondary", _SEC): 46.8,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 58.3,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 37.1,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 1.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 63.7,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 33.0,
    ("attainment", "all", _EXT, "male", "No education"): 36.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 27.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 57.1,
    ("literacy_rate", "all", _EXT, "male"): 54.6,
}

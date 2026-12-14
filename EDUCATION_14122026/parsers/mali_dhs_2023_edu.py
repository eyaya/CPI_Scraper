"""Mali DHS 2023-24 final report (INSTAT, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mali/
mali_dhs_2023_final_report.pdf, INSTAT's own file), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork
2023-2024 -> period 2023, reference_period "2023/24".

DHS-8 layout, French, every background characteristic as printed:
  2.11.1 / 2.11.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.12             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (7-12) and NIVEAU
                   SECONDAIRE (13-18)
  2.13             participation in organised learning (adjusted NAR) of children
                   age 6 at the start of the school year (Mali's entry age is 7)
  3.2.1 / 3.2.2    attainment of women / men 15-49
  3.3.1 / 3.3.2    literacy of women / men 15-49
In this round BOTH the women's and the men's tables close with "Ensemble 15-49",
then "50-64" and "Ensemble 15-64" (an extended sample of women AND men to 64):
"Ensemble 15-49" is the Total; the two extension rows are read as their own
population ("Women age 15-64" / "Men age 15-64").

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed. "a" (median not computed) is not emitted. Kidal's data are flagged
by the report as not representative of the whole region; kept as printed.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated by DHS-8); Table C.15 (attendance by single year of age, appendix).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, OMITTED_A, attendance, health_pages, hh_attainment,
                          literacy, organised_learning, parse_pages, pri, resp_attainment, sec)

SURVEY = "Mali DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023/24"
_PRI, _SEC = pri("7-12"), sec("13-18")
_ECE6 = ("Children age 6 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")

_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.11.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.11.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-18"),
    organised_learning("2.13", "Taux de participation dans des activités d’apprentissage"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
SPECS[4].population, SPECS[4].age_group = _ECE6, "6"
for _s in SPECS[5:]:
    _s.sections = {"EXTENDED SAMPLE": ("Women" if _s.sex == "female" else "Men") + " age 15-64"}

SUBS = [OMITTED_A, FOOTNOTE_A,
        (r"^Ensemble 15[–-]49 ", "Ensemble "),
        (r"^(50[–-]64 [\d.]+ )", r"EXTENDED SAMPLE\nÂge\n\1"),
        (r"^Ensemble 15[–-]64 ", "Ensemble ")]


def parse(local_path: str):
    pages, mod = health_pages("mali_dhs_2023", local_path)
    df = parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                     headings=mod.HEADINGS, wrapped=mod.WRAPPED)
    ext = df["population"].str.endswith("age 15-64")
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-64"
    return df


PARSERS = {"mali_dhs_2023_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mali/mali_dhs_2023_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 58.5,
    ("gross_attendance_ratio", "primary", _PRI): 78.6,
    ("net_attendance_ratio", "secondary", _SEC): 32.4,
    ("gross_attendance_ratio", "secondary", _SEC): 45.7,
    ("early_learning_participation", "pre_primary", _ECE6): 47.2,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 53.7,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 0.6,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 54.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 37.0,
    ("median_years_schooling", "all", "Men age 15-64", "male"): 3.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 31.9,
    ("literacy_rate", "all", "Women age 15-64", "female"): 28.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 49.7,
    ("literacy_rate", "all", "Men age 15-64", "male"): 47.2,
}

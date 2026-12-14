"""Benin DHS 2017-18 final report (INSAE, now INStaD, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_dhs_2017_final_report.pdf, INSAE's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the health
module's page reader. Fieldwork 2017-2018 -> period 2017, reference_period
"2017/18".

DHS-7 layout, French, every background characteristic as printed:
  2.10.1 / 2.10.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.11             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-64 extension rows:
                   "Ensemble 15-49" is the Total, "50-64" and "Ensemble 15-64"
                   are read as population "Men age 15-64")
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-64)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed.

NOT IN THIS ROUND: participation in organised learning (no such table),
out-of-school, completion and learning outcomes (not tabulated); 18.9/18.10
support for learning / learning materials (no schema topic).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, attendance, health_pages, hh_attainment, literacy,
                          parse_pages, pri, resp_attainment, sec)

SURVEY = "Benin DHS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017/18"
_PRI, _SEC = pri("6-11"), sec("12-18")

_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.10.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.10.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
for _s in (SPECS[5], SPECS[7]):
    _s.sections = {"EXTENDED MEN SAMPLE": "Men age 15-64"}
SUBS = [FOOTNOTE_A,
        (r"^Ensemble 15-49 ", "Ensemble "),
        (r"^(50-64 [\d.]+ )", r"EXTENDED MEN SAMPLE\nGroupe d’âges\n\1"),
        (r"^Ensemble 15-64 ", "Ensemble ")]


def parse(local_path: str):
    pages, mod = health_pages("benin_dhs_2017", local_path)
    df = parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                     headings=mod.HEADINGS, wrapped=mod.WRAPPED)
    ext = df["population"] == "Men age 15-64"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-64"
    return df


PARSERS = {"benin_dhs_2017_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_dhs_2017_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 65.3,
    ("gross_attendance_ratio", "primary", _PRI): 89.4,
    ("net_attendance_ratio", "secondary", _SEC): 33.6,
    ("gross_attendance_ratio", "secondary", _SEC): 45.8,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 50.7,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 1.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 55.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 36.1,
    ("median_years_schooling", "all", "Men age 15-64", "male"): 3.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 34.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 54.2,
    ("literacy_rate", "all", "Men age 15-64", "male"): 52.5,
}

"""Senegal continuous DHS 2018 (EDS-Continue, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2018_final_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2018 -> period 2018.

DHS-7 layout, French, every background characteristic as printed:
  2.10.1 / 2.10.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.11             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE and NIVEAU SECONDAIRE.
                   The table's footnote prints the template "(A-B ans)"; the
                   school ages 6-11 / 12-18 are those the report's own
                   definition box states (p. 14: "Enfants de 6-11 ans ... 12-18 ans").
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59). DHS-7 prints five
                   categories; the fifth differs by sex in this round (women "Pas de
                   carte dans la langue", men "Aveugle/malvoyant").

`category` carries the English DHS category name; labels are as printed. "a"
(median not computed) is not emitted.

NOT IN THIS ROUND: organised learning / ECE participation (DHS-7 does not
tabulate it here; 13.4/13.5 are learning-support tables, no schema topic),
out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    ATT_CATS, FOOTNOTE_A, MEN_SUBS, OMITTED_A, TableSpec, attendance, ecol, health_pages,
    hh_attainment, parse_pages, pri, resp_attainment, sec)

SURVEY = "Senegal DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"
_PRI, _SEC = pri("6-11"), sec("12-18")

_LIT4 = ["Higher than secondary schooling", "Can read a whole sentence",
         "Can read part of a sentence", "Cannot read at all"]


def literacy7(table, title, sex, pop, fifth):
    """DHS-7 literacy: 5 categories, Total, % literate, N (8 columns)."""
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT4 + [fifth])]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.10.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.10.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49",
              "No card with required language"),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49",
              "Blind/visually impaired"),
]
SUBS = [OMITTED_A, FOOTNOTE_A,
        (r"^Total 15[–-]59 ", "Ensemble 15-59 "),       # men's 3.2.2 closes "Total 15-59"
        (r"^Note : \(fin du tableau\)$", "")] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2018", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"senegal_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 52.3,
    ("gross_attendance_ratio", "primary", _PRI): 79.3,
    ("net_attendance_ratio", "secondary", _SEC): 27.7,
    ("gross_attendance_ratio", "secondary", _SEC): 63.1,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 49.9,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 43.8,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 0.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 36.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 4.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 48.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 58.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 57.5,
}

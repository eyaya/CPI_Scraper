"""Senegal DHS-MICS 2010-11 (EDS-MICS, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2010_final_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2010-2011 -> period 2010, reference_period "2010/11".

DHS-6 layout, French, 14 administrative regions:
  2.10             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU MOYEN
                   SECONDAIRE (12-16), ages as the table's notes print them. The
                   secondary level here is the "moyen secondaire" (lower secondary)
                   cycle, so it is filed as level lower_secondary.
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows) + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59): six categories
                   (no card AND blind)
  18.6             % of children age 3-5 who attended an educational learning
                   programme + by type of establishment (kept in French)

WITHHELD (defect in the PDF itself): in Table 3.3.1 (women's literacy) the nine
region rows Dakar ... Fatick print the distribution cells of the AGE rows above
them (Dakar = the 15-24 row, Ziguinchor = 15-19, ...) and "100" in the blind
column; their printed literacy rates contradict their own cells (Dakar 59.6 vs
48.8). Those nine rows are not emitted; Kolda ... Sédhiou and every other cut
are internally consistent and kept.

NOT IN THIS ROUND: 18.3 (restates 2.10's NARs with an orphanhood cut -- the
same quantities, so not read twice); 18.4 never-attended by age (printed in a
column interleaved with running text); household attainment (not tabulated);
organised learning at age 5, out-of-school, completion.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    MEN_SUBS, OMITTED_A, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import (
    BLIND, NO_CARD, ece_types, literacy7, resp_att)

SURVEY = "Senegal DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"
_PRI = pri("6-11")
_SEC = "De facto household population of lower secondary school age (12-16 years)"
_ECE35 = "Children age 3-5"
_TYPES = ["École maternelle", "Jardin d'enfants", "Daara, Coran, Arabe", "Case de Tout Petits", "Autre"]

SPECS = [
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE",
               "NIVEAU MOYEN SECONDAIRE", _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU MOYEN SECONDAIRE",
               "NIVEAU PRIMAIRE", _SEC, "lower_secondary", "12-16"),
    resp_att("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_att("3.2.2", "Niveau d’instruction: Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation: Femmes", "female", "Women age 15-49", (NO_CARD, BLIND)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (NO_CARD, BLIND)),
    ece_types("18.6", "Programme d'apprentissage ou d'éveil", _TYPES, _ECE35),
]
_CORRUPT = r"^(?:Dakar|Ziguinchor|Diourbel|Saint-Louis|Tambacounda|Kaolack|Thiès|Louga|Fatick) (?:[\d.]+ ){5}100 100\.0 [\d.]+ \d+$"
SUBS = [OMITTED_A,
        (r"(?<=\s)a-(?=\s+\d+$)", "na"),                 # men's 50-59 median "a-"
        (_CORRUPT, ""),
        (r"^économique$", ""),                      # wrapped tail of "Quintile(s) de bien-être"
        # the reader's end marker also sits BETWEEN 2.10's two level blocks, so it
        # is dropped and the unprefixed footnotes below each table end it instead
        (r"^Note : \(fin du tableau\)$", ""),
        (r"^(A achevé avec succès|Le taux net de fréquentation scolaire \(TNF\)|C[’']est-à-dire les (?:femmes|hommes)|Le tableau n'est basé)",
         r"Note : \1")] + MEN_SUBS
HEADINGS = {"orphelin (père et/ou mère décédé)": "orphanhood",
            "quintile de bien-être économique": "wealth_quintile",
            "quintile de bien-être": "wealth_quintile",
            "quintiles de bien-être": "wealth_quintile",
            "quintile de bien- être économique": "wealth_quintile"}   # "bien-" / "être ..." re-joined
WRAPPED = {"orphelin (père et/ou", "quintile de bien-"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2010", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 54.2,
    ("gross_attendance_ratio", "primary", _PRI): 76.5,
    ("net_attendance_ratio", "lower_secondary", _SEC): 28.4,
    ("gross_attendance_ratio", "lower_secondary", _SEC): 60.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 57.9,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 36.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 4.0,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 37.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 60.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 58.7,
    ("early_learning_participation", "pre_primary", _ECE35): 21.6,
}

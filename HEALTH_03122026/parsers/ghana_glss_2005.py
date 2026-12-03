"""Ghana GLSS 5 (2005/06) report (GSS) -> tidy health rows.

Official name: "Ghana Living Standards Survey, Report of the Fifth Round (GLSS
5)", September 2008. Implemented by the Ghana Statistical Service (GSS).
Fieldwork 4 September 2005 - 3 September 2006, so period = 2005,
reference_period = "2005/06", survey_type household_survey.
Source: GSS's own file, statsghana.gov.gh/gssmain/fileUpload/Living
conditions/glss5_report.pdf, via its Wayback `id_` capture of 2022-06-20 (see
sources/ghana_glss_2005.yaml).

GLSS tables are CROSS-TABULATIONS (rows = age groups, columns = locality x
sex, printed in two blocks with "(Cont'd)"), read with hhs_report.parse_grid:
every printed cell is one row - locality cells carry breakdown residence
(Accra (GAMA), Other Urban, Rural Coastal, Rural Forest, Rural Savannah;
locality "other") with the row's age group in `age_group`; the "Ghana"
columns give the national figure by age (breakdown age) and sex.

Tables (Chapter 3, Health):
* 3.1   % of persons who suffered an illness or injury in the two weeks
        preceding the interview, by age group x locality x sex
        -> illness_reported.
* 3.3   % of persons who reported ill (or injured) in the two weeks and
        consulted a health practitioner, same layout -> illness_consulted.
* 3.12  % of women 15-49 (or their partners) using any contraceptive method,
        by age group x locality -> contraceptive_prevalence_any (ALL women,
        not currently married women: its own population).
* 3.21  health insurance status by region and locality: the "Yes, covered"
        TOTAL column -> health_insurance_coverage, population "Persons covered
        by a health insurance scheme". (The scheme was just starting: 8.1
        percent. "Yes, registered" = registered but not yet covered, and the
        Male / Female columns are shares of the WHOLE population (male +
        female = total), not rates by sex: neither is emitted.)

NOT IN THIS ROUND: disability; catastrophic health spending; modern-method
CPR (Tables 3.13 / 3.14 print the methods but no "modern" total row).
Other health measures with no topic: illness that stopped usual activity
(3.2), type of practitioner / facility consulted (3.4-3.6), consultation and
medicine costs (3.7), financier of medical expenses (3.8), pregnancy status
(3.9-3.10), women pregnant in the last 12 months who received prenatal care
(3.11, no provider), children 0-5 never vaccinated (3.16), vaccination /
child-welfare payments (3.17), age at weaning (3.18), HIV knowledge (3.19,
3.20), reasons for not registering with health insurance (3.22).
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Ghana GLSS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005/06"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
CONSULT = "Persons reporting illness or injury in the 2 weeks preceding the survey"
CPR = "Women age 15-49 (or their partners)"
NHIS = "Persons covered by a health insurance scheme"
AGES = ("0 - 5", "6 - 19", "20 - 49", "50+", "Total")


def _loc_sex(places):
    """Male / Female / All columns for each place in turn (None = Ghana)."""
    cols, i = [], 0
    for p in places:
        for sex in ("male", "female", "total"):
            cols.append(GCol(i, sex=sex, place=p))
            i += 1
    return cols


_B1 = _loc_sex(["Accra (GAMA)", "Other Urban", "Rural Coastal"])
_B2 = _loc_sex(["Rural Forest", "Rural Savannah", None])

SPECS = [
    GridSpec("3.1", "Persons suffering from an illness or injury", 9, [_B1, _B2],
             topic="illness_reported", population=ILL, expect=AGES),
    GridSpec("3.3", "Proportion of persons who reported ill and consulted", 9, [_B1, _B2],
             topic="illness_consulted", population=CONSULT, expect=AGES),
    GridSpec("3.12", "Women aged 15 - 49 years (or their partners) who are using any", 6,
             [[GCol(0, place="Accra (GAMA)"), GCol(1, place="Other Urban"), GCol(2, place="Rural Coastal"),
               GCol(3, place="Rural Forest"), GCol(4, place="Rural Savannah"), GCol(5)]],
             topic="contraceptive_prevalence_any", population=CPR, sex="female",
             total_labels=("All age groups",), expect=("All age groups",), pages=1),
    # Yes registered M F T, Yes covered M F T, No M F T
    GridSpec("3.21", "Coverage rate of health insurance", 9, [[GCol(5)]],
             topic="health_insurance_coverage", population=NHIS, rows="place",
             row_slugs={"Urban": "residence", "Accra (GAMA)": "residence", "Other Urban": "residence",
                        "Rural": "residence", "Rural Coastal": "residence", "Rural Forest": "residence",
                        "Rural Savannah": "residence"},
             row_default="region", total_labels=("Ghana",), pages=1,
             expect=("Ghana", "Western", "Upper West", "Urban", "Rural Savannah")),
]

SOURCE_FILE = ("Ghana", "ghana_glss_2005_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 20.8,
    ("illness_consulted", CONSULT): 59.9,
    ("contraceptive_prevalence_any", CPR): 24.2,
    ("health_insurance_coverage", NHIS): 8.1,
}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = [r for spec in SPECS for r in parse_grid(pages, spec)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"ghana_glss_2005": parse}

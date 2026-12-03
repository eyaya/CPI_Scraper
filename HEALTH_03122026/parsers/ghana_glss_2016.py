"""Ghana GLSS 7 (2016/17) main report (GSS) -> tidy health rows.

Official name: "Ghana Living Standards Survey Round 7 (GLSS 7), Main Report",
June 2019. Implemented by the Ghana Statistical Service (GSS). Fieldwork
October 2016 - October 2017, so period = 2016, reference_period = "2016/17",
survey_type household_survey.
Source: GSS's own file, statsghana.gov.gh/gssmain/fileUpload/pressrelease/
GLSS7 MAIN REPORT_FINAL.pdf, via its Wayback `id_` capture of 2022-11-03 (see
sources/ghana_glss_2016.yaml; an earlier 2020-09-27 capture is truncated).

Read with hhs_report.parse_grid. GLSS 7 prints its illness tables with rows =
locality and columns = age group x sex. ONLY THE "Ghana" ROW IS A RATE: the
locality rows (Accra 0.9, Other Urban 6.5, ..., Rural 11.4) are each
locality's CONTRIBUTION to the national percentage (they add up to the Ghana
row), not the share of the locality's own population, so they are not
emitted. (The report's text gives 15.0 percent ill; the table prints 14.7 -
the printed table figure is emitted.)

Tables (Chapter 4, Health):
* 4.1   % of persons who suffered an illness or injury in the two weeks
        preceding the interview, Ghana row, by age group (0-5, 6-19, 20-49,
        50+) x sex -> illness_reported.
* 4.3   % of persons who reported ill and consulted a health practitioner
        (same layout; one age heading is printed "19-Jun" for 6-19 in the PDF)
        -> illness_consulted (45.3, as in the text).
* 4.15  contraceptive use among women 15-49 (or their partners) by region:
        "Modern method" row -> contraceptive_prevalence_modern (10 regions).
* 4.20  health insurance by region and locality: four columns which the
        text (section 4.12) identifies as any health insurance registered /
        covered (77.7 / 51.7) and NHIS registered / covered (77.0 / 44.9) ->
        health_insurance_coverage, four populations kept apart.

NOT EMITTED: Table 4.14 ("currently married women ... by age group and
contraceptive method") prints exactly the same national figures as Table 4.15
(all women: modern 18.1, no method 74.8), so one of the two population labels
is wrong; only 4.15 is emitted (its national 18.1 matches all-women levels).
NOT IN THIS ROUND: disability, catastrophic health spending.
Other health measures with no topic: illness that stopped usual activity
(4.2), reasons for consulting (4.4), sector / type of facility (4.5, 4.6),
financier of medical expenses (4.7), average health expenditure in the two
weeks (4.8, GH cedis), travel and waiting time to / at the facility (4.9,
4.10, minutes), pregnancy and antenatal attendance (4.11-4.13), amount paid
for contraceptives (4.16), children 0-5 not vaccinated (4.17), vaccination
payments (4.18), HIV mother-to-child transmission awareness (4.19).
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Ghana GLSS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016/17"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
CONSULT = "Persons reporting illness or injury in the 2 weeks preceding the survey"
CPR = "Women age 15-49 (or their partners)"
REG_ANY = "Persons registered with a health insurance scheme"
COV_ANY = "Persons covered by a health insurance scheme"
REG_NHIS = "Persons registered with the National Health Insurance Scheme"
COV_NHIS = "Persons covered by the National Health Insurance Scheme"
REGIONS = ["Western", "Central", "Greater Accra", "Volta", "Eastern", "Ashanti", "Brong Ahafo",
           "Northern", "Upper East", "Upper West"]
LOCS = ["Urban", "Rural", "Accra", "Other Urban", "Rural Coastal", "Rural Forest", "Rural Savannah"]


def _age_sex():
    cols, i = [], 0
    for age in ("0-5", "6-19", "20-49", "50+", None):
        for sex in ("male", "female", "total"):
            cols.append(GCol(i, sex=sex, age=age))
            i += 1
    return cols


_GHANA_ROW = dict(rows="place", total_labels=("Ghana",), keep=("Ghana",), expect=("Ghana",), pages=1)

SPECS = [
    GridSpec("4.1", "Persons who suffered from an illness or injury two weeks preceding the interview by age",
             15, [_age_sex()], topic="illness_reported", population=ILL, **_GHANA_ROW),
    GridSpec("4.3", "Persons who reported ill and consulted", 15, [_age_sex()],
             topic="illness_consulted", population=CONSULT, **_GHANA_ROW),
    GridSpec("4.15", "Contraceptive usage among women 15 to 49 years", 11,
             [[GCol(0)] + [GCol(i + 1, place=r, slug="region") for i, r in enumerate(REGIONS)]],
             topic="contraceptive_prevalence_modern", population=CPR, sex="female", rows="place",
             total_labels=("Modern method",), keep=("Modern method",), expect=("Modern method",), pages=1),
    GridSpec("4.20", "Health insurance coverage by region", 4,
             [[GCol(0, population=REG_ANY), GCol(1, population=COV_ANY),
               GCol(2, population=REG_NHIS), GCol(3, population=COV_NHIS)]],
             topic="health_insurance_coverage", rows="place",
             row_slugs={p: "residence" for p in LOCS}, row_default="region",
             total_labels=("Ghana",), pages=1, expect=tuple(["Ghana"] + REGIONS + LOCS)),
]

SOURCE_FILE = ("Ghana", "ghana_glss_2016_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 14.7,
    ("illness_consulted", CONSULT): 45.3,
    ("contraceptive_prevalence_modern", CPR): 18.1,
    ("health_insurance_coverage", REG_ANY): 77.7,
    ("health_insurance_coverage", COV_ANY): 51.7,
    ("health_insurance_coverage", REG_NHIS): 77.0,
    ("health_insurance_coverage", COV_NHIS): 44.9,
}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = [r for spec in SPECS for r in parse_grid(pages, spec)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"ghana_glss_2016": parse}

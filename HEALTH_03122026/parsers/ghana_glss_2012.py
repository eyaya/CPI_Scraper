"""Ghana GLSS 6 (2012/13) main report (GSS) -> tidy health rows.

Official name: "Ghana Living Standards Survey Round 6 (GLSS 6), Main Report",
August 2014. Implemented by the Ghana Statistical Service (GSS). Fieldwork
18 October 2012 - 17 October 2013, so period = 2012, reference_period =
"2012/13", survey_type household_survey.
Source: GSS's own file, statsghana.gov.gh/gssmain/fileUpload/Living
conditions/GLSS6_Main Report.pdf, via its Wayback `id_` capture of 2019-07-11
(see sources/ghana_glss_2012.yaml).

Cross-tabulations read with hhs_report.parse_grid (see ghana_glss_2005 for
the layout): locality cells -> breakdown residence (Accra (GAMA), Other
Urban, Rural Coastal, Rural Forest, Rural Savannah) with the row's age group
in `age_group`; the "Ghana" columns -> national figure by age and sex.

Tables (Chapter 4, Health):
* 4.1    % of persons suffering an illness or injury during the two weeks
         preceding the interview, age group x locality x sex -> illness_reported.
* 4.3    % of persons who reported ill and consulted a health practitioner,
         same layout -> illness_consulted.
* 4.12a  % of women 15-49 using any contraceptive method, age x locality
         -> contraceptive_prevalence_any, population all women.
* 4.12b  the same for currently married women 15-49 (or their partners).
* 4.13   contraceptive method by age group: the "Modern method" row
         -> contraceptive_prevalence_modern (all women 15-49, by age).
* 4.14   contraceptive method by locality: the "Modern method" row (same
         population; its national figure, 16.0, is also printed in 4.13 and is
         kept once).
* 4.21   "Registered or covered under a scheme", TOTAL column, by region and
         locality -> health_insurance_coverage, population "Persons registered
         or covered under a health insurance scheme". (The Male / Female
         columns are shares of the whole population - male + female = total -
         and are not emitted.)

NOT IN THIS ROUND: disability, catastrophic health spending.
Other health measures with no topic: illness that stopped usual activity
(4.2), practitioner / facility consulted (4.4-4.6), average consultation fees
and medicine payments (4.7, GH cedis), financier of medical bills (4.8),
pregnancy (4.9-4.11), amount paid for contraceptives (4.15a/b), children 0-5
not vaccinated (4.16), vaccination / child-welfare payments (4.17), age at
weaning (4.18), HIV knowledge (4.19, 4.20), reasons for not registering with
health insurance (4.22), scheme type (4.23).
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Ghana GLSS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012/13"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
CONSULT = "Persons reporting illness or injury in the 2 weeks preceding the survey"
CPR = "Women age 15-49 (or their partners)"
CPR_MAR = "Currently married women age 15-49 (or their partners)"
NHIS = "Persons registered or covered under a health insurance scheme"
AGES = ("0 - 5", "20 - 49", "50+", "Total")
LOCS = ["Accra (GAMA)", "Other Urban", "Rural Coastal", "Rural Forest", "Rural Savannah"]


def _loc_sex(places):
    cols, i = [], 0
    for p in places:
        for sex in ("male", "female", "total"):
            cols.append(GCol(i, sex=sex, place=p))
            i += 1
    return cols


_B1 = _loc_sex([None, "Accra (GAMA)", "Other Urban"])
_B2 = _loc_sex(["Rural Coastal", "Rural Forest", "Rural Savannah"])
_LOC6 = [GCol(i, place=p) for i, p in enumerate(LOCS)] + [GCol(5)]
_AGE8 = [GCol(i, age=a) for i, a in enumerate(
    ["15 - 19", "20 - 24", "25 - 29", "30 - 34", "35 - 39", "40 - 44", "45 - 49"])] + [GCol(7)]
_MODERN = dict(rows="place", total_labels=("Modern method",), keep=("Modern method",),
               expect=("Modern method",), pages=1, sex="female",
               topic="contraceptive_prevalence_modern", population=CPR)

SPECS = [
    GridSpec("4.1", "Percentage of persons suffering from an illness", 9, [_B1, _B2],
             topic="illness_reported", population=ILL, expect=AGES),
    GridSpec("4.3", "Percentage of persons who reported ill and consulted", 9, [_B1, _B2],
             topic="illness_consulted", population=CONSULT, expect=AGES),
    GridSpec("4.12a", "Percent distribution of women 15-49 years who are using any", 6, [_LOC6],
             topic="contraceptive_prevalence_any", population=CPR, sex="female", pages=1,
             expect=("15-19", "Total")),
    GridSpec("4.12b", "Percent distribution of currently married women", 6, [_LOC6],
             topic="contraceptive_prevalence_any", population=CPR_MAR, sex="female", pages=1,
             expect=("15-19", "Total")),
    GridSpec("4.13", "Women aged 15-49 years (or their partners) by age group", 8, [_AGE8], **_MODERN),
    GridSpec("4.14", "Percentage distribution of women aged 15-49 years", 6, [_LOC6], **_MODERN),
    # Registered/covered Total, Male, Female; Not registered Total, Male, Female
    GridSpec("4.21", "Coverage rate of health insurance", 6, [[GCol(0)]],
             topic="health_insurance_coverage", population=NHIS, rows="place",
             row_slugs={p: "residence" for p in ["Urban", "Rural"] + LOCS},
             row_default="region", total_labels=("Ghana",), pages=1,
             expect=("Ghana", "Western", "Upper West", "Urban", "Rural Savannah")),
]

SOURCE_FILE = ("Ghana", "ghana_glss_2012_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 14.3,
    ("illness_consulted", CONSULT): 66.2,
    ("contraceptive_prevalence_any", CPR): 21.9,
    ("contraceptive_prevalence_any", CPR_MAR): 29.5,
    ("contraceptive_prevalence_modern", CPR): 16.0,
    ("health_insurance_coverage", NHIS): 67.6,
}


def parse(local_path: str):
    pages = read_pages(local_path)
    seen, recs = {}, []
    for spec in SPECS:
        for r in parse_grid(pages, spec):
            k = (r["topic"], r["population"], r["sex"], r["age_group"], r["breakdown"], r["breakdown_value"])
            if k in seen:      # the national modern-method figure is printed in 4.13 and 4.14
                if r["breakdown"] != "total" or seen[k] != r["value"]:
                    raise ValueError(f"conflicting rows {k}: {seen[k]} vs {r['value']}")
                continue
            seen[k] = r["value"]
            recs.append(r)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"ghana_glss_2012": parse}

"""Kenya MIS 2020 final report (MOH DNMP, KNBS, with ICF) -> tidy health rows.

Official name: "Kenya Malaria Indicator Survey 2020" (2020 KMIS), implemented by
the Ministry of Health Division of National Malaria Programme (DNMP) and the
Kenya National Bureau of Statistics (KNBS); ICF (The DHS Program) technical
assistance. SOURCE IS THE DHS PROGRAM (ICF) COPY, MIS36 - a fallback: KNBS's
site (WordPress media library searched Nov 2026) and the Internet Archive's
index of PDFs on www.knbs.or.ke hold no copy of the 2020 KMIS report. See
sources/kenya_mis_2020.yaml. Fieldwork November - December 2020 -> period
2020, reference_period "2020". survey_type "mis".

Breakdowns as printed: residence, malaria endemicity zone (5 epidemiological
zones: highland epidemic prone, lake endemic, coast endemic, seasonal, low
risk -> `malaria_endemicity`), education, wealth quintile, age, sex, ... The
KMIS prints no province or county rows, so no `region` breakdown.

In-scope topics: ITN household ownership (Table 3.1), children under an ITN
(3.6), ANC from a skilled provider (3.10) and ANC 8+ visits (3.11), both for
the most recent live birth in the 2 years before the survey.

NOT IN THIS ROUND: ANC 4+ (Table 3.11 prints "4-7" and "8+" separately;
never summed); anaemia (Table 4.7 prints the severe / moderate / mild / no
anaemia distribution for children 6 months - 14 years, no "any anaemia"
column; never derived); no delivery, immunisation, nutrition, mortality or HIV
module in this MIS.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya MIS 2020"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2020"
PERIOD = "2020"

HEADINGS = {
    "malaria endemicity": "malaria_endemicity",
    "age at birth": "mother_age",
    "age in months": "age",
    "age (in months)": "age",
    "mother's age at birth": "mother_age",
}
WRAPPED = {"primary", "secondary", "highland epidemic"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"

SPECS = [
    # % >=1 any, % >=1 ITN, avg any, avg ITN, N hh | per 2 persons: any, ITN, N hh
    TableSpec("3.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population=_HH),
    # % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("3.6", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population=_CH, age_group="0-59 months"),
    # Doctor/nurse/midwife/health personnel, CHW, TBA, No ANC, Total, % skilled, N women
    TableSpec("3.10", "Antenatal care", 7, [Col(5, "anc_skilled_provider", 6)],
              population=_W2, sex="female", age_group="15-49"),
    # visits: None, 1, 2, 3, 4-7, 8+, DK, Total | first visit: none, <4, 4-6, 7+, DK, Total |
    # N women | median | N with ANC
    TableSpec("3.11", "Number of antenatal care visits", 17, [Col(5, "anc_8plus_visits", 14)],
              population=_W2, sex="female", age_group="15-49"),
]


def _clean(pages):
    out = []
    for p in pages:
        new = []
        for s in p:
            s = s.strip()
            if not s or re.fullmatch(r"[–—�\- ]+", s):
                continue
            if s.startswith("Total includes "):
                s = "Note: " + s
            new.append(s)
        out.append(new)
    return out


def parse(local_path: str):
    pages = _clean(read_pdf_lines(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"kenya_mis_2020": parse}
SOURCE_FILE = ("Kenya", "kenya_mis_2020_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 49.0,
    ("itn_use_children", _CH): 42.0,
    ("anc_skilled_provider", _W2): 92.8,
    ("anc_8plus_visits", _W2): 3.6,
}

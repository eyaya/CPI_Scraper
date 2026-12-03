"""Kenya MIS 2015 final report (NMCP / MOH, KNBS, with ICF) -> tidy health rows.

Official name: "Kenya Malaria Indicator Survey 2015" (2015 KMIS), implemented by
the National Malaria Control Programme (NMCP) of the Ministry of Health and the
Kenya National Bureau of Statistics (KNBS); ICF (The DHS Program) technical
assistance. Source: KNBS's own file (knbs.or.ke/wp-content/uploads/2023/09/
2015-Kenya-Malaria-Indicator-Survey-Report.pdf; see sources/kenya_mis_2015.yaml).
Fieldwork July - August 2015 -> period 2015, reference_period "2015".
survey_type "mis".

Breakdowns as printed: residence, malaria endemicity zone (5 epidemiological
zones: highland epidemic, lake endemic, coast endemic, semi-arid seasonal, low
risk -> `malaria_endemicity`), education, wealth quintile, age, sex, ... The
KMIS prints no province or county rows, so no `region` breakdown.

In-scope topics: ITN household ownership (Table 3.1), children under an ITN
(3.6) - the report's nets are long-lasting insecticidal nets (LLINs), the only
ITNs distributed, as in ghana_mis_2016 - and ANC from a skilled provider for
the most recent birth in the 2 years before the survey (4.1).

NOT IN THIS ROUND: anaemia (Table 6.4 prints the severe / moderate / mild / no
anaemia distribution for children 6 months - 14 years, no "any anaemia"
column; never derived); no delivery, immunisation, nutrition, mortality or HIV
module in this MIS.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya MIS 2015"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2015"
PERIOD = "2015"

HEADINGS = {
    "malaria endemicity": "malaria_endemicity",
    "age (in months)": "age",
    "mother's age at birth": "mother_age",
}
WRAPPED = {"primary", "secondary"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"

SPECS = [
    # % >=1 any, % >1 any, % >=1 LLIN, % >1 LLIN, avg any, avg LLIN, N hh | per 2 persons:
    # any, LLIN, N hh
    TableSpec("3.1", "Household possession of mosquito nets", 10,
              [Col(2, "itn_household_ownership", 6)], population=_HH),
    # % any net, % LLIN, N | in hh with LLIN: % LLIN, N | in hh with 1 LLIN/2: % LLIN, N
    TableSpec("3.6", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 2)],
              population=_CH, age_group="0-59 months"),
    # Doctor, Nurse/midwife, CHW, TBA, Other, No ANC, Total, % skilled, N women
    TableSpec("4.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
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


PARSERS = {"kenya_mis_2015": parse}
SOURCE_FILE = ("Kenya", "kenya_mis_2015_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 62.5,
    ("itn_use_children", _CH): 56.1,
    ("anc_skilled_provider", _W2): 93.7,
}

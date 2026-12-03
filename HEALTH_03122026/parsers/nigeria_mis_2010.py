"""Nigeria MIS 2010 final report (NPC and NMCP, with ICF International) -> tidy health rows.

Official name: "Nigeria Malaria Indicator Survey 2010" (2010 NMIS). Implemented
by the National Population Commission (NPC) and the National Malaria Control
Programme (NMCP) of the Federal Ministry of Health; ICF International provided
technical assistance through MEASURE DHS. The National Bureau of Statistics is
not named as a partner. Fieldwork October - December 2010, so period = 2010,
reference_period = "2010".

SOURCE: the DHS Program (ICF) copy, MIS8 -- FALLBACK. NPC's own path
population.gov.ng/images/2010 Nigeria MIS Final Report.pdf is in the Wayback
Machine only as a 404 page; NPC's NMIS dataset page linked the DHS Program
file (see sources/nigeria_mis_2010.yaml).

GEOGRAPHY: six geopolitical zones under "Zone" -> breakdown `zone` (no state
estimates in this round). "Areas for LLIN malaria campaigns" is kept as its
own breakdown.

Topics: ITN household ownership (5.1), children under 5 sleeping under an ITN
(5.6), anaemia in children 6-59 months, Hb < 11.0 g/dl (6.2). Other health
topics are not collected by an MIS.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

from .dhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Nigeria MIS 2010"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {"zone": "zone", "areas for llin malaria campaigns": "llin_campaign_area",
            "mother's interview status": "mother_interview_status", "age (in months)": "age"}

_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_ANC = "Children age 6-59 months tested for anaemia"

SPECS = [
    # Any net: % >=1, % >1, avg | ITN: % >=1, % >1, avg | LLIN: % >=1, % >1, avg | N households
    TableSpec("5.1", "Household possession of mosquito nets", 10,
              [Col(3, "itn_household_ownership", 9)], population=_HH),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("5.6", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population=_ITN_CH, age_group="0-59 months"),
    # Mild, Moderate, Severe, Any (< 11.0 g/dl), N children
    TableSpec("6.2", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
]


def parse(local_path: str):
    return to_frame(parse_report(local_path, SPECS, headings=HEADINGS),
                    SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"nigeria_mis_2010": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_mis_2010_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 41.5,
    ("itn_use_children", _ITN_CH): 28.9,
    ("anaemia_children", _ANC): 71.6,
}

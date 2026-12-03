"""Nigeria MIS 2015 final report (NMEP, NPopC and NBS, with ICF) -> tidy health rows.

Official name: "Nigeria Malaria Indicator Survey 2015" (2015 NMIS). Implemented
by the National Malaria Elimination Programme (NMEP), the National Population
Commission (NPopC) and the National Bureau of Statistics (NBS); ICF
International provided technical assistance through The DHS Program.
Fieldwork October - November 2015, so period = 2015, reference_period = "2015".

SOURCE: the DHS Program (ICF) copy, MIS20 -- FALLBACK. No copy on an NPC or NBS
domain was found (NPC's NMIS dataset page linked the DHS Program file; see
sources/nigeria_mis_2015.yaml).

GEOGRAPHY: the ".1 National" tables print the six zones under "Zone" ->
breakdown `zone`; the ".2 States" tables print the 36 states + FCT-Abuja under
their zone sub-headings -> breakdown `region`, breakdown_label "State" (their
Total row repeats the national total and is dropped). Children's net use
(Table 5.8) is by zone only. Estimates for the North East exclude rural Borno.

Topics: ITN household ownership (5.1.1/5.1.2), children under 5 sleeping under
an ITN (5.8), anaemia in children 6-59 months, Hb < 11.0 g/dl (6.2.1/6.2.2).

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

from .dhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Nigeria MIS 2015"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2015"
PERIOD = "2015"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", **{z: "region" for z in _ZONES}, "age (in months)": "age"}

_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_ANC = "Children age 6-59 months tested for anaemia"
_STATE = r"^State\b(?!,)"

# % any net, ITN, LLIN | avg any, ITN, LLIN | N hh | % 1 net/2 persons any, ITN, LLIN | N hh
_NET = dict(ncols=11, cols=[Col(1, "itn_household_ownership", 6)], population=_HH)
# Mild, Moderate, Severe, Any (< 11.0 g/dl), N children
_AN = dict(ncols=5, cols=[Col(3, "anaemia_children", 4)], population=_ANC, age_group="6-59 months")

SPECS = [
    TableSpec("5.1.1", "Household possession of mosquito nets: National", **_NET),
    TableSpec("5.1.2", "Household possession of mosquito nets: States", header_end=_STATE, **_NET),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("5.8", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population=_ITN_CH, age_group="0-59 months"),
    TableSpec("6.2.1", "Prevalence of anaemia in children: National", **_AN),
    TableSpec("6.2.2", "Prevalence of anaemia in children: States", header_end=_STATE, **_AN),
]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        state_table = r["table_ref"] in ("Table 5.1.2", "Table 6.2.2")
        if state_table and r["breakdown"] == "total":
            continue                       # repeats the national total
        if r["breakdown"] == "region":
            r["breakdown_label"] = "State"
        out.append(r)
    return out


def parse(local_path: str):
    return to_frame(_tidy(parse_report(local_path, SPECS, headings=HEADINGS)),
                    SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"nigeria_mis_2015": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_mis_2015_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 68.8,
    ("itn_use_children", _ITN_CH): 43.6,
    ("anaemia_children", _ANC): 68.4,
}

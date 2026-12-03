"""Nigeria MIS 2021 final report (NMEP and NPC, with ICF) -> tidy health rows.

Official name: "Nigeria Malaria Indicator Survey 2021" (2021 NMIS). Implemented
by the National Malaria Elimination Programme (NMEP) of the Federal Ministry of
Health in collaboration with the National Population Commission (NPC); ICF
provided technical assistance through The DHS Program. The National Bureau of
Statistics is not named as a partner. Fieldwork 12 October - 4 December 2021,
so period = 2021, reference_period = "2021".

SOURCE: the DHS Program (ICF) copy, MIS41 -- FALLBACK. No copy on an NPC domain
was found (see sources/nigeria_mis_2021.yaml).

GEOGRAPHY: the ".1 National" tables print the six zones under "Zone" ->
breakdown `zone`; the ".2 States" tables print the 36 states + FCT-Abuja under
their zone sub-headings -> breakdown `region`, breakdown_label "State" (their
Total row repeats the national total and is dropped).

Topics: ITN household ownership (3.1.1/3.1.2) and children under 5 sleeping
under an ITN (3.6.1/3.6.2). NOT IN THIS ROUND: anaemia prevalence (Tables
4.7.1/4.7.2 print only haemoglobin < 8.0 g/dl, i.e. severe anaemia).

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

from .dhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Nigeria MIS 2021"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2021"
PERIOD = "2021"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", **{z: "region" for z in _ZONES}, "age (in months)": "age"}

_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_STATE = r"^State\b(?!,)"

# % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
_NET = dict(ncols=8, cols=[Col(1, "itn_household_ownership", 4)], population=_HH)
# % any net, % ITN, N children | in hh with ITN: % ITN, N
_USE = dict(ncols=5, cols=[Col(1, "itn_use_children", 2)], population=_ITN_CH,
            age_group="0-59 months")

SPECS = [
    TableSpec("3.1.1", "Household possession of mosquito nets: National", **_NET),
    TableSpec("3.1.2", "Household possession of mosquito nets: States", header_end=_STATE, **_NET),
    TableSpec("3.6.1", "Use of mosquito nets by children: National", **_USE),
    TableSpec("3.6.2", "Use of mosquito nets by children: States", header_end=_STATE, **_USE),
]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        if r["table_ref"] in ("Table 3.1.2", "Table 3.6.2") and r["breakdown"] == "total":
            continue                       # repeats the national total
        if r["breakdown"] == "region":
            r["breakdown_label"] = "State"
        out.append(r)
    return out


def parse(local_path: str):
    return to_frame(_tidy(parse_report(local_path, SPECS, headings=HEADINGS)),
                    SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"nigeria_mis_2021": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_mis_2021_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 56.0,
    ("itn_use_children", _ITN_CH): 41.2,
}

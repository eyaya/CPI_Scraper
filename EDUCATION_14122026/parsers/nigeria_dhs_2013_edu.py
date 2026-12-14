"""Nigeria DHS 2013 final report (NPC, with ICF International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_dhs_2013_final_report.pdf -- NPC's own copy via a Wayback capture of
population.gov.ng, as the health round), read in place through
`discover: shared_copy`. Fieldwork Feb-Jun 2013 -> period 2013.
The NDHS is run by the National Population Commission (NPC), the source of
record for Nigeria's DHS rounds (user decision 2026-11-27, see health).

Tables (DHS-6 layout, all background characteristics as printed):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+: 7-category distribution (incl. "Don't know/missing")
                   + median years completed
  2.12.1           NAR and GAR by sex + gender parity indices, PRIMARY (age 6-12)
  2.12.2           the same, SECONDARY (age 13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6-category distribution +
                   median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: 7-category distribution (incl.
                   "Missing") + % literate
The respondent tables print a "15-24" aggregate age row beside 15-19 and 20-24;
it is kept as its own age row, as printed.

GEOGRAPHY: six zones under "Zone" (breakdown `zone`); the 36 states + FCT
under "State", each block introduced by its zone name as a sub-heading. States
are `region` with breakdown_label "State" (as in the health module).

NOT IN THIS ROUND: organised-learning participation, out-of-school, completion
and learning outcomes (not tabulated); the men's tables stop at 15-49 (no
15-59 extension in this round).
"""
from __future__ import annotations

from indicators.education.parsers._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Nigeria DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES}}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary", "Don't know/missing"]
_ATT_CATS = _HH_CATS[:6]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired", "Missing"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"


def _hh_attainment(table, sex, title, pop):
    # 7 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


def _attendance(table, level_title, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec(table, f"School attendance ratios: {level_title}", 8, cols,
                     population=pop, age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49")


def _literacy(table, sex, who, pop):
    # 7 categories, Total, % literate, Number
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, f"Literacy: {who}", 10, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    _hh_attainment("2.11.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.11.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("2.12.1", "Primary school", _PRI, "primary", "6-12"),
    _attendance("2.12.2", "Secondary school", _SEC, "secondary", "13-18"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [OMITTED_A]


def parse(local_path: str):
    df = parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                   headings=HEADINGS)
    df.loc[df["breakdown"] == "region", "breakdown_label"] = "State"
    return df


PARSERS = {"nigeria_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 59.1,
    ("gross_attendance_ratio", "primary", _PRI): 87.0,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="6-12")): 0.92,
    ("median_years_schooling", "all", _HH_F, "female"): 1.7,
    ("attainment", "all", _HH_F, "female", "No education"): 40.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 37.8,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 5.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 21.2,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 9.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 53.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 75.2,
}

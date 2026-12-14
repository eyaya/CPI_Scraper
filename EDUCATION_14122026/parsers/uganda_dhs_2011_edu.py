"""Uganda DHS 2011 final report (UBOS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Uganda/
uganda_dhs_2011_final_report.pdf, UBOS's own file), read in place through
`discover: shared_copy`, with the health round's word-box page reader (it
clips the two-column pages). Fieldwork June-December 2011 -> period 2011.

DHS-6 tables, every background characteristic as printed (age, residence, the
10 regions, wealth):
  2.12.1 / 2.12.2  attainment of the household population age 6+ (6 categories +
                   "Don't know/missing") + median years
  2.13             NAR / GAR by sex + GPIs in THREE sections: pre-primary (3-5),
                   primary (6-12) and secondary (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-54 extension) + median
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-54); the men's table
                   prints an extra "Missing" category

NOT IN THIS ROUND: out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import uganda_dhs_2011 as _health
from indicators.health.parsers.uganda_dhs_2011 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_LIT, hh_attainment, literacy, resp_attainment
from ._survey_edu import TableSpec, ecol

SURVEY = "Uganda DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_POP = "De facto household population of {lvl} school age ({ages} years)"
_SECTIONS = [("PRE-PRIMARY SCHOOL", "pre_primary", "pre-primary", "3-5"),
             ("PRIMARY SCHOOL", "primary", "primary", "6-12"),
             ("SECONDARY SCHOOL", "secondary", "secondary", "13-18")]
_PRI = _POP.format(lvl="primary", ages="6-12")
_SEC = _POP.format(lvl="secondary", ages="13-18")
_PRE = _POP.format(lvl="pre-primary", ages="3-5")
_LIT = ["Secondary school or higher"] + STD_LIT[1:]


def _attendance():
    out = []
    for section, lvl, name, ages in _SECTIONS:
        cols = []
        for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
            cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                     ecol(off + 2, topic, lvl),
                     ecol(off + 3, "gender_parity_index", lvl,
                          population=f"Ratio of female to male {r}, {name} school-age "
                                     f"population ({ages} years)")]
        skip = tuple(s for s, *_ in _SECTIONS if s != section)
        out.append(TableSpec("2.13", "School attendance ratios", 8, cols,
                             sections={section: _POP.format(lvl=name, ages=ages)},
                             skip_sections=skip, age_group=ages))
    return out


SPECS = [
    hh_attainment("2.12.1", "female", _HHF),
    hh_attainment("2.12.2", "male", _HHM),
    *_attendance(),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT + ["Missing"], ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                               men_tables=("3.2.2", "3.3.2"), ext_hi="54",
                               headings=HEADINGS,
                               wrapped=WRAPPED | {"don't know/", "don’t know/"},
                               # the household tables' footnotes print split around
                               # a superscript ("1 7th" / "Completed grade at ...")
                               subs=[(r"^([12]) (\d+th)$", r"Note: \1 \2"),
                                     # 2.13's first footnote marker prints as a lone "-1"
                                     (r"^-1$", "Note: 1")])
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"uganda_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Uganda/uganda_dhs_2011_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "pre_primary", _PRE): 23.4,
    ("gross_attendance_ratio", "pre_primary", _PRE): 41.4,
    ("net_attendance_ratio", "primary", _PRI): 81.0,
    ("gross_attendance_ratio", "primary", _PRI): 121.4,
    ("net_attendance_ratio", "secondary", _SEC): 16.9,
    ("gross_attendance_ratio", "secondary", _SEC): 23.3,
    ("attainment", "all", _HHF, "female", "No education"): 19.9,
    ("median_years_schooling", "all", _HHF, "female"): 2.7,
    ("median_years_schooling", "all", _HHM, "male"): 3.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 12.9,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 5.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 4.1,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 5.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 64.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 77.5,
    ("literacy_rate", "all", "Men age 15-54", "male"): 77.5,
}

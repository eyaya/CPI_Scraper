"""Kenya DHS 2014 final report (KNBS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Kenya/
kenya_dhs_2014_final_report.pdf, KNBS's own file), read in place through
`discover: shared_copy`, with the health round's page cleaner (it closes every
table at its Total row). Fieldwork May-October 2014 -> period 2014.

DHS-7 tables, every background characteristic as printed:
  2.13.1 / 2.13.2  attainment of the household population age 6+ (6 categories, no
                   "Don't know" column) + median years
  2.14             NAR / GAR by sex + GPIs, primary (6-13) and secondary (14-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-54 extension) + median
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-54 extension)
and the county twins 3.2.1C, 3.2.2C, 3.3.1C, 3.3.2C (the 47 counties).

GEOGRAPHY, as in the health round: the background tables print the 8 former
provinces under "Region", so they are breakdown `former_province`; only the
counties (X.YC tables) are `region`. In the county tables the unlabelled
province subtotal rows (Nairobi apart, which is also a county), the national
Total and the men's 50-54 / 15-54 extension rows all repeat the background
table and are dropped.

NOT IN THIS ROUND: organised-learning participation (DHS-7 prints none),
out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

import dataclasses

from indicators.health.parsers import kenya_dhs_2014 as _health

from . import _edu_east
from ._dhs8_edu import STD_LIT, attendance, hh_attainment, literacy, resp_attainment

SURVEY = "Kenya DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"
_LIT = ["Secondary school or higher"] + STD_LIT[1:]
_HEADINGS = {**_health._HEAD_PROV}       # "Region" -> former_province, "County" -> region
_COUNTY = dict(header_end=_health._COUNTY_HDR, default_breakdown=_health._COUNTY)


def _resp(suffix):
    c = bool(suffix)
    specs = [
        resp_attainment("3.2.1" + suffix, "female", "Women age 15-49"),
        resp_attainment("3.2.2" + suffix, "male", "Men age 15-49",
                        ext_pop="Men age 15-54"),
        literacy("3.3.1" + suffix, "female", "Women age 15-49", cats=_LIT),
        literacy("3.3.2" + suffix, "male", "Men age 15-49", cats=_LIT,
                 ext_pop="Men age 15-54"),
    ]
    return [dataclasses.replace(s, **_COUNTY) for s in specs] if c else specs


SPECS = [
    hh_attainment("2.13.1", "female", _HHF, dk=False),
    hh_attainment("2.13.2", "male", _HHM, dk=False),
    *attendance("2.14", "6-13", "14-17", pri_pop=_PRI, sec_pop=_SEC),
    *_resp(""),
    *_resp("C"),
]


def _reopen_sections(pages):
    """The health cleaner closes a table at every Total row. Two Totals are NOT
    the end of their table: 2.14's primary-section Total (the SECONDARY section
    follows) and the men's tables' "Total 15-49" (the 50-54 / 15-54 extension
    rows follow)."""
    men = tuple(f"Table {t} " for t in ("3.2.2", "3.3.2", "3.2.2C", "3.3.2C"))
    out, sec, ext = [], 0, 0
    for pg in pages:
        new = []
        is_men = any(l.startswith(men) and "...." not in l for l in pg)
        for k, l in enumerate(pg):
            if l == "Note: [end of table]" and 0 < k < len(pg) - 1:
                if pg[k + 1] == "SECONDARY SCHOOL":
                    sec += 1
                    continue
                if (is_men and pg[k - 1].startswith("Total 15-49 ")
                        and pg[k + 1].startswith("50-54 ")):
                    ext += 1
                    continue
            new.append(l)
        out.append(new)
    if sec != 1 or ext != 4:
        raise ValueError(f"expected 1 section and 4 extension re-openings, found {sec}, {ext}")
    return out


def parse(local_path: str):
    pages = _reopen_sections(_edu_east.pages_from(_health, local_path))
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                               men_tables=("3.2.2", "3.3.2", "3.2.2C", "3.3.2C"), ext_hi="54",
                               headings=_HEADINGS, wrapped=_health.WRAPPED)
    county = df["table_ref"].str.endswith("C")
    keep = ~county | ((df["breakdown"] == "region")
                      & ~(df["characteristic"].isin(_health._PROVINCES - {"Nairobi"})))
    return df.loc[keep].reset_index(drop=True)


PARSERS = {"kenya_dhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Kenya/kenya_dhs_2014_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 85.7,
    ("gross_attendance_ratio", "primary", _PRI): 107.3,
    ("net_attendance_ratio", "secondary", _SEC): 32.6,
    ("gross_attendance_ratio", "secondary", _SEC): 54.3,
    ("attainment", "all", _HHF, "female", "No education"): 15.9,
    ("median_years_schooling", "all", _HHF, "female"): 5.8,
    ("median_years_schooling", "all", _HHM, "male"): 6.3,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 7.0,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 7.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 2.9,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 7.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 87.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 92.4,
    ("literacy_rate", "all", "Men age 15-54", "male"): 92.1,
}

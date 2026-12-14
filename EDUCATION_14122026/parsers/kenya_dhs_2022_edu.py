"""Kenya DHS 2022, Main Report Volume 1 (KNBS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Kenya/
kenya_dhs_2022_main_report_vol1.pdf, KNBS's own file), read in place through
`discover: shared_copy`. Fieldwork February-July 2022 -> period 2022.

DHS-8 tables built by _dhs8_edu, every background characteristic as printed:
  2.11.1 / 2.11.2  attainment of the household population age 6+ (6 categories --
                   Kenya prints NO "Don't know" column) + median years
  2.12             NAR / GAR by sex + GPIs, primary (6-13) and secondary (14-17)
  2.13             organised learning, children age 5 (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-54 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-54 extension)
and the matching COUNTY tables (2.11.1C, 2.11.2C, 2.12C, 2.13C, 3.2.1C,
3.2.2C, 3.3.1C, 3.3.2C): the 47 counties as a region breakdown.

Each county table repeats the national Total, which the main table already
carries; the county tables' Total rows are dropped so the key stays unique.
(This also avoids a misprint: Table 3.3.2C labels its Total "15-49" but prints
the 15-54 figures -- 93.8 on 14,453 men, the main table's "Total 15-54" row.)

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

import dataclasses

from indicators.health.parsers.kenya_dhs_2022 import HEADINGS, WRAPPED

from ._dhs8_edu import (attendance, hh_attainment, literacy, organised_learning, parse_dhs8,
                        resp_attainment)

SURVEY = "Kenya DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"
_ECE = ("Children age 5 at the beginning of the school year "
        "(1 year younger than the official primary school entry age)")
_HHT = "Educational attainment of the {s} household population"


def _both(suffix, by_county):
    t = (lambda base: base + suffix)
    sfx = " by county" if by_county else ""
    return [
        hh_attainment(t("2.11.1"), "female", _HHF, dk=False, title=_HHT.format(s="female") + sfx),
        hh_attainment(t("2.11.2"), "male", _HHM, dk=False, title=_HHT.format(s="male") + sfx),
        *attendance(t("2.12"), "6-13", "14-17", pri_pop=_PRI, sec_pop=_SEC,
                    title="School attendance ratios" + sfx),
        organised_learning(t("2.13"), 5, pop=_ECE,
                           title="Participation rate in organised learning" + sfx),
        resp_attainment(t("3.2.1"), "female", "Women age 15-49",
                        title="Educational attainment by county: Women" if by_county else None),
        resp_attainment(t("3.2.2"), "male", "Men age 15-49",
                        ext_pop=None if by_county else "Men age 15-54",
                        title="Educational attainment by county: Men" if by_county else None),
        literacy(t("3.3.1"), "female", "Women age 15-49",
                 title="Literacy by county: Women" if by_county else None),
        literacy(t("3.3.2"), "male", "Men age 15-49",
                 ext_pop=None if by_county else "Men age 15-54",
                 title="Literacy by county: Men" if by_county else None),
    ]


# County tables print "County" where the main tables print "Background
# characteristic", and no group heading: the rows are the counties.
_COUNTY = dict(header_end=r"^(background\s+)?characteristic\b|^County\b(?!,)",
               default_breakdown=("region", "County"))
SPECS = _both("", False) + [dataclasses.replace(s, **_COUNTY) for s in _both("C", True)]


def parse(local_path: str):
    df = parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                    men_tables=("3.2.2", "3.3.2", "3.2.2C", "3.3.2C"), ext_hi="54",
                    headings=HEADINGS, wrapped=WRAPPED)
    county_total = df["table_ref"].str.endswith("C") & (df["breakdown"] == "total")
    return df.loc[~county_total].reset_index(drop=True)


PARSERS = {"kenya_dhs_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Kenya/kenya_dhs_2022_main_report_vol1.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 86.2,
    ("gross_attendance_ratio", "primary", _PRI): 106.7,
    ("net_attendance_ratio", "secondary", _SEC): 48.8,
    ("gross_attendance_ratio", "secondary", _SEC): 82.3,
    ("early_learning_participation", "pre_primary", _ECE): 87.9,
    ("median_years_schooling", "all", _HHF, "female"): 6.6,
    ("median_years_schooling", "all", _HHM, "male"): 6.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 5.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 2.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 91.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 93.9,
    ("literacy_rate", "all", "Men age 15-54", "male"): 93.8,
}

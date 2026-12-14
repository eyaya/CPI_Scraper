"""Tanzania DHS 2010 final report (NBS, with ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Tanzania/
tanzania_dhs_2010_final_report.pdf; provenance in indicators/health/sources/
tanzania_dhs_2009.yaml), read in place through `discover: shared_copy`, with the
health round's page reader (_pages). Fieldwork December 2009 - May 2010 ->
period 2009, reference_period "2009-10" (descriptor name follows the health
round).

DHS-6 tables, read with the _dhs8_edu builders, every background
characteristic as printed:
  2.4.1 / 2.4.2  attainment of the de facto female / male household population
                 age 6+ (6 categories + "Don't know/missing") + median years
  2.5            NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-13) and SECONDARY
                 SCHOOL (14-19; ages from the table's footnote)
  3.2.1 / 3.2.2  attainment of women / men 15-49: FOUR categories (No education,
                 Some primary, Completed primary, Secondary+) + median years
  3.3.1          literacy of women 15-49: Post-primary, secondary school or
                 higher; Can read a whole sentence; Can read part of a sentence;
                 Cannot read at all; Blind/visually impaired; Missing
  3.3.2          literacy of men 15-49: the same without the Blind column
Geography as printed (residence, Mainland/Zanzibar block, zones, regions). The
men's tables print "Total 15-49" only. Table 3.3.2's second page repeats the
full title instead of "-Continued"; it is marked as the continuation.

NOT IN THIS ROUND: participation in organised learning (not tabulated),
out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

import re

from indicators.health.parsers.tanzania_dhs_2009 import HEADINGS, WRAPPED, _pages

from indicators.education.parsers._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy,
                                                    resp_attainment)
from indicators.education.parsers._survey_edu import (OMITTED_A, _apply_subs, _records,
                                                      _relabel, to_education)

SURVEY = "Tanzania DHS 2009"
PERIOD = "2009"
REFERENCE_PERIOD = "2009-10"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-13 years)"
_SEC = "De facto household population of secondary school age (14-19 years)"
_RESP = ["No education", "Some primary", "Completed primary", "Secondary+"]
_LITW = ["Post-primary, secondary school or higher", "Can read a whole sentence",
         "Can read part of a sentence", "Cannot read at all", "Blind/visually impaired", "Missing"]
_LITM = [c for c in _LITW if not c.startswith("Blind")]

SPECS = [
    hh_attainment("2.4.1", "female", _HHF, cats=STD_ATT, dk=True, age="6+"),
    hh_attainment("2.4.2", "male", _HHM, cats=STD_ATT, dk=True, age="6+"),
    *attendance("2.5", "7-13", "14-19", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49", cats=_RESP),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_RESP),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LITW),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LITM),
]

# Only the men's tables print "Total 15-49" (their whole-sample total).
SUBS = [(r"^Total 15[^\d\s]49 ", "Total ")]


def _continued(pages, title, tid):
    """Table 3.3.2's second page repeats the full title instead of '-Continued';
    mark the repeat as a continuation, as Table 3.3.1's second page is printed."""
    out, seen = [], 0
    for pg in pages:
        new = []
        for l in pg:
            if l == title:
                seen += 1
                if seen > 1:
                    l = f"Table {tid}—Continued"
            new.append(l)
        out.append(new)
    if seen != 2:
        raise ValueError(f"{title!r}: expected 2 title lines, found {seen}")
    return out


def parse(local_path: str):
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in _pages(local_path)]
    pages = _continued(_apply_subs(pages, SUBS), "Table 3.3.2 Literacy: Men", "3.3.2")
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"tanzania_dhs_2009_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tanzania/tanzania_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 79.7,
    ("gross_attendance_ratio", "primary", _PRI): 99.0,
    ("median_years_schooling", "all", _HHF, "female"): 3.6,
    ("median_years_schooling", "all", _HHM, "male"): 4.6,
    ("attainment", "all", _HHF, "female", "No education"): 26.5,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 19.1,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 6.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 9.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 72.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 82.1,
}

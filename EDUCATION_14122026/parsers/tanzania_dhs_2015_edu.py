"""Tanzania DHS-MIS 2015-16 final report (NBS and OCGS Zanzibar, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Tanzania/
tanzania_dhs_mis_2015_16_final_report_FR321.pdf -- the DHS Program copy, the
health round's labelled fallback because NBS's own PDF has no text layer),
read in place through `discover: shared_copy`, with the health round's page
reader (_pages: Zanzibar region names re-spaced, footer-only pages dropped).
Fieldwork August 2015 - February 2016 -> period 2015, reference_period "2015-16".

DHS-7 tables, read with the _dhs8_edu builders, every background
characteristic as printed:
  2.13.1 / 2.13.2  attainment of the de facto female / male household population
                   age 6+ (6 categories, no "don't know" column) + median years
  2.14             NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-13) and SECONDARY
                   SCHOOL (14-17; on the continuation page)
  3.2.1 / 3.2.2    attainment of women / men 15-49: FOUR categories (No education,
                   Some primary, Completed primary, Secondary+) + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49 (Secondary A level or higher, Can
                   read a whole sentence, Can read part of a sentence, Cannot read
                   at all) + percentage literate
GEOGRAPHY as printed: residence; a "Tanzania Mainland/Zanzibar" block (Mainland
with its own Urban / Rural rows, Zanzibar, Unguja, Pemba -- breakdown
`mainland_zanzibar`); zones; regions. The men's tables print "Total 15-49" only.

NOT IN THIS ROUND: participation in organised learning (not tabulated in
DHS-7), out-of-school, completion and learning outcomes. Table 2.12
(attendance by survivorship of parents) is not an education-schema topic.
"""
from __future__ import annotations

import re

from indicators.health.parsers.tanzania_dhs_2015 import HEADINGS, WRAPPED, _pages

from indicators.education.parsers._dhs8_edu import (attendance, hh_attainment, literacy,
                                                    resp_attainment)
from indicators.education.parsers._survey_edu import (OMITTED_A, _apply_subs, _records,
                                                      _relabel, to_education)

SURVEY = "Tanzania DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015-16"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"
_HH = ["No education", "Some primary", "Completed primary", "Some secondary",
       "Completed secondary", "More than secondary"]
_RESP = ["No education", "Some primary", "Completed primary", "Secondary+"]
_LIT = ["Secondary A level or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all"]

SPECS = [
    hh_attainment("2.13.1", "female", _HHF, cats=_HH, dk=False, age="6+"),
    hh_attainment("2.13.2", "male", _HHM, cats=_HH, dk=False, age="6+"),
    *attendance("2.14", "7-13", "14-17", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49", cats=_RESP),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_RESP),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT),
]


# Only the men's tables print "Total 15-49" (their whole-sample total; no
# extension rows follow). The men's literacy title and its Total sit on
# different pages, so this is a line substitution, not a page-scoped rewrite.
SUBS = [(r"^Total 15[^\d\s]49 ", "Total ")]


_FOOT = re.compile(r"• \d+$|^\d+ •")


def _carry_title(pages, title):
    """A table title printed at the foot of a page whose column header starts on
    the next page (Table 3.3.2): move the title block onto that next page."""
    out = [list(p) for p in pages]
    moved = 0
    for i, pg in enumerate(out[:-1]):
        hit = [k for k, l in enumerate(pg) if l.startswith(title) and "...." not in l]
        if hit and not any(re.match(r"characteristic\b(?!s)", l) for l in pg[hit[0]:]):
            block = [l for l in pg[hit[0]:] if not _FOOT.search(l)]
            out[i] = pg[:hit[0]]
            out[i + 1] = block + out[i + 1]
            moved += 1
    if moved != 1:
        raise ValueError(f"{title!r}: expected one split title, moved {moved}")
    return out


def parse(local_path: str):
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in _pages(local_path)]
    pages = _carry_title(_apply_subs(pages, SUBS), "Table 3.3.2 Literacy: Men")
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"tanzania_dhs_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tanzania/tanzania_dhs_mis_2015_16_final_report_FR321.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 75.7,
    ("gross_attendance_ratio", "primary", _PRI): 90.2,
    ("net_attendance_ratio", "secondary", _SEC): 22.8,
    ("gross_attendance_ratio", "secondary", _SEC): 28.8,
    ("median_years_schooling", "all", _HHF, "female"): 4.5,
    ("median_years_schooling", "all", _HHM, "male"): 5.1,
    ("attainment", "all", _HHF, "female", "No education"): 24.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 14.7,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 6.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 8.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 76.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 83.2,
}

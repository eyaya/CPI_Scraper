"""Ghana Maternal Health Survey 2017 report (GSS, GHS, with ICF) -> MMR rows.

Official name: "Ghana Maternal Health Survey 2017" (2017 GMHS). A DHS-Program
household survey, not a standard DHS round, so survey_type is
"household_survey". Source: GSS's own file, statsghana.gov.gh/docfiles/
publications/Maternal/"For website.pdf" (the full 2018 report, 319 pages), via
its Wayback `id_` capture of 2018-09-21 (see sources/ghana_gmhs_2017.yaml).
Fieldwork 15 June - 12 October 2017, so period = reference_period = 2017.

SCOPE: the maternal mortality ratio only (the topic no DHS round of Ghana
measures). Table 8.4 prints it for the 7 years preceding the survey, with a
95% CI, by ZONE (Coastal / Middle / Northern - groupings of regions, not
first-level admin units, so geography stays "Total country") and in total.
The table's columns are the zones, so it is read directly (`_mmr`) rather
than with dhs_report.parse_table, whose rows are background characteristics.
The report's other chapters (ANC, delivery, contraception, ...) duplicate DHS
topics for a non-DHS sample and are not taken.
"""
from __future__ import annotations

import re

from .dhs_report import read_pdf_lines, to_frame

SURVEY = "Ghana MHS 2017"
REFERENCE_PERIOD = "2017"
PERIOD = "2017"
POPULATION = "Live births in the 7 years preceding the survey"

_TITLE = "Table 8.4 Maternal mortality ratio"
_COLS = [("zone", "Zone", "Coastal"), ("zone", "Zone", "Middle"),
         ("zone", "Zone", "Northern"), ("total", "Total", "Total")]


def _mmr(pages) -> list[dict]:
    for p in reversed(pages):                       # the table, not the contents page
        if not any(l.startswith(_TITLE) for l in p) or sum("...." in l for l in p) >= 3:
            continue
        i = next(i for i, l in enumerate(p) if l.startswith("Maternal mortality ratio (MMR)"))
        vals = p[i].split(")", 1)[1].split()        # "2 336 296 276 310": footnote 2, then values
        if len(vals) == 5 and vals[0] == "2":
            vals = vals[1:]
        if not all(v.isdigit() for v in vals):
            raise ValueError(f"Table 8.4: non-numeric MMR cells {vals!r}")
        cis = re.findall(r"CI:\s*\((\d+),\s*(\d+)\)", p[i + 1])
        if len(vals) != 4 or len(cis) != 4:
            raise ValueError(f"Table 8.4: unexpected MMR lines {p[i]!r} / {p[i + 1]!r}")
        return [{
            "topic": "maternal_mortality_ratio", "population": POPULATION, "sex": "total",
            "age_group": "Total","breakdown": slug, "breakdown_label": lab,
            "breakdown_value": val, "geography": "Total country", "value": float(v),
            "unit": "per_100000_live_births", "ci_low": float(lo), "ci_high": float(hi),
            "base_n": None, "flag": "", "table_ref": "Table 8.4", "series_code": "T8.4:MMR",
        } for (slug, lab, val), v, (lo, hi) in zip(_COLS, vals, cis)]
    raise ValueError(f"{_TITLE!r} not found")


def parse(local_path: str):
    return to_frame(_mmr(read_pdf_lines(local_path)), SURVEY, PERIOD, REFERENCE_PERIOD,
                    survey_type="household_survey")


PARSERS = {"ghana_gmhs_2017": parse}
# Retained source + printed national total, replayed by tests/test_offline.py.
# The module emits one topic, so there is one national total to check
# (zones: Coastal 336 [151, 521], Middle 296 [177, 414], Northern 276 [186, 365]).
SOURCE_FILE = ("Ghana", "ghana_gmhs_2017_report.pdf")
CHECKS = {
    ("maternal_mortality_ratio", POPULATION): 310.0,
}

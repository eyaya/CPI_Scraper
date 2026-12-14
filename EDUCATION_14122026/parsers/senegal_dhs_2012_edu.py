"""Senegal continuous DHS 2012-13 (EDS-Continue year 1, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2012_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2012-2013 -> period 2012, reference_period "2012/13".

This first-year report tabulates ONE education table:
  3.2  NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU SECONDAIRE
       (12-16), ages as the table's notes print them; 4 "grandes régions" kept
       as breakdown `zone` as in the health round. The primary block closes with
       "Total", the secondary block with "Ensemble": both are the national row.

NOT IN THIS ROUND: respondent attainment and literacy (no individual
education tables in this year-1 report), household attainment, early learning,
out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import attendance, health_pages, parse_pages, pri, sec

SURVEY = "Senegal DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012/13"
_PRI, _SEC = pri("6-11"), sec("12-16")

SPECS = [
    attendance("3.2", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("3.2", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-16"),
]
SUBS = [(r"^Note : \(fin du tableau\)$", "Note : fin")]


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2012", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"senegal_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2012_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 51.1,
    ("gross_attendance_ratio", "primary", _PRI): 78.3,
    ("net_attendance_ratio", "secondary", _SEC): 24.5,
    ("gross_attendance_ratio", "secondary", _SEC): 64.8,
    ("net_attendance_ratio", "primary", _PRI, "female"): 51.8,
    ("gross_attendance_ratio", "secondary", _SEC, "male"): 66.9,
}

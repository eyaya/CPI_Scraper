"""Seychelles NBS Statistical Abstract 2007 edition (PDF), Table 90 "School
enrolment by level, 2004-2008" -> education rows (enrolment, 2004-2008).

Creche, primary, special education, secondary (S1-S5) and post-secondary
(non-tertiary) enrolment, both sexes; levels checked to sum to the printed
TOTAL each year. "Post-secondary (non-tertiary)" (A-level school, polytechnic,
institutes) keeps its own population: later editions print "Tertiary
non-university education and training". Source line: Education Planning
Division, Ministry of Education; published by the NSO. Grades (P1-S5) and the
institution breakdown are not read. No later edition prints 2004-2008.
See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C

_LABELS = {"total": "TOTAL", "creche": "CRECHE", "primary": "PRIMARY", "special": "Special Education",
           "secondary": "SECONDARY", "postsec": "POST-SECONDARY"}


def parse(local_path: str):
    return C.read_table(local_path, "Table 90", _LABELS, {"2004", "2005", "2006", "2007", "2008"})


PARSERS = {"seychelles_abstract_2007_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_2007.pdf"
CHECKS = {
    ("enrolment", "primary", C.POP["primary"][1], "total", "Total", "2004"): 9504,
    ("enrolment", "secondary", C.POP["secondary"][1], "total", "Total", "2008"): 7542,
    ("enrolment", "post_secondary", C.POP["postsec"][1], "total", "Total", "2007"): 2217,
}

"""Seychelles NBS Statistical Abstract 2014-2015 edition (PDF), Table 85
"Enrolment by level (public and private institutions), 2010-2014" -> education
rows for 2010 ONLY.

2011-2014 are printed again (revised) by the 2024 edition, which is the one
read for those years; this edition is the latest that prints 2010. Creche,
primary, special education, secondary (S1-S5) and tertiary non-university
education and training (same wording as the 2024 chart); the levels (with
university, "-" in 2010) are checked to sum to the printed TOTAL in every
year. Source line: Education Management Information System (Ministry of
Education); published by the NSO. See _sc_edu for shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C

_LABELS = {"total": "TOTAL", "creche": "CRECHE", "primary": "PRIMARY", "special": "SPECIAL EDUCATION",
           "secondary": "SECONDARY", "tnu": "Tertiary Non-University", "univ": "Tertiary University"}


def parse(local_path: str):
    df = C.read_table(local_path, "Table 85", _LABELS, {"2010"})
    return df


PARSERS = {"seychelles_abstract_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_2014_2015.pdf"
CHECKS = {
    ("enrolment", "primary", C.POP["primary"][1], "total", "Total", "2010"): 8607,
    ("enrolment", "tertiary", C.POP["tnu"][1], "total", "Total", "2010"): 2551,
}

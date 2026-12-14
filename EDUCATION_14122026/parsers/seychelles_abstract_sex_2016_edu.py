"""Seychelles NBS Statistical Abstract 2016-2017 edition (PDF), per-school enrolment tables (Table 88-Table 90:
creches, primary, secondary schools, 2016) -> MALE and FEMALE enrolment by level
for 2016. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2016; withheld here: none.
The tables print no year in their titles; the edition is the 2016-2017 one, data year 2016.
See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('Table 88', 'Table 89', 'Table 90'), "Statistical Abstract 2016-2017 edition", year="2016")
    return df


PARSERS = {"seychelles_abstract_sex_2016_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_283_2016.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2016"): 1546,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2016"): 1556,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "male", "Total", "2016"): 4538,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "female", "Total", "2016"): 4469,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "male", "Total", "2016"): 3426,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "female", "Total", "2016"): 3568,
}

"""Seychelles NBS Statistical Abstract 2017-2018 edition (PDF), per-school enrolment tables (Table 88-Table 90:
creches, primary, secondary schools, 2017) -> MALE and FEMALE enrolment by level
for 2017. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2017; withheld here: none.

See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('Table 88', 'Table 89', 'Table 90'), "Statistical Abstract 2017-2018 edition")
    return df


PARSERS = {"seychelles_abstract_sex_2017_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_517_2017.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2017"): 1553,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2017"): 1538,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "male", "Total", "2017"): 4515,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "female", "Total", "2017"): 4522,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "male", "Total", "2017"): 3377,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "female", "Total", "2017"): 3543,
}

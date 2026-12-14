"""Seychelles NBS Statistical Abstract 2019-2020 (PDF), per-school enrolment tables (Table 87-Table 89:
creches, primary, secondary schools, 2019) -> MALE and FEMALE enrolment by level
for 2019. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2019; withheld here: none.

See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('Table 87', 'Table 88', 'Table 89'), "Statistical Abstract 2019-2020")
    return df


PARSERS = {"seychelles_abstract_sex_2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_947_2019.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2019"): 1565,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2019"): 1501,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "male", "Total", "2019"): 4705,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "female", "Total", "2019"): 4678,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "male", "Total", "2019"): 3520,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "female", "Total", "2019"): 3483,
}

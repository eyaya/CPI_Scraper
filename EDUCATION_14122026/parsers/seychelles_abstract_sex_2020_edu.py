"""Seychelles NBS Statistical Abstract 2021 edition (PDF), per-school enrolment tables (Table 87-Table 89:
creches, primary, secondary schools, 2020) -> MALE and FEMALE enrolment by level
for 2020. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2020; withheld here: none.

See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('Table 87', 'Table 88', 'Table 89'), "Statistical Abstract 2021 edition")
    return df


PARSERS = {"seychelles_abstract_sex_2020_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_1163_2020.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2020"): 1573,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2020"): 1535,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "male", "Total", "2020"): 4784,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "female", "Total", "2020"): 4725,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "male", "Total", "2020"): 3571,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "female", "Total", "2020"): 3603,
}

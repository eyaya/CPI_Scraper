"""Seychelles NBS Statistical Abstract 2018-2019 edition (PDF), per-school enrolment tables (Table 87-Table 89:
creches, primary, secondary schools, 2018) -> MALE and FEMALE enrolment by level
for 2018. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2018; withheld here: primary (edition total 9,258 vs latest 9,260).

See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('Table 87', 'Table 88', 'Table 89'), "Statistical Abstract 2018-2019 edition")
    return df


PARSERS = {"seychelles_abstract_sex_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_771_2018.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2018"): 1559,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2018"): 1506,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "male", "Total", "2018"): 3512,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "female", "Total", "2018"): 3484,
}

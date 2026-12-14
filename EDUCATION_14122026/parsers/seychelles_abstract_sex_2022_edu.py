"""Seychelles NBS Statistical Abstract 2022 (PDF), per-school enrolment tables (ED.05.00.-ED.07.00.:
creches, primary, secondary schools, 2022) -> MALE and FEMALE enrolment by level
for 2022. Grand Total rows; Male + Female = Total and the grade totals checked.
Emitted only where the edition's level total equals the latest edition's
(2024 edition) figure for 2022; withheld here: primary (edition total 9,520 vs latest 9,538); secondary (edition total 7,617 vs latest 7,622).

See _sc_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _sc_edu as C


def parse(local_path: str):
    df, _year, _withheld = C.sex_rows(local_path, ('ED.05.00.', 'ED.06.00.', 'ED.07.00.'), "Statistical Abstract 2022")
    return df


PARSERS = {"seychelles_abstract_sex_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_1604_2022.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2022"): 1741,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "female", "Total", "2022"): 1584,
}

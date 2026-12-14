"""Côte d'Ivoire, MENA/DESPS "Statistiques scolaires de poche" edition 2024-2025
-> education rows (read through _ci_poche; see there for the documented
ministry-data exception and the tables read).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ci_poche as C

EDITION = "MENA/DESPS statistiques de poche 2024-2025"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(C.parse_edition(local_path, EDITION, **{}))


PARSERS = {"civ_poche_2024_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cote_dIvoire/civ_poche_20242025.pdf"
CHECKS = {
    ("gross_intake_ratio_first_grade", "primary", C.POP[("gross_intake_ratio_first_grade", "primary")], "total", "Total", "2024"): 112.48,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2025"): 51.41,
    ("pupils_per_classroom", "pre_primary", C.POP[("pupils_per_classroom", "pre_primary")], "total", "Total", "2024"): 30.0,
    ("gross_enrolment_ratio", "primary", C.POP[("gross_enrolment_ratio", "primary")], "total", "Total", "2024"): 109.53,
    ("gross_enrolment_ratio", "lower_secondary", C.POP[("gross_enrolment_ratio", "lower_secondary")], "total", "Total", "2020"): 75.8,
}

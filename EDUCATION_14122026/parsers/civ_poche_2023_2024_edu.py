"""Côte d'Ivoire, MENA/DESPS "Statistiques scolaires de poche" edition 2023-2024
-> education rows (read through _ci_poche; see there for the documented
ministry-data exception and the tables read).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ci_poche as C

EDITION = "MENA/DESPS statistiques de poche 2023-2024"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(C.parse_edition(local_path, EDITION, **{'sec': False, 'ratio_max': 2022}))


PARSERS = {"civ_poche_2023_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cote_dIvoire/civ_poche_20232024.pdf"
CHECKS = {
    ("net_intake_rate_first_grade", "primary", C.POP[("net_intake_rate_first_grade", "primary")], "total", "Total", "2023"): 81.72,
    ("exam_pass_rate", "all", "Candidates sitting the CEPE", "total", "CEPE", "2023"): 71.28,
    ("exam_pass_rate", "all", "Candidates sitting the BAC", "total", "BAC", "2024"): 34.17,
    ("gross_enrolment_ratio", "primary", C.POP[("gross_enrolment_ratio", "primary")], "total", "Total", "2023"): 105.93,

}

"""Niger, INS Annuaire statistique 2007-2011, education chapter 13 -> education
rows: primary GER and enrolled pupils by sex (Tableau 13.03), school years
2006-2007 to 2009-2010 (2010-2011 is revised in the 2011-2015 edition). See
_ne_as.
Added 2026-12-12: pupils per class and per teacher (pre-school and primary,
up to 2009-2010) and BEPC pass rates, sessions 2007-2010.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ne_as as N

EDITION = "INS Annuaire statistique 2007-2011"


def parse(local_path: str) -> pd.DataFrame:
    rows, _ = N.parse_edition(local_path, EDITION, max_period=2009,
                              primary=r"premierdegr.*Tauxbrutdescolarisation",
    ratios=[(r"Enseignementpré-?scolaire", "pre_primary"), (r"Enseignementdupremierd[ée]gr.\(primaire\)", "primary")],
                              exam_max=2010)
    return pd.DataFrame(rows)


PARSERS = {"niger_as_2007_2011_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Niger/niger_annuaire_statistique_2007_2011.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "total", "Total", "2006"): 57.1,
    ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary", "total", "Total", "2006"): 40,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2007"): 19.4,
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "female", "Total", "2009"): 63.9,
    ("enrolment", "primary", "Pupils enrolled in primary education", "total", "Total", "2008"): 1554102,
}

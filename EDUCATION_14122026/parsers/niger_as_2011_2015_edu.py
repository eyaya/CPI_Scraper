"""Niger, INS Annuaire statistique 2011-2015, education chapter 14 -> education
rows: primary GER and enrolled pupils by sex (14.09, 2010-2011 to 2014-2015;
this edition revises 2010-2011, so it wins that year over the 2007-2011
edition: 67.1 here vs 76.1 there), secondary enrolment by cycle (14.10) up to
2013-2014 (2014-2015 is revised in the 2016-2020 edition). See _ne_as.
Added 2026-12-12: pupils per class and per teacher (pre-school and primary,
up to 2014-2015) and BEPC pass rates by sex, sessions 2011-2015.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ne_as as N

EDITION = "INS Annuaire statistique 2011-2015"


def parse(local_path: str) -> pd.DataFrame:
    rows, _ = N.parse_edition(local_path, EDITION, max_period=2014, sec_max_period=2013,
                              primary=r"premierdegr.*Tauxbrutdescolarisation",
                              secondary_counts=r"seconddegr.*Evolutiondeseffectifs",
    ratios=[(r"Enseignementpré-?scolaire", "pre_primary"), (r"Enseignementdupremierd[ée]gr.\(primaire\)", "primary")],
                              exam_max=2015)
    return pd.DataFrame(rows)


PARSERS = {"niger_as_2011_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Niger/niger_annuaire_statistique_2011_2015.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "total", "Total", "2010"): 67.1,
    ("pupils_per_class", "primary", "Pupils per class, primary", "total", "Total", "2010"): 43,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2012"): 48.3,
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "female", "Total", "2014"): 68.0,
    ("enrolment", "primary", "Pupils enrolled in primary education", "total", "Total", "2013"): 2277021,
    ("enrolment", "lower_secondary", "Pupils enrolled in secondary first cycle (CEG)", "male", "Total", "2010"): 180033,
}

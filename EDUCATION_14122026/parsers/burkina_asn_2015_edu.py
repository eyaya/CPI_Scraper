"""Burkina Faso, INSD Annuaire statistique national 2015 (education chapter 05)
-> education rows, school years 2002/03-2014/15 only.

Same tables as the 2024 edition (read through _bf_asn): primary GER by sex
and region, post-primary and secondary GER by sex and region, post-primary +
secondary GER, primary completion rate, pupil-teacher ratio, CP2 / CE2 / CM1
promotion, repetition and dropout rates. Added 2026-12-12: gross intake ratio
to CP1 (national and regional, 2008/09-2014/15) and to the first year of
post-primary (2003/04-2014/15); pupils per class, post-primary + secondary,
general and technical (2002/03-2014/15); examination pass rates (CEP,
entrée en 6ème, BEPC, Baccalauréat) for sessions up to 2015 -- the 2024
edition's exam series starts in 2016, so exam_max = 2015.
WITHHELD: CP1 gross intake 2004/05-2007/08 -- the national table (05.09) and
the regional table's "Burkina Faso" row (05.14) print different values
(2004/05 boys 78.9 vs 75.6). Years from 2015/16 on are taken from
the 2024 edition (newest published figures), so this edition is cut at
max_period = 2014 (school year 2014/15). Its literacy table is not read (the
2024 edition prints every survey year).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _bf_asn as B

EDITION = "INSD Annuaire statistique 2015"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(B.parse_edition(local_path, EDITION, max_period=2014, literacy=False,
                                         exam_max=2015))


PARSERS = {"burkina_asn_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Burkina_Faso/burkina_annuaire_statistique_2015.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", B.POP["ger_pri"][2], "total", "Total", "2006"): 67.0,
    ("gross_enrolment_ratio", "primary", B.POP["ger_pri"][2], "female", "Total", "2010"): 75.0,
    ("completion_rate", "primary", B.POP["cr_pri"][2], "total", "Total", "2004"): 32.2,
    ("pupil_teacher_ratio", "primary", B.POP["ptr_pri"][2], "total", "Total", "2010"): 54.3,
    ("repetition_rate", "primary", "Pupils in CP2 (primary)", "total", "Total", "2004"): 10.0,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2004"): 46.6,
    ("exam_pass_rate", "all", "Candidates sitting the Entrée en 6ème", "total", "Entrée en 6ème", "2003"): 15.6,
    ("gross_intake_ratio_first_grade", "primary", B.POP["gia_pri"][2], "total", "Total", "2010"): 85.7,
}

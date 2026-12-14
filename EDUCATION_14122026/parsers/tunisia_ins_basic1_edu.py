"""Tunisia INS statistics page 81, "Elèves inscrits au 1er cycle de
l'enseignement de base" (source: Ministère de l'éducation), 2015-2023, male and
female -> education rows (enrolment, primary = basic education first cycle,
grades 1-6). No both-sexes total is printed and none is summed. The year is as
printed (the INS gives a single year per school year). See _tn_edu.
"""
from __future__ import annotations

from indicators.education.parsers import _tn_edu as T

POP = "Pupils enrolled in basic education, first cycle (grades 1-6)"


def parse(local_path: str):
    return T.by_sex(local_path, "Elèves inscrits au 1er cycle de l'enseignement de base",
                    "primary", POP, "INS statistiques/81")


PARSERS = {"tunisia_ins_basic1_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Tunisia/tunisia_ins_statistiques_81.html"
CHECKS = {
    ("enrolment", "primary", POP, "male", "Total", "2015"): 558154,
    ("enrolment", "primary", POP, "female", "Total", "2023"): 579432,
}

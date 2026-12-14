"""Tunisia INS statistics page 82, "2ème cycle de l'enseignement de base public
et l'enseignement secondaire public" -- "Elèves inscrits" (source: Ministère de
l'éducation), 2015-2023, male and female -> education rows (enrolment, level
secondary = public basic education second cycle, grades 7-9, plus public
secondary, grades 10-13, as one printed figure). No both-sexes total is printed
and none is summed. See _tn_edu.
"""
from __future__ import annotations

from indicators.education.parsers import _tn_edu as T

POP = ("Pupils enrolled in public basic education second cycle (grades 7-9) "
       "and public secondary education")


def parse(local_path: str):
    return T.by_sex(local_path, "Elèves inscrits", "secondary", POP, "INS statistiques/82")


PARSERS = {"tunisia_ins_basic2sec_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Tunisia/tunisia_ins_statistiques_82.html"
CHECKS = {
    ("enrolment", "secondary", POP, "male", "Total", "2015"): 410515,
    ("enrolment", "secondary", POP, "female", "Total", "2023"): 573066,
}

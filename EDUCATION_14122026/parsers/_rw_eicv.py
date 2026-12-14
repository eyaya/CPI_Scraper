"""Rwanda NISR EICV (Integrated Household Living Conditions Survey) education
indicators (helper, not a round). NISR runs the survey: data_owner nso,
survey_type household_survey; each EICV is its own round.

The reports name the same household-survey measures differently -- EICV3's
text "net / gross ATTENDANCE rate", its annex "net / gross ENROLMENT rate";
EICV7's Table 4.1 "Net Attendance Rate", its Table 6.4 "Net Enrollment Rate"
with identical values. They are attendance-based household measures, so they
go to the attendance topics; the population labels below are shared by every
round so the series join.

Quintiles are CONSUMPTION quintiles (real consumption per adult equivalent),
not DHS wealth quintiles: breakdown "consumption_quintile".
"""
from __future__ import annotations

from indicators.education.parsers import _eaf_edu as E

POP = {
    "nar_pri": "Children of primary school age (7-12)",
    "gar_pri": "Population of primary school age (7-12), gross",
    "nar_sec": "Children of secondary school age (13-18)",
    "gar_sec": "Population of secondary school age (13-18), gross",
    "lit_1524": "Persons aged 15-24",
    "lit_15p": "Persons aged 15 and above",
}
TOPIC = {"nar_pri": ("net_attendance_ratio", "primary"), "gar_pri": ("gross_attendance_ratio", "primary"),
         "nar_sec": ("net_attendance_ratio", "secondary"), "gar_sec": ("gross_attendance_ratio", "secondary"),
         "lit_1524": ("literacy_rate", "all"), "lit_15p": ("literacy_rate", "all")}
AGE = {"lit_1524": "15-24", "lit_15p": "15+", "nar_pri": "7-12", "gar_pri": "7-12",
       "nar_sec": "13-18", "gar_sec": "13-18"}
PROVINCES = ("Kigali City", "City of Kigali", "Southern", "Western", "Northern", "Eastern")


def rec(survey, period, ref, key, value, table, cut="total", label="Total", sex="total"):
    topic, level = TOPIC[key]
    kw = {}
    if cut == "residence":
        kw = dict(breakdown="residence", blabel="Urban/rural", char=label, locality=label.lower())
    elif cut == "region":
        kw = dict(geo=label, blabel="Province")
    elif cut == "consumption_quintile":
        kw = dict(breakdown="consumption_quintile", blabel="Consumption quintile", char=label)
    return E.rec(survey, topic, level, POP[key], sex, period, ref, "rate", value, "percent", table,
                 survey_type="household_survey", age=AGE[key], frequency="ad_hoc", **kw)

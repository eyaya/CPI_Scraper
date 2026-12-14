"""South Sudan Household Health Survey 2010 final report (NBS / MoH) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
South_Sudan/south_sudan_shhs_2010_final_report.pdf, NBS's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy`. SHHS 2
follows the MICS4 methodology (UNICEF lists it as South Sudan MICS4 2010) ->
survey_type "mics". Fieldwork late March - end of June 2010 -> period 2010.

Pages are normalised with the HEALTH module's own page reader (indicators.
health.parsers.south_sudan_shhs_2010._pages: "(*)" as "*", typography, footnote
letters after headings) plus an untitled-continuation step for THIS module's
table ids; MICS4 prints the Total row LAST. Wrapped state names ("Northern Bahr
/ <numbers> / El Ghazal") are rejoined by the shared reader with the health
module's WRAPPED prefixes.

Tables (MICS4 Education chapter), all background characteristics as printed
(10 states as `region`); primary ages 6-13 (as the age rows print), secondary
14-16:
  ED.1   literacy of young women 15-24 (% literate)
  ED.4   primary adjusted net attendance rate, by sex
  ED.5   secondary adjusted net attendance rate and % attending primary, by sex
  ED.6   survival rate to the last grade of primary (grade 8)
  ED.7   primary completion rate (MICS4 definition: new entrants to the last
         grade over children of graduation age) and transition rate to secondary
  ED.8   gender parity indices of the primary / secondary adjusted NARs

WITHHELD: ED.6's mother's-education "None" row prints only 5 of 8 cells (the
survival rate cannot be placed). NOT IN THIS ROUND: ED.2 school readiness, ED.3
net intake rate (no schema topic); ED.1's "% not known".
"""
from __future__ import annotations

import re

from indicators.health.parsers import south_sudan_shhs_2010 as _h

from . import _survey_edu as _se
from ._survey_edu import TableSpec, ecol

SURVEY = "South Sudan SHHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {**_h.HEADINGS, "state": "region", "wealth index quintiles": "wealth_quintile",
            "age-group": "age", "age at the beginning of school year": "age",
            "mother's education": "education"}

_PRI = "Children of primary school age (6-13 years)"
_SEC = "Children of secondary school age (14-16 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance rate, {lvl} school age"

SPECS = [
    TableSpec("ED.1", "Literacy among young women", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    # per sex: adjusted NAR, N
    TableSpec("ED.4", "Primary school attendance", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="6-13"),
    # per sex: adjusted NAR, % attending primary, N
    TableSpec("ED.5", "Secondary school attendance", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(1, "current_attendance", "all", "Primary school", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(4, "current_attendance", "all", "Primary school", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8),
               ecol(7, "current_attendance", "all", "Primary school", base=8)],
              population=_SEC, age_group="14-16"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 8,
              [ecol(7, "survival_rate", "primary",
                    population="Children entering the first grade of primary school "
                               "(survival to the last grade, grade 8)")],
              population="(per column)"),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 4,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of primary school completion age (MICS4 definition)"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year")],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

FIXES = {
    "ED.6": {"None 62.7 100.0 100.0 100.0 100.0": None},
}
SUBS: list = []
RELABEL: dict = {}


def _untitled_continuations(pages: list[list[str]]) -> list[list[str]]:
    """As the health module's step, for THIS module's table ids."""
    ids = {s.table for s in SPECS}
    for k in range(1, len(pages)):
        prev = next((re.match(r"^Table (\S+): ", l) for l in pages[k - 1][:8]
                     if re.match(r"^Table (\S+): ", l)), None)
        if (prev and prev.group(1) in ids and not any(l.startswith("Table") for l in pages[k][:8])
                and any(re.match(r"^Total [\d(.]", l) for l in pages[k])
                and not any(re.match(r"^Total [\d(.]", l) for l in pages[k - 1])):
            pages[k] = [f"Table {prev.group(1)} (cont'd)"] + pages[k]
    return pages


def parse(local_path: str):
    pages = _se._apply_subs(_untitled_continuations([list(p) for p in _h._pages(local_path)]), SUBS)
    recs = _se._relabel(_se._records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, FIXES,
                                     _h.END_PATTERNS), RELABEL)
    return _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"south_sudan_shhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/South_Sudan/south_sudan_shhs_2010_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 13.2,
    ("adjusted_net_attendance_rate", "primary", _PRI): 26.2,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 23.4,
    ("survival_rate", "primary", "Children entering the first grade of primary school "
                                 "(survival to the last grade, grade 8)"): 64.5,
    ("completion_rate", "primary", "Children of primary school completion age (MICS4 definition)"): 10.8,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 56.0,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 4.4,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 35.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.81,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.43,
}

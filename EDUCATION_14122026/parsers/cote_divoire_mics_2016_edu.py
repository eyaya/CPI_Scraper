"""Côte d'Ivoire MICS 2016 (MICS5, INS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cote_dIvoire/cote_divoire_mics_2016_final_report.pdf; UNICEF's copy via its
Wayback `id_` capture -- the labelled UNICEF MICS fallback, see the health
descriptor), read in place through `discover: shared_copy` with the health
module's MICS page reader. Fieldwork 2016 -> period 2016.

Tables (MICS5 chapter X "Alphabétisation et fréquentation scolaire", French),
all background characteristics as printed; Masculin | Féminin | Ensemble column
blocks are read as sex:
  ED.1 / ED.1M  % literate, young women / young men 15-24
  ED.4          primary (6-11): adjusted NAR, % not attending school or
                pre-school, % attending pre-school, % out of school
  ED.5          secondary (12-18): adjusted NAR, % attending primary, % out of
                school
  ED.7          primary completion rate, transition rate and effective transition
                rate to secondary, each with its own population column
  ED.8          gender parity indices of the adjusted NARs (its girls/boys NAR
                columns restate ED.4 / ED.5 and are not emitted)
A table continued on the next page reprints its "Ensemble" row; the repeat is
dropped only when identical in every column (drop_repeats).

NOT IN THIS ROUND: ED.2 school readiness, ED.3 primary entry (no schema topic);
ED.6 survival to the last grade; ED.9 parity of out-of-school children.
"""
from __future__ import annotations

from ._frwest_edu import TableSpec, ecol, mics_health_pages, parse_pages

SURVEY = "Côte d'Ivoire MICS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"


def _blocks(width, fields):
    cols = []
    for b, sex in enumerate(("male", "female", None)):
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Alphabétisation (jeunes femmes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Alphabétisation (jeunes hommes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l'école primaire", 15,
              _blocks(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or pre-school"),
                          (2, "current_attendance", "all", "Pre-school"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l'école secondaire", 12,
              _blocks(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.7", "Achèvement de l'école primaire", 6,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year"),
               ecol(4, "transition_rate", "secondary", base=5,
                    # worded so its first 50 characters differ from the transition
                    # population above (the series_id slug is cut at 50)
                    population="Children not repeating the last grade of primary school who were "
                               "in it the previous year")],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d'éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]


# A stray "bl" token inside ED.1's group heading on its continuation page; left
# as is, the heading is not recognised and the education rows were filed under
# the preceding residence group.
SUBS = [(r"^Niveau bl d'instruction de la femme$", "Niveau d'instruction de la femme")]


def parse(local_path: str):
    pages, mod = mics_health_pages("cote_divoire_mics_2016", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=mod.HEADINGS, subs=SUBS, rejoin=True, drop_repeats=True)


PARSERS = {"cote_divoire_mics_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cote_dIvoire/cote_divoire_mics_2016_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 47.2,
    ("literacy_rate", "all", "Men age 15-24", "male"): 63.8,
    ("adjusted_net_attendance_rate", "primary", _PRI): 76.8,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 79.4,
    ("out_of_school_rate", "primary", _PRI): 23.2,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 40.6,
    ("out_of_school_rate", "secondary", _SEC): 41.5,
    ("completion_rate", "primary",
     "Children of the official age for the last grade of primary school"): 83.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.93,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.78,
}

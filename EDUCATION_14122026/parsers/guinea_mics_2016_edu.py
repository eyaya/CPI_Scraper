"""Guinea MICS 2016 (MICS5, INS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Guinea/
guinea_mics_2016_final_report.pdf, INS's own file), read in place through
`discover: shared_copy` with the health module's MICS page reader. Fieldwork
2016 -> period 2016.

Tables (MICS5 education chapter, French), all background characteristics as
printed (administrative regions as region, natural regions as natural_region);
Masculin | Féminin | Total column blocks are read as sex:
  ED.1    % literate, young women 15-24 (this round prints no men's table)
  ED.4    primary (6-11): adjusted NAR, % not attending school or pre-primary,
          % attending pre-primary, % out of school
  ED.5    secondary (12-18): adjusted NAR, % attending primary, % out of school
  ED.5C   the same for COLLÈGE age (12-15) -- printed as "Table ED.5: - Collège"
  ED.5L   the same for LYCÉE age (16-18) -- printed as "Tableau ED.5 - Lycée"
          (these two print no national row -- their "Ensemble" line is empty --
          and only their adjusted NAR and out-of-school columns are emitted: the
          middle column is headed "Fréquente l'école primaire" in all three
          tables, a header the lycée figures do not support)
  ED.7    primary completion rate, transition and effective transition rates to
          secondary, each with its own population column
  ED.8    gender parity indices of the adjusted NARs
  ED.10   GROSS attendance ratios, primary and secondary, by sex, + their GPIs

The national row is labelled "Guinée" in ED.1 (read as the Total). The Collège /
Lycée tables share ED.5's id, so their titles are renamed ED.5C / ED.5L for the
reader; their empty "Ensemble" lines are dropped. ED.10's second page prints no
title and is marked as its continuation (one exact page, checked).

NOT IN THIS ROUND: ED.2 readiness, ED.3 primary entry (no schema topic); ED.6
survival to the last grade; ED.9 parity of out-of-school children.
"""
from __future__ import annotations

from ._frwest_edu import TableSpec, ecol, mics_health_pages, parse_pages

SURVEY = "Guinea MICS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_COL = "Children of collège (lower secondary) school age at the beginning of the school year (12-15 years)"
_LYC = "Children of lycée (upper secondary) school age at the beginning of the school year (16-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_GPIG = "Ratio of girls' to boys' gross attendance ratio, {lvl} school age"


def _blocks(width, fields):
    cols = []
    for b, sex in enumerate(("male", "female", None)):
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _sec(table, title, pop, level, ages, middle=True):
    fields = [(0, "adjusted_net_attendance_rate", level, "Total"),
              (2, "out_of_school_rate", level, "Total")]
    if middle:
        fields.insert(1, (1, "current_attendance", "all", "Primary school"))
    return TableSpec(table, title, 12, _blocks(4, fields), population=pop, age_group=ages)


SPECS = [
    TableSpec("ED.1", "Alphabétisation des jeunes femmes", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l'école primaire", 15,
              _blocks(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Not attending school or pre-primary"),
                          (2, "current_attendance", "all", "Pre-primary"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    _sec("ED.5", "Fréquentation de l'école secondaire", _SEC, "secondary", "12-18"),
    _sec("ED.5C", "Collège", _COL, "lower_secondary", "12-15", middle=False),
    _sec("ED.5L", "Lycée", _LYC, "upper_secondary", "16-18", middle=False),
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
    # primary: girls, boys, total GAR, GPI | secondary: girls, boys, total GAR, GPI
    TableSpec("ED.10", "Taux bruts de scolarisation", 8,
              [ecol(0, "gross_attendance_ratio", "primary", sex="female", population=_PRI),
               ecol(1, "gross_attendance_ratio", "primary", sex="male", population=_PRI),
               ecol(2, "gross_attendance_ratio", "primary", population=_PRI),
               ecol(3, "gender_parity_index", "primary", population=_GPIG.format(lvl="primary")),
               ecol(4, "gross_attendance_ratio", "secondary", sex="female", population=_SEC),
               ecol(5, "gross_attendance_ratio", "secondary", sex="male", population=_SEC),
               ecol(6, "gross_attendance_ratio", "secondary", population=_SEC),
               ecol(7, "gender_parity_index", "secondary", population=_GPIG.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [
    (r"^Guinée (?=\d)", "Total "),
    (r"^Table ED\.5: - Collège(?: \(suite\))? ?: ", "Table ED.5C: Collège : "),
    (r"^Tableau ED\.5 - Lycée(?: \(suite\))? ?: ", "Table ED.5L: Lycée : "),
    (r"^Ensemble$", ""),
]


def parse(local_path: str):
    pages, mod = mics_health_pages("guinea_mics_2016", local_path)
    # ED.10 runs onto a page that prints no title: mark exactly that page (it opens
    # with "Région naturelle" then ED.10's Basse Guinée row) as its continuation
    hits = [i for i, pg in enumerate(pages) if len(pg) > 1 and pg[0] == "Région naturelle"
            and pg[1].startswith("Basse Guinée 97.1 97.1 100.3 0.94 ")]
    if len(hits) != 1:
        raise ValueError(f"ED.10 continuation page: expected 1 match, found {len(hits)}")
    pages[hits[0]] = ["Table ED.10 (cont'd)"] + pages[hits[0]]
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=mod.HEADINGS, subs=SUBS, end_patterns=list(mod.END_PATTERNS) + [r"^\d{3}$"],   # + bare page numbers
                      
                       rejoin=True, drop_repeats=True)


PARSERS = {"guinea_mics_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Guinea/guinea_mics_2016_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 39.0,
    ("adjusted_net_attendance_rate", "primary", _PRI): 60.3,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 63.0,
    ("out_of_school_rate", "primary", _PRI): 39.7,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 29.3,
    ("out_of_school_rate", "secondary", _SEC): 45.0,
    ("completion_rate", "primary",
     "Children of the official age for the last grade of primary school"): 61.1,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.91,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.74,
    ("gross_attendance_ratio", "primary", _PRI): 90.4,
    ("gross_attendance_ratio", "secondary", _SEC): 42.3,
}

"""Burkina Faso MICS 2006 (MICS3, INSD) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Burkina_Faso/burkina_faso_mics_2006_final_report.pdf, INSD's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy` with the
health module's MICS page reader. Fieldwork 2006 -> period 2006. Burkina
Faso's only MICS round (later rounds were folded into its DHS).

Tables (MICS3 education chapter, French; Total printed LAST), all background
characteristics as printed; Masculin | Féminin | Total blocks read as sex:
  ED.1   % of children 36-59 months attending pre-school (MICS 52); its second
         figure (CP1 pupils who attended pre-school the previous year, MICS 53)
         has no schema topic and is not emitted
  ED.3   primary net attendance ratio (MICS3 NAR, not adjusted), age 7-12
  ED.4   secondary net attendance ratio, age 13-19 (printed "taux net de
         scolarisation"; household-survey attendance, filed as net attendance)
  ED.6   net primary completion rate (MICS 59) and transition rate to secondary
         (MICS 58), each with its own population column
  ED.7   gender parity indices of the primary and secondary NARs
  ED.8   % literate, young women 15-24 (MICS 60)

Typography handled in SUBS (no figure changed): "x" (too few cases) is the
engine's suppressed token "*"; the duplicated heading "Milieu de Milieu de
résidence" (ED.4) is printed once; a two-line heading is joined; labels wrapped
around their numbers line are re-joined (rejoin).

NOT IN THIS ROUND: ED.2 primary entry, ED.4w secondary-age children attending
primary, ED.5 reaching grade 5 (no schema topic / survival kept out).
"""
from __future__ import annotations

from ._frwest_edu import TableSpec, ecol, mics_health_pages, parse_pages

SURVEY = "Burkina Faso MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_ECE = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (7-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-19 years)"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"


def _blocks(width, fields):
    cols = []
    for b, sex in enumerate(("male", "female", None)):
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Niveau d’instruction préscolaire", 4,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE, age_group="36-59 months"),
    TableSpec("ED.3", "Taux de fréquentation net du cycle primaire", 6,
              _blocks(2, [(0, "net_attendance_ratio", "primary", "Total")]),
              population=_PRI, age_group="7-12"),
    TableSpec("ED.4", "Taux net de scolarisation secondaire", 6,
              _blocks(2, [(0, "net_attendance_ratio", "secondary", "Total")]),
              population=_SEC, age_group="13-19"),
    TableSpec("ED.6", "Achèvement de l'école primaire", 4,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of the official age for the last grade of primary school (net)"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year")],
              population="(per column)"),
    TableSpec("ED.7", "Parité des sexes dans l’éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Alphabétisation des adultes", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
]

SUBS = [
    (r"(?<= )x(?= |$)", "*"),
    (r"^Milieu de Milieu de résidence$", "Milieu de résidence"),
    (r"^Age\*\*$", "Age"),                    # footnote stars on a heading
]
HEADINGS = {"age": "age", "age à la rentrée scolaire": "age", "groupe d'âges": "age",
            "milieu de résidence": "residence"}


def parse(local_path: str):
    pages, mod = mics_health_pages("burkina_faso_mics_2006", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=mod.WRAPPED, subs=SUBS,
                       end_patterns=mod.END_PATTERNS, rejoin=True)


PARSERS = {"burkina_faso_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burkina_Faso/burkina_faso_mics_2006_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE): 2.2,
    ("net_attendance_ratio", "primary", _PRI): 46.2,
    ("net_attendance_ratio", "primary", _PRI, "male"): 48.6,
    ("net_attendance_ratio", "secondary", _SEC): 15.8,
    ("completion_rate", "primary",
     "Children of the official age for the last grade of primary school (net)"): 16.9,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 53.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.90,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.91,
    ("literacy_rate", "all", "Women age 15-24", "female"): 25.0,
}

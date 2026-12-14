"""Chad MICS 2010 (INSEED; MICS4) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Chad/
chad_mics_2010_final_report.pdf, UNICEF's MICS copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`. MICS4,
French. Fieldwork 2010 -> period 2010.

Unlike the health tables of this round, the ED tables are single-page with
their group headings on lines of their own, so the shared MICS reader reads
them directly (no row rebuilding).

Tables (all background characteristics as printed: 22 regions, residence,
mother's / own education, wealth quintiles, religion of household head):
  ED.1  % literate, women 15-24 (MICS 7.1); the "% non connu" column is not
        an education-schema topic
  ED.2  % of first-graders who attended pre-school the previous year (MICS 7.2)
        -> early_learning_participation, pre_primary
  ED.4  adjusted NAR, primary (6-11), by sex (MICS 7.4)
  ED.5  adjusted NAR, secondary (12-17), by sex (MICS 7.5); the "% attending
        primary" columns are not an education-schema topic
  ED.6  % reaching the last primary grade (survival rate, MICS 7.6)
  ED.7  primary completion rate (MICS 7.7) and transition to secondary (7.8).
        MICS4 defines 7.7 as children of any age in the last primary grade over
        the completion-age population, i.e. a gross intake ratio to the last
        grade -> gross_intake_ratio_last_grade, as for the other MICS4/5 rounds
  ED.8  gender parity indices of the adjusted NAR (the NAR columns repeat
        ED.4 / ED.5 and are not re-emitted)

NOT READ: ED.3 (net intake rate) and ED.9 (orphan attendance ratio), not
education-schema topics.
"""
from __future__ import annotations

from indicators.health.parsers import chad_mics_2010 as _h
from indicators.health.parsers.mics_report import read_mics_pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Chad MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {**_h.HEADINGS, "instruction": "education", "religion": "religion",
            "niveau d'instruction de la mère": "education",
            "age en début d'année scolaire": "age"}

_W24 = "Women age 15-24"
_G1 = "Children attending the first grade of primary school"
_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-17 years)"
_SURV = "Children entering the first grade of primary school"
_GIR = "Children of primary school completion age (entrants to the last grade, MICS4 definition)"
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI_P = "Ratio of girls' to boys' adjusted NAR, primary school-age population"
_GPI_S = "Ratio of girls' to boys' adjusted NAR, secondary school-age population"

SPECS = [
    TableSpec("ED.1", "Alphabétisation des jeunes femmes", 3,
              [ecol(0, "literacy_rate", base=2)], population=_W24, sex="female",
              age_group="15-24"),
    TableSpec("ED.2", "Préparation à l’école", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)], population=_G1),
    TableSpec("ED.4", "Fréquentation de l’école primaire", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l’école secondaire", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8)],
              population=_SEC, age_group="12-17"),
    TableSpec("ED.6", "Enfants ayant fait la dernière classe d’école primaire", 6,
              [ecol(5, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Achèvement de l’école primaire et passage à l’école secondaire", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population=_GIR),
    TableSpec("ED.8", "Parité entre les sexes en matière d’éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI_P),
               ecol(5, "gender_parity_index", "secondary", population=_GPI_S)],
              population=_GPI_P),
]


def read_pages(local_path: str):
    return read_mics_pages(local_path, lang="fr")


def parse(local_path: str):
    recs = _records(read_pages(local_path), SPECS, "mics", HEADINGS, None, None, None)
    return to_education(_relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"chad_mics_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Chad/chad_mics_2010_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", _W24, "female"): 22.4,
    ("early_learning_participation", "pre_primary", _G1): 2.5,
    ("adjusted_net_attendance_rate", "primary", _PRI): 51.8,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 48.3,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 16.7,
    ("survival_rate", "primary", _SURV): 89.3,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 45.9,
    ("transition_rate", "secondary", _TRANS): 32.6,
    ("gender_parity_index", "primary", _GPI_P): 0.87,
    ("gender_parity_index", "secondary", _GPI_S): 0.55,
}

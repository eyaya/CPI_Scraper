"""Burundi MICS 2005 (ENECEF-Burundi, ISTEEBU -- now INSBU; MICS3) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Burundi/
burundi_mics_2005_final_report.pdf, UNICEF's MICS copy, labelled fallback in
the health descriptor), read in place through `discover: shared_copy`. MICS3,
French. Fieldwork 2005 -> period 2005.

THE ROWS ARE REBUILT with the health helper parsers/_mics_rows.rebuild, as in
the health module (indicators/health/parsers/burundi_mics_2005.py): the group
heading is printed BESIDE the first row of its group, often broken over
lines, so the printed rows are paired in order with the labels declared in
ROWS and every extracted label word is checked. ",3" is 0.3.

Tables (5 regions as `region`, as in the health round and the Burundi DHS):
  ED.1  % of children 36-59 months attending pre-school (MICS 52) and % of
        first-graders who attended pre-school (MICS 53) ->
        early_learning_participation, pre_primary, two populations. Cells
        printed "." (not applicable: the age rows belong to one column only)
        are written "*" so they are not emitted -- no figure is changed.
  ED.3  net primary attendance (7-12), by sex (MICS 55) -> net_attendance_ratio
  ED.6  net primary completion rate (MICS 59, the MICS3 net definition) and
        transition to secondary (MICS 58). CAUTION: the report's text gives
        7.2% for the net rate and calls the table's 3.5% the gross one; the
        table's printed figures are kept as published.
  ED.7  gender parity indices of the net attendance ratios (the NAR columns
        repeat ED.3 and are not re-emitted)
  ED.8  % literate, women 15-24 (MICS 60; titled "adults")

WITHHELD, from the PDF itself:
  ED.4  secondary attendance: the Est and Sud labels are swapped (against
        ED.7's own secondary figures) and the five wealth rows repeat the region
        rows (Pauvre = Nord, Moyen = "Est", ...).
  ED.5  survival to grade 5: the five wealth rows repeat the sex and region
        rows (Moyen = Masculin, Riches = Féminin, Plus riches = Nord) and the
        Total row is shifted (95.8 95.8 98.6 97.3 98.7).
NOT READ: ED.2 (net intake, not an education-schema topic).
"""
from __future__ import annotations

from indicators.health.parsers import burundi_mics_2005 as _h
from indicators.health.parsers._mics_rows import rebuild, table_lines
from indicators.health.parsers.mics_report import read_mics_pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Burundi MICS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

_SEX = ("Sexe", ["Masculin", "Féminin"])
_REG = ("Région", ["Nord", "Sud", "Est", "Ouest", "Centre"])
_RES = ("Milieu", ["Urbain", "Rural"])
_WQ = ("Indice de bien-être", ["Très pauvre", "Pauvre", "Moyen", "Riche", "Plus riche"])
_WQS = ("Indice de bien-être", ["Très pauvre", "Pauvres", "Moyen", "Riches", "Plus riches"])
_EDU_M = "Niveau d'éducation de la mère"

ROWS = {
    "ED.1": [_SEX, _REG, _RES, ("Age de l'enfant", ["36-47 mois", "48-59 mois", "7 ans"]),
             (_EDU_M, ["Sans", "Primaire", "Secondaire", "Programme Informel"]), _WQ],
    "ED.3": [_REG, _RES, ("Age", [str(a) for a in range(7, 13)]),
             (_EDU_M, ["Sans", "Primaire", "Secondaire+", "Informel"]), _WQ],
    "ED.6": [_SEX, _REG, _RES, _WQS],
    "ED.7": [_REG, _RES, _WQS],
    "ED.8": [_REG, _RES,
             ("Education", ["Sans", "Primaire", "Secondaire +", "Programme informel",
                            "Manquant/NSP"]),
             ("Age", ["15-19", "20-24"]), _WQ],
}

HEADINGS = {**_h.HEADINGS, "age de l'enfant": "age"}
FRAG = set(_h.FRAG) | {"l'enfant", "de", "du"}

# ED.1 "." cells (not applicable) -> "*" (suppressed, not emitted)
FIXES = {"ED.1": {"Age de l’enfant 36-47 mois 3.8 1573 . 0": "Age de l’enfant 36-47 mois 3.8 1573 * *",
                  "48-59 mois 5.9 1195 . 0": "48-59 mois 5.9 1195 * *",
                  "7 ans . 0 1.7 551": "7 ans * * 1.7 551"}}

_ECE = "Children age 36-59 months"
_G1 = "Children attending the first grade of primary school"
_PRI = "Children of primary school age (7-12 years)"
_COMP = "Children of primary school completion age (MICS3 net definition)"
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI_P = "Ratio of girls' to boys' net attendance ratio, primary school-age population"
_GPI_S = "Ratio of girls' to boys' net attendance ratio, secondary school-age population"
_W24 = "Women age 15-24"

SPECS = [
    TableSpec("ED.1", "Éducation préscolaire", 4,
              [ecol(0, "early_learning_participation", "pre_primary", base=1, population=_ECE,
                    age_group="36-59 months"),
               ecol(2, "early_learning_participation", "pre_primary", base=3, population=_G1)],
              population=_ECE),
    TableSpec("ED.3", "Taux net de scolarisation primaire", 6,
              [ecol(0, "net_attendance_ratio", "primary", base=1, sex="male"),
               ecol(2, "net_attendance_ratio", "primary", base=3, sex="female"),
               ecol(4, "net_attendance_ratio", "primary", base=5)],
              population=_PRI, age_group="7-12"),
    TableSpec("ED.6", "Achèvement de l'école primaire et passage à l'école secondaire", 4,
              [ecol(0, "completion_rate", "primary", base=1),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population=_COMP),
    TableSpec("ED.7", "Parité entre les sexes en matière d'éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI_P),
               ecol(5, "gender_parity_index", "secondary", population=_GPI_S)],
              population=_GPI_P),
    TableSpec("ED.8", "Alphabétisation des adultes", 3,
              [ecol(0, "literacy_rate", base=2)], population=_W24, sex="female",
              age_group="15-24"),
]


def read_pages(local_path: str):
    return read_mics_pages(local_path, lang="fr")


def parse(local_path: str):
    raw = read_pages(local_path)
    recs = []
    for spec in SPECS:
        page = rebuild(table_lines(raw, spec.table), spec.table, spec.title, spec.ncols,
                       ROWS[spec.table], FRAG, fixes=FIXES.get(spec.table))
        recs.extend(_records([page], [spec], "mics", HEADINGS, None, None, None))
    return to_education(_relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"burundi_mics_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burundi/burundi_mics_2005_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE): 4.7,
    ("early_learning_participation", "pre_primary", _G1): 1.7,
    ("net_attendance_ratio", "primary", _PRI): 70.8,
    ("net_attendance_ratio", "primary", _PRI, "female"): 69.5,
    ("completion_rate", "primary", _COMP): 3.5,
    ("transition_rate", "secondary", _TRANS): 13.6,
    ("gender_parity_index", "primary", _GPI_P): 0.96,
    ("gender_parity_index", "secondary", _GPI_S): 0.78,
    ("literacy_rate", "all", _W24, "female"): 53.1,
}

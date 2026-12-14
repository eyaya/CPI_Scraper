"""Mauritania MICS 2011 (MICS4, ONS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Mauritania/mauritania_mics_2011_final_report.pdf; UNICEF's MICS copy via its
Wayback `id_` capture, the labelled fallback -- see the health descriptor),
read in place through `discover: shared_copy`. Fieldwork 2011 -> period 2011.

Layout as for the health round (indicators/health/parsers/mauritania_mics_2011
.py): upper-case group headings on their own lines, TOTAL printed LAST, and the
vertical chapter sidebar ("EDUCATION ET ALPHABETISATION") extracting as stray
tokens glued to row ends or as label-only lines, which leaves a few labels
("Tagant", "Tiris-Zemmour") on a line of their own above their numbers. The
sidebar tokens are stripped from line ends and the rows are rebuilt with the
health package's _mics_rows.rebuild: printed rows paired IN ORDER with the
labels declared in ROWS, every label word checked, so a missing, extra or
re-ordered row raises. Cells printed ",95" are 0.95; "." (not computed, ED.6)
and "na" (not applicable, ED.8) are read as suppressed and not emitted.

Tables (French), all background characteristics as printed; Masculin |
Féminin | Total blocks are read as sex:
  ED.1  % literate, young women 15-24
  ED.4  primary school age (6-11): adjusted NAR
  ED.5  secondary school age (12-17): adjusted NAR, % attending primary
  ED.6  survival rate to the last grade of primary (% of children entering
        grade 1 who reach grade 6); grade-to-grade columns not emitted
  ED.7  primary "completion rate" -> gross_intake_ratio_last_grade (MICS4:
        children of any age in the last grade over the population of
        completion age -- urban 106.3, i.e. a gross ratio, as filed for the other
        MICS4/5 rounds); transition rate to secondary (simple: of the children
        in the last primary grade the previous year)
  ED.8  gender parity indices of the adjusted NARs (its girls/boys NAR columns
        restate ED.4 / ED.5 and are not emitted)

NOT IN THIS ROUND: ED.2 school readiness and ED.3 net intake rate (no schema
topic); out-of-school rates (not printed by this MICS4 report); men's literacy
(no men's questionnaire table on literacy).
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mics
from indicators.health.parsers._mics_rows import rebuild, table_lines

from ._frwest_edu import TableSpec, ecol, mics_health_pages
from ._survey_edu import EDU_HEADINGS, to_education

SURVEY = "Mauritania MICS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-17 years)"
_SURV = "Children entering the first grade of primary school"
_GIR = "Children of primary school completion age (age for the last grade of primary)"
_STR = "Simple transition: children in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"

_WIL = ("WILAYA", ["Hodh El Charghi", "Hodh El Gharbi", "Assaba", "Gorgol", "Brakna", "Trarza",
                   "Adrar", "Dakhlet Nouadhibou", "Tagant", "Guidimakha", "Tiris-Zemmour",
                   "Nouakchott"])
_SEX = ("SEXE", ["Masculin", "Féminin"])
_RES = ("MILIEU", ["Urbain", "Rural"])
_EDU5 = ["Aucun", "Coranique/Mahadra", "Primaire", "Secondaire & +", "Manquant/NSP"]
_MERE = "NIVEAU D'INSTRUCTION DE LA MERE"
_WQ = ("QUINTILE DU BIEN-ETRE ECONOMIQUE", ["Le plus pauvre", "Second", "Moyen", "Quatrième",
                                             "Le plus riche"])
_AGE_SCH = "AGE EN DEBUT D'ANNEE SCOLAIRE (en années)"


def _lang(sonin: str, missing: bool = True) -> tuple:
    labs = ["Arabe", "Poular", sonin, "Wolof", "Autre langue"] + (["Manquant"] if missing else [])
    return ("LANGUE DU CHEF DE MENAGE", labs)


ROWS = {
    "ED.1": [_WIL, _RES, ("AGE (en annee)", ["15-19", "20-24"]),
             ("NIVEAU D'INSTRUCTION DE LA FEMME", _EDU5), _WQ, _lang("Soninké")],
    "ED.4": [_WIL, _RES, (_AGE_SCH, ["6", "7", "8", "9", "10", "11"]), (_MERE, _EDU5), _WQ,
             _lang("Soniké")],
    "ED.5": [_WIL, _RES, (_AGE_SCH, ["12", "13", "14", "15", "16", "17"]),
             (_MERE, _EDU5[:4] + ["Ne peut pas déterminé", "Manquant/NSP"]), _WQ, _lang("Soniké")],
    "ED.6": [_SEX, _WIL, _RES, (_MERE, _EDU5), _WQ, _lang("Soninké", missing=False)],
    "ED.7": [_SEX, _WIL, _RES, (_MERE, _EDU5), _WQ],
    "ED.8": [_WIL, _RES, (_MERE, _EDU5[:4] + ["Ne peut etre déterminé", "Manquant/NSP"]), _WQ,
             _lang("Soninké")],
}

HEADINGS = {
    "sexe": "sex", "milieu": "residence", "wilaya": "region",
    "age (en annee)": "age",
    "age en debut d'annee scolaire (en années)": "age",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction de la mere": "education",
    "quintile du bien-etre economique": "wealth_quintile",
    "langue du chef de menage": "language",
}
SIDEBAR = {"EDUCATION", "ET", "ALPHABETISATION"}
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Alphabétisation chez les jeunes femmes", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l'école primaire", 6,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l'école secondaire", 9,
              _by_sex(3, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school")]),
              population=_SEC, age_group="12-17"),
    TableSpec("ED.6", "Enfants ayant fait la dernière classe d'école primaire", 6,
              [ecol(5, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Achèvement de l'école primaire et passage à l'école secondaire", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(2, "transition_rate", "secondary", base=3, population=_STR)],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d'éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]


def _clean(line: str) -> str:
    toks = line.split()
    while len(toks) > 1 and toks[-1] in SIDEBAR:
        toks.pop()
    # "." = not computed (ED.6), "na" = not applicable (ED.8): suppressed, not emitted
    return " ".join("*" if t in (".", "na") else t for t in toks)


def parse(local_path: str):
    raw, _mod = mics_health_pages("mauritania_mics_2011", local_path)
    hmap = {**EDU_HEADINGS, **HEADINGS}
    recs: list[dict] = []
    for spec in SPECS:
        rx = rf"^Tableau\s+{re.escape(spec.table)}\s*:\s*\S"
        lines = [_clean(l) for l in table_lines(raw, spec.table, rx)]
        page = rebuild(lines, spec.table, spec.title, spec.ncols, ROWS[spec.table], set(),
                       total="TOTAL")
        # the shared reader recognises the national row as "Total" and takes an
        # all-capitals line for a section, so the headings go sentence case
        page = ["Total" + l[len("TOTAL"):] if l.startswith("TOTAL ") else
                l.capitalize() if l.lower() in HEADINGS else l for l in page]
        recs.extend(_mics.parse_table([page], spec, hmap))
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"mauritania_mics_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mauritania/mauritania_mics_2011_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 57.4,
    ("adjusted_net_attendance_rate", "primary", _PRI): 61.0,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 23.7,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 32.9,
    ("survival_rate", "primary", _SURV): 78.1,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 76.4,
    ("transition_rate", "secondary", _STR): 66.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.05,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.84,
}

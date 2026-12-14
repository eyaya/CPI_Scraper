"""Côte d'Ivoire MICS 2006 (MICS3, INS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cote_dIvoire/cote_divoire_mics_2006_final_report.pdf; UNICEF's MICS copy via
its Wayback `id_` capture, the labelled fallback -- see the health descriptor),
read in place through `discover: shared_copy`. Fieldwork 2006 -> period 2006.

Layout as for the health round: group headings on their own lines, the
national row "Ensemble" LAST, one label wrapped around its numbers ("Mère pas
dans le" / numbers / "ménage"). Rows are rebuilt with the health package's
_mics_rows.rebuild_vocab: each printed label must be declared in the vocabulary
of its group and groups must be contiguous, so an undeclared or misplaced row
raises. "." cells (not computed) are read as suppressed and not emitted.

Tables (MICS3, French), all background characteristics as printed; Masculin |
Féminin | Ensemble blocks are read as sex (topic choices as for Burkina Faso
MICS 2006, the other MICS3 round of this group):
  ED.1   % of children 36-59 months attending an early childhood education
         programme (its "% of first-graders who attended pre-school" column is
         school readiness, no schema topic, not emitted; the age rows print no
         first-grader cell, read as suppressed)
  ED.3   primary net attendance ratio ("scolarisation nette"), age 6-11
  ED.4W  % of secondary-age children (12-18) attending PRIMARY school
  ED.5   survival rate: % of children entering the first grade who reach the
         fifth grade (CM1); the grade-to-grade columns are not emitted
  ED.6   net primary completion rate (children age 11 in the last grade, CM2,
         not repeating, over all children age 11) and the transition rate to
         secondary
  ED.7   gender parity indices of the primary / secondary net attendance ratios
         (its girls/boys NAR columns restate ED.3 / ED.4 and are not emitted)
  ED.8   % literate, women 15-24 (the group heading prints "Niveau d'instruction
         de la mère"; kept as printed)

NOT IN THIS ROUND: ED.4, the secondary net attendance ratio -- its page has no
text layer in this copy (only the sampling-error appendix cites it); ED.2 net
intake rate (no schema topic).
"""
from __future__ import annotations

import re

from indicators.health.parsers import mics_report as _mics
from indicators.health.parsers._mics_rows import rebuild_vocab, table_parts

from ._frwest_edu import TableSpec, ecol, mics_health_pages
from ._survey_edu import EDU_HEADINGS, to_education

SURVEY = "Côte d'Ivoire MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_ECE = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_SURV = "Children entering the first grade of primary school (reaching the fifth grade)"
_NCR = "Children of the official age for the last grade of primary school (net)"
_TR = "Children who were in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"

_REG = ["Centre", "Centre Nord", "Nord Est", "Centre Est", "Sud (sans Abidjan)", "Sud Ouest",
        "Centre Ouest", "Ouest", "Nord Ouest", "Nord", "Ville Abidjan"]
_MERE = "Niveau d’instruction de la mère"
_EDU3 = ["Aucun", "Primaire", "Secondaire ou plus"]
_WQ = ("Quintiles de bien-être économique du ménage",
       ["Le plus pauvre", "Second", "Moyen", "Quatrième", "Le plus riche"])
_SEX = ("Sexe", ["Masculin", "Féminin"])
_RES = ("Milieu de résidence", ["Urbain", "Rural"])


def _v(*groups) -> dict:
    return dict(groups)


VOCAB = {
    "ED.1": _v(_SEX, ("Région", _REG), _RES, ("Age de l'enfant", ["36-47 mois", "48-59 mois"]),
               (_MERE, _EDU3), _WQ),
    "ED.3": _v(("Région", _REG), _RES, ("Age", [str(a) for a in range(6, 12)]), (_MERE, _EDU3), _WQ),
    "ED.4W": _v(_RES, ("Age", [str(a) for a in range(12, 19)]), (_MERE, _EDU3), _WQ),
    "ED.5": _v(_SEX, ("Région", [r if r != "Sud (sans Abidjan)" else "Sud (sans ville d' Abidjan)"
                                 for r in _REG]), _RES,
               (_MERE, _EDU3 + ["Mère non dans le ménage"]), _WQ),
    "ED.6": _v(_SEX, ("Région", _REG), _RES, (_MERE, _EDU3 + ["Mère pas dans le ménage"]), _WQ),
    "ED.7": _v(("Région", _REG), _RES, (_MERE, _EDU3 + ["Mère pas dans le ménage"]), _WQ),
    "ED.8": _v(("Région", _REG), _RES, (_MERE, _EDU3), ("Age", ["15-19 ans", "20-24 ans"]), _WQ),
}

HEADINGS = {
    "sexe": "sex", "région": "region", "milieu de résidence": "residence",
    "age": "age", "age de l'enfant": "age",
    "niveau d’instruction de la mère": "education", "niveau d'instruction de la mère": "education",
    "quintiles de bien-être économique du ménage": "wealth_quintile",
}
FRAG = set("Sexe Région Milieu de résidence Age l'enfant Niveau d’instruction la mère "
           "Quintiles".split())
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Pourcentage d'enfants de 36-59 mois", 4,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE, age_group="36-59 months"),
    TableSpec("ED.3", "Pourcentage d’enfants d'âge scolaire dans le primaire fréquentant", 6,
              _by_sex(2, [(0, "net_attendance_ratio", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.4W", "Pourcentage d'enfants ayant l'âge d'aller à l'école secondaire", 6,
              _by_sex(2, [(0, "current_attendance", "all", "Primary school")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.5", "Pourcentage d’enfants qui entrent au CP1", 5,
              [ecol(4, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.6", "Taux d'achèvement de l'école primaire", 4,
              [ecol(0, "completion_rate", "primary", base=1, population=_NCR, age_group="11"),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
              population="(per column)"),
    TableSpec("ED.7", "Proportion de filles et de garçons du primaire", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Pourcentage de femmes de 15-24 ans qui sont lettrées", 3,
              [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
]

_ED1_AGE = re.compile(r"^(\d\d-\d\d mois \S+ \S+) 0$")


def _clean(line: str) -> str:
    # ED.1 age rows print no first-grader cell ("36-47 mois 3.6 1601 0"): suppressed
    line = _ED1_AGE.sub(r"\1 * 0", line)
    return " ".join("*" if t == "." else t for t in line.split())


_NUMTOK = re.compile(r"^\(?(?:-?\d+(?:[.,]\d+)?|\*)\)?$")


def _join_around(lines: list[str]) -> list[str]:
    """'Mère pas dans le' / '* 0 54.1 80' / 'ménage' -> one row: a label-only line,
    a numbers-only line, then a lower-case label-only line (ED.6)."""
    out, i = [], 0
    while i < len(lines):
        if i + 2 < len(lines):
            a, b, c = lines[i], lines[i + 1].split(), lines[i + 2]
            if (a and not re.search(r"\d", a) and b and all(_NUMTOK.match(t) for t in b)
                    and c and c[0].islower() and not re.search(r"\d", c)):
                out.append(f"{a} {c} {' '.join(b)}")
                i += 3
                continue
        out.append(lines[i])
        i += 1
    return out


def parse(local_path: str):
    raw, _mod = mics_health_pages("cote_divoire_mics_2006", local_path)
    hmap = {**EDU_HEADINGS, **HEADINGS}
    recs: list[dict] = []
    for spec in SPECS:
        part = _join_around([_clean(l) for l in table_parts(raw, spec.table)[0]])
        page = rebuild_vocab(part, spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                             total="Ensemble")
        recs.extend(_mics.parse_table([page], spec, hmap))
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"cote_divoire_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cote_dIvoire/cote_divoire_mics_2006_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE): 5.5,
    ("net_attendance_ratio", "primary", _PRI): 55.1,
    ("net_attendance_ratio", "primary", _PRI, "female"): 51.3,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 25.0,
    ("survival_rate", "primary", _SURV): 52.1,
    ("completion_rate", "primary", _NCR): 17.0,
    ("transition_rate", "secondary", _TR): 55.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.88,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.71,
    ("literacy_rate", "all", "Women age 15-24", "female"): 39.6,
}

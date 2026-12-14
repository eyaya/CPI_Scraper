"""Shared helper for the EARLIER Senegal and Mali education rounds (DHS-4..DHS-7).

A helper (leading "_"), not a round: it defines no PARSERS. It adds the
pre-DHS-8 table shapes to _frwest_edu's builders:

* literacy7  -- DHS-7 literacy: five categories (secondary+, whole sentence, part
               of a sentence, cannot read, + a fifth that varies by round/sex:
               "no card in the required language" or "blind/visually impaired"),
               Total, % literate, N.
* resp_att   -- respondent attainment with or without a "Manquant" column.
* ece_types  -- "Programme d'apprentissage ou d'éveil": % of children 3-5 by type
               of establishment + % who attended any (early_learning_participation).

Category names are the English DHS names, as in _frwest_edu.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import ATT_CATS, TableSpec, ecol

LIT4 = ["Higher than secondary schooling", "Can read a whole sentence",
        "Can read part of a sentence", "Cannot read at all"]
NO_CARD = "No card with required language"

# 2014-2017 continuous EDS print "-" (not "a") for a median omitted because more
# than half completed no schooling: a lone "-" just before the row's final count.
OMITTED_DASH = (r"(?<=\s)-(?=\s+[\d,]+$)", "na")
BLIND = "Blind/visually impaired"
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


def literacy7(table, title, sex, pop, extra=(NO_CARD,), *, age_group="15-49"):
    """Categories LIT4 + `extra`, then Total, % literate, N."""
    cats = LIT4 + list(extra)
    k = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=k + 2) for i, c in enumerate(cats)]
    cols.append(ecol(k + 1, "literacy_rate", base=k + 2))
    return TableSpec(table, title, k + 3, cols, population=pop, sex=sex, age_group=age_group,
                     sections=_EXT if sex == "male" else None)


def resp_att(table, title, sex, pop, *, missing=False, median=True, age_group="15-49"):
    """6 attainment categories [+ Manquant], Total, [median years], N."""
    cats = list(ATT_CATS) + (["Missing"] if missing else [])
    k = len(cats)
    n = k + 1 + (1 if median else 0)
    cols = [ecol(i, "attainment", category=c, base=n) for i, c in enumerate(cats)]
    if median:
        cols.append(ecol(k + 1, "median_years_schooling", base=n))
    return TableSpec(table, title, n + 1, cols, population=pop, sex=sex, age_group=age_group,
                     sections=_EXT if sex == "male" else None)


# Mali's DHS attainment scale has no "completed secondary" step: Aucun, Primaire
# incomplet, Primaire complet, Secondaire incomplet, Supérieur.
MALI_ATT = ["No education", "Some primary", "Completed primary", "Some secondary",
            "More than secondary"]


def attain(table, title, sex, pop, cats, *, extra=(), tail=("total", "n"), age_group="15-49",
           ext_sections=True):
    """A distribution over `cats` (+ `extra` categories such as "Don't know"),
    followed by the columns named in `tail` in printed order: "total", "n",
    "median" (median years). Only categories and the median are emitted."""
    allcats = list(cats) + list(extra)
    k = len(allcats)
    pos = {name: k + i for i, name in enumerate(tail)}
    n = pos.get("n")
    cols = [ecol(i, "attainment", category=c, base=n) for i, c in enumerate(allcats)]
    if "median" in pos:
        cols.append(ecol(pos["median"], "median_years_schooling", base=n))
    return TableSpec(table, title, k + len(tail), cols, population=pop, sex=sex,
                     age_group=age_group,
                     sections=_EXT if (sex == "male" and ext_sections) else None)


def ece_types(table, title, types, pop="Children age 3-5", age_group="3-5"):
    """% of children by type of establishment, % who attended any, N."""
    k = len(types)
    cols = [ecol(i, "current_attendance", category=c, base=k + 1) for i, c in enumerate(types)]
    cols.append(ecol(k, "early_learning_participation", "pre_primary", base=k + 1))
    return TableSpec(table, title, k + 2, cols, population=pop, age_group=age_group)

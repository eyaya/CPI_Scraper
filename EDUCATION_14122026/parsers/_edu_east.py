"""Helper: education specs read from a health round's OWN prepared pages.

`_dhs8_edu.parse_dhs8` reads a PDF with the bare engine reader. Older DHS rounds
need the page preparation their health module already does -- table notes
marked "Note:", "(Continued...)" page feet, Uganda 2000/2006/2011's word-box
page readers, Kenya's page cleaners -- so this helper takes pages produced by
that health module (`pages_from(health_module, path)`) and otherwise does
exactly what parse_dhs8 does: optional "a" -> na, subs, the men's extension
rewrite, the shared engine, relabel, to_education.

A helper (leading "_"), not a round: it defines no PARSERS.
"""
from __future__ import annotations

import re

from indicators.health.parsers import dhs_report as _dhs

from ._dhs8_edu import EXT, STD_ATT, _men_extension
from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education


# ---- CSA (Ethiopia) layout: every table prints a WEIGHTED and an UNWEIGHTED count
def wu_hh(table, sex, pop, *, dk=True, title=None):
    """Household attainment: cats [+ Don't know/missing], Total, W N, U N, Median."""
    cats = STD_ATT + (["Don't know/missing"] if dk else [])
    n = len(cats)
    cols = [ecol(i, "attainment", category=c, base=n + 1) for i, c in enumerate(cats)]
    cols.append(ecol(n + 3, "median_years_schooling", base=n + 1))
    return TableSpec(table, title or f"Educational attainment of the {sex} household population",
                     n + 4, cols, population=pop, sex=sex, age_group="6+")


def wu_resp(table, sex, pop, *, ext_pop=None, title=None, cats=STD_ATT):
    """Respondent attainment: cats, Total, Median, W N, U N."""
    n = len(cats)
    cols = [ecol(i, "attainment", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "median_years_schooling", base=n + 2))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, title or f"Educational attainment: {who}", n + 4, cols,
                     population=pop, sex=sex, age_group="15-49",
                     sections={EXT: ext_pop} if ext_pop else None)


def wu_lit(table, sex, pop, cats, *, ext_pop=None, title=None):
    """Literacy: cats, Total, % literate, W N, U N."""
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, title or f"Literacy: {who}", n + 4, cols, population=pop, sex=sex,
                     age_group="15-49", sections={EXT: ext_pop} if ext_pop else None)


def pages_from(health_mod, path: str) -> list[list[str]]:
    """The health round's own page lines (its reader + fixes), else the engine's."""
    for fn in ("_pages", "_read_pages"):
        if hasattr(health_mod, fn):
            return getattr(health_mod, fn)(path)
    if hasattr(health_mod, "_clean_pages"):
        return health_mod._clean_pages(_dhs.read_pdf_lines(path))
    return _dhs.read_pdf_lines(path)


def parse_pages(pages, specs, survey, period, reference_period, *, men_tables=(), ext_hi=None,
                subs=None, relabel=None, headings=None, wrapped=None, survey_type="dhs"):
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in pages]
    pages = _apply_subs(pages, subs)
    if men_tables:
        pages = _men_extension(pages, men_tables, ext_hi)
    recs = _relabel(_records(pages, specs, "dhs", headings, wrapped, None, None), relabel)
    df = to_education(recs, survey, period, reference_period, survey_type)
    if ext_hi:
        ext = df["population"] == f"Men age 15-{ext_hi}"
        df.loc[ext & (df["breakdown"] == "total"), "age_group"] = f"15-{ext_hi}"
    return df

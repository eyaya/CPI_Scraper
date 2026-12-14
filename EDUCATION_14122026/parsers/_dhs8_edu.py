"""Helper: the standard DHS-8 education tables, parameterised per round.

DHS-8 final reports (ICF-typeset, 2022 onwards) print the same nine education
tables -- the Ghana DHS 2022 pilot (ghana_dhs_2022_edu.py) reads them with
hand-written specs. Rounds differ only in table numbers, the official school
ages, the attainment/literacy categories, whether the household tables carry a
"Don't know" column, and how far the men's extension sample runs (15-54 or
15-59). This module builds the specs from those parameters so a round module is
configuration only. A helper (leading "_"), not a round: it defines no PARSERS.

    from ._dhs8_edu import hh_attainment, attendance, organised_learning, \
        resp_attainment, literacy, parse_dhs8

The men's extension rows ("Total 15-49", "50-54"/"50-59", "Total 15-54"/"15-59")
are handled ON THE MEN'S TABLE PAGES ONLY (the household tables print a 50-54
age row of their own): "Total 15-49" becomes the table's Total, and a section
line is inserted before the extension rows so they are read under their own
population ("Men age 15-54"). No figure is changed.
"""
from __future__ import annotations

import re

from indicators.health.parsers import dhs_report as _dhs

from ._survey_edu import (OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol,
                          to_education)

STD_ATT = ["No education", "Some primary", "Completed primary", "Some secondary",
           "Completed secondary", "More than secondary"]
STD_LIT = ["Higher than secondary schooling", "Can read a whole sentence",
           "Can read part of a sentence", "Cannot read at all",
           "No card with required language", "Blind/visually impaired"]
EXT = "EXTENDED MEN SAMPLE"


def hh_attainment(table, sex, pop, *, cats=STD_ATT, dk=True, age="6+",
                  title=None):
    """Household-population attainment: cats [+ Don't know], Total, Number, Median."""
    n = len(cats) + (1 if dk else 0)
    base = n + 1
    cols = [ecol(i, "attainment", category=c, base=base) for i, c in enumerate(cats)]
    if dk:
        cols.append(ecol(len(cats), "attainment", category="Don't know", base=base))
    cols.append(ecol(n + 2, "median_years_schooling", base=base))
    title = title or ("Educational attainment of the female household population" if sex == "female"
                      else "Educational attainment of the male household population")
    return TableSpec(table, title, n + 3, cols, population=pop, sex=sex, age_group=age)


def attendance(table, pri_ages, sec_ages, *, pri_pop=None, sec_pop=None,
               title="School attendance ratios", pri="PRIMARY SCHOOL", sec="SECONDARY SCHOOL"):
    """NAR (M, F, T, GPI) | GAR (M, F, T, GPI), one spec per level section."""
    pri_pop = pri_pop or f"De facto household population of primary school age ({pri_ages} years)"
    sec_pop = sec_pop or f"De facto household population of secondary school age ({sec_ages} years)"
    out = []
    for section, skip, pop, lvl, ages in ((pri, sec, pri_pop, "primary", pri_ages),
                                          (sec, pri, sec_pop, "secondary", sec_ages)):
        cols = []
        for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
            cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                     ecol(off + 2, topic, lvl),
                     ecol(off + 3, "gender_parity_index", lvl,
                          population=f"Ratio of female to male {r}, {lvl} school-age "
                                     f"population ({ages} years)")]
        out.append(TableSpec(table, title, 8, cols, sections={section: pop},
                             skip_sections=(skip,), age_group=ages))
    return out


def organised_learning(table, age, *, pop=None, title="Participation rate in organised learning"):
    """ECE programme, Primary school, Neither, Total, Adjusted NAR, Number."""
    pop = pop or (f"Children age {age} at the beginning of the school year "
                  "(1 year younger than the official primary school entry age)")
    return TableSpec(table, title, 6,
                     [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
                      ecol(1, "current_attendance", category="Primary school", base=5),
                      ecol(2, "current_attendance",
                           category="Neither early childhood education nor primary school", base=5),
                      ecol(4, "early_learning_participation", "pre_primary", base=5)],
                     population=pop, age_group=str(age))


def resp_attainment(table, sex, pop, *, cats=STD_ATT, median=True, ext_pop=None, title=None):
    """Women's/men's attainment: cats, Total, Median, Number (Median omitted if
    the column is not a median, e.g. a header printed 'Mean years')."""
    n = len(cats)
    cols = [ecol(i, "attainment", category=c, base=n + 2) for i, c in enumerate(cats)]
    if median:
        cols.append(ecol(n + 1, "median_years_schooling", base=n + 2))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, title or f"Educational attainment: {who}", n + 3, cols,
                     population=pop, sex=sex, age_group="15-49",
                     sections={EXT: ext_pop} if ext_pop else None)


def literacy(table, sex, pop, *, cats=STD_LIT, ext_pop=None, title=None):
    """Literacy: cats, Total, % literate, Number."""
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, title or f"Literacy: {who}", n + 3, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={EXT: ext_pop} if ext_pop else None)


_D = r"[^\d\s]"   # the dash between ages, whatever glyph the PDF used


def _men_extension(pages, men_tables, ext_hi):
    """Rewrite the extension rows on the pages that carry a men's table."""
    titles = [re.compile(r"^Table " + re.escape(t) + r"\s") for t in men_tables]
    total49 = re.compile(rf"^Total 15{_D}49 ")
    # ext_hi None: the men's tables print only "Total 15-49" (no extension rows)
    row_ext = re.compile(rf"^50{_D}{ext_hi}(?= )" if ext_hi else r"(?!)")
    tot_ext = re.compile(rf"^Total 15{_D}{ext_hi} " if ext_hi else r"(?!)")
    hits = 0
    out = []
    for pg in pages:
        if not any(t.match(l) and "...." not in l for t in titles for l in pg):
            out.append(pg)
            continue
        new, opened = [], False
        for line in pg:
            if total49.match(line):
                line = total49.sub("Total ", line)
                opened = False
                hits += 1
            elif row_ext.match(line) and not opened:
                new += [EXT, "Age"]
                opened = True
                line = row_ext.sub(f"50-{ext_hi}", line)
            elif tot_ext.match(line):
                if not opened:
                    new.append(EXT)
                line = tot_ext.sub("Total ", line)
                opened = False
            new.append(line)
        out.append(new)
    if hits < len(men_tables):
        raise ValueError(f"men's extension: 'Total 15-49' found {hits}x for {men_tables}")
    return out


def parse_dhs8(path, specs, survey, period, reference_period, *, men_tables=(), ext_hi=None,
               subs=None, relabel=None, headings=None, wrapped=None, lang="en",
               survey_type="dhs"):
    # "a" (median omitted) is optional: not every round prints one.
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in _dhs.read_pdf_lines(path, lang=lang)]
    pages = _apply_subs(pages, subs)
    if men_tables:
        pages = _men_extension(pages, men_tables, ext_hi)
    recs = _relabel(_records(pages, specs, "dhs", headings, wrapped, None, None), relabel)
    df = to_education(recs, survey, period, reference_period, survey_type)
    if ext_hi:
        ext = df["population"] == f"Men age 15-{ext_hi}"
        df.loc[ext & (df["breakdown"] == "total"), "age_group"] = f"15-{ext_hi}"
    return df

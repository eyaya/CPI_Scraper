"""Helper for the francophone Central-Africa education rounds (fr-central group).

Not a round (leading "_"). Sits on top of `_survey_edu` (imported, never
edited) and adds what the French EDS / MICS reports of Cameroon, Chad, CAR,
Congo, DR Congo, Gabon, Burundi, Madagascar, Comoros, Djibouti and Tunisia
share:

* `parse_pages(pages, specs, ...)`: the `_survey_edu` record path, but on pages
  the caller has already prepared -- several of these reports need the health
  module's own page clean-up (margin words, "À suivre…", wrapped headings)
  BEFORE the tables are located, which `parse_dhs` / `parse_mics` cannot take.
  A `post(record) -> record | None` hook repairs individual rows.
* `men_extension(r)`: the DHS men's tables end "Ensemble 15-49", "50-59",
  "Ensemble 15-59". The first is the national row; the other two are the
  extended men's sample, kept under population "Men age 15-59".
* `special_areas(names)`: a post hook keeping sub-domains printed inside the
  region list (Antananarivo / "Analamanga sans Antananarivo") out of `region`.
* French EDS spec builders for the four standard education tables.
* FR_HEADINGS: French group headings of the education tables.
"""
from __future__ import annotations

import re

from ._survey_edu import (TableSpec, _apply_subs, _records, _relabel, ecol,  # noqa: F401
                          to_education)

FR_HEADINGS = {
    "groupe d'âges": "age", "groupe d'âge": "age", "âge": "age",
    "âge au début de l'année scolaire": "age",
    "sexe": "sex", "résidence": "residence", "milieu de résidence": "residence",
    "région": "region", "province": "region", "département": "region",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "quintile du bien-être économique": "wealth_quintile",
    "quintiles du bien-être économique": "wealth_quintile",
    "indice de bien-être économique": "wealth_quintile",
    "niveau d'instruction": "education", "niveau d'instruction de la mère": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "sexe du chef de ménage": "household_head_sex",
}

PRIMARY_FR = "NIVEAU PRIMAIRE"
SECONDARY_FR = "NIVEAU SECONDAIRE"


def parse_pages(pages, specs, survey, period, reference_period, *, kind="dhs",
                survey_type=None, data_owner="nso", headings=None, wrapped=None,
                fixes=None, end_patterns=None, subs=None, relabel=None, post=None, drop=None):
    """`drop`: regexes of whole lines to remove (footnotes the engine does not
    recognise as a table end, e.g. "1 A achevé avec succès 5 classes ...").
    Every pattern must remove at least one line."""
    if drop:
        rx = [re.compile(p) for p in drop]
        used = [0] * len(rx)
        new = []
        for pg in pages:
            keep = []
            for line in pg:
                hit = [k for k, p in enumerate(rx) if p.search(line)]
                for k in hit:
                    used[k] += 1
                if not hit:
                    keep.append(line)
            new.append(keep)
        unused = [drop[k] for k, n in enumerate(used) if n == 0]
        if unused:
            raise ValueError(f"drop pattern(s) never matched: {unused}")
        pages = new
    pages = _apply_subs(pages, subs)
    recs = _records(pages, specs, kind, {**FR_HEADINGS, **(headings or {})}, wrapped, fixes,
                    end_patterns)
    if post is not None:
        posts = post if isinstance(post, (list, tuple)) else [post]
        out = []
        for r in recs:
            for p in posts:
                r = p(r)
                if r is None:
                    break
            if r is not None:
                out.append(r)
        recs = out
    recs = _relabel(recs, relabel)
    return to_education(recs, survey, period, reference_period, survey_type or kind, data_owner)


_ENS = re.compile(r"^(?:Ensemble|Total)\s+15\s*[–-]\s*(49|59|54|64)$")
_EXT = re.compile(r"^(50|55)\s*[–-]\s*(59|54|64)$")


def men_extension(r):
    """'Ensemble 15-49' -> national; '50-59' / 'Ensemble 15-59' -> '<Men|Women> age 15-59'.

    Named for the usual case (the extended men's sample); it applies to women
    too where a report interviews them beyond 49 (Gabon: 15-64)."""
    v = r["breakdown_value"]
    who = r["population"].split(" age ")[0]
    if who not in ("Men", "Women"):
        return r
    m = _ENS.match(v)
    if m and m.group(1) == "49":
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
    elif m:
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", population=f"{who} age 15-{m.group(1)}",
                 age_group=f"15-{m.group(1)}")
    elif _EXT.match(v):
        upper = _EXT.match(v).group(2)
        r.update(breakdown="age", breakdown_label="Groupe d'âges", age_group=v.replace("–", "-"),
                 geography="Total country", population=f"{who} age 15-{upper}")
    return r


def special_areas(names):
    names = set(names)

    def _p(r):
        if r["breakdown"] == "region" and r["breakdown_value"] in names:
            r.update(breakdown="special_area", geography="Total country")
        return r
    return _p


# ------------------------------------------------------------------ builders
def hh_attainment(table, title, sex, pop, cats, *, dk=True, median=True, order="dk_total_n_med",
                  age_group="6+", header_end=None, sections=None):
    """Household population attainment (DHS 2.x.1/2.x.2).

    order "dk_total_n_med": cats..., [DK], Total, N, Median (DHS-7/8 French);
    order "dk_total_med_n": cats..., [DK], Total, Median, N.
    """
    k = len(cats)
    cols = [ecol(i, "attainment", category=c) for i, c in enumerate(cats)]
    i = k
    if dk:
        cols.append(ecol(i, "attainment", category="Don't know/missing"))
        i += 1
    total = i
    if order == "dk_total_n_med":
        n, med = total + 1, total + 2
    else:
        med, n = total + 1, total + 2
    for c in cols:
        c.base = n
    if median:
        cols.append(ecol(med, "median_years_schooling", base=n))
    ncols = total + (3 if median else 2)
    kw = dict(population=pop, sex=sex, age_group=age_group, sections=sections)
    if header_end:
        kw["header_end"] = header_end
    return TableSpec(table, title, ncols, cols, **kw)


def attendance(table, title, section, skip, pop, lvl, ages, gpi_pop, *, header_end=None):
    """DHS-7/8 attendance ratios: NAR M, F, T, GPI | GAR M, F, T, GPI (one section)."""
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl, population=gpi_pop.format(r=r))]
    kw = dict(sections={section: pop}, skip_sections=(skip,), age_group=ages)
    if header_end:
        kw["header_end"] = header_end
    return TableSpec(table, title, 8, cols, **kw)


def resp_attainment(table, title, sex, pop, cats, *, order="total_med_n", header_end=None,
                    age_group="15-49"):
    """Women's / men's attainment: cats..., Total, Median, N (DHS-7/8)."""
    k = len(cats)
    if order == "total_med_n":
        med, n = k + 1, k + 2
    else:
        n, med = k + 1, k + 2
    cols = [ecol(i, "attainment", category=c, base=n) for i, c in enumerate(cats)]
    cols.append(ecol(med, "median_years_schooling", base=n))
    kw = dict(population=pop, sex=sex, age_group=age_group)
    if header_end:
        kw["header_end"] = header_end
    return TableSpec(table, title, k + 3, cols, **kw)


def literacy(table, title, sex, pop, cats, *, header_end=None, age_group="15-49"):
    """Women's / men's literacy: cats..., Total, % literate, N."""
    k = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=k + 2) for i, c in enumerate(cats)]
    cols.append(ecol(k + 1, "literacy_rate", base=k + 2))
    kw = dict(population=pop, sex=sex, age_group=age_group)
    if header_end:
        kw["header_end"] = header_end
    return TableSpec(table, title, k + 3, cols, **kw)

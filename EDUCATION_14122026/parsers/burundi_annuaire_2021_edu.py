"""Burundi INSBU Annuaire Statistique 2021, chapter 7 Enseignement -> education
rows. Same PDF the public-debt indicator retains (indicators/public_debt/
source_data/Burundi/INSBU_Annuaire_2021.pdf), read in place.

INSBU (the NSO) publishes the tables; the source line is the Ministry's
"Annuaire Statistique Scolaire": data_owner nso, survey_type admin. School
year "2010-2011" -> period 2010. Space thousands separators are split into the
expected number of columns (see _dj_edu.split_k).

Read:
  7.01  pre-school: pupils (total; the girls / boys lines print 3 values for
        4 years and cannot be aligned -- not read), gross pre-school enrolment
        ratio total / girls / boys, pupil-educator ratio, 2017-18 to 2020-21
  7.02  basic education (fondamental, 9 grades): pupils total / girls / boys
        and pupil-teacher ratio
  7.07  post-basic (post-fondamental): pupils total / girls / boys and
        pupil-teacher ratio
SELF-CONTRADICTIONS WITHHELD:
  * basic enrolment (and its sex split) is kept only where 7.02 equals the
    provincial Total of 7.05 (2011-12, 2012-13, 2014-15, 2015-16, 2018-19);
    the other years print two different national totals;
  * post-basic enrolment and its pupil-teacher ratio are kept only for
    2010-11 to 2014-15: from 2015-16 the 7.07 totals differ from 7.06's
    "Total général" in every year (e.g. 265,719 vs 231,004).
Added 2026-12-12: pupils per classroom ("Ratio élèves/salle de classe", as
printed: pre-school 2017-18 to 2020-21, basic all years, post-basic 2010-11 to
2014-15 like its other post-basic figures) and new entrants to the first
grade of basic education ("Nouveaux inscrits", total / girls / boys, all
years -- no other table prints them, so nothing contradicts them).
Checks: girls + boys = total on every kept year.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _dj_edu as D
from indicators.education.parsers import _eaf_edu as E

SURVEY = "Burundi Education Statistics (INSBU Annuaire Statistique)"
POP = {
    "pre": "Pupils enrolled in pre-school education",
    "pre_ger": "Pre-school-age population",
    "pre_ptr": "Pupils per educator, pre-school",
    "bas": "Pupils enrolled in basic education (enseignement fondamental, grades 1-9)",
    "bas_ptr": "Pupils per teacher, basic education (fondamental)",
    "pb": "Pupils enrolled in post-basic education (post-fondamental)",
    "pb_ptr": "Pupils per teacher, post-basic education (post-fondamental)",
    "pre_pcr": "Pupils per classroom, pre-school",
    "bas_pcr": "Pupils per classroom, basic education (fondamental)",
    "pb_pcr": "Pupils per classroom, post-basic education (post-fondamental)",
    "bas_new": "New entrants to the first grade of basic education (fondamental)",
}


def _years(line):
    return [int(a) for a, _ in re.findall(r"(20\d\d)-(20\d\d)", line)]


def _row(lines, label_re, k, start=0):
    pat = re.compile(label_re)
    for i in range(start, len(lines)):
        m = pat.match(lines[i])
        if m:
            rest = lines[i][m.end():].replace("%", "").replace(",", ".").strip()
            if "." in rest:
                v = [float(x) for x in rest.split()]
                if len(v) != k:
                    raise ValueError(f"{label_re}: {v}")
                return v, i
            return D.split_k(rest, k), i
    raise ValueError(f"row {label_re!r} not found")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(138, 146)]
    rows = []

    def add(topic, level, key, sex, y, v, measure, unit, tab):
        rows.append(E.rec(SURVEY, topic, level, POP[key], sex, y, f"{y}-{y + 1}", measure, v, unit, tab))

    t = E.table(tx, r"^Tableau 7\.01\.")
    yrs = _years(next(l for l in t if l.startswith("Indicateurs")))
    v, i = _row(t, r"^Elèves du préscolaire", len(yrs))
    for y, x in zip(yrs, v):
        add("enrolment", "pre_primary", "pre", "total", y, x, "count", "persons", "Tableau 7.01")
    g, i = _row(t, r"^Taux brut de prescolarisation", len(yrs), i)
    gf, _ = _row(t, r"^dont : Filles", len(yrs), i)
    gm, _ = _row(t, r"^Garçons", len(yrs), i)
    for sex, vals in (("total", g), ("female", gf), ("male", gm)):
        for y, x in zip(yrs, vals):
            add("gross_enrolment_ratio", "pre_primary", "pre_ger", sex, y, x, "rate", "percent", "Tableau 7.01")
    v, _ = _row(t, r"^Ratio élèves/Educateurs", len(yrs))
    for y, x in zip(yrs, v):
        add("pupil_teacher_ratio", "pre_primary", "pre_ptr", "total", y, x, "ratio", "ratio", "Tableau 7.01")
    v, _ = _row(t, r"^Ratio élèves/ ?salle de classe", len(yrs))
    for y, x in zip(yrs, v):
        add("pupils_per_classroom", "pre_primary", "pre_pcr", "total", y, x, "ratio", "ratio", "Tableau 7.01")

    t = E.table(tx, r"^Tableau 7\.02\.")
    yrs = _years(next(l for l in t if l.startswith("Indicateurs")))
    tot, i = _row(t, r"^Elèves du fondamental", len(yrs))
    fil, _ = _row(t, r"^dont : Filles", len(yrs), i)
    gar, _ = _row(t, r"^Garçons", len(yrs), i)
    ptr, _ = _row(t, r"^Ratio élèves/Maître", len(yrs))
    pcr, _ = _row(t, r"^Ratio élèves/ ?salle de classe", len(yrs))
    new, k = _row(t, r"^Nouveaux inscrits", len(yrs))
    nfil, _ = _row(t, r"^dont : Filles", len(yrs), k)
    ngar, _ = _row(t, r"^Garçons", len(yrs), k)
    for j, y in enumerate(yrs):
        add("pupils_per_classroom", "basic", "bas_pcr", "total", y, pcr[j], "ratio", "ratio", "Tableau 7.02")
        if nfil[j] + ngar[j] != new[j]:
            raise ValueError(f"7.02 {y}: new entrants girls + boys != total")
        for sex, x in (("total", new[j]), ("female", nfil[j]), ("male", ngar[j])):
            add("new_entrants_first_grade", "basic", "bas_new", sex, y, x, "count", "persons", "Tableau 7.02")
    t5 = E.table(tx, r"^Tableau 7\.05\.")
    prov_tot, _ = _row(t5, r"^Total", len(yrs))
    for j, y in enumerate(yrs):
        add("pupil_teacher_ratio", "basic", "bas_ptr", "total", y, ptr[j], "ratio", "ratio", "Tableau 7.02")
        if tot[j] != prov_tot[j]:
            continue
        if fil[j] + gar[j] != tot[j]:
            raise ValueError(f"7.02 {y}: girls + boys != total")
        for sex, x in (("total", tot[j]), ("female", fil[j]), ("male", gar[j])):
            add("enrolment", "basic", "bas", sex, y, x, "count", "persons", "Tableau 7.02")

    t = E.table(tx, r"^Tableau 7\.07\.")
    yrs = _years(next(l for l in t if l.startswith("Indicateurs")))
    tot, i = _row(t, r"^Elèves du post-fondamental", len(yrs))
    fil, _ = _row(t, r"^dont : Filles", len(yrs), i)
    gar, _ = _row(t, r"^Garçons", len(yrs), i)
    ptr, _ = _row(t, r"^Ratio élèves/Maître", len(yrs))
    pcr, _ = _row(t, r"^Ratio élèves/Salle de classe", len(yrs))
    for j, y in enumerate(yrs):
        if y > 2014:
            continue
        if fil[j] + gar[j] != tot[j]:
            raise ValueError(f"7.07 {y}: girls + boys != total")
        for sex, x in (("total", tot[j]), ("female", fil[j]), ("male", gar[j])):
            add("enrolment", "secondary", "pb", sex, y, x, "count", "persons", "Tableau 7.07")
        add("pupil_teacher_ratio", "secondary", "pb_ptr", "total", y, ptr[j], "ratio", "ratio", "Tableau 7.07")
        add("pupils_per_classroom", "secondary", "pb_pcr", "total", y, pcr[j], "ratio", "ratio", "Tableau 7.07")
    return pd.DataFrame(rows)


PARSERS = {"burundi_annuaire_2021_edu": parse}
SOURCE_FILE = "indicators/public_debt/source_data/Burundi/INSBU_Annuaire_2021.pdf"
CHECKS = {
    ("enrolment", "basic", POP["bas"], "total", "Total", "2018"): 2480260,
    ("enrolment", "basic", POP["bas"], "female", "Total", "2011"): 984114,
    ("pupil_teacher_ratio", "basic", POP["bas_ptr"], "total", "Total", "2020"): 51,
    ("gross_enrolment_ratio", "pre_primary", POP["pre_ger"], "female", "Total", "2020"): 13.6,
    ("enrolment", "secondary", POP["pb"], "total", "Total", "2013"): 475679,
    ("enrolment", "pre_primary", POP["pre"], "total", "Total", "2017"): 107591,
    ("new_entrants_first_grade", "basic", POP["bas_new"], "total", "Total", "2010"): 333138,
    ("new_entrants_first_grade", "basic", POP["bas_new"], "female", "Total", "2020"): 206747,
    ("pupils_per_classroom", "basic", POP["bas_pcr"], "total", "Total", "2016"): 59,
    ("pupils_per_classroom", "pre_primary", POP["pre_pcr"], "total", "Total", "2020"): 58,
}

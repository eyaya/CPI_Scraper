"""Gabon DGSEE, Annuaire statistique du Gabon 2001-2007, chapter IV.2
education -> education rows. NSO's own file via its Wayback `id_` capture
(stat-gabon.org/documents/PDF/Donnees stat/Compteannuaire/Ann0107d.pdf).

DGSEE (the NSO) publishes the table; source lines MEN and MESRIT. data_owner
nso, survey_type admin, survey "Gabon Education Statistics (DGSEE Annuaire)".
period = first year of the school year.

Read: Tableau IV.2.1.4 "Population scolarisée", school years 2001/02 to
2007/08 (7 columns, ".." = not available):
  * enseignement préprimaire -- footnote 1: only the schools run by the
    Ministry of Social Affairs (the national-education pre-schools are not
    available) -- kept, with the coverage in the population label;
  * enseignement primaire, total / filles / garçons (girls + boys = total
    checked per year);
  * enseignement universitaire -- footnote 2: USTM not included.
Thousands are space-grouped ("279 868"); a row is read as 7 cells, the unique
grouping that yields 7 cells. The secondary rows print no figure.
Added 2026-12-12: Baccalauréat pass rates 2002/03-2007/08 (see _bac). The
lower-secondary exam table IV.2.7.1 (BEPC, CAP, BET, BT, BP) and the 6ème
entrance exam IV.2.3.1 print ".." in every cell -- nothing to read.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Gabon Education Statistics (DGSEE Annuaire)"
_YEARS = ("2001/02", "2002/03", "2003/04", "2004/05", "2005/06", "2006/07", "2007/08")
_PRE = "Children enrolled in pre-primary schools run by the Ministry of Social Affairs only"
_PRI = "Pupils enrolled in primary education"
_UNI = "Students enrolled in university education (excluding USTM)"


def _cells(tokens, n):
    """All readings of tokens as n cells (".." or an integer of 1-2 tokens)."""
    if n == 0:
        if not tokens:
            yield []
        return
    if not tokens:
        return
    if tokens[0] == "..":
        for rest in _cells(tokens[1:], n - 1):
            yield [None] + rest
        return
    for rest in _cells(tokens[1:], n - 1):
        yield [int(tokens[0])] + rest
    if len(tokens) >= 2 and re.fullmatch(r"\d{3}", tokens[1]) and len(tokens[0]) <= 3:
        for rest in _cells(tokens[2:], n - 1):
            yield [int(tokens[0] + tokens[1])] + rest


def _row(line):
    toks = line.split()
    ok = {tuple(c) for c in _cells(toks, 7)}
    if len(ok) != 1:
        raise ValueError(f"row {line!r}: {len(ok)} readings")
    return list(ok.pop())


def _rec(level, pop, sex, ay, value):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual", "measure": "count",
        "value": value, "unit": "persons", "base_n": "", "flag": "", "table_ref": "Tableau IV.2.1.4",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        t = next(x for x in (pdf.pages[i].extract_text() or "" for i in range(110, 135))
                 if "Tableau IV.2.1.4 : Population scolarisée" in x)
    lines = [l.strip() for l in t.split("Tableau IV.2.1.4 : Population scolarisée")[1].splitlines()]
    pre = _row(re.sub(r"^Enseignement préprimaire1 ", "", next(l for l in lines if l.startswith("Enseignement préprimaire"))))
    k = next(i for i, l in enumerate(lines) if l.startswith("Enseignement primaire"))
    pri = _row(lines[k].replace("Enseignement primaire", "", 1))
    fil = _row(lines[k + 1].replace("Filles", "", 1))
    gar = _row(lines[k + 2].replace("Garçons", "", 1))
    uni = _row(re.sub(r"^Enseignement universitaire2 ", "", next(l for l in lines if l.startswith("Enseignement universitaire"))))
    rows = []
    for j, ay in enumerate(_YEARS):
        if pri[j] is not None:
            if fil[j] is None or gar[j] is None or fil[j] + gar[j] != pri[j]:
                raise ValueError(f"primary {ay}: girls + boys != total")
            rows += [_rec("primary", _PRI, "total", ay, pri[j]), _rec("primary", _PRI, "female", ay, fil[j]),
                     _rec("primary", _PRI, "male", ay, gar[j])]
        if pre[j] is not None:
            rows.append(_rec("pre_primary", _PRE, "total", ay, pre[j]))
        if uni[j] is not None:
            rows.append(_rec("tertiary", _UNI, "total", ay, uni[j]))
    rows += _bac(local_path)
    return pd.DataFrame(rows)


_BAC = [("Résultats d'ensemble", "Baccalauréat, résultats d'ensemble"),
        ("Série A", "Baccalauréat classique, série A"), ("Série B", "Baccalauréat classique, série B"),
        ("Série C", "Baccalauréat classique, série C"), ("Série D", "Baccalauréat classique, série D"),
        ("Série E", "Baccalauréat classique, série E"),
        ("Total baccalauréats classiques", "Baccalauréats classiques, total"),
        ("Série F", "Baccalauréat technique, série F"), ("Série G", "Baccalauréat technique, série G"),
        ("Série MI", "Baccalauréat technique, série MI"),
        ("Total baccalauréats techniques", "Baccalauréats techniques, total")]


def _rates(s):
    return [None if c == ".." else float(c.replace(",", ".")) for c in s.split()]


def _bac(local_path):
    """Tableaux IV.2.8.1 / IV.2.8.1.1 / IV.2.8.2 (source ONB, the Baccalauréat
    office): pass rate ("Taux de réussite en %") of the Baccalauréat overall,
    of the classical series A-E and their total, and of the technical series F,
    G, MI and their total, 2002/03-2007/08 (2001/02 not available). Category =
    the exam as printed. A block's rates are kept only when some reading of its
    space-grouped "Présentés" / "Admis" counts reproduces every printed rate
    within 0.15 points (a consistency check; no rate is computed)."""
    with pdfplumber.open(local_path) as pdf:
        text = "\n".join(pdf.pages[i].extract_text() or "" for i in range(130, 137))
    lines = [l.strip() for l in text.splitlines()]
    rows, n = [], 0
    for k, l in enumerate(lines):
        for label, cat in _BAC:
            if not l.startswith(f"{label} Présentés "):
                continue
            pres = l[len(label) + len(" Présentés "):]
            adm = lines[k + 1]
            rate = lines[k + 2]
            if not (adm.startswith("Admis ") and rate.startswith("Taux de réussite en % ")):
                raise ValueError(f"{label}: block layout")
            r = _rates(rate[len("Taux de réussite en % "):])
            if len(r) != 7:
                raise ValueError(f"{label}: {len(r)} rate cells")
            ok = False
            for p in _cells(pres.split(), 7):
                for a in _cells(adm[len("Admis "):].split(), 7):
                    if all(rv is None or (pv and av is not None and abs(av / pv * 100 - rv) <= 0.15)
                           for pv, av, rv in zip(p, a, r)):
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                raise ValueError(f"{label}: printed rates do not match the printed counts")
            for ay, v in zip(_YEARS, r):
                if v is None:
                    continue
                rec = _rec("upper_secondary", f"Candidates sitting the Baccalauréat ({cat})", "total", ay, v)
                rec.update(topic="exam_pass_rate", category=cat, measure="rate", unit="percent",
                           table_ref="Tableaux IV.2.8.1-IV.2.8.2 (source ONB)")
                rows.append(rec)
            n += 1
    if n != len(_BAC):
        raise ValueError(f"{n} Baccalauréat blocks read")
    return rows


PARSERS = {"gabon_annuaire_2001_2007_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Gabon/gabon_annuaire_statistique_2001_2007.pdf"
CHECKS = {
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the Baccalauréat (Baccalauréat, résultats d'ensemble)",
     "total", "Baccalauréat, résultats d'ensemble", "2005"): 51.5,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the Baccalauréat (Baccalauréat technique, série MI)",
     "total", "Baccalauréat technique, série MI", "2005"): 92.4,
    ("enrolment", "primary", _PRI, "total", "Total", "2002"): 279868,
    ("enrolment", "primary", _PRI, "female", "Total", "2005"): 139251,
    ("enrolment", "pre_primary", _PRE, "total", "Total", "2007"): 3811,
    ("enrolment", "tertiary", _UNI, "total", "Total", "2001"): 6442,
}

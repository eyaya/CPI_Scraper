"""Shared reader for the Mauritania "Annuaire Statistique" (Office National de la
Statistique, now ANSADE), chapter 5 EDUCATION (helper, not a round).

Bilingual French/Arabic text PDF. Each edition prints the last 2-3 school
years in three tables (source line: Direction des Stratégies, de la
Planification et de la Coopération / Ministère de l'Education Nationale;
published by the NSO -> data_owner nso, survey_type admin):
  TABLEAU 5.1  fundamental (primary) education efficiency indicators, % :
               gross enrolment ratio, gross intake ratio to 1AF, retention rate
               to 6AF, repetition rate, net enrolment ratio -- each with Filles
               / Garçons sub-rows;
  TABLEAU 5.2  fundamental education summary: pupils by sex (total, boys, girls);
  TABLEAU 5.3  secondary education summary: pupils by sex.
The gross intake ratio to 1AF is emitted as gross_intake_ratio_first_grade.
Thousands are printed with a SPACE ("627 710"), so the figures are assigned to
the year columns by their x position on the page (pdfplumber words), never by
splitting the text. "…" (not available) is skipped.

Editions overlap; every edition module reads only the school years no later
edition prints (`keep`). School year "2018-2019" -> period 2018.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Mauritania Education Statistics (ONS/ANSADE Annuaire statistique)"
_YR = re.compile(r"^(20\d\d)-(20\d\d)$")
_NUMTOK = re.compile(r"^\d+(?:[.,]\d+)?$")

RATES = {  # printed label prefix -> (topic, population)
    "Taux brut de scolarisation": ("gross_enrolment_ratio",
                                   "Pupils in fundamental education per 100 children of official primary age"),
    "Taux net de scolarisation": ("net_enrolment_ratio",
                                  "Children of official primary age enrolled in fundamental education"),
    "Taux brut d'admission": ("gross_intake_ratio_first_grade",
                              "New entrants to the 1st year of fundamental education (1AF) per 100 children of entry age"),
    "Taux de retention": ("survival_rate", "Pupils of a cohort reaching the 6th year of fundamental education (6AF)"),
    "Taux de rétention": ("survival_rate", "Pupils of a cohort reaching the 6th year of fundamental education (6AF)"),
    "Taux de redoublement": ("repetition_rate", "Pupils in fundamental education"),
}
POP_PRI = "Pupils enrolled in fundamental (primary) education"
POP_SEC = "Pupils enrolled in secondary education (general)"


def _lines(page):
    """[(top, [(x_center, text)])] grouped by line."""
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
    rows = {}
    for w in words:
        key = round(w["top"] / 3)
        rows.setdefault(key, []).append(((w["x0"] + w["x1"]) / 2, w["x0"], w["text"]))
    return [(k, sorted(v, key=lambda t: t[1])) for k, v in sorted(rows.items())]


def _table(pages, tid):
    """(years [(x, period, ref)], [(label, [value per year or None])]) of TABLEAU tid."""
    for page in pages:
        lines = _lines(page)
        texts = [" ".join(t for _, _, t in ws) for _, ws in lines]
        start = next((i for i, t in enumerate(texts) if re.search(rf"TABLEAU\s+{re.escape(tid)}\s*:", t)), None)
        if start is None:
            continue
        hdr = next(i for i in range(start, len(lines)) if sum(bool(_YR.match(t)) for _, _, t in lines[i][1]) >= 2)
        years = []
        for xc, _, t in lines[hdr][1]:
            m = _YR.match(t)
            if m:
                years.append((xc, m.group(1), t))
        out = []
        for i in range(hdr + 1, len(lines)):
            ws = lines[i][1]
            txt = texts[i]
            if txt.startswith("Source") or re.search(r"TABLEAU\s+\d", txt):
                break
            # French label = leading non-numeric words left of the first year column
            left = min(x for x, _, _ in years) - 40
            label = " ".join(t for xc, x0, t in ws if x0 < left and not _NUMTOK.match(t) and t != "…").strip()
            label = re.sub(r"\s*:\s*$", "", label)
            if not label:
                continue
            vals = []
            for yx, _, _ in years:
                near = [(xc, t) for xc, x0, t in ws if x0 >= left and (_NUMTOK.match(t) or t == "…")]
                col = [t for xc, t in near if min(years, key=lambda y: abs(y[0] - xc))[0] == yx]
                if not col or col == ["…"] or "…" in col:
                    vals.append(None)
                else:
                    vals.append(float("".join(col).replace(",", ".")) if any("." in c or "," in c for c in col)
                                else int("".join(col)))
            if any(v is not None for v in vals):
                out.append((label, vals))
        return [(p, r) for _, p, r in years], out
    raise ValueError(f"TABLEAU {tid} not found")


def _rec(topic, level, pop, sex, period, ref, measure, value, unit, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": period, "reference_period": ref, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse_edition(path, keep, edition):
    with pdfplumber.open(path) as pdf:
        pages = [p for p in pdf.pages if "TABLEAU 5." in (p.extract_text() or "")]
        out = []
        # 5.1 rates: a rate row, then Filles / Garçons sub-rows
        years, rows = _table(pages, "5.1")
        cur = None
        for label, vals in rows:
            key = next((k for k in RATES if label.startswith(k)), None)
            if key:
                cur, sex = RATES[key], "total"
            elif label.startswith("Filles") and cur:
                sex = "female"
            elif label.startswith("Gar") and cur:
                sex = "male"
            else:
                cur = None
                continue
            topic, pop = cur
            for (per, ref), v in zip(years, vals):
                if per in keep and v is not None:
                    out.append(_rec(topic, "primary", pop, sex, per, ref, "rate", v, "percent",
                                    f"{edition}, Tableau 5.1"))
        # 5.2 / 5.3 pupils by sex
        for tid, level, pop in (("5.2", "primary", POP_PRI), ("5.3", "secondary", POP_SEC)):
            years, rows = _table(pages, tid)
            i = next(k for k, (lab, _) in enumerate(rows) if lab.startswith("Elèves par sexe"))
            got = {"total": rows[i][1]}
            for lab, vals in rows[i + 1:i + 3]:
                got["male" if lab.startswith("Gar") else "female" if lab.startswith("Filles") else lab] = vals
            if set(got) != {"total", "male", "female"}:
                raise ValueError(f"{edition} {tid}: pupils-by-sex rows {sorted(got)}")
            for k, (per, ref) in enumerate(years):
                t, m, f = got["total"][k], got["male"][k], got["female"][k]
                if None in (t, m, f):
                    continue
                if m + f != t:
                    raise ValueError(f"{edition} {tid} {ref}: boys {m} + girls {f} != {t}")
                if per in keep:
                    for sex, v in (("total", t), ("male", m), ("female", f)):
                        out.append(_rec("enrolment", level, pop, sex, per, ref, "count", v, "persons",
                                        f"{edition}, Tableau {tid}"))
    if not out:
        raise ValueError(f"{edition}: no rows for {sorted(keep)}")
    return pd.DataFrame(out)

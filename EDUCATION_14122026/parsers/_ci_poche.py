"""Shared reader for Côte d'Ivoire's "Statistiques scolaires de poche" (Ministry
of National Education and Literacy, MENA / DESPS) -- helper, not a round.

DOCUMENTED EXCEPTION to the NSO rule (user decision 2026-12-10): the Institut
National de la Statistique publishes no education series online (www.ins.ci
serves only the hosting provider's default page, checked 2026-12-12), so the
ministry's own pocket statistics are used, flagged data_owner
ministry_of_education, survey_type admin. Rates are computed by the ministry
on INS population estimates from the RGPH 2021 (footnote of each table).

Read per edition:
  the primary indicator table ("Taux d'Admission (TBA, TNA), Taux de
  Scolarisation (TBS, TNS), Taux d'Achèvement (TAP) ... pour l'année scolaire
  YYYY-YYYY") -- one school year, MASCULIN / FEMININ / Ensemble: TBS (gross
  enrolment ratio), TNS (net enrolment ratio), TAP (primary completion rate),
  and "Total élèves" (enrolled pupils; spaced thousands split under
  masculin + féminin = ensemble);
  the secondary evolution tables ("Evolution des Taux Brut d'Admission (TBA),
  Taux Brut de Scolarisation (TBS) et Taux d'Achèvement (TAS) [des filles]
  dans le 1er / 2nd cycle du secondaire général de YYYY à YYYY") -- five
  school years, both sexes and girls: TBS and TAS.
Admission rates (TBA / TNA) have no schema topic. Editions before 2022-2023
print the primary indicators only as charts (bar labels), which are not read.
Added 2026-12-12 (new schema topics): primary TBA / TNA and new entrants to
CP1 (from the same primary table); TBA to the first year of each general
secondary cycle (evolution tables, both sexes and girls); pre-school TBA (and
TBS where the line is legible -- in the 2024-2025 edition the TBS line is
interleaved with the footnote in the text layer and is withheld) from
Tableau 6; pre-school pupils per classroom ("salle de classe"), per class
("groupe pédagogique") and per teacher (Tableau 7, two school years; an older
edition is read only for years before the newer edition's, `ratio_max`);
examination pass rates from the "Synthèse des résultats du CEPE / BEPC / BAC
<year>" tables (total, girls, boys; category = the exam as printed).
EDITIONS: the newest edition's secondary series wins; an older edition is read
for secondary years before it (`sec_max_period`).
"""
from __future__ import annotations

import itertools
import re

import fitz
import pdfplumber

SURVEY = "Côte d'Ivoire Education Statistics (MENA/DESPS statistiques de poche)"
_SEX = ("male", "female", "total")
POP = {
    ("gross_enrolment_ratio", "primary"): "Primary school-age population (6-11)",
    ("net_enrolment_ratio", "primary"): "Primary school-age population (6-11)",
    ("completion_rate", "primary"): "Primary completion (TAP)",
    ("enrolment", "primary"): "Pupils enrolled in primary education",
    ("gross_enrolment_ratio", "lower_secondary"): "General secondary first-cycle school-age population",
    ("completion_rate", "lower_secondary"): "General secondary first-cycle completion (TAS)",
    ("gross_enrolment_ratio", "upper_secondary"): "General secondary second-cycle school-age population",
    ("completion_rate", "upper_secondary"): "General secondary second-cycle completion (TAS)",
    # added 2026-12-12
    ("gross_intake_ratio_first_grade", "primary"): "Primary entry-age population (6 years)",
    ("net_intake_rate_first_grade", "primary"): "Primary entry-age population (6 years)",
    ("new_entrants_first_grade", "primary"): "New entrants to CP1",
    ("gross_intake_ratio_first_grade", "pre_primary"): "Pre-school entry-age population (3 years)",
    ("gross_enrolment_ratio", "pre_primary"): "Pre-school age population (3-5)",
    ("gross_intake_ratio_first_grade", "lower_secondary"): "General secondary first-cycle entry-age population",
    ("gross_intake_ratio_first_grade", "upper_secondary"): "General secondary second-cycle entry-age population",
    ("pupils_per_classroom", "pre_primary"): "Pupils per classroom, pre-school",
    ("pupils_per_class", "pre_primary"): "Pupils per class (groupe pédagogique), pre-school",
    ("pupil_teacher_ratio", "pre_primary"): "Pupils per teacher, pre-school",
    ("exam_pass_rate", "all"): "Candidates sitting the exam",   # replaced per exam
}


def _pct(t):
    return float(t.replace("%", "").replace(",", "."))


def _three_counts(groups):
    """Split digit groups into (m, f, total) with m + f = total, uniquely."""
    found = []
    n = len(groups)
    for a, b in itertools.combinations(range(1, n), 2):
        parts = [groups[:a], groups[a:b], groups[b:]]
        if any(len(p[0]) > 3 or any(len(g) != 3 for g in p[1:]) for p in parts):
            continue
        m, f, t = (int("".join(p)) for p in parts)
        if m + f == t:
            found.append((m, f, t))
    return found[0] if len(found) == 1 else None


def rec(topic, level, sex, ay, measure, value, unit, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "ministry_of_education",
        "topic": topic, "level": level, "category": "Total", "population": POP[(topic, level)],
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse_edition(path, edition, primary=True, sec_max_period=None, sec=True, ratio_max=None):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    rows = []
    with pdfplumber.open(path) as pdf:
        if primary:
            i = next(k for k, p in enumerate(doc)
                     if re.search(r"Taux d.Achèvement \(TAP\)", p.get_text())
                     and re.search(r"Total élèves", p.get_text()))
            t = re.sub(r"(\d)\s+,(\d)", r"\1,\2", pdf.pages[i].extract_text() or "")
            m = re.search(r"pour l.année scolaire\s*(\d{4})\s*-\s*\n?\s*(\d{4})", t)
            ay = f"{m.group(1)}-{m.group(2)}"
            tab = re.search(r"Tableau\s*(\d+)", t).group(0)
            got = {}
            for key, topic in (("TBS", "gross_enrolment_ratio"), ("TNS", "net_enrolment_ratio"),
                               ("TAP", "completion_rate")):
                mm = re.search(rf"\b{key}\s+([\d,]+)%\s+([\d,]+)%\s+([\d,]+)%", t)
                vals = [_pct(x) for x in mm.groups()]
                if not min(vals[0], vals[1]) - 0.05 <= vals[2] <= max(vals[0], vals[1]) + 0.05:
                    raise ValueError(f"{edition} {key}: total {vals[2]} outside {vals[:2]}")
                got[topic] = vals
                for s, v in zip(_SEX, vals):
                    rows.append(rec(topic, "primary", s, ay, "rate", v, "percent", f"{edition}, {tab}"))
            for key, topic in (("TBA", "gross_intake_ratio_first_grade"),
                               ("TNA", "net_intake_rate_first_grade")):
                mm = re.search(rf"\b{key}\s+([\d,]+)%\s+([\d,]+)%\s+([\d,]+)%", t)
                if mm:
                    vals = [_pct(x) for x in mm.groups()]
                    if min(vals[0], vals[1]) - 0.05 <= vals[2] <= max(vals[0], vals[1]) + 0.05:
                        for s_, v in zip(_SEX, vals):
                            rows.append(rec(topic, "primary", s_, ay, "rate", v, "percent", f"{edition}, {tab}"))
            mm = re.search(r"Nouveaux CP1\s+([\d ]+)", t)
            c = _three_counts(mm.group(1).split()) if mm else None
            if c is not None:
                for s_, v in zip(_SEX, c):
                    rows.append(rec("new_entrants_first_grade", "primary", s_, ay, "count", v, "persons",
                                    f"{edition}, {tab}"))
            mm = re.search(r"Total élèves\s+([\d ]+)", t)
            c = _three_counts(mm.group(1).split())
            if c is None:
                raise ValueError(f"{edition}: cannot split Total élèves {mm.group(1)!r}")
            for s, v in zip(_SEX, c):
                rows.append(rec("enrolment", "primary", s, ay, "count", v, "persons", f"{edition}, {tab}"))
        if sec:
            pages = [k for k, p in enumerate(doc)
                     if re.search(r"Evolution des Taux Brut d.Admission", p.get_text())
                     and re.search(r"cycle du secondaire", p.get_text())]
            for k in pages:
                t = re.sub(r"(\d)\s+,(\d)", r"\1,\2", pdf.pages[k].extract_text() or "")
                for block in re.split(r"(?=Tableau\s*\d+\s*:)", t):
                    if "Evolution des Taux Brut" not in block or "secondaire" not in block:
                        continue
                    head = " ".join(block.split("\n")[:6])
                    level = ("lower_secondary" if re.search(r"1er\s*cycle", head) else
                             "upper_secondary" if re.search(r"2nd\s*cycle", head) else None)
                    if level is None:
                        continue
                    sex = "female" if re.search(r"des filles", head) else "total"
                    ym = re.search(r"^((?:\d{4}-\d{4}[ 	]+){4}\d{4}-\d{4})[ 	]*$", block, re.M)
                    if not ym:
                        continue
                    years = ym.group(1).split()
                    tab = re.search(r"Tableau\s*\d+", block).group(0)
                    for key, topic in (("TBS", "gross_enrolment_ratio"), ("TAS", "completion_rate"),
                                       ("TBA", "gross_intake_ratio_first_grade")):
                        mm = re.search(rf"\b{key}\s+((?:[\d,]+%\s*){{5}})", block)
                        if not mm:
                            raise ValueError(f"{edition} {tab}: {key} row not found")
                        vals = [_pct(x) for x in mm.group(1).split()]
                        for ay, v in zip(years, vals):
                            if sec_max_period is None or int(ay[:4]) <= sec_max_period:
                                rows.append(rec(topic, level, sex, ay, "rate", v, "percent",
                                                f"{edition}, {tab}"))
        # --- pre-school indicator table (TBA / TBS by sex) and ratios (two years)
        for k, p in enumerate(doc):
            pt = p.get_text()
            if re.search(r"Tableau\s*6\s*:", pt) and "préscolaire" in pt and "Total Elèves" in pt:
                t = re.sub(r"(\d)\s+,(\d)", r"\1,\2", pdf.pages[k].extract_text() or "")
                t6 = t[t.find("Tableau 6"):t.find("Tableau 7") if "Tableau 7" in t else None]
                m = re.search(r"pour\s+l.e?s?\s+ann[ée]es?\s+scolaires?\s*(\d{4})\s*-\s*(\d{4})", t6)
                if m:
                    ay = f"{m.group(1)}-{m.group(2)}"
                    for key, topic in (("TBA", "gross_intake_ratio_first_grade"),
                                       ("TBS", "gross_enrolment_ratio")):
                        mm = re.search(rf"^{key}\s+([\d,]+)%\s+([\d,]+)%\s+([\d,]+)%\s*$", t6, re.M)
                        if mm:   # a garbled line (text layer interleaved with the footnote) does not match
                            vals = [_pct(x) for x in mm.groups()]
                            if min(vals[0], vals[1]) - 0.05 <= vals[2] <= max(vals[0], vals[1]) + 0.05:
                                for s_, v in zip(_SEX, vals):
                                    rows.append(rec(topic, "pre_primary", s_, ay, "rate", v, "percent",
                                                    f"{edition}, Tableau 6"))
                m7 = re.search(r"Tableau\s*7\s*:.*?(\d{4}-\d{4})\s+(\d{4}-\d{4})\s*\n(.*?)(?:\n\d+\s*$|MENA|$)",
                               t, re.S)
                if m7:
                    yrs = [m7.group(1), m7.group(2)]
                    lines = [l.strip() for l in m7.group(3).splitlines() if l.strip()]
                    merged = []
                    for l in lines:          # a lone value wrapped onto the next line
                        if merged and re.fullmatch(r"\d+", l) and len(re.findall(r"\b\d+\b", merged[-1])) == 1:
                            merged[-1] += " " + l
                        else:
                            merged.append(l)
                    for l in merged:
                        mm = re.match(r"Ratio élèves par (salle de classe|groupe pédagogique|maître)\s+(\d+)\s+(\d+)$", l)
                        if not mm:
                            continue
                        topic = {"salle de classe": "pupils_per_classroom", "groupe pédagogique": "pupils_per_class",
                                 "maître": "pupil_teacher_ratio"}[mm.group(1)]
                        for ay2, v in zip(yrs, (mm.group(2), mm.group(3))):
                            if ratio_max is None or int(ay2[:4]) <= ratio_max:
                                rows.append(rec(topic, "pre_primary", "total", ay2, "ratio", float(v), "ratio",
                                                f"{edition}, Tableau 7"))
                break
        # --- examination summaries ("Synthèse des résultats du CEPE / BEPC / BAC <year>")
        for k, p in enumerate(doc):
            if "Synthèse des résultats" not in p.get_text():
                continue
            t = pdf.pages[k].extract_text() or ""
            for m in re.finditer(r"Synthèse des résultats du (\w+) (\d{4})(.*?)(?=Tableau|$)", t, re.S):
                exam, year, blk = m.group(1), m.group(2), m.group(3)
                g = {}
                for lab, sex in (("TAUX DE REUSSITE DES FILLES", "female"), ("TAUX DE REUSSITE DES GARCONS", "male"),
                                 ("TAUX DE REUSSITE", "total")):
                    mm = re.search(rf"^{lab}\s+([\d,]+)\s*%", blk, re.M)
                    if mm:
                        g[sex] = _pct(mm.group(1))
                if {"total", "male", "female"} <= set(g) and not \
                        min(g["male"], g["female"]) - 0.05 <= g["total"] <= max(g["male"], g["female"]) + 0.05:
                    continue
                for sex, v in g.items():
                    r = rec("exam_pass_rate", "all", sex, year, "rate", v, "percent", f"{edition}, {exam} {year}")
                    r.update(category=exam, population=f"Candidates sitting the {exam}",
                             reference_period=year, period=year)
                    rows.append(r)
    return rows

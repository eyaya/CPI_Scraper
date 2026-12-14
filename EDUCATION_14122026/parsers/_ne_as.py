"""Shared reader for the education chapter of Niger's Annuaire statistique
(Institut National de la Statistique) -- helper, not a round.

INS republishes the education ministries' statistics (source lines: Direction
des Statistiques / Ministère de l'Education nationale, Ministère des
Enseignements secondaires): data_owner nso, survey_type admin, one survey label
for all editions so the years join; period = first year of the school year.

EDITIONS cover five school years each and revise earlier figures (primary GER
2010/11: 76.1 in the 2007-2011 edition, 67.1 in the 2011-2015 edition). Each
older edition is read only up to the year before the next edition starts
(`max_period`), so every year carries the latest published figure.

Blocks read (each a heading followed by Ensemble / Garçons / Filles rows, one
column per school year):
  "Taux brut de scolarisation", "Taux net de scolarisation", "Taux
  d'achèvement", "Taux de survie" -- rates;
  "Population scolarisée" of the PRIMARY indicator table -- enrolled pupils
  (equals the "Elèves" total of the primary establishment table);
  secondary enrolment by cycle (Garçons / Filles / Total) -- counts.
Gross / net intake rates have no schema topic and are not read. The
"Population scolarisée (13-16ans)" / "(17-19ans)" lines of the secondary
indicator tables are NOT read: their figures are neither the enrolment nor a
plausible population (2019/20 lower secondary 2,058,438 after 487,858).

Cleaning, all printed-digit-preserving:
* stray spaces inside rates ("3 4,5" -> 34,5) are rejoined only when a row has
  more tokens than years;
* counts printed with spaced thousands ("1 490 055") are split under the
  constraint Garçons + Filles = Ensemble / Total for every year; when several
  readings satisfy it ("475 283" = 279 + 196 or 475,283), the reading whose
  values keep one digit length within each row is taken, and a block with no
  unique such reading is withheld (reported in `skipped`);
* a sex triplet whose total lies outside [min(boys, girls), max(boys, girls)]
  (+/- 0.5) is self-contradictory and withheld for that year.
"""
from __future__ import annotations

import itertools
import re

import fitz
import pdfplumber

SURVEY = "Niger Education Statistics (INS Annuaire statistique)"
_YR = re.compile(r"(\d{4})\s*-\s*(\d{4})")
_SEX = {"ensemble": "total", "total": "total", "garçons": "male", "filles": "female"}
_MISSING = ("…", "...", "-", "nd")


def years_in(line):
    ys = _YR.findall(line)
    return [f"{a}-{b}" for a, b in ys] if len(ys) >= 2 else None


def _rate_tokens(toks, n):
    toks = [t for t in toks if t]
    while len(toks) > n:
        for i in range(len(toks) - 1):
            if re.fullmatch(r"\d{1,2}", toks[i]) and re.fullmatch(r"\d+,\d+", toks[i + 1]):
                toks[i:i + 2] = [toks[i] + toks[i + 1]]
                break
        else:
            return None
    return toks if len(toks) == n else None


def _rate(t):
    return None if t in _MISSING else float(t.replace(",", "."))


def _splits(groups, n):
    """Readings of digit groups (and missing markers) as n values."""
    out = []

    def rec(i, acc):
        if len(acc) == n:
            if i == len(groups):
                out.append(tuple(acc))
            return
        if i >= len(groups):
            return
        g = groups[i]
        if g in _MISSING:
            rec(i + 1, acc + [None])
            return
        if not g.isdigit():
            return
        num, j = g, i + 1
        rec(j, acc + [int(num)])
        while j < len(groups) and groups[j].isdigit() and len(groups[j]) == 3 and len(num) <= 3 + 3 * 3:
            num += groups[j]
            j += 1
            rec(j, acc + [int(num)])

    rec(0, [])
    return out


def _take(groups, i):
    """Readings of the next value starting at groups[i]: (value, next index)."""
    g = groups[i]
    if g in _MISSING:
        return [(None, i + 1)]
    if not g.isdigit():
        return []
    if len(g) > 3:                      # unspaced number
        return [(int(g), i + 1)]
    out, num, j = [(int(g), i + 1)], g, i + 1
    while j < len(groups) and groups[j].isdigit() and len(groups[j]) == 3 and j - i < 3:
        num += groups[j]
        j += 1
        out.append((int(num), j))
    return out


def counts_block(rows, n):
    """Joint year-by-year split of the total / male / female rows with
    male + female = total checked at every year; None unless exactly one
    reading consumes all three rows."""
    T, M, F = rows["total"], rows["male"], rows["female"]
    sols = []

    def rec(it, im, if_, acc):
        if len(sols) > 200:
            return
        if len(acc) == n:
            if it == len(T) and im == len(M) and if_ == len(F):
                sols.append(acc)
            return
        if it >= len(T) or im >= len(M) or if_ >= len(F):
            return
        for t, jt in _take(T, it):
            for m, jm in _take(M, im):
                for f, jf in _take(F, if_):
                    if None in (t, m, f) or m + f == t:
                        rec(jt, jm, jf, acc + [(t, m, f)])

    rec(0, 0, 0, [])
    if not sols or len(sols) > 200:
        return None
    # several readings: keep the one(s) where every value of a row has the
    # same number of digits as the row's other values (spaced thousands are
    # printed consistently within a row); accept only a unique best reading
    def spread(sol):
        return sum(len({len(str(x[k])) for x in sol if x[k] is not None}) for k in range(3))
    best = min(spread(x) for x in sols)
    top = [x for x in sols if spread(x) == best]
    if len(top) != 1:
        return None
    sol = top[0]
    return {"total": [x[0] for x in sol], "male": [x[1] for x in sol], "female": [x[2] for x in sol]}


def chapter_lines(path):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    pages = [i for i, p in enumerate(doc)
             if re.search(r"(?i)Tableau\s*1[34]\.\s*\d+", p.get_text())
             and re.search(r"(?i)scolari|élèves|degré|baccalaur|BEPC", p.get_text())]
    with pdfplumber.open(path) as pdf:
        lines = []
        for i in pages:
            t = pdf.pages[i].extract_text() or ""
            lines += [l.strip() for l in t.splitlines()]
    return lines


def table(lines, pattern):
    """Lines of the first table whose title matches, up to its Source line."""
    for i, l in enumerate(lines):
        if re.match(r"(?i)^Tableau\s*1[34]\.\d+", l) and re.search(pattern, l.replace(" ", ""), re.I):
            out = []
            for m in lines[i + 1:]:
                if m.startswith("Source") or re.match(r"(?i)^Tableau\s*1[34]\.\d+", m):
                    break
                out.append(m)
            return out
    return None


def blocks(body):
    """{heading: {sex: [tokens]}} plus the school years."""
    years, cur, out = None, None, {}
    for l in body:
        ys = years_in(l)
        if ys:
            years = ys
            continue
        toks = l.split()
        if not toks:
            continue
        # a row may carry a prefix ("Elèves Garçons 350 006 ...")
        k = next((i for i, t in enumerate(toks) if t.lower() in _SEX), None)
        if k is not None and k <= 1 and cur is not None:
            out.setdefault(cur, {})[_SEX[toks[k].lower()]] = toks[k + 1:]
            continue
        cur = l
    return years, out


def rec(topic, level, pop, sex, ay, measure, value, unit, table_ref):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table_ref, "series_code": "",
    }


RATE_HEADS = {
    "taux brut de scolarisation": ("gross_enrolment_ratio", "School-age population ({})"),
    "taux net de scolarisation": ("net_enrolment_ratio", "School-age population ({})"),
    "taux d'achèvement": ("completion_rate", "Completion ({})"),
    "taux de survie": ("survival_rate", "Survival to the last grade ({})"),
}
LEVEL_NAME = {"primary": "primary", "lower_secondary": "lower secondary (CEG, 13-16)",
              "upper_secondary": "upper secondary (lycée, 17-19)"}
ENROL_POP = {"primary": "Pupils enrolled in primary education",
             "lower_secondary": "Pupils enrolled in secondary first cycle (CEG)",
             "upper_secondary": "Pupils enrolled in secondary second cycle (lycée)",
             "secondary": "Pupils enrolled in secondary education (both cycles)"}


def rate_rows(body, level, edition, tref, keep, skip_heads=(), skipped=None):
    rows = []
    years, B = blocks(body)
    if not years:
        return rows
    for head, sexes in B.items():
        h = head.lower().replace(" ", "").replace("’", "'")
        key = next((k for k in RATE_HEADS if k.replace(" ", "") in h), None)
        if key is None or key in skip_heads or set(sexes) != {"total", "male", "female"}:
            continue
        vals = {}
        for s, toks in sexes.items():
            t = _rate_tokens(toks, len(years))
            if t is None:
                vals = None
                break
            vals[s] = [_rate(x) for x in t]
        if vals is None:
            if skipped is not None:
                skipped.append(f"{tref}: {head} (tokens do not fit the years)")
            continue
        topic, pop = RATE_HEADS[key]
        for j, ay in enumerate(years):
            if not keep(ay):
                continue
            t, m, f = vals["total"][j], vals["male"][j], vals["female"][j]
            if None not in (t, m, f) and not (min(m, f) - 0.5 <= t <= max(m, f) + 0.5):
                if skipped is not None:
                    skipped.append(f"{tref}: {head} {ay} total {t} outside boys {m} / girls {f}")
                continue
            for s, v in (("total", t), ("male", m), ("female", f)):
                if v is not None:
                    rows.append(rec(topic, level, pop.format(LEVEL_NAME[level]), s, ay, "rate",
                                    v, "percent", f"{edition}, {tref}"))
    return rows


def count_rows(years, sexes, level, edition, tref, keep, skipped):
    if set(sexes) != {"total", "male", "female"}:
        return []
    vals = counts_block(sexes, len(years))
    if vals is None:
        skipped.append(f"{tref}: {ENROL_POP[level]} (no unique reading of the spaced digits)")
        return []
    rows = []
    for j, ay in enumerate(years):
        if keep(ay):
            for s in ("total", "male", "female"):
                v = vals[s][j]
                if v is not None:
                    rows.append(rec("enrolment", level, ENROL_POP[level], s, ay, "count", v,
                                    "persons", f"{edition}, {tref}"))
    return rows


def parse_edition(path, edition, max_period=None, primary=None, secondary_counts=None,
                  lower=None, upper=None, upper_skip_heads=("taux de survie",),
                  sec_max_period=None, ratios=None, exam_max=None, bac=False):
    """Read one edition. Each argument is a title regex (spaces removed before
    matching) or None to skip that table."""
    lines = chapter_lines(path)
    keep = (lambda ay: True) if max_period is None else (lambda ay: int(ay[:4]) <= max_period)
    rows, skipped = [], []
    if primary:
        body = table(lines, primary)
        if body is None:
            raise ValueError(f"{edition}: primary table {primary!r} not found")
        tref = "primary indicators"
        rows += rate_rows(body, "primary", edition, tref, keep, skipped=skipped)
        years, B = blocks(body)
        for head, sexes in B.items():
            if re.search(r"(?i)population\s*scolarisée", head) and "13" not in head:
                rows += count_rows(years, sexes, "primary", edition, tref, keep, skipped)
    if secondary_counts:
        sec_keep = keep if sec_max_period is None else (lambda ay: int(ay[:4]) <= sec_max_period)
        body = table(lines, secondary_counts)
        if body is None:
            raise ValueError(f"{edition}: secondary enrolment table not found")
        years, B = blocks(body)
        for head, sexes in B.items():
            h = head.lower().replace(" ", "")
            lvl = ("lower_secondary" if "1er" in h or "cycle(ceg)" in h else
                   "upper_secondary" if "2è" in h or "2ème" in h or "lycée" in h else
                   "secondary" if "secondaire" in h else None)
            if lvl:
                rows += count_rows(years, sexes, lvl, edition, "secondary enrolment", sec_keep, skipped)
    if lower:
        body = table(lines, lower)
        if body is None:
            raise ValueError(f"{edition}: lower-secondary table not found")
        rows += rate_rows(body, "lower_secondary", edition, "lower secondary indicators", keep,
                          skipped=skipped)
    if upper:
        body = table(lines, upper)
        if body is None:
            raise ValueError(f"{edition}: upper-secondary table not found")
        rows += rate_rows(body, "upper_secondary", edition, "upper secondary indicators", keep,
                          skip_heads=upper_skip_heads, skipped=skipped)
    if ratios:
        for pat, level in ratios:
            rows += ratio_rows(lines, pat, level, edition, keep)
    if exam_max is not None:
        rows += bepc_rows(lines, edition, exam_max, skipped)
        if bac:
            rows += bac_rows(lines, edition, exam_max)
    return rows, skipped


# ---------------------------------------------------------------------------
# Added 2026-12-12: intake rates, pupils per class / per teacher, examinations
RATE_HEADS.update({
    "taux brut d'admission": ("gross_intake_ratio_first_grade", "Entry-age population ({})"),
    "taux net d'admission": ("net_intake_rate_first_grade", "Entry-age population ({})"),
})
_RATIO_POP = {("pupils_per_class", "pre_primary"): "Pupils per class, pre-school",
              ("pupils_per_class", "primary"): "Pupils per class, primary",
              ("pupil_teacher_ratio", "pre_primary"): "Pupils per teacher, pre-school",
              ("pupil_teacher_ratio", "primary"): "Pupils per teacher, primary"}


def _vals(toks, n):
    toks = [t for t in toks if t]
    if len(toks) != n:
        return None
    out = []
    for t in toks:
        if t in _MISSING or t == "...":
            out.append(None)
        elif re.fullmatch(r"\d+(,\d+)?", t):
            out.append(float(t.replace(",", ".")))
        else:
            return None
    return out


def ratio_rows(lines, pattern, level, edition, keep):
    """'Nombre d'élèves par classe / par enseignant(s)' -- the TOTAL row of the
    establishment table (sector rows are not read). The Total row is printed on
    the heading line (2007-2011, 2011-2015 editions) or just before the
    wrapped heading (2016-2020, 2021-2025)."""
    body = table(lines, pattern)
    if body is None:
        return []
    years = next((years_in(l) for l in body if years_in(l)), None)
    if not years:
        return []
    rows = []
    for i, l in enumerate(body):
        flat = l.replace(" ", "").lower()
        kind = ("pupils_per_class" if re.search(r"(par)?classe$|parclasse", flat) and "classes" not in flat
                else "pupil_teacher_ratio" if re.search(r"(par)?enseignants?$|parenseignant", flat) else None)
        if kind is None:
            continue
        toks = l.split()
        if "Total" in toks:
            cand = toks[toks.index("Total") + 1:]
        else:
            j = next((k for k in range(i - 1, max(i - 7, -1), -1) if body[k].startswith("Total ")), None)
            if j is None:
                continue
            cand = body[j].split()[1:]
        vals = _vals(cand, len(years))
        if vals is None:
            continue
        for ay, v in zip(years, vals):
            if v is not None and keep(ay):
                rows.append(rec(kind, level, _RATIO_POP[(kind, level)], "total", ay, "ratio", v, "ratio",
                                f"{edition}, {level.replace('_', '-')} establishments"))
    # one row per (kind, year): a heading matched twice would duplicate
    seen, out = set(), []
    for r in rows:
        k = (r["topic"], r["period"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def exam_rec(exam, sex, area, year, value, table_ref):
    nat = area is None
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "exam_pass_rate", "level": "all", "category": exam,
        "population": f"Candidates sitting the {exam}", "sex": sex, "age_group": "Total",
        "breakdown": "total" if nat else "region", "breakdown_label": "Total" if nat else "Région",
        "characteristic": "Total" if nat else area, "geography": "Total country" if nat else area,
        "locality": "all", "period": year, "reference_period": year, "frequency": "annual",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": table_ref, "series_code": "",
    }


def bepc_rows(lines, edition, exam_max, skipped):
    """BEPC pass rate ('Taux de réussite (%)') -- national and, where printed,
    by region, Total / Garçons / Filles; session years."""
    body = table(lines, r"BEPC")
    if body is None:
        return []
    years = next((re.findall(r"\b(20\d\d)\b", l) for l in body
                  if len(re.findall(r"\b20\d\d\b", l)) >= 4 and not re.search(r"[A-Za-z]", l)), None)
    if not years:
        return []
    n = len(years)
    got, area, in_rate = {}, None, False
    for l in body:
        toks = l.split()
        if not toks:
            continue
        flat = l.replace(" ", "").lower()
        if "tauxderéussite" in flat:
            in_rate, area = True, None
        if "Total" in toks:
            k = toks.index("Total")
            label = " ".join(toks[:k])
            lab_flat = label.replace(" ", "").lower()
            if lab_flat.startswith(("candidats", "admis", "présentés")):
                in_rate = False
                continue
            area = None if (not label or "taux" in lab_flat or label == "Ensemble") else label
            vals = _vals(toks[k + 1:], n)
            if vals and (in_rate or area is not None):
                got[(area, "total")] = vals
            continue
        sx = next((t for t in toks[:2] if t in ("Garçons", "Filles")), None)
        if sx and (in_rate or area is not None):
            vals = _vals(toks[toks.index(sx) + 1:], n)
            if vals:
                got[(area, "male" if sx == "Garçons" else "female")] = vals
    rows = []
    areas = {a for a, _ in got}
    for a in areas:
        t, m, f = got.get((a, "total")), got.get((a, "male")), got.get((a, "female"))
        for j, y in enumerate(years):
            if int(y) > exam_max:
                continue
            tv = t[j] if t else None
            mv = m[j] if m else None
            fv = f[j] if f else None
            if None not in (tv, mv, fv) and not min(mv, fv) - 0.15 <= tv <= max(mv, fv) + 0.15:
                skipped.append(f"BEPC {a or 'national'} {y}: total {tv} outside {mv} / {fv}")
                continue
            for sex, v in (("total", tv), ("male", mv), ("female", fv)):
                if v is not None:
                    rows.append(exam_rec("BEPC", sex, a, y, v, f"{edition}, BEPC results"))
    return rows


def bac_rows(lines, edition, exam_max):
    """Baccalauréat pass rate ('% admis') of the 'Ensemble' block, for the
    general and the technician baccalauréat (2021-2025 edition layout)."""
    rows = []
    for pat, exam in ((r"baccalauréatgénéral", "Baccalauréat général"),
                      (r"baccalauréatdutechnicien", "Baccalauréat du technicien")):
        body = table(lines, pat)
        if body is None:
            continue
        years = next((re.findall(r"\b(20\d\d)", l) for l in body
                      if len(re.findall(r"\b20\d\d", l)) >= 4 and l.split()[0][:2] == "20"), None)
        if not years:
            continue
        start = next((i for i, l in enumerate(body) if l.startswith("Ensemble")), None)
        if start is None:
            continue
        for l in body[start:start + 4]:
            if l.startswith("% admis"):
                vals = _vals(l.split()[2:], len(years))
                if vals:
                    for y, v in zip(years, vals):
                        if v is not None and int(y) <= exam_max:
                            rows.append(exam_rec(exam, "total", None, y, v, f"{edition}, {exam} results"))
                break
    return rows

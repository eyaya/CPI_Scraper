"""Shared reader for the education chapter of Burkina Faso's Annuaire
statistique national (INSD) -- helper, not a round.

The INSD yearbook republishes the education ministries' annual statistics
(source lines: DGESS / MENA / MEBAPLN / MESRSI) with multi-year tables, and
compiles the literacy rate of its own household surveys (EBCVM 2003, EA-QUIBB
2005 / 2007, EICVM 2009, EMC 2014, EHCVM 2018 / 2021).

* Admin indicators -> survey "Burkina Faso Education Statistics (INSD
  Annuaire statistique)", survey_type admin, data_owner nso (NSO-published
  ministry statistics, as for Ghana / Seychelles / Algeria), period = first
  year of the school year, reference_period as printed.
* Literacy -> one round per household survey ("Burkina Faso EHCVM 2018"),
  survey_type household_survey, period = survey year.

EDITIONS: one round module per edition. A newer edition re-prints recent
years, sometimes revised (e.g. the 2015/16 completion rate is 57.9 in the 2015
edition and 58.2 in the 2024 edition). An older edition is therefore read only
for years BEFORE the first year the newest edition prints (`max_period`), so
every year carries the latest published figure and no two editions compete.

Layouts handled (pdfplumber text):
  sexyear  a year-header line, then rows ending Garçons / Filles / Ensemble
           (or Hommes / Femmes); several year blocks may follow each other;
           numbers wrapped onto the next line are re-attached;
  single   one indicator row (label may wrap around its numbers);
  region   blocks of k school years, a G / F / Ens. sub-header, then one row
           per region with 3k numbers ("Burkina Faso" = national: checked
           against the sexyear table when both exist, not emitted twice);
  grade    "CP2 <years>" blocks with Taux de promotion / redoublement / abandon;
  litreg   literacy by region, one column per survey year (both sexes).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber

ADMIN = "Burkina Faso Education Statistics (INSD Annuaire statistique)"
LIT_SURVEY = {"2003": "EBCVM 2003", "2005": "EA-QUIBB 2005", "2007": "EA-QUIBB 2007",
              "2009": "EICVM 2009", "2014": "EMC 2014", "2018": "EHCVM 2018", "2021": "EHCVM 2021"}
REGIONS = ["Boucle du Mouhoun", "Cascades", "Centre", "Centre-Est", "Centre-Nord", "Centre-Ouest",
           "Centre-Sud", "Est", "Hauts-Bassins", "Nord", "Plateau Central", "Sahel", "Sud-Ouest"]
_ALIAS = {"B. du Mouhoun": "Boucle du Mouhoun", "Boucle du": "Boucle du Mouhoun",
          "Plateau": "Plateau Central", "Plateau central": "Plateau Central"}
_YEAR = re.compile(r"^(\d{4})(?:/(\d{2}|\d{4}))?\*?$")
_NUM = re.compile(r"^\d+(?:,\d+)?$")
_SEX = {"garçons": "male", "garçon": "male", "hommes": "male", "g": "male",
        "filles": "female", "fille": "female", "femmes": "female", "f": "female",
        "ensemble": "total", "ens.": "total", "ens": "total"}


def _is_num(t):
    return bool(_NUM.match(t)) or t.lower() in ("nd", "-", "…")


def _val(t):
    return float(t.replace(",", ".")) if _NUM.match(t) else None


def split(line):
    """(label, [number tokens]) -- trailing numeric tokens are values."""
    toks = line.split()
    k = len(toks)
    while k > 0 and _is_num(toks[k - 1]):
        k -= 1
    return " ".join(toks[:k]), toks[k:]


def years_of(line):
    toks = line.replace("Ens.", "").split()
    ys = [t for t in toks if _YEAR.match(t)]
    if ys and len(ys) == len([t for t in toks if t not in ("CP2", "CE2", "CM1", "CP1")]):
        return ys
    return None


def ay(tok):
    """'2014/2015' -> ('2014', '2014/15'); '2003' -> ('2003', '2003')."""
    m = _YEAR.match(tok)
    y1, y2 = m.group(1), m.group(2)
    return y1, (f"{y1}/{y2[-2:]}" if y2 else y1)


def chapter_tables(path):
    """{title: [body lines]} for every 'Tableau' of the education chapter."""
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    pages = [i for i, p in enumerate(doc)
             if re.search(r"(?i)Education et Formation", p.get_text())
             and re.search(r"Tableau\s*(2\.4\.|05\.)", p.get_text())]
    out = {}
    with pdfplumber.open(path) as pdf:
        lines = []
        for i in pages:
            lines += (pdf.pages[i].extract_text() or "").splitlines()
    cur = None
    for l in lines:
        l = l.strip()
        if re.match(r"^Tableau\s*(2\.4\.|05\.)\s*\d+", l):
            cur = l
            out.setdefault(cur, [])
            continue
        if cur is None:
            continue
        if l.startswith("Source") or l.startswith("Institut national de la statistique"):
            cur = None if l.startswith("Institut") else cur
            continue
        out[cur].append(l)
    return out


def find(tables, pattern):
    """The matching table with the most numbers in its body (the list of
    tables at the head of the chapter repeats the titles with no body)."""
    best, score = (None, None), 0
    for t, body in tables.items():
        if re.search(pattern, t, re.I):
            n = sum(1 for l in body for tok in l.split() if _NUM.match(tok))
            if n > score:
                best, score = (t, body), n
    return best


def sexyear(body):
    """{(sex, year_tok): value} from year-header + Garçons/Filles/Ensemble rows."""
    out, years, i = {}, None, 0
    while i < len(body):
        l = body[i]
        ys = years_of(l)
        if ys:
            years = ys
            i += 1
            continue
        lab, nums = split(l)
        while years and len(nums) < len(years) and i + 1 < len(body) \
                and all(_is_num(t) for t in body[i + 1].split()) and body[i + 1].split():
            i += 1
            nums += body[i].split()
        key = lab.split()[-1].lower() if lab else ""
        if years and key in _SEX and len(nums) == len(years):
            for y, t in zip(years, nums):
                v = _val(t)
                if v is not None:
                    out[(_SEX[key], y)] = v
        i += 1
    return out


def single(body):
    """{year_tok: value} for one-row tables (label may wrap); every year block."""
    out, years = {}, None
    for l in body:
        ys = years_of(l)
        if ys:
            years = ys
            continue
        lab, nums = split(l)
        if years and len(nums) == len(years):
            out.update({y: _val(t) for y, t in zip(years, nums) if _val(t) is not None})
            years = None
    return out


def _region(lab):
    lab = lab.strip()
    return _ALIAS.get(lab, lab)


def region(body):
    """{(region, sex, year_tok): value} from G/F/Ens blocks."""
    out, years, pend = {}, None, ""
    for i, l in enumerate(body):
        ys = years_of(l)
        if ys:
            years = ys
            continue
        toks = l.split()
        if toks and all(t.lower().rstrip(".") in ("g", "f", "ens", "garçons", "filles", "ensemble",
                                                  "garçon", "fille", "hommes", "femmes")
                        for t in toks):
            continue
        lab, nums = split(l)
        if not years:
            continue
        if not nums:
            pend = lab
            continue
        if not lab:
            lab = pend
        name = _region(lab)
        if name not in REGIONS + ["Burkina Faso"]:
            pend = ""
            continue
        if len(nums) != 3 * len(years):
            raise ValueError(f"region row {lab!r}: {len(nums)} numbers for {len(years)} years")
        for k, y in enumerate(years):
            for s, sex in enumerate(("male", "female", "total")):
                v = _val(nums[3 * k + s])
                if v is not None:
                    out[(name, sex, y)] = v
        pend = ""
    return out


def grade(body):
    """{(grade, indicator, year_tok): value}."""
    out, g, years, pend = {}, None, None, ""
    for i, l in enumerate(body):
        toks = l.split()
        if toks and toks[0] in ("CP1", "CP2", "CE1", "CE2", "CM1", "CM2") and years_of(" ".join(toks[1:])):
            g, years = toks[0], years_of(" ".join(toks[1:]))
            continue
        lab, nums = split(l)
        if not g or not years:
            continue
        if not nums:
            if lab in ("redoublement",) and pend:
                pass
            pend = lab
            continue
        full = (lab or pend).lower()
        if not lab and i + 1 < len(body) and not split(body[i + 1])[1]:
            full = (pend + " " + body[i + 1]).lower()
        j = i
        while len(nums) < len(years) and j + 1 < len(body) and body[j + 1].split()                 and all(_is_num(t) for t in body[j + 1].split()):
            j += 1
            nums = nums + body[j].split()
        ind = ("promotion" if "promotion" in full else "abandon" if "abandon" in full
               else "redoublement" if ("redoublement" in full or full.strip() == "taux de") else None)
        if ind and len(nums) == len(years):
            for y, t in zip(years, nums):
                v = _val(t)
                if v is not None:
                    out[(g, ind, y)] = v
        pend = ""
    return out


def admin_row(topic, level, pop, sex, geo, ytok, measure, value, unit, table, region_cut=False):
    period, ref = ay(ytok)
    return {
        "survey": ADMIN, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total",
        "breakdown": "region" if region_cut else "total",
        "breakdown_label": "Région" if region_cut else "Total",
        "characteristic": geo if region_cut else "Total",
        "geography": geo if region_cut else "Total country", "locality": "all",
        "period": period, "reference_period": ref, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def lit_row(year, sex, value, table, geo=None, age=None):
    nat = geo is None and age is None
    br = "region" if geo else ("age" if age else "total")
    return {
        "survey": f"Burkina Faso {LIT_SURVEY[year]}", "survey_type": "household_survey",
        "data_owner": "nso", "topic": "literacy_rate", "level": "all", "category": "Total",
        "population": "Population aged 15 and over", "sex": sex,
        "age_group": age or "15+", "breakdown": br,
        "breakdown_label": {"region": "Région", "age": "Groupe d'âge", "total": "Total"}[br],
        "characteristic": geo or age or "Total", "geography": geo or "Total country",
        "locality": "all", "period": year, "reference_period": year, "frequency": "ad_hoc",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


# --- the admin indicators read from every edition ----------------------------
POP = {
    "ger_pre": ("gross_enrolment_ratio", "pre_primary", "Pre-school age population (taux brut de préscolarisation)"),
    "ger_pri": ("gross_enrolment_ratio", "primary", "Primary school-age population"),
    "cr_pri": ("completion_rate", "primary", "Primary completion (taux d'achèvement du primaire)"),
    "ptr_pri": ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary"),
    "ger_sec": ("gross_enrolment_ratio", "secondary", "Post-primary and secondary school-age population"),
    "ger_pp": ("gross_enrolment_ratio", "lower_secondary", "Post-primary school-age population"),
    "ger_s2": ("gross_enrolment_ratio", "upper_secondary", "Secondary (second cycle) school-age population"),
    "cr_pp": ("completion_rate", "lower_secondary", "Post-primary completion (taux d'achèvement du post-primaire)"),
    "gia_pri": ("gross_intake_ratio_first_grade", "primary", "Primary entry-age population (CP1)"),
    "gia_pp": ("gross_intake_ratio_first_grade", "lower_secondary", "Post-primary entry-age population (first year of post-primary)"),
    "gia_s2": ("gross_intake_ratio_first_grade", "upper_secondary", "Secondary entry-age population (first year of secondary)"),
}
EXAMS = {  # title regex -> exam name as printed
    r"résultats du Certificat d.Etudes Primaires": "CEP",
    r"résultats de l.entrée en 6": "Entrée en 6ème",
    r"résultats du BEPC": "BEPC",
    r"résultats du baccalauréat": "Baccalauréat",
}


def exam_rows(body):
    """{year: pass rate} from the 'Taux (%)' / 'Pourcentage' row of each year block."""
    out, years = {}, None
    for l in body:
        ys = years_of(l)
        if ys:
            years = ys
            continue
        lab, nums = split(l)
        if years and re.match(r"(?i)^(taux|pourcentage)", lab or "") and len(nums) == len(years):
            for y, t in zip(years, nums):
                if _val(t) is not None:
                    out[y] = _val(t)
    return out


def exam_row(exam, sex, geo, year, value, table, region_cut=False):
    r = admin_row("exam_pass_rate", "all", f"Candidates sitting the {exam}", sex, geo, year,
                  "rate", value, "percent", table, region_cut=region_cut)
    r["category"] = exam
    return r
WITHHELD: list = []   # filled by parse_edition, for the record

GRADE_TOPIC = {"promotion": "promotion_rate", "redoublement": "repetition_rate", "abandon": "dropout_rate"}


def parse_edition(path, edition, max_period=None, literacy=True, exam_max=None):
    T = chapter_tables(path)
    rows = []
    keep = (lambda y: True) if max_period is None else (lambda y: int(ay(y)[0]) <= max_period)
    nat = {}

    def emit_sexyear(key, pat):
        t, body = find(T, pat)
        if not t:
            return
        topic, level, pop = POP[key]
        for (sex, y), v in sexyear(body).items():
            if keep(y):
                nat[(key, sex, ay(y)[0])] = v
                rows.append(admin_row(topic, level, pop, sex, "", y, "rate", v, "percent",
                                      f"{edition}, {t.split(':')[0].strip()}"))

    def emit_single(key, pat, measure, unit):
        t, body = find(T, pat)
        if not t:
            return
        topic, level, pop = POP[key]
        for y, v in single(body).items():
            if keep(y):
                rows.append(admin_row(topic, level, pop, "total", "", y, measure, v, unit,
                                      f"{edition}, {t.split(':')[0].strip()}"))

    def emit_region(key, pat):
        """Regional rows; the table's own "Burkina Faso" row is checked against
        the national sexyear table. Where the two disagree for a year, that
        indicator-year is self-contradictory and is withheld in BOTH tables
        (national and regional rows), and logged in WITHHELD."""
        t, body = find(T, pat)
        if not t:
            return
        topic, level, pop = POP[key]
        vals = region(body)
        bad_years = set()
        for (reg, sex, y), v in vals.items():
            if reg == "Burkina Faso" and keep(y):
                ref = nat.get((key, sex, ay(y)[0]))
                if ref is not None and abs(ref - v) > 0.05:
                    bad_years.add(ay(y)[0])
        if bad_years:
            WITHHELD.append(f"{edition} {t.split(':')[0].strip()}: {key} years {sorted(bad_years)} "
                            f"(regional table's national row differs from the national table)")
            rows[:] = [r for r in rows if not (r["topic"] == topic and r["level"] == level
                                               and r["population"] == pop and r["period"] in bad_years)]
        for (reg, sex, y), v in vals.items():
            if not keep(y) or ay(y)[0] in bad_years:
                continue
            if reg == "Burkina Faso":
                if (key, sex, ay(y)[0]) not in nat:
                    rows.append(admin_row(topic, level, pop, sex, "", y, "rate", v, "percent",
                                          f"{edition}, {t.split(':')[0].strip()}"))
                    nat[(key, sex, ay(y)[0])] = v
                continue
            rows.append(admin_row(topic, level, pop, sex, reg, y, "rate", v, "percent",
                                  f"{edition}, {t.split(':')[0].strip()}", region_cut=True))

    t, body = find(T, r"taux brut de préscolarisation")
    if t and sexyear(body):
        emit_sexyear("ger_pre", r"taux brut de préscolarisation")
    else:
        emit_single("ger_pre", r"taux brut de préscolarisation", "rate", "percent")
    emit_sexyear("ger_pri", r"taux brut de scolarisation au primaire(?!.*région)")
    emit_sexyear("cr_pri", r"taux d.ach[eè]vement (du|au) primaire(?!.*région)")
    emit_single("ptr_pri", r"ratio élèves\s*/\s*maître", "ratio", "ratio")
    emit_sexyear("ger_sec", r"taux brut de scolarisation de l.ensemble (du )?post-primaire et (du )?secondaire")
    emit_region("ger_pri", r"taux brut de scolarisation au primaire par région")
    emit_region("cr_pri", r"taux d.ach[eè]vement au primaire par région")
    emit_region("ger_pp", r"taux brut de scolarisation au post-primaire selon le sexe et la région")
    emit_region("ger_s2", r"taux brut de scolarisation (au|du) secondaire selon le sexe et la région")
    emit_region("cr_pp", r"taux d.ach[eè]vement au post-primaire selon le sexe et la région")
    t, body = find(T, r"indicateurs de qualité au primaire")
    if t:
        for (g, ind, y), v in grade(body).items():
            if keep(y):
                rows.append(admin_row(GRADE_TOPIC[ind], "primary", f"Pupils in {g} (primary)", "total",
                                      "", y, "rate", v, "percent", f"{edition}, {t.split(':')[0].strip()}"))
    # --- intake ratios (CP1, first year of post-primary / secondary)
    emit_sexyear("gia_pri", r"taux brut d.admission (en|au) CP1(?!.*région)")
    emit_region("gia_pri", r"taux brut d.admission (en|au) CP1 par région")
    emit_sexyear("gia_pp", r"taux brut d.admission en première ann.e\s*(de)?\s*du\s*post-primaire(?!.*région)")
    emit_region("gia_pp", r"taux brut d.admission en première ann.e du post-primaire selon le sexe et")
    emit_sexyear("gia_s2", r"taux brut d.admission en première ann.e\s*(de)?\s*du\s*secondaire(?!.*région)(?!.*et$)")
    emit_region("gia_s2", r"taux brut d.admission en première ann.e du secondaire selon le sexe et")
    # --- examinations (session years; an older edition stops at exam_max)
    ekeep = (lambda y: True) if exam_max is None else (lambda y: int(ay(y)[0]) <= exam_max)
    for pat, exam in EXAMS.items():
        t, body = find(T, pat)
        if t:
            for y, v in exam_rows(body).items():
                if ekeep(y):
                    rows.append(exam_row(exam, "total", "", y, v, f"{edition}, {t.split(':')[0].strip()}"))
    t, body = find(T, r"taux de réussite au CEP selon le sexe et la région")
    if t:
        nat_cep = {r["period"]: r["value"] for r in rows
                   if r["topic"] == "exam_pass_rate" and r["category"] == "CEP" and r["sex"] == "total"}
        for (reg, sex, y), v in region(body).items():
            if not ekeep(y):
                continue
            if reg == "Burkina Faso":
                if sex == "total" and y in nat_cep and abs(nat_cep[y] - v) > 0.05:
                    raise ValueError(f"{t}: national CEP {y} {v} != {nat_cep[y]}")
                if sex != "total":
                    rows.append(exam_row("CEP", sex, "", y, v, f"{edition}, {t.split(':')[0].strip()}"))
                continue
            rows.append(exam_row("CEP", sex, reg, y, v, f"{edition}, {t.split(':')[0].strip()}",
                                 region_cut=True))
    # --- pupils per class, post-primary + secondary (rows "Ratio élèves / classe Enseignement ...")
    t, body = find(T, r"ratio élèves par classe de l.ensemble du post-primaire et du secondaire")
    if t:
        years = None
        for l in body:
            ys = years_of(l)
            if ys:
                years = ys
                continue
            lab, nums = split(l)
            m = re.search(r"Enseignement (général|technique)", lab or "")
            if years and m and len(nums) == len(years):
                pop = f"Pupils per class, post-primary and secondary {m.group(1)} education"
                for y, tok in zip(years, nums):
                    v = _val(tok)
                    if v is not None and keep(y):
                        rows.append(admin_row("pupils_per_class", "secondary", pop, "total", "", y,
                                              "ratio", v, "ratio", f"{edition}, {t.split(':')[0].strip()}"))
    if literacy:
        t, body = find(T, r"Evolution du taux d.alphabétisation des individus de 15 ans et plus$")
        if t:
            for (sex, y), v in sexyear(body).items():
                yy = ay(y)[0]
                if yy in LIT_SURVEY:
                    rows.append(lit_row(yy, sex, v, f"{edition}, {t.split(':')[0].strip()}"))
        t, body = find(T, r"Taux d.alphabétisation des individus de 15 ans et plus par région")
        if t:
            years = None
            for l in body:
                ys = years_of(l)
                if ys:
                    years = ys
                    continue
                lab, nums = split(l)
                name = _region(lab)
                if years and name in REGIONS and len(nums) == len(years):
                    for y, n in zip(years, nums):
                        if y in LIT_SURVEY and _val(n) is not None:
                            rows.append(lit_row(y, "total", _val(n), f"{edition}, {t.split(':')[0].strip()}", geo=name))
        t, body = find(T, r"selon l.âge en 2009 et (en )?2014")
        if t:
            years = None
            for l in body:
                ys = years_of(l)
                if ys:
                    years = ys
                    continue
                lab, nums = split(l)
                m = re.match(r"^(\d+) à (\d+) ans$|^(\d+) ans et plus$", lab)
                if years and m and len(nums) == len(years):
                    band = f"{m.group(1)}-{m.group(2)}" if m.group(1) else f"{m.group(3)}+"
                    for y, n in zip(years, nums):
                        rows.append(lit_row(y, "total", _val(n), f"{edition}, {t.split(':')[0].strip()}", age=band))
    return rows

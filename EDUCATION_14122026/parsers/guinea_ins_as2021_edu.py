"""Guinea, INS Annuaire statistique 2021, chapter 6 (education) -> education rows.

Admin series (INS republishes the primary-education ministry's yearbook,
source line BSD / MEPU-A): survey "Guinea Education Statistics (INS
Annuaire statistique)", data_owner nso, survey_type admin, years as printed
(2015 ... 2021, one column per school year as labelled by INS):
  Tableau 6.28  primary gross enrolment ratio,
  Tableau 6.29  primary net enrolment ratio,
  Tableau 6.30  primary gross completion ratio ("taux brut d'achèvement"),
  each for the eight regions and Guinée, both sexes / Filles / Garçons.
Literacy (15+) compiled from INS surveys and the census, one round each:
  Tableau 6.1  by sex and by milieu (Urbain / Rural) -- QUIBB 2002, EIBEP
               2002-2003, ELEP 2007, ELEP 2012, RGPH 2014, EHCVM 2018-2019;
  Tableau 6.2  by region -- 2007, 2012, 2014, 2018/2019.
The 1983 / 1994-95 / 1996 columns are before the 2000 floor (and 1994-95 is
self-contradictory: total 22.5 below both sexes). The "Conakry" line of
Tableau 6.1 is not read (it overlaps the "Urbain" milieu); Conakry is read as a
region from Tableau 6.2.

WITHHELD: net enrolment ratios above 100 in any sex (Conakry 2017-2021,
Kindia 2020-2021 boys -- a net ratio cannot exceed 100; 7 region-years) and any sex triplet whose total lies outside
the girls / boys range.
ADDED 2026-12-12 (new schema topics): gross / net intake ratio to CP1 by
region and sex (6.26 / 6.27, same rules); primary pupils per classroom and per
teacher (6.16); secondary (collège + lycée) pupils per class and per teacher,
gross / net intake to 7ème and 11ème année by sex (6.33; 11ème net intake 2019
withheld -- boys 28.4 against a total of 7.1).
NOT READ: examination results (6.31 / 6.32 / 6.39 / 6.40 / 6.47 print
candidates and passes as counts only; no pass rate is printed, none derived),
enrolment counts, the
ECOWAS comparison table 31.6 (UN figures).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

ADMIN = "Guinea Education Statistics (INS Annuaire statistique)"
_REGIONS = ("Boké", "Conakry", "Faranah", "Kankan", "Kindia", "Labé", "Mamou", "N'Zérékoré")
_LIT = {"2002": ("QUIBB 2002", "household_survey", "2002"),
        "2002-03": ("EIBEP 2002-2003", "household_survey", "2002-03"),
        "2007": ("ELEP 2007", "household_survey", "2007"),
        "2012": ("ELEP 2012", "household_survey", "2012"),
        "2014": ("RGPH 2014", "census", "2014"),
        "2018/2019": ("EHCVM 2018-2019", "household_survey", "2018/2019")}
_ADMIN_T = {"6. 26": ("gross_intake_ratio_first_grade", "Primary entry-age population (CP1)"),
            "6. 27": ("net_intake_rate_first_grade", "Primary entry-age population (CP1)"),
            "6. 28": ("gross_enrolment_ratio", "Primary school-age population"),
            "6. 29": ("net_enrolment_ratio", "Primary school-age population"),
            "6. 30": ("completion_rate", "Primary gross completion (taux brut d'achèvement)")}


def _num(t):
    t = t.replace(",", ".")
    return float(t) if re.fullmatch(r"\d+(\.\d+)?", t) else None


def _norm(name):
    return name.replace("’", "'").strip()


def _rec(survey, stype, topic, pop, sex, period, ref, br, char, geo, loc, value, table, age="Total"):
    return {
        "survey": survey, "survey_type": stype, "data_owner": "nso",
        "topic": topic, "level": "all" if topic == "literacy_rate" else "primary",
        "category": "Total", "population": pop, "sex": sex, "age_group": age,
        "breakdown": br, "breakdown_label": {"total": "Total", "region": "Région administrative",
                                             "residence": "Milieu de résidence"}[br],
        "characteristic": char, "geography": geo, "locality": loc,
        "period": period, "reference_period": ref,
        "frequency": "annual" if stype == "admin" else "ad_hoc",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _table(lines, ident):
    """Body of the real table (the list of tables repeats the title with a
    page number and no body): the first match whose body has a year line."""
    for i, l in enumerate(lines):
        if not re.match(rf"^Tableau {re.escape(ident)}\s*:", l):
            continue
        out = []
        for m in lines[i + 1:]:
            if m.startswith("Source") or m.startswith("Tableau"):
                break
            out.append(m)
        if any(re.match(r"^(\d{4}|1983)\s", x) for x in out):
            return out
    raise ValueError(f"Tableau {ident}: body not found")


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    pages = [i for i, p in enumerate(doc[:120])
             if re.search(r"Tableau 6\. (1|2|16|26|27|28|29|30|33):", p.get_text())]
    with pdfplumber.open(local_path) as pdf:
        lines = []
        for i in pages:
            lines += [l.strip() for l in (pdf.pages[i].extract_text() or "").splitlines()]
    rows = []
    # --- admin: region blocks (region row = both sexes, then Filles, Garçons)
    for ident, (topic, pop) in _ADMIN_T.items():
        body = _table(lines, ident)
        years = next(l.split() for l in body if re.fullmatch(r"(\d{4}\s+){3,}\d{4}", l))
        cur, got = None, {}
        for l in body:
            toks = l.split()
            vals = [_num(t) for t in toks[-len(years):]]
            if len(toks) <= len(years) or None in vals:
                continue
            lab = _norm(" ".join(toks[:-len(years)]))
            if lab in _REGIONS or lab == "Guinée":
                cur = lab
                got[(cur, "total")] = vals
            elif lab in ("Filles", "Garçons") and cur:
                got[(cur, "female" if lab == "Filles" else "male")] = vals
        if len(got) != 3 * (len(_REGIONS) + 1):
            raise ValueError(f"Tableau {ident}: {len(got)} rows read")
        tref = f"INS Annuaire statistique 2021, Tableau {ident.replace(' ', '')}"
        for area in _REGIONS + ("Guinée",):
            nat = area == "Guinée"
            for j, y in enumerate(years):
                t, f, m = got[(area, "total")][j], got[(area, "female")][j], got[(area, "male")][j]
                if not min(f, m) - 0.5 <= t <= max(f, m) + 0.5:
                    continue
                if topic == "net_enrolment_ratio" and max(t, f, m) > 100:
                    continue
                for sex, v in (("total", t), ("female", f), ("male", m)):
                    rows.append(_rec(ADMIN, "admin", topic, pop, sex, y, y,
                                     "total" if nat else "region", "Total" if nat else area,
                                     "Total country" if nat else area, "all", v, tref))
    # --- added 2026-12-12: single-row ratios (6.16 primary, 6.33 secondary)
    #     and grade-7 / grade-11 intake by sex (6.33)
    for ident, specs in (
            ("6. 16", (("Ratio élèves/salle de classe", "pupils_per_classroom", "primary",
                        "Pupils per classroom, primary"),
                       ("Ratio élèves/enseignant", "pupil_teacher_ratio", "primary",
                        "Pupils per teacher, primary"))),
            ("6. 33", (("Ratio élèves/ classe", "pupils_per_class", "secondary",
                        "Pupils per class, secondary (collège + lycée)"),
                       ("Ratio élèves/ enseignant", "pupil_teacher_ratio", "secondary",
                        "Pupils per teacher, secondary (collège + lycée)")))):
        body = _table(lines, ident)
        years = next(l.split() for l in body if re.fullmatch(r"(\d{4}\s+){3,}\d{4}", l))
        n = len(years)
        tref = f"INS Annuaire statistique 2021, Tableau {ident.replace(' ', '')}"
        for lab, topic, level, pop in specs:
            line = next((l for l in body if l.startswith(lab)), None)
            if line is None:
                continue
            vals = [_num(t) for t in line.split()[-n:]]
            if None in vals:
                continue
            for y, v in zip(years, vals):
                r = _rec(ADMIN, "admin", topic, pop, "total", y, y, "total", "Total", "Total country",
                         "all", v, tref)
                r.update(level=level, measure="ratio", unit="ratio")
                rows.append(r)
        if ident == "6. 33":
            for lab, topic, level, pop in (
                    ("Taux brut d’inscription en 7", "gross_intake_ratio_first_grade", "lower_secondary",
                     "Lower-secondary entry-age population (7ème année)"),
                    ("Taux net d’inscription en 7", "net_intake_rate_first_grade", "lower_secondary",
                     "Lower-secondary entry-age population (7ème année)"),
                    ("Taux brut d’inscription en 11", "gross_intake_ratio_first_grade", "upper_secondary",
                     "Upper-secondary entry-age population (11ème année)"),
                    ("Taux net d’inscription en 11", "net_intake_rate_first_grade", "upper_secondary",
                     "Upper-secondary entry-age population (11ème année)")):
                k = next((i for i, l in enumerate(body) if l.startswith(lab)), None)
                if k is None or not body[k + 1].startswith("Filles") or not body[k + 2].startswith("Garçons"):
                    continue
                trip = [[_num(t) for t in body[k + j].split()[-n:]] for j in range(3)]
                if any(None in v for v in trip):
                    continue
                if topic.startswith("gross"):
                    gross_trip = trip
                for j, y in enumerate(years):
                    t, f, m = trip[0][j], trip[1][j], trip[2][j]
                    if not min(f, m) - 0.5 <= t <= max(f, m) + 0.5:
                        continue
                    if topic.startswith("net") and any(trip[i][j] == gross_trip[i][j] for i in range(3)):
                        continue        # 11ème 2019: boys' net 28.4 repeats the boys' gross 28.4 (total 7.1)
                    for sex, v in (("total", t), ("female", f), ("male", m)):
                        r = _rec(ADMIN, "admin", topic, pop, sex, y, y, "total", "Total",
                                 "Total country", "all", v, tref)
                        r["level"] = level
                        rows.append(r)
    # --- literacy by sex and milieu (6.1)
    body = _table(lines, "6. 1")
    hdr = next(l for l in body if l.startswith("1983"))
    cols = hdr.split()
    for l in body:
        toks = l.split()
        lab = " ".join(toks[:-len(cols)]) if len(toks) > len(cols) else None
        if lab not in ("Total", "Masculin", "Féminin", "Urbain", "Rural"):
            continue
        vals = [_num(t) for t in toks[-len(cols):]]
        for c, v in zip(cols, vals):
            if c not in _LIT or v is None:
                continue
            name, stype, ref = _LIT[c]
            sex = {"Masculin": "male", "Féminin": "female"}.get(lab, "total")
            br = "residence" if lab in ("Urbain", "Rural") else "total"
            row = _rec(f"Guinea {name}", stype, "literacy_rate", "Population aged 15 and over", sex,
                       c[:4], ref, br, lab if br == "residence" else "Total", "Total country",
                       {"Urbain": "urban", "Rural": "rural"}.get(lab, "all"), v,
                       "INS Annuaire statistique 2021, Tableau 6.1", age="15+")
            if not (lab == "Total" and any(r["survey"] == row["survey"] and r["sex"] == "total"
                                           and r["breakdown"] == "total" for r in rows)):
                rows.append(row)
    # --- literacy by region (6.2)
    body = _table(lines, "6. 2")
    cols = next(l for l in body if l.startswith("2007")).split()
    for l in body:
        toks = l.split()
        if len(toks) <= len(cols):
            continue
        lab = _norm(" ".join(toks[:-len(cols)]))
        if lab not in _REGIONS:
            continue
        for c, t in zip(cols, toks[-len(cols):]):
            v = _num(t)
            if v is None:
                continue
            name, stype, ref = _LIT[c]
            rows.append(_rec(f"Guinea {name}", stype, "literacy_rate", "Population aged 15 and over",
                             "total", c[:4], ref, "region", lab, lab, "all", v,
                             "INS Annuaire statistique 2021, Tableau 6.2", age="15+"))
    return pd.DataFrame(rows)


PARSERS = {"guinea_ins_as2021_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Guinea/guinea_ins_annuaire_statistique_2021.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Primary school-age population", "total", "Total", "2021"): 100.2,
    ("net_enrolment_ratio", "primary", "Primary school-age population", "female", "Total", "2015"): 57.6,
    ("completion_rate", "primary", "Primary gross completion (taux brut d'achèvement)", "male", "Total", "2019"): 62.8,
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2014"): 32.0,
    ("gross_intake_ratio_first_grade", "primary", "Primary entry-age population (CP1)", "total", "Total", "2021"): 116.8,
    ("net_intake_rate_first_grade", "primary", "Primary entry-age population (CP1)", "female", "Total", "2015"): 36.1,
    ("pupils_per_classroom", "primary", "Pupils per classroom, primary", "total", "Total", "2015"): 41.3,
    ("pupils_per_class", "secondary", "Pupils per class, secondary (collège + lycée)", "total", "Total", "2021"): 39.2,
    ("literacy_rate", "all", "Population aged 15 and over", "female", "Total", "2018"): 27.7,
}

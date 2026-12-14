"""Madagascar RGPH-3 (2018 census) thematic report "Compétences linguistiques
et scolarisation à Madagascar" (INSTAT, February / October 2021) -> education
rows. NSO's own file. Census rows -> "Madagascar RGPH 2018" (period 2018);
the report also prints EPM 2010 (INSTAT household survey) figures, emitted
under their own round, and 1993-census figures, which are read (for the
consistency checks) but NOT emitted: the collector's floor is 2000.

Read:
  Tableau 4.13  gross pre-school enrolment ratio by region (22 + MADAGASCAR) x
                Urbain / Rural / Ensemble x sex
  Tableau 4.22  primary gross (2018) and net (1993, 2018) enrolment ratios,
                boys and girls (no both-sexes figure printed; none derived)
  Tableau 4.39  higher education: students (count), GER, NER by sex
  Tableau 2.17  literacy rate by five-year age group 15-59 and sex, 1993 and 2018
  Tableau 1.2   key indicators: only the cells printed under an unambiguous
                column (rows printing "-" + two values, or three values)
WITHHELD (as-published rule):
  * Tableau 1.2 primary NER 1993 = 48.3 is below BOTH sexes' 1993 rates in
    Tableau 4.22 (boys 49.64, girls 49.02): self-contradictory.
  * Tableau 1.2 rows printing two values under three year columns (literacy
    15+, population 3-29, lower-secondary NER): the column is ambiguous.
  * Tableau 2.17 "ENSEMBLE" row (three values under six columns; 77.1 vs
    Tableau 1.2's 76.7 for 2018).
  * Tableau 4.22 indices (boys/girls; the 1993 index 0.97 contradicts
    49.64/49.02) and Tableau 4.35 (mixed EPM 2010 / ENSOMD 2012 / 2018
    columns with cells missing).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

_N = r"\d+(?:,\d+)?"
_POP = {
    "pre_primary": "Children of official pre-school age",
    "primary": "Children of official primary school age",
    "lower_secondary": "Children of official lower secondary school age",
    "upper_secondary": "Children of official upper secondary school age",
    "tertiary": "Population of official higher-education age",
}
_LVL = {"primaire": "primary", "secondaire1": "lower_secondary", "secondaire2": "upper_secondary",
        "supérieur": "tertiary"}


def _f(s):
    return float(s.replace(",", "."))


def _rec(survey, stype, period, topic, level, pop, sex, value, measure, unit, table,
         breakdown="total", char="Total", geo="Total country", locality="all", age="Total"):
    return {
        "survey": survey, "survey_type": stype, "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": age, "breakdown": breakdown,
        "breakdown_label": {"total": "Total", "region": "Région", "residence": "Milieu de résidence",
                            "age": "Groupe d'âge"}[breakdown],
        "characteristic": char, "geography": geo, "locality": locality,
        "period": period, "reference_period": period, "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _block(texts, tid):
    for t in texts:
        lines = t.splitlines()
        for i, l in enumerate(lines):
            if re.match(rf"^Tableau {re.escape(tid)}\.\s", l) and                     any(re.match(r"^(Indicateurs|Masculin|Urbain|1993|Région|Garçon)", x.strip())
                        for x in lines[i + 1:i + 6]):
                return lines[i + 1:]
    raise ValueError(f"Tableau {tid} not found")


def parse(local_path: str) -> pd.DataFrame:
    # locate the table pages with PyMuPDF (fast), lay them out with pdfplumber
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    want = re.compile(r"Tableau (1\.2|2\.17|4\.13|4\.22|4\.39)\.")
    idx = [i for i, p in enumerate(fitz.open(local_path)) if i >= 40 and want.search(p.get_text())]
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in idx]
    C = ("Madagascar RGPH 2018", "census", "2018")
    rows = []

    # 4.13 pre-school GER: region x (urban, rural, all) x (M, F, T)
    seen_nat = False
    for l in _block(texts, "4.13"):
        m = re.match(rf"^(.+?)\s+((?:{_N}\s+){{8}}{_N})$", l.strip())
        if not m:
            if seen_nat:
                break
            continue
        name, vals = m.group(1), [_f(x) for x in m.group(2).split()]
        nat = name == "MADAGASCAR"
        for b, loc in enumerate(("urban", "rural", "all")):
            for s, sex in enumerate(("male", "female", "total")):
                v = vals[3 * b + s]
                if nat and loc == "all":
                    kw = {}
                elif nat:
                    kw = dict(breakdown="residence", char={"urban": "Urbain", "rural": "Rural"}[loc], locality=loc)
                else:
                    kw = dict(breakdown="region", char=name, geo=name, locality=loc)
                rows.append(_rec(*C, "gross_enrolment_ratio", "pre_primary", _POP["pre_primary"], sex, v,
                                 "rate", "percent", "Tableau 4.13", **kw))
        seen_nat = seen_nat or nat
    if not seen_nat:
        raise ValueError("Tableau 4.13: MADAGASCAR row not read")

    # 4.22 primary: TBS 2018 only (1993 "-"), TNS 1993 + 2018; boys / girls only
    blk = _block(texts, "4.22")
    for l in blk[:8]:
        m = re.match(r"^(TBS|TNS)\s+(.*)$", l.strip())
        if not m:
            continue
        cells = m.group(2).split()
        if len(cells) != 6:
            raise ValueError(f"Tableau 4.22 row {l!r}")
        topic = "gross_enrolment_ratio" if m.group(1) == "TBS" else "net_enrolment_ratio"
        for (y, surv), off in ((("1993", "Madagascar RGPH 1993"), 0), (("2018", "Madagascar RGPH 2018"), 3)):
            for k, sex in enumerate(("male", "female")):
                if cells[off + k] != "-":
                    rows.append(_rec(surv, "census", y, topic, "primary", _POP["primary"], sex,
                                     _f(cells[off + k]), "rate", "percent", "Tableau 4.22"))

    # 4.39 higher education by sex
    for l in _block(texts, "4.39")[:8]:
        s = l.strip()
        m = re.match(r"^Nombre total d.étudiants\s+(\d+ \d{3})\s+(\d+ \d{3})\s+(\d+ \d{3})$", s)
        if m:
            vals = [int(x.replace(" ", "")) for x in m.groups()]
            if vals[0] + vals[1] != vals[2]:
                raise ValueError(f"Tableau 4.39 students {vals}")
            for sex, v in zip(("male", "female", "total"), vals):
                rows.append(_rec(*C, "enrolment", "tertiary", "Students in higher education", sex, v,
                                 "count", "persons", "Tableau 4.39"))
        m = re.match(rf"^(TBS|TNS)\s*(?:en\s*)?\(\s*(?:en\s*)?%\s*\)\s+({_N})\s+({_N})\s+({_N})$", s)
        if m:
            topic = "gross_enrolment_ratio" if m.group(1) == "TBS" else "net_enrolment_ratio"
            for sex, v in zip(("male", "female", "total"), m.groups()[1:]):
                rows.append(_rec(*C, topic, "tertiary", _POP["tertiary"], sex, _f(v), "rate", "percent",
                                 "Tableau 4.39"))

    # 2.17 literacy by age and sex, 1993 and 2018
    for l in _block(texts, "2.17")[:20]:
        m = re.match(rf"^(\d\d-\d\d) ans\s+((?:{_N}\s+){{5}}{_N})$", l.strip())
        if not m:
            continue
        age, vals = m.group(1), [_f(x) for x in m.group(2).split()]
        for (y, surv), off in ((("1993", "Madagascar RGPH 1993"), 0), (("2018", "Madagascar RGPH 2018"), 3)):
            for k, sex in enumerate(("male", "female", "total")):
                rows.append(_rec(surv, "census", y, "literacy_rate", "all", "Population aged 15 and over", sex,
                                 vals[off + k], "rate", "percent", "Tableau 2.17", breakdown="age", char=age,
                                 age=age))

    # 1.2 key indicators: "- v2010 v2018" rows and full rows (1993 primary NER withheld)
    for l in _block(texts, "1.2")[:16]:
        m = re.match(rf"^(TBS|TNS) au niveau (primaire|secondaire1|secondaire2|supérieur)\s+(-|{_N})\s+({_N})\s+({_N})$",
                     l.strip())
        if not m:
            continue
        topic = "gross_enrolment_ratio" if m.group(1) == "TBS" else "net_enrolment_ratio"
        lvl = _LVL[m.group(2)]
        rows.append(_rec("Madagascar EPM 2010", "household_survey", "2010", topic, lvl, _POP[lvl], "total",
                         _f(m.group(4)), "rate", "percent", "Tableau 1.2"))
        rows.append(_rec(*C, topic, lvl, _POP[lvl], "total", _f(m.group(5)), "rate", "percent", "Tableau 1.2"))
    df = pd.DataFrame(rows)
    # "TNS au niveau supérieur" is printed twice (4,0 and 4): keep one, after checking they agree
    key = ["survey", "topic", "level", "population", "sex", "breakdown", "characteristic", "geography",
           "locality", "age_group", "period"]
    dup = df[df.duplicated(key, keep=False)]
    for _, g in dup.groupby(key):
        if g["value"].nunique() != 1:
            raise ValueError(f"conflicting repeats: {g[['table_ref', 'value']].values.tolist()}")
    df = df.drop_duplicates(key, keep="first")
    # the collector's floor is 2000: the 1993-census columns are read (they take
    # part in the consistency checks above) but not emitted
    return df[df["period"].astype(int) >= 2000].reset_index(drop=True)


PARSERS = {"madagascar_rgph_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Madagascar/madagascar_rgph3_competences_linguistiques_scolarisation.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "pre_primary", _POP["pre_primary"], "total", "Total", "2018"): 33.1,
    ("gross_enrolment_ratio", "primary", _POP["primary"], "total", "Total", "2018"): 105.3,
    ("net_enrolment_ratio", "primary", _POP["primary"], "female", "Total", "2018"): 68.6,
    ("enrolment", "tertiary", "Students in higher education", "total", "Total", "2018"): 203812,
    ("net_enrolment_ratio", "tertiary", _POP["tertiary"], "total", "Total", "2018"): 4.0,
    ("gross_enrolment_ratio", "primary", _POP["primary"], "total", "Total", "2010"): 118.0,
}

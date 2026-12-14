"""São Tomé and Príncipe IV RGPH 2012, thematic report "Características
educacionais da população" (INE STP) -> education rows. Census 2012 -> period
2012, survey_type census. NSO's own file, read from its Wayback `id_` capture
(ine.st no longer serves it).

Read:
  Tabela 3.4  illiterates (count) and illiteracy rate, population 15+, by
              five-year age group and sex (Total row = national);
  Tabela 5.1  "taxa de escolarização actual" (share of each age group now in
              school), by specific age group and sex. The 6-14 group is printed
              twice (conventional and UNESCO groupings) with identical values;
              it is emitted once and the copy asserted equal. The RDSTP row is
              the population aged 3+;
  Tabela 5.3 / 5.4  gross / net enrolment rate, ensino básico (official age
              6-11), and 5.5 / 5.6 ensino secundário (12-17), by sex, for the
              country (RDSTP), urban / rural and the seven districts.
Tables 3.3 / 3.5 are printed as images in this file (not read; no OCR).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Sao Tome and Principe RGPH 2012"
PERIOD = "2012"
_DISTRICTS = ("Água Grande", "Mé-Zóchi", "Cantagalo", "Caué", "Lembá", "Lobata", "Príncipe")
_NUM = r"\d+(?:,\d+)?"


def _f(s):
    return float(s.replace(",", "."))


def _rec(topic, level, cat, pop, sex, age, br, ch, measure, value, unit, table):
    geo = ch if br == "region" else "Total country"
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Meio de residência",
                            "region": "Distrito", "age": "Grupo etário"}[br],
        "characteristic": "Total" if br == "total" else ch, "geography": geo,
        "locality": {"Urbano": "urban", "Rural": "rural"}.get(ch, "all") if br == "residence" else "all",
        "period": PERIOD, "reference_period": PERIOD, "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": table, "series_code": "",
    }


def _page(texts, title):
    for t in texts:
        if title in t and re.search(r"\d+,\d+", t):
            return t
    raise ValueError(f"STP RGPH 2012: {title!r} not found")


def _three(text, start_title):
    """Rows 'label v v v' (label possibly on the line before the numbers)."""
    lines = [l.strip() for l in text.splitlines()]
    i = next(k for k, l in enumerate(lines) if l.startswith(start_title))
    out, prev = [], ""
    for l in lines[i + 1:]:
        m = re.match(rf"^(.*?)\s*({_NUM}) ({_NUM}) ({_NUM})$", l)
        if m:
            lab = m.group(1).strip() or prev
            out.append((lab, [_f(m.group(k)) for k in (2, 3, 4)]))
            prev = ""
        elif l and not re.search(r"\d", l):
            prev = l
    return out


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[25:60]]
    rows = []
    # --- 3.4 illiteracy
    t = _page(texts, "Tabela 3.4: Efectivos dos analfabetos")
    pop15 = "Population aged 15 and over"
    n = 0
    for l in t.splitlines():
        m = re.match(rf"^(Total|\d{{2}}-\d{{2}}|80\+) (\d+) ({_NUM}) (\d+) ({_NUM}) (\d+) ({_NUM})$", l.strip())
        if not m:
            continue
        lab = m.group(1)
        br, ch, age = ("total", "Total", "15+") if lab == "Total" else ("age", lab, lab)
        cnt = [int(m.group(k)) for k in (2, 4, 6)]
        if cnt[1] + cnt[2] != cnt[0]:
            raise ValueError(f"3.4 {lab}: counts do not add up")
        for k, sex in enumerate(("total", "male", "female")):
            rows.append(_rec("illiteracy_rate", "all", "Total", pop15, sex, age, br, ch, "rate",
                             _f(m.group(3 + 2 * k)), "percent", "Tabela 3.4"))
            rows.append(_rec("literacy_status", "all", "Analfabetos", pop15, sex, age, br, ch,
                             "count", cnt[k], "persons", "Tabela 3.4"))
        n += 1
    if n != 15:
        raise ValueError(f"3.4: {n} rows")
    # --- 5.1 current schooling rate by age group
    t = _page(texts, "Tabela 5.1: Taxa de escolarização actual")
    seen = {}
    for l in t.splitlines():
        m = re.match(rf"^[`´']?(RDSTP|\d{{1,2}}-\d{{1,2}}) ({_NUM}) ({_NUM}) ({_NUM})$", l.strip())
        if not m:
            continue
        lab = m.group(1)
        v = [_f(m.group(k)) for k in (2, 3, 4)]
        if lab in seen:
            if seen[lab] != v:
                raise ValueError(f"5.1 {lab} printed twice with different values")
            continue
        seen[lab] = v
        age = "3+" if lab == "RDSTP" else lab
        for k, sex in enumerate(("total", "male", "female")):
            rows.append(_rec("age_specific_enrolment_rate", "all", "Total",
                             f"Population aged {age} years", sex, age, "total", "Total",
                             "rate", v[k], "percent", "Tabela 5.1"))
    if len(seen) != 10:
        raise ValueError(f"5.1: {sorted(seen)}")
    # --- 5.3-5.6 GER / NER
    for tab, topic, level, pop in (
            ("Tabela 5.3:", "gross_enrolment_ratio", "primary", "Population aged 6-11 (official age, ensino básico)"),
            ("Tabela 5.4:", "net_enrolment_ratio", "primary", "Population aged 6-11 (official age, ensino básico)"),
            ("Tabela 5.5:", "gross_enrolment_ratio", "secondary", "Population aged 12-17 (official age, ensino secundário)"),
            ("Tabela 5.6:", "net_enrolment_ratio", "secondary", "Population aged 12-17 (official age, ensino secundário)")):
        got = dict(_three(_page(texts, tab), tab))
        need = ("RDSTP", "Urbano", "Rural") + _DISTRICTS
        if set(need) - set(got):
            raise ValueError(f"{tab} missing {set(need) - set(got)}")
        for lab in need:
            br = "total" if lab == "RDSTP" else "residence" if lab in ("Urbano", "Rural") else "region"
            for k, sex in enumerate(("total", "male", "female")):
                rows.append(_rec(topic, level, "Total", pop, sex, "Total", br, lab, "rate",
                                 got[lab][k], "percent", tab.rstrip(":")))
    return pd.DataFrame(rows)


PARSERS = {"sao_tome_rgph_2012_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Sao_Tome_and_Principe/stp_rgph_2012_caracteristicas_educacionais.pdf"
CHECKS = {
    ("illiteracy_rate", "all", "Population aged 15 and over", "total", "Total"): 9.85,
    ("illiteracy_rate", "all", "Population aged 15 and over", "female", "Total"): 14.54,
    ("literacy_status", "all", "Population aged 15 and over", "total", "Analfabetos"): 10260,
    ("gross_enrolment_ratio", "primary", "Population aged 6-11 (official age, ensino básico)", "total", "Total"): 112.07,
    ("net_enrolment_ratio", "secondary", "Population aged 12-17 (official age, ensino secundário)", "female", "Total"): 51.38,
    ("age_specific_enrolment_rate", "all", "Population aged 6-11 years", "total", "Total"): 89.22,
}

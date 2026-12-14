"""Cameroon 3ème RGPH 2005, Volume II Tome 2 "Scolarisation - Instruction -
Alphabétisation" (BUCREP, the census bureau) -> education rows. Census 2005
-> period 2005, survey_type census, data_owner nso. BUCREP's own file via its
Wayback `id_` capture (bucrep.cm phocadownload id 90; the live link is 404).

Regional tables (ten regions + ENSEMBLE; nine cells per row = urban M F T,
rural M F T, all M F T; region = breakdown `region`, urban / rural = locality):
  3.5   taux de fréquentation scolaire à 6 ans  -> age_specific_enrolment_rate (age 6)
  3.6 / 3.7    primary gross / net enrolment rate (6-11; 6-12 in Nord-Ouest
               and Sud-Ouest, the anglophone primary cycle -- footnote *)
  3.9 / 3.10   secondary gross / net enrolment rate (12-18; 13-19 NO / SO)
  3.11 / 3.12  net enrolment rate, secondary 1st cycle / 2nd cycle
  3.13         gross enrolment rate, higher education (19-24; 20-24 NO / SO)
  5.2          literacy rate in the official languages, population 15+
National tables:
  3.8   attendance rate of children 6-11 / 6-12 and 6-14 by residence and sex
        (the early-school-leaving and "marginalisation" rates are not schema
        topics)
  3.14  girls/boys ratio and gender parity index by level and residence
  4.3   population 15+ by level of instruction (%), residence x sex
  4.2   population 15+ by highest diploma (%), residence x sex
Checks: in every row the both-sexes cell lies between the male and female
cells, and the all-residence cell between urban and rural (0.15 tolerance for
rounding); distributions sum to 100 (+/- 0.3). A row failing a check is
withheld (and listed in WITHHELD below).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Cameroon RGPH 2005"
_N = r"\d+,\d"
_ROW9 = re.compile(rf"^([A-ZÉÈ][A-ZÉÈ \-]+?)(?: \*)? ((?:{_N} ){{8}}{_N})$")
_REGIONS = {"ADAMAOUA", "CENTRE", "EST", "EXTREME-NORD", "LITTORAL", "NORD", "NORD-OUEST", "OUEST",
            "SUD", "SUD-OUEST"}
_LOCS = (("urban", "Urbain"), ("rural", "Rural"), ("all", None))
_SEX3 = ("male", "female", "total")
WITHHELD: list = []


def _f(s):
    return float(s.replace(",", "."))


def _rec(topic, level, cat, pop, sex, age, geo, loc, measure, value, unit, table):
    nat = geo == "ENSEMBLE"
    if nat:
        br, bl, ch = ("total", "Total", "Total") if loc == "all" else ("residence", "Milieu de résidence",
                                                                       dict(_LOCS)[loc])
    else:
        br, bl, ch = "region", "Région", geo.title()
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": br, "breakdown_label": bl, "characteristic": ch,
        "geography": "Total country" if nat else geo.title(), "locality": loc,
        "period": "2005", "reference_period": "2005", "frequency": "ad_hoc", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _between(v, a, b):
    return min(a, b) - 0.15 <= v <= max(a, b) + 0.15


def _consistent(c):
    """c = 9 cells (U M F T, R M F T, A M F T)."""
    for k in (0, 3, 6):
        if not _between(c[k + 2], c[k], c[k + 1]):
            return False
    for s in (0, 1, 2):
        if not _between(c[6 + s], c[s], c[3 + s]):
            return False
    return True


def _page(texts, title):
    for t in texts:
        if title in t:
            return t.split(title, 1)[1]
    raise ValueError(f"Cameroon RGPH 2005: {title!r} not found")


def _regional(texts, num, title, topic, level, pop, age, measure="rate", unit="percent"):
    body = _page(texts, f"Tableau {num}. {title}")
    rows, n = [], 0
    for l in body.splitlines():
        m = _ROW9.match(l.strip())
        if not m:
            continue
        geo = m.group(1).strip()
        if geo not in _REGIONS | {"ENSEMBLE"}:
            continue
        c = [_f(x) for x in m.group(2).split()]
        n += 1
        if not _consistent(c):
            WITHHELD.append((num, geo))
            continue
        for j, (loc, _) in enumerate(_LOCS):
            for s, sex in enumerate(_SEX3):
                rows.append(_rec(topic, level, "Total", pop, sex, age, geo, loc, measure, c[3 * j + s],
                                 unit, f"Tableau {num}"))
        if geo == "ENSEMBLE":
            break
    if n != 11:
        raise ValueError(f"Tableau {num}: {n} rows")
    return rows


def _distribution(texts, num, title, labels, pop):
    body = _page(texts, f"Tableau {num}. {title}")
    lines = [l.strip() for l in body.splitlines()]
    rows, got = [], {}
    for k, l in enumerate(lines):
        m = re.match(rf"^(.*?) ?((?:{_N} ){{8}}{_N})$", l)
        if not m:
            continue
        lab = m.group(1).strip()
        if lab == "" and k:
            lab = lines[k - 1]
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        for full, start, cont in labels:
            if lab == start and (cont is None or nxt == cont):
                got[full] = [_f(x) for x in m.group(2).split()]
        if lab == "TOTAL":
            got["Total"] = [_f(x) for x in m.group(2).split()]
            break
    if set(got) != {l[0] for l in labels} | {"Total"}:
        raise ValueError(f"Tableau {num}: rows {sorted(got)}")
    for j in range(9):
        if abs(sum(v[j] for k, v in got.items() if k != "Total") - 100) > 0.3:
            raise ValueError(f"Tableau {num}: column {j} does not sum to 100")
    for cat, c in got.items():
        for j, (loc, _) in enumerate(_LOCS):
            for s, sex in enumerate(_SEX3):
                rows.append(_rec("attainment", "all", cat, pop, sex, "15+", "ENSEMBLE", loc, "share",
                                 c[3 * j + s], "percent", f"Tableau {num}"))
    return rows


def parse(local_path: str) -> pd.DataFrame:
    WITHHELD.clear()
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(70, 160)]
    pri = "Population of official primary age (6-11; 6-12 in Nord-Ouest and Sud-Ouest)"
    sec = "Population of official secondary age (12-18; 13-19 in Nord-Ouest and Sud-Ouest)"
    rows = []
    rows += _regional(texts, "3.5", "Taux de fréquentation scolaire à 6 ans", "age_specific_enrolment_rate",
                      "all", "Children aged 6 years", "6")
    rows += _regional(texts, "3.6", "Taux brut de scolarisation dans le primaire", "gross_enrolment_ratio",
                      "primary", pri, "Total")
    rows += _regional(texts, "3.7", "Taux net de scolarisation dans le primaire", "net_enrolment_ratio",
                      "primary", pri, "Total")
    rows += _regional(texts, "3.9", "Taux brut de scolarisation dans le secondaire", "gross_enrolment_ratio",
                      "secondary", sec, "Total")
    rows += _regional(texts, "3.10", "Taux net de scolarisation dans le secondaire par", "net_enrolment_ratio",
                      "secondary", sec, "Total")
    rows += _regional(texts, "3.11", "Taux net de scolarisation dans le secondaire 1er", "net_enrolment_ratio",
                      "lower_secondary",
                      "Population of official 1st-cycle secondary age (12-15; 13-17 in Nord-Ouest and Sud-Ouest)",
                      "Total")
    rows += _regional(texts, "3.12", "Taux net de scolarisation dans le secondaire 2nd", "net_enrolment_ratio",
                      "upper_secondary",
                      "Population of official 2nd-cycle secondary age (16-18; 18-19 in Nord-Ouest and Sud-Ouest)",
                      "Total")
    rows += _regional(texts, "3.13", "Taux brut de scolarisation dans le supérieur", "gross_enrolment_ratio",
                      "tertiary", "Population aged 19-24 (20-24 in Nord-Ouest and Sud-Ouest)", "Total")
    rows += _regional(texts, "5.2", "Taux d’alphabétisation en langues officielles de la population de 15",
                      "literacy_rate", "all", "Population aged 15 and over (literacy in an official language)",
                      "15+")
    # 3.8 national attendance rates by residence, age band and sex
    body = _page(texts, "Tableau 3.8. Taux de fréquentation scolaire, de sortie scolaire précoce")
    loc, n = None, 0
    for l in body.splitlines():
        l = l.strip()
        if l in ("Milieu urbain", "Milieu rural", "Ensemble"):
            loc = {"Milieu urbain": "urban", "Milieu rural": "rural", "Ensemble": "all"}[l]
            continue
        m = re.match(rf"^(6-11 / 6-12 ans \*|6-14 ans) ((?:{_N} ){{8}}{_N})$", l)
        if not m or loc is None:
            continue
        c = [_f(x) for x in m.group(2).split()]
        age = "6-14" if m.group(1) == "6-14 ans" else "6-11"
        pop = ("Children aged 6-14" if age == "6-14"
               else "Children aged 6-11 (6-12 in Nord-Ouest and Sud-Ouest)")
        if not _between(c[2], c[0], c[1]):
            WITHHELD.append(("3.8", f"{loc} {age}"))
            continue
        for s, sex in enumerate(_SEX3):
            rows.append(_rec("age_specific_enrolment_rate", "all", "Total", pop, sex, age, "ENSEMBLE", loc,
                             "rate", c[s], "percent", "Tableau 3.8"))
        n += 1
        if loc == "all" and age == "6-14":
            break
    if n != 6:
        raise ValueError(f"Tableau 3.8: {n} rows")
    # 3.14 girls/boys ratio and gender parity index
    body = _page(texts, "Tableau 3.14. Rapport filles/garçons et indice de parité")
    loc = None
    for l in body.splitlines():
        l = l.strip()
        if l in ("MILIEU URBAIN", "MILIEU RURAL", "ENSEMBLE"):
            loc = {"MILIEU URBAIN": "urban", "MILIEU RURAL": "rural", "ENSEMBLE": "all"}[l]
            continue
        m = re.match(r"^(Rapport filles/garçons|Indice de parité entre sexes) (\d,\d\d) (\d,\d\d) (\d,\d\d)$", l)
        if not m or loc is None:
            continue
        for lv, v in zip(("primary", "secondary", "tertiary"), m.groups()[1:]):
            pop = ("Ratio of girls to boys enrolled" if m.group(1).startswith("Rapport")
                   else "Gender parity index of the gross enrolment ratio")
            rows.append(_rec("gender_parity_index", lv, "Total", f"{pop}, {lv}", "total", "Total",
                             "ENSEMBLE", loc, "index", _f(v), "index", "Tableau 3.14"))
        if loc == "all" and m.group(1).startswith("Indice"):
            break
    rows += _distribution(texts, "4.3", "Répartition (%) de la population de 15 ans et plus par niveau",
                          [("Sans niveau", "SANS NIVEAU", None), ("Primaire", "PRIMAIRE", None),
                           ("Secondaire 1", "SECONDAIRE 1", None), ("Secondaire 2", "SECONDAIRE 2", None),
                           ("Supérieur", "SUPERIEUR", None)],
                          "Population aged 15 and over, by level of instruction")
    rows += _distribution(texts, "4.2", "Répartition (%) de la population âgée de 15 ans et plus par diplôme",
                          [("Sans diplôme", "SANS DIPLOME", None), ("CEPE / CEP / FSLC", "CEPE / CEP / FSLC", None),
                           ("BEPC / CAP / GCE O Level", "BEPC / CAP /", "GCE O Level"),
                           ("Probatoire", "PROBATOIRE", None),
                           ("Baccalauréat / GCE A Level", "BACCALAUREAT /", "GCE A Level"),
                           ("DEUG / BTS / HND / DUT", "DEUG / BTS / HND / DUT", None),
                           ("Licence / DIPES 1 / Ingénieur travaux", "LICENCE / DIPES 1 /", "INGENIEUR TRAVAUX"),
                           ("Maîtrise", "MAITRISE", None),
                           ("DEA / DESS / DIPES 2 / Ingénieur conception", "DEA / DESS / DIPES 2 /",
                            "INGENIEUR CONCEPTION"),
                           ("Doctorat / PhD", "DOCTORAT / PhD", None)],
                          "Population aged 15 and over, by highest diploma")
    return pd.DataFrame(rows)


PARSERS = {"cameroon_rgph_2005_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cameroon/cameroon_rgph_2005_tome2_scolarisation.pdf"
_PRI = "Population of official primary age (6-11; 6-12 in Nord-Ouest and Sud-Ouest)"
CHECKS = {
    ("gross_enrolment_ratio", "primary", _PRI, "total", "Total"): 105.8,
    ("net_enrolment_ratio", "primary", _PRI, "total", "Total"): 75.5,
    ("literacy_rate", "all", "Population aged 15 and over (literacy in an official language)", "total", "Total"): 70.0,
    ("attainment", "all", "Population aged 15 and over, by level of instruction", "total", "Sans niveau"): 29.2,
    ("gross_enrolment_ratio", "tertiary", "Population aged 19-24 (20-24 in Nord-Ouest and Sud-Ouest)",
     "female", "Total"): 9.6,
}

"""Congo RGPH 2007 "principales données" (CNSEE, now INS) -> education rows.
Census 2007 -> period 2007. NSO's own file via its Wayback `id_` capture
(cnsee.org/pdf/rgph2007pd.pdf). No education thematic report of this census
was found online (CNSEE / INS sites, Wayback, web search).

Read:
  Tableau 14  national, Ensemble / Masculin / Féminin: literacy rate in French
              (ages 9+, 15+, 15-24), illiteracy rate in any language (9+, 15+,
              15-24), primary gross and net enrolment rates, specific enrolment
              rate (primary and secondary, 6-16). Note: the female literacy
              rate 9+ is printed "7 6,2%" -- read as 76,2 (a stray space).
  Tableau 29  "Indicateurs socioéconomiques" of the INDIGENOUS (autochtone /
              Pygmy) population (section "Populations autochtones", tables
              24-29): the same enrolment indicators plus the "épuré" primary
              specific rates (6-14, 6-16). Their population label names the
              indigenous population, so they never mix with Tableau 14.
Checks: Ensemble lies between Masculin and Féminin (0.15); a failing
indicator would be withheld.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Congo RGPH 2007"
_P = r"(\d ?\d*,\d)%"
_T14 = [
    ("Taux d’alphabétisation en langue française (9 ans et +)", "literacy_rate", "all",
     "Population aged 9 and over (literacy in French)", "9+"),
    ("Taux d’alphabétisation en langue française (15 ans et +)", "literacy_rate", "all",
     "Population aged 15 and over (literacy in French)", "15+"),
    ("Taux d’alphabétisation en langue française (15 – 24 ans)", "literacy_rate", "all",
     "Population aged 15-24 (literacy in French)", "15-24"),
    ("Taux d’analphabétisme (toutes langues confondues) (9 ans et +)", "illiteracy_rate", "all",
     "Population aged 9 and over (illiterate in every language)", "9+"),
    ("Taux d’analphabétisme (toutes langues confondues) (15 ans et +)", "illiteracy_rate", "all",
     "Population aged 15 and over (illiterate in every language)", "15+"),
    ("Taux d’analphabétisme (toutes langues confondues) (15 – 24 ans)", "illiteracy_rate", "all",
     "Population aged 15-24 (illiterate in every language)", "15-24"),
    ("Taux brut de scolarisation au primaire", "gross_enrolment_ratio", "primary",
     "Population of official primary age", "Total"),
    ("Taux net de scolarisation au primaire", "net_enrolment_ratio", "primary",
     "Population of official primary age", "Total"),
    ("Taux spécifique de scolarisation (primaire et secondaire 6 – 16 ans)", "age_specific_enrolment_rate", "all",
     "Population aged 6-16 (primary and secondary)", "6-16"),
]
_IND = "Indigenous (autochtone / Pygmy) population"
_T29 = [
    ("Taux spécifique de scolarisation au primaire", "age_specific_enrolment_rate", "all",
     f"{_IND} aged 6-16 (primary and secondary)", "6-16"),
    ("Taux brut de scolarisation (au primaire)", "gross_enrolment_ratio", "primary",
     f"{_IND} of official primary age", "Total"),
    ("Taux net de scolarisation au primaire", "net_enrolment_ratio", "primary", f"{_IND} aged 6-11", "6-11"),
    ("Taux spécifique épuré de scolarisation au", "age_specific_enrolment_rate", "primary",
     f"{_IND} aged 6-14 (attending primary only, 'épuré')", "6-14"),
    ("Taux spécifique épuré de scolarisation au", "age_specific_enrolment_rate", "primary",
     f"{_IND} aged 6-16 (attending primary only, 'épuré')", "6-16"),
]
WITHHELD: list = []


def _v(s):
    return float(s.replace(" ", "").replace(",", "."))


def _rec(topic, level, pop, sex, age, value, table):
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso", "topic": topic, "level": level,
        "category": "Total", "population": pop, "sex": sex, "age_group": age, "breakdown": "total",
        "breakdown_label": "Total", "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": "2007", "reference_period": "2007", "frequency": "ad_hoc", "measure": "rate", "value": value,
        "unit": "percent", "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _emit(rows, spec, vals, table):
    _, topic, level, pop, age = spec
    e, m, f = vals
    if not (min(m, f) - 0.15 <= e <= max(m, f) + 0.15):
        WITHHELD.append((table, pop))
        return
    for sex, v in (("total", e), ("male", m), ("female", f)):
        rows.append(_rec(topic, level, pop, sex, age, v, table))


def parse(local_path: str) -> pd.DataFrame:
    WITHHELD.clear()
    with pdfplumber.open(local_path) as pdf:
        p14 = pdf.pages[13].extract_text() or ""
        p19 = pdf.pages[18].extract_text() or ""
    rows = []
    t14 = p14.split("Tableau 14 :", 1)[1]
    lines = [l.strip() for l in t14.splitlines()]
    for spec in _T14:
        l = next((x for x in lines if x.startswith(spec[0] + " ")), None)
        m = re.match(rf"^.* {_P} {_P} {_P}$", l or "")
        if not m:
            raise ValueError(f"Tableau 14: {spec[0]!r}")
        _emit(rows, spec, [_v(g) for g in m.groups()], "Tableau 14")
    t29 = p19.split("Tableau 29 :", 1)[1]
    lines = [l.strip() for l in t29.splitlines()]
    vals = [l for l in lines if re.match(rf"^.*?{_P} {_P} {_P}$", l)]
    # first five rows are the schooling indicators, in print order
    if len(vals) < 5:
        raise ValueError("Tableau 29: rows")
    for spec, l in zip(_T29, vals[:5]):
        if not l.startswith(spec[0]):
            raise ValueError(f"Tableau 29: expected {spec[0]!r}, got {l!r}")
        m = re.match(rf"^.* {_P} {_P} {_P}$", l)
        _emit(rows, spec, [_v(g) for g in m.groups()], "Tableau 29")
    return pd.DataFrame(rows)


PARSERS = {"congo_rgph_2007_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Congo/congo_rgph_2007_principales_donnees.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Population of official primary age", "total", "Total"): 115.3,
    ("literacy_rate", "all", "Population aged 9 and over (literacy in French)", "female", "Total"): 76.2,
    ("net_enrolment_ratio", "primary", f"{_IND} aged 6-11", "total", "Total"): 44.0,
}

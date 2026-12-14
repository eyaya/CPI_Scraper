"""Chad RGPH2 2009, thematic report "Scolarisation, alphabétisation et niveau
d'instruction" (INSEED, September 2014) -> education rows. Census 2009 ->
period 2009. INSEED's own file via its Wayback `id_` capture (the live
jdownloads link returns an HTML page).

Read: "Tableau synoptique des principaux indicateurs" -- national rates for
Ensemble / Garçons / Filles / Urbain / Rural:
  gross and net enrolment rates: primary (6-11), secondary 1st cycle (12-15),
  2nd cycle (16-18), secondary (12-18); literacy rates of the 15+ and the
  15-24.
Checks: Ensemble lies between Garçons and Filles and between Urbain and Rural
(0.15); an indicator failing either check is withheld.
NOT IN THIS ROUND: the regional chapter tables (3.05-3.16, 4.02, 4.04), age
rates (3.01), attainment structure (5.01-5.04).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Chad RGPH 2009"
_IND = [
    ("Taux Brut de Scolarisation au Primaire (6-11 ans)", "gross_enrolment_ratio", "primary",
     "Population aged 6-11 (official primary age)", "6-11"),
    ("Taux Net de Scolarisation au Primaire (6-11 ans)", "net_enrolment_ratio", "primary",
     "Population aged 6-11 (official primary age)", "6-11"),
    ("Taux Brut de Scolarisation au Secondaire 1er Cycle (12-15 ans)", "gross_enrolment_ratio", "lower_secondary",
     "Population aged 12-15 (official secondary 1st-cycle age)", "12-15"),
    ("Taux Net de Scolarisation au Secondaire 1er Cycle (12-15 ans)", "net_enrolment_ratio", "lower_secondary",
     "Population aged 12-15 (official secondary 1st-cycle age)", "12-15"),
    ("Taux Brut de Scolarisation au Secondaire 2nd Cycle (16-18 ans)", "gross_enrolment_ratio", "upper_secondary",
     "Population aged 16-18 (official secondary 2nd-cycle age)", "16-18"),
    ("Taux Net de Scolarisation au Secondaire 2nd Cycle (16-18 ans)", "net_enrolment_ratio", "upper_secondary",
     "Population aged 16-18 (official secondary 2nd-cycle age)", "16-18"),
    ("Taux Brut de Scolarisation au Secondaire (12-18 ans)", "gross_enrolment_ratio", "secondary",
     "Population aged 12-18 (official secondary age)", "12-18"),
    ("Taux Net de Scolarisation au Secondaire (12-18 ans)", "net_enrolment_ratio", "secondary",
     "Population aged 12-18 (official secondary age)", "12-18"),
    ("Taux d'alphabétisation des 15 ans et plus", "literacy_rate", "all", "Population aged 15 and over", "15+"),
    ("Taux d'alphabétisation des 15-24 ans", "literacy_rate", "all", "Population aged 15-24", "15-24"),
]
_ROWS = {"Ensemble": ("total", "all"), "Garçons": ("male", "all"), "Filles": ("female", "all"),
         "Urbain": ("total", "urban"), "Rural": ("total", "rural")}
WITHHELD: list = []


def _between(v, a, b):
    return min(a, b) - 0.15 <= v <= max(a, b) + 0.15


def parse(local_path: str) -> pd.DataFrame:
    WITHHELD.clear()
    with pdfplumber.open(local_path) as pdf:
        text = "\n".join(pdf.pages[i].extract_text() or "" for i in range(12, 18))
    text = text.split("TABLEAU SYNOPTIQUE DES PRINCIPAUX INDICATEURS", 1)[1].split("INTRODUCTION GENERALE", 1)[0]
    lines = [l.strip() for l in text.splitlines()]
    blocks, cur = {}, None
    for l in lines:
        hit = next((i for i in _IND if l == i[0]), None)
        if hit:
            cur = hit
            blocks[cur[0]] = {}
            continue
        m = re.match(r"^(Ensemble|Garçons|Filles|Urbain|Rural) (\d+,\d)$", l)
        if m and cur is not None:
            blocks[cur[0]][m.group(1)] = float(m.group(2).replace(",", "."))
    rows = []
    for label, topic, level, pop, age in _IND:
        b = blocks.get(label, {})
        if set(b) != set(_ROWS):
            raise ValueError(f"{label}: rows {sorted(b)}")
        if not (_between(b["Ensemble"], b["Garçons"], b["Filles"])
                and _between(b["Ensemble"], b["Urbain"], b["Rural"])):
            WITHHELD.append(label)
            continue
        for lab, (sex, loc) in _ROWS.items():
            br = "total" if loc == "all" else "residence"
            rows.append({
                "survey": SURVEY, "survey_type": "census", "data_owner": "nso", "topic": topic, "level": level,
                "category": "Total", "population": pop, "sex": sex, "age_group": age, "breakdown": br,
                "breakdown_label": "Total" if br == "total" else "Milieu de résidence",
                "characteristic": "Total" if br == "total" else lab, "geography": "Total country",
                "locality": loc, "period": "2009", "reference_period": "2009", "frequency": "ad_hoc",
                "measure": "rate", "value": b[lab], "unit": "percent", "base_n": "", "flag": "",
                "table_ref": "Tableau synoptique des principaux indicateurs", "series_code": "",
            })
    return pd.DataFrame(rows)


PARSERS = {"chad_rgph2_2009_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Chad/chad_rgph2_2009_scolarisation_alphabetisation.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Population aged 6-11 (official primary age)", "total", "Total"): 68.3,
    ("net_enrolment_ratio", "primary", "Population aged 6-11 (official primary age)", "female", "Total"): 37.4,
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total"): 22.3,
}

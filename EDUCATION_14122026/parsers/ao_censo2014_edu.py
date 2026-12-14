"""Angola Recenseamento Geral da População e Habitação 2014 -- "Resultados
Definitivos" (Instituto Nacional de Estatística, INE) -> education rows.
Census 2014 -> survey "Angola RGPH 2014", period 2014, NSO's own file.

Read:
  Quadro 11  population 15+ and the population that can read and write
             (total / men / women) and the literacy rate, for Angola, urban,
             rural and each province within them -> literacy_status
             (count, category "Sabe ler e escrever") + literacy_rate (both
             sexes; no sex-specific rate is printed and none is derived);
  Quadro 9   population 5-11 attending primary, 12-14 attending the 1st
             cycle of secondary, 15-18 attending the 2nd cycle (total / men /
             women) with the age-group population as base_n -> topic
             current_attendance, measure count (no rate is printed);
  Quadro 17  population 18+ by highest level completed, national percent
             distribution -> attainment (share).
LAYOUT: digits are space-grouped exactly like the column gaps, so rows are
rebuilt from word positions (a 3-digit word < 6 pt after the previous number
joins it; the label is the leading words up to the first 12 pt gap). Decimal
commas are read as points.
Checks: men + women = total on every count row and provinces sum to the area
total (Angola / Urbano / Rural), both to rounding (the published counts are
rounded: urban literate provinces sum to 6,908,679 vs 6,908,680 printed).
Province spellings are normalised (Uige -> Uíge, Huila -> Huíla, Bie -> Bié,
Malange -> Malanje).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY, PERIOD = "Angola RGPH 2014", "2014"
_PROV = {"Cabinda": "Cabinda", "Zaire": "Zaire", "Uíge": "Uíge", "Uige": "Uíge", "Luanda": "Luanda",
         "Cuanza Norte": "Cuanza Norte", "Cuanza Sul": "Cuanza Sul", "Malanje": "Malanje", "Malange": "Malanje",
         "Lunda Norte": "Lunda Norte", "Benguela": "Benguela", "Huambo": "Huambo", "Bié": "Bié", "Bie": "Bié",
         "Moxico": "Moxico", "Cuando Cubango": "Cuando Cubango", "Namibe": "Namibe", "Huíla": "Huíla",
         "Huila": "Huíla", "Cunene": "Cunene", "Lunda Sul": "Lunda Sul", "Bengo": "Bengo"}
_BLOCK = {"Angola": "all", "Urbana": "urban", "Urbano": "urban", "Rural": "rural"}
_NUM = re.compile(r"^\d+(?:,\d+)?$")


def _lines(page):
    rows = {}
    for w in page.extract_words():
        rows.setdefault(round(w["top"] / 2.5), []).append(w)
    out = []
    for key in sorted(rows):
        ws = sorted(rows[key], key=lambda w: w["x0"])
        cut = len(ws)
        for i in range(1, len(ws)):
            if ws[i]["x0"] - ws[i - 1]["x1"] >= 12:
                cut = i
                break
        label = " ".join(w["text"] for w in ws[:cut])
        nums, prev = [], None
        for w in ws[cut:]:
            t = w["text"]
            if not _NUM.match(t):
                nums = None
                break
            if prev is not None and re.fullmatch(r"\d{3}", t) and w["x0"] - prev["x1"] < 6 and "," not in nums[-1]:
                nums[-1] += t
            else:
                nums.append(t)
            prev = w
        if nums:
            out.append((label.strip(), [float(n.replace(",", ".")) if "," in n else int(n) for n in nums]))
    return out


def _area(label, block):
    """block = locality of the current block; returns (breakdown, char, geo, locality)."""
    if label in _BLOCK:
        loc = _BLOCK[label]
        return ("total", "Total", "Total country", "all") if loc == "all" else \
            ("residence", "Urbano" if loc == "urban" else "Rural", "Total country", loc)
    p = _PROV.get(label)
    return ("region", p, p, block) if p else None


def _rec(topic, cat, pop, sex, age, area, measure, value, unit, table, base=""):
    br, ch, geo, loc = area
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all" if topic != "current_attendance" else
        {"5-11": "primary", "12-14": "lower_secondary", "15-18": "upper_secondary"}[age],
        "category": cat, "population": pop, "sex": sex, "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Área de residência", "region": "Província"}[br],
        "characteristic": ch, "geography": geo, "locality": loc, "period": PERIOD,
        "reference_period": PERIOD, "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": unit, "base_n": base, "flag": "", "table_ref": table, "series_code": "",
    }


def _blocks(rows, ncol):
    """[(area, values)] walking Angola / Urbano / Rural blocks of province rows."""
    block, out = None, []
    for label, v in rows:
        if len(v) != ncol:
            continue
        if label in _BLOCK:
            block = _BLOCK[label]
        if block is None:
            continue
        a = _area(label, block)
        if a:
            out.append((a, v))
    return out


def _check_sums(items, idx, what):
    tot = {}
    for a, v in items:
        tot.setdefault(a[3], {}).setdefault("rows", []).append((a, v[idx]))
    for loc, d in tot.items():
        head = [x for a, x in d["rows"] if a[0] in ("total", "residence")]
        provs = [x for a, x in d["rows"] if a[0] == "region"]
        if len(head) != 1 or len(provs) != 18 or abs(sum(provs) - head[0]) > 18:   # rounding, <= 1 per province
            raise ValueError(f"{what} ({loc}): provinces {sum(provs)} ({len(provs)}) != {head}")


def parse(local_path: str) -> pd.DataFrame:
    out = []
    with pdfplumber.open(local_path) as pdf:
        q11 = _lines(pdf.pages[116])
        q9 = _lines(pdf.pages[112]) + _lines(pdf.pages[113])
        q17 = re.sub(r"[ \t]+", " ", pdf.pages[54].extract_text() or "")
    # Quadro 11: pop 15+, literate T/M/F, rate
    items = _blocks(q11, 5)
    _check_sums(items, 1, "Quadro 11")
    p15 = "Population aged 15 years and above"
    for a, v in items:
        pop, t, m, f, rate = v
        if abs(m + f - t) > max(10, t * 1e-5):              # published counts are rounded
            raise ValueError(f"Quadro 11 {a}: M+F != T")
        for sex, x in (("total", t), ("male", m), ("female", f)):
            out.append(_rec("literacy_status", "Sabe ler e escrever", p15, sex, "15+", a, "count", x, "persons",
                            "Quadro 11", pop if sex == "total" else ""))
        out.append(_rec("literacy_rate", "Total", p15, "total", "15+", a, "rate", rate, "percent", "Quadro 11"))
    # Quadro 9: [5-11 T M F, pop5-11, 12-14 T M F, pop, 15-18 T M F, pop]
    items = _blocks(q9, 12)
    _check_sums(items, 0, "Quadro 9")
    groups = (("5-11", "Population aged 5-11 years attending primary education"),
              ("12-14", "Population aged 12-14 years attending the 1st cycle of secondary education"),
              ("15-18", "Population aged 15-18 years attending the 2nd cycle of secondary education"))
    for a, v in items:
        for g, (age, pop) in enumerate(groups):
            t, m, f, base = v[4 * g:4 * g + 4]
            if abs(m + f - t) > max(10, t * 1e-5):          # published counts are rounded
                raise ValueError(f"Quadro 9 {a} {age}: M+F != T")
            for sex, x in (("total", t), ("male", m), ("female", f)):
                out.append(_rec("current_attendance", "Total", pop, sex, age, a, "count", x, "persons",
                                "Quadro 9", base if sex == "total" else ""))
    # Quadro 17: national distribution 18+
    m = re.search(r"Angola primário secundário secundário superior\s*\n([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+)", q17)
    if not m:
        raise ValueError("Quadro 17 not found")
    cats = ("Nenhum nível", "Ensino primário", "I ciclo do ensino secundário", "II ciclo do ensino secundário",
            "Ensino superior")
    for k, cat in enumerate(cats):
        out.append(_rec("attainment", cat, "Population aged 18 years and above", "total", "18+",
                        ("total", "Total", "Total country", "all"), "share", float(m.group(k + 1).replace(",", ".")),
                        "percent", "Quadro 17"))
    return pd.DataFrame(out)


PARSERS = {"ao_censo2014_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Angola/angola_censo_2014_resultados_definitivos.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 years and above", "total", "Total"): 65.6,
    ("literacy_status", "all", "Population aged 15 years and above", "female", "Sabe ler e escrever"): 3784923,
    ("current_attendance", "primary", "Population aged 5-11 years attending primary education", "total", "Total"): 4181105,
    ("current_attendance", "upper_secondary", "Population aged 15-18 years attending the 2nd cycle of secondary education",
     "male", "Total"): 56362,
    ("attainment", "all", "Population aged 18 years and above", "total", "Nenhum nível"): 47.9,
}

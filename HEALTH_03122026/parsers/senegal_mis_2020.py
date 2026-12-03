"""Senegal MIS 2020 final report (ANSD, with MSAS / PNLP and ICF) -> tidy health rows.

Official name: "Sénégal : Enquête sur les Indicateurs du Paludisme (EIPS) 2020-2021,
Rapport final" (Janvier 2022; DHS Program MIS, FR-series MIS38). Fieldwork December
2020 - January 2021 -> period 2020, reference_period "2020/21", survey_type "mis".

IMPLEMENTING AGENCIES: Agence Nationale de la Statistique et de la Démographie (ANSD), in
collaboration with the Programme National de Lutte contre le Paludisme (PNLP) of the
Ministère de la Santé et de l'Action Sociale; ICF (The DHS Program) technical
assistance.

Source: ANSD's own file on ansd.sn (sites/default/files/2023-04/MIS38.pdf, 155 pages,
linked from ansd.sn/enquete); see sources/senegal_mis_2020.yaml.

In-scope topics in a malaria indicator survey: household ITN ownership (3.1) and
children under 5 who slept under an ITN (3.6). Breakdowns as printed: Résidence,
"Grande région" (4 zones -> `zone`, geography "Total country"), age, sex, wealth, and
"District sanitaire": that block prints the three southeastern REGIONS (Tambacounda,
Kolda, Kédougou - first-level admin units, the survey's oversampled domains) each
followed by its health districts; the region rows get breakdown `region` (geography =
the region) and the district rows breakdown `health_district` (a district sharing its
region's name, e.g. Kolda / Kolda, is the row right after the region row).

NOT IN THIS ROUND'S REPORT (MIS): every other health topic; anaemia (only the share of
children with haemoglobin < 8.0 g/dl is tabulated, Table 4.5, not anaemia < 11 g/dl).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table, to_frame

SURVEY = "Senegal MIS 2020"
PERIOD = "2020"
REFERENCE_PERIOD = "2020/21"
SURVEY_TYPE = "mis"

HEADINGS = {
    "grande région": "zone",
    "district sanitaire": "health_district",
    "âge en mois": "age",
    "région": "zone",                       # 4 zones, not admin-1 regions
    "region": "zone",
    "combustible utilisé pour cuisiner": "cooking_fuel",
    "consommation de tabac/ cigarettes par la mère": "smoking_status",
    "quintile de bien-être": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "niveau d'instruction de la mère": "education",
    "âge en mois": "age",
    "age en mois": "age",
    "âge de l'enfant en mois": "age",
    "âge (en mois)": "age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique en mois 3": "birth_interval",
    "intervalle avec la naissance précédente": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "taille à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "lieu d'accouchement": "place_of_delivery",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "sexe de l'enfant": "sex",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "grossesse, allaitement": "maternity_status",
    "utilise un diu": "using_iud",
    "statut tabagique": "smoking_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "statut d'anémie de la mère": "mother_anaemia_status",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
}
WRAPPED = {"mère non interviewée", "moyen ou plus gros que", "soins prénatals dans un établissement",
           "accouchement dans un établissement", "moyen/secondaire", "n'a pas allaité au",
           "non enceinte ou n'allaite", "fume des cigarettes/"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_NB2 = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_HDR = r"^(caract[ée]ristiques?\s+)?soci(o-?)?(d[ée]mographiques?|économiques?)\b(?!.*S[ée]n[ée]gal)"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]



SPECS = [
    # % moustiquaire, % MII, moy., moy. MII, Effectif, % pour 2 (x2), Effectif (8)
    TableSpec("3.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^base\s+quelconque"),
    # % moustiquaire, % MII, Effectif | % MII (ménages MII), Effectif (5)
    TableSpec("3.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITN_CH, age_group="0-59 months"),
]

_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$")
_THOUSANDS = re.compile(r"(?<!\S)([1-9]\d{0,2})\.(\d{3})(?!\S)")


def _page_words(p):
    """Words of a PyMuPDF page in reading order; rotated-text pages turned back."""
    import pymupdf
    blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
    dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                               for b in blocks for l in b.get("lines", []))
    words = p.get_text("words")
    if not dirs or dirs.most_common(1)[0][0] not in ((0, -1), (0, 1)):
        return [w[:5] for w in words]
    d = dirs.most_common(1)[0][0]
    H, W = p.rect.height, p.rect.width
    out = []
    for w in words:
        if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
            continue           # page number printed horizontally
        x0, y0, x1, y1 = w[:4]
        out.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                   else (y0, W - x1, y1, W - x0, w[4]))
    return out


def _lines(ws, tol=2.5):
    """Group words into printed lines (same rule as the engine), keeping the words."""
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines, ys = [], []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    return [sorted(l, key=lambda w: w[0]) for l in lines], ys


def _nnum(line):
    return sum(bool(_NUMTOK.match(w[4])) for w in line[1:])


def _has_num(line):
    return any(_NUMTOK.match(w[4]) for w in line[1:])  # numbers after the first word


def _merge_split_rows(ws):
    """A label wrapped over two lines whose cells are split between them:
    'Moyen/Secondaire 99.4 90.7 ...' / 'ou plus 71.6 770' -> one row."""
    lines, ys = _lines(ws)
    out, i = [], 0
    while i < len(lines):
        a = lines[i]
        if i + 1 < len(lines):
            b = lines[i + 1]
            h = a[0][3] - a[0][1]
            t = b[0][4]
            if (t[:1].islower() and not t.startswith("sociod") and not _NUMTOK.match(a[0][4])
                    and abs(b[0][0] - a[0][0]) < 8 and ys[i + 1] - ys[i] < 1.6 * h
                    and sum(_has_num([None, w]) for w in a + b) >= 3 and _nnum(a) != _nnum(b)):
                la = [w for w in a if not _NUMTOK.match(w[4])]
                lb = [w for w in b if not _NUMTOK.match(w[4])]
                nums = [w for w in a + b if _NUMTOK.match(w[4]) and w not in la + lb]
                y0, y1 = a[0][1], a[0][3]
                x = max(w[2] for w in la)
                merged = [(w[0], y0, w[2], y1, w[4]) for w in la]
                merged += [(x + 1 + k, y0, x + 2 + k, y1, w[4]) for k, w in enumerate(lb)]
                merged += [(w[0], y0, w[2], y1, w[4]) for w in sorted(nums, key=lambda w: w[0])]
                out.append(merged)
                i += 2
                continue
        out.append(a)
        i += 1
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = []
            for l in _merge_split_rows([w for w in _page_words(p) if w[2] > 36]):  # drop margin running header
                s = " ".join(_group_lines(l, merge_thousands=True))
                lines.append(_THOUSANDS.sub(r"\1\2", _FR_DECIMAL.sub(r"\1.\2", s)))
            pages.append(_prepare(lines))
    return pages


_FOOTNOTE_RE = re.compile(r"^\d{1,2}\.? ?[A-ZÀ-Ý]")
_ROW_END = re.compile(r"(?:\s\(?[\d.*]+\)?){3}$")
_NUM_END = re.compile(r"\s\(?[\d.*]+\)?$")


def _prepare(lines):
    out = []
    for l in lines:
        if re.match(r"^[ÀA] suivre", l) or re.fullmatch(r"\d{1,3}", l):
            continue                   # continued marker / bare page number
        if re.fullmatch(r"[-–]( [-–*])+", l):
            continue                   # unlabelled all-suppressed row
        if l in ("•", "Nutrition", "Santé de l’enfant", "Paludisme", "Santé maternelle"):
            continue                   # running header printed in the margin of rotated pages
        if re.search(r"Table 7\.4—Suite$", l):
            l = "Tableau 7.4 (femmes non en union sexuellement actives)"   # another panel, not read
        if l == "Ensemble" and out and re.fullmatch(r"[\d. ()*]+", out[-1]):
            out[-1] = "Ensemble " + out[-1]   # label printed after the row (7.11.1)
            continue
        if (re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]|^Calculé par|^Les valeurs entre parenthèses|^Un astérisque", l)
                or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l))):
            l = "Note : " + l          # legend / footnote ends the table
        if (out and re.match(r"^Ensemble\d?\b", out[-1]) and _NUM_END.search(out[-1])
                and not _NUM_END.search(l) and not l.startswith("Note")):
            out.append("Note : (fin du tableau)")   # text after the Total row
        if out and re.fullmatch(r"(?:de )?la mère\d?|économique|être économique|mois\d?|vivants|"
                                r"palustre\d?|naissance|naissance de l.enfant|naissance précédente\d?", l) \
                and not _NUM_END.search(out[-1]) and len(out[-1]) < 45:
            out[-1] += " " + l         # group heading wrapped over two lines
            continue
        out.append(l)
    return out


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         sex="total", age_group="Total", base=None, unit="percent"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


_REGIONS = {"Tambacounda", "Kolda", "Kédougou"}
_EBF_TABLE = "(none)"
_EBF_TOTAL = {"0-5"}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    prev: dict = {}
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["breakdown"] == "health_district":
                v = r["breakdown_value"]
                if v in _REGIONS and prev.get(r["table_ref"], (None,))[0] != v:
                    r.update(breakdown="region", geography=v)   # region subtotal row
                prev[r["table_ref"]] = (v, r["series_code"])
            if r["table_ref"] == _EBF_TABLE:
                if r["breakdown_value"] in _EBF_TOTAL:
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            recs.append(r)
    return recs




def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"senegal_mis_2020": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_mis_2020_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", "Households"): 75.3,
    ("itn_use_children", _ITN_CH): 46.5,
}

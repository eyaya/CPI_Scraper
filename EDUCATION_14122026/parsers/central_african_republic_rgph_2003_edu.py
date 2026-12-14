"""Central African Republic RGPH 2003, "RCA 2003 en chiffres" (Bureau Central
du Recensement, now ICASEES) -> education rows. Census 2003 -> period 2003.
NSO's own file, from the census documentation archive ICASEES distributes in
its NADA catalogue (study 40, "Rapports RGPH 2003", download 244 -- a zip that
also holds the questionnaires and manuals; the PDF "RCA 2003 en chiffres.pdf"
is retained on its own). The thematic report "RGPH03 Education.pdf" (download
240) prints its tables without "Tableau" titles and is not read.

Read (section 2.7 "Alphabétisation et scolarisation", Ensemble / Homme /
Femme):
  illiteracy rate, population 10+, RCA / urban / rural;
  population 10+ by level of instruction (sans instruction, primaire,
  secondaire, supérieur, autres, non déclaré) -- checked to sum to 100;
  primary gross enrolment rate (6-11), RCA / urban / rural;
  primary net enrolment rate (6-11), RCA / urban / rural and by préfecture;
  secondary gross enrolment rate, national;
  secondary net enrolment rate, national and by préfecture.
Préfecture names are printed differently in the two lists ("Kemo" / "Kémo",
"Nan- Mambéré" / "Nana-Mambéré", "Sangha–Mbaéré" / "SanghaMbaéré") -- mapped
to one spelling. Checks: Ensemble lies between Homme and Femme (0.15) and the
national value between urban and rural; a failing row is withheld.
NOT READ: the "Évolution du TNS" block (RGPH 1988 and MICS 2000 rows are
other sources; its RGPH 2003 row repeats the national TNS).
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Central African Republic RGPH 2003"
_CANON = {"ombella m'poko": "Ombella-M'Poko", "ombella-m'poko": "Ombella-M'Poko", "lobaye": "Lobaye",
          "mambere-kadei": "Mambéré-Kadéï", "nan- mambéré": "Nana-Mambéré", "nana-mambéré": "Nana-Mambéré",
          "sangha–mbaéré": "Sangha-Mbaéré", "sanghambaéré": "Sangha-Mbaéré", "ouham-pende": "Ouham-Pendé",
          "ouham": "Ouham", "kemo": "Kémo", "kémo": "Kémo", "nana-grebizi": "Nana-Grébizi",
          "nana-gribizi": "Nana-Grébizi", "ouaka": "Ouaka", "bamingui-bangoran": "Bamingui-Bangoran",
          "haute-kotto": "Haute-Kotto", "vakaga": "Vakaga", "basse-kotto": "Basse-Kotto", "mbomou": "Mbomou",
          "haut-mbomou": "Haut-Mbomou", "bangui": "Bangui"}
_NUM = re.compile(r"^\d+,\d$")
WITHHELD: list = []


def _f(s):
    return float(s.replace(",", "."))


def _rec(topic, level, cat, pop, sex, age, geo, loc, measure, value):
    if geo == "RCA":
        br, bl, ch, g = (("total", "Total", "Total", "Total country") if loc == "all" else
                         ("residence", "Milieu", {"urban": "Urbain", "rural": "Rural"}[loc], "Total country"))
    else:
        br, bl, ch, g = "region", "Préfecture", geo, geo
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso", "topic": topic, "level": level,
        "category": cat, "population": pop, "sex": sex, "age_group": age, "breakdown": br,
        "breakdown_label": bl, "characteristic": ch, "geography": g, "locality": loc, "period": "2003",
        "reference_period": "2003", "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": "percent", "base_n": "", "flag": "", "table_ref": "RCA 2003 en chiffres, section 2.7",
        "series_code": "",
    }


def _rows_after(toks, start, stop):
    """(label, [3 floats]) rows between token indexes start and stop."""
    out, i = [], start
    while i < stop:
        if i + 3 < len(toks) and not _NUM.match(toks[i]) and all(_NUM.match(t) for t in toks[i + 1:i + 4]):
            out.append((toks[i], [_f(t) for t in toks[i + 1:i + 4]]))
            i += 4
        else:
            i += 1
    return out


def _idx(toks, text, after=0):
    return next(i for i in range(after, len(toks)) if toks[i].startswith(text))


def parse(local_path: str) -> pd.DataFrame:
    WITHHELD.clear()
    fitz.TOOLS.mupdf_display_errors(False)
    d = fitz.open(local_path)
    toks = [l.strip() for p in (d[11], d[12]) for l in p.get_text().splitlines() if l.strip()]
    rows = []
    a = _idx(toks, "Taux d'analphabétisme")
    b = _idx(toks, "Répartition de la population âgée de 10 ans")
    c = _idx(toks, "Taux brut de scolarisation (TBS) au")
    e = _idx(toks, "Taux net de scolarisation (TNS)")
    f_ = _idx(toks, "Taux net de scolarisation (TNS) au primaire", e + 1)
    g = _idx(toks, "Évolution du taux net")
    h = _idx(toks, "Taux brut de scolaisation (TBS) au")
    k = _idx(toks, "Taux net de scolarisation (TNS) au", h)

    def emit(block, topic, level, pop, age, cat="Total", measure="rate", geo_from_label=False):
        for lab, (e_, m, fm) in block:
            if lab in ("RCA", "Urbain", "Rural"):
                geo, loc = "RCA", {"RCA": "all", "Urbain": "urban", "Rural": "rural"}[lab]
            else:
                geo, loc = _CANON[lab.lower()], "all"
            if not (min(m, fm) - 0.15 <= e_ <= max(m, fm) + 0.15):
                WITHHELD.append((topic, level, lab))
                continue
            for sex, v in (("total", e_), ("male", m), ("female", fm)):
                rows.append(_rec(topic, level, cat, pop, sex, age, geo, loc, measure, v))

    def check_res(block):
        d_ = dict(block)
        if {"RCA", "Urbain", "Rural"} <= set(d_):
            for s in range(3):
                lo, hi = sorted((d_["Urbain"][s], d_["Rural"][s]))
                if not lo - 0.15 <= d_["RCA"][s] <= hi + 0.15:
                    raise ValueError("national value outside urban / rural")

    blk = _rows_after(toks, a, b)
    check_res(blk)
    emit(blk, "illiteracy_rate", "all", "Population aged 10 and over", "10+")
    blk = _rows_after(toks, b, c)
    if abs(sum(v[0] for _, v in blk) - 100) > 0.3:
        raise ValueError("instruction distribution does not sum to 100")
    for lab, (e_, m, fm) in blk:
        for sex, v in (("total", e_), ("male", m), ("female", fm)):
            rows.append(_rec("attainment", "all", lab, "Population aged 10 and over, by level of instruction",
                             sex, "10+", "RCA", "all", "share", v))
    blk = _rows_after(toks, c, e)
    check_res(blk)
    emit(blk, "gross_enrolment_ratio", "primary", "Children aged 6-11 (official primary age)", "6-11")
    blk = _rows_after(toks, e, f_) + _rows_after(toks, f_, g)
    check_res(blk)
    emit(blk, "net_enrolment_ratio", "primary", "Children aged 6-11 (official primary age)", "6-11")
    blk = [("RCA", [_f(t) for t in toks[h + 2:h + 5]])]
    emit(blk, "gross_enrolment_ratio", "secondary", "Population of official secondary age", "Total")
    blk = _rows_after(toks, k, len(toks))
    emit(blk, "net_enrolment_ratio", "secondary", "Population of official secondary age", "Total")
    return pd.DataFrame(rows)


PARSERS = {"central_african_republic_rgph_2003_edu": parse}
SOURCE_FILE = ("indicators/education/source_data/Central_African_Republic/"
               "central_african_republic_rgph_2003_en_chiffres.pdf")
CHECKS = {
    ("illiteracy_rate", "all", "Population aged 10 and over", "total", "Total"): 57.3,
    ("net_enrolment_ratio", "primary", "Children aged 6-11 (official primary age)", "female", "Total"): 36.9,
    ("gross_enrolment_ratio", "secondary", "Population of official secondary age", "total", "Total"): 21.0,
    ("attainment", "all", "Population aged 10 and over, by level of instruction", "total", "Sans instruction"): 45.2,
}

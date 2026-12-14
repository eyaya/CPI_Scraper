"""Guinea-Bissau RGPH 2009 (III Recenseamento Geral da População e Habitação),
thematic report "Características sócio-culturais" (INE Guiné-Bissau) ->
education rows. Census 2009 -> period 2009, survey_type census, NSO's own file.

The tables cover the population OF GUINEAN NATIONALITY aged 6 and over (the
population label says so). Only the "Total" (all ethnic groups) rows are read;
the ethnic-group rows are not a standard cut.

  Quadro 10  school attendance (frequenta / frequentou / nunca frequentou /
             ND), counts and %, national;
  Quadro 12  the same by Urbano / Rural (residence cut);
  Quadro 13  level of instruction (sem nível, EBU, secundário, profissional,
             médio, universitário, ND), counts and %, of those who attend or
             attended school -- its total (630,806) equals Quadro 10's
             frequenta + frequentou, so the population is labelled so;
  Quadro 14  level of instruction by sex (sem nível, EBU, secundário, outros,
             ND), same population.
Checks: categories sum to the printed total on every row read; the narrative's
33.2 % EBU is the same count over ALL persons 6+ (not re-emitted).
NOT READ: Quadro 9 (distribution of the LITERATE by sex -- shares of literates,
not a literacy rate), Quadro 11 / 11A (attendance by ethnic group and sex).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Guinea-Bissau RGPH 2009"
_POP = "Population of Guinean nationality aged 6 and over"
_POP_EVER = "Population of Guinean nationality aged 6 and over who attend or attended school"
_ATT = ("Frequenta (currently attending)", "Frequentou (attended in the past)", "Nunca frequentou (never attended)", "ND")
_LVL13 = ("Sem nível", "EBU (ensino básico unificado)", "Secundário", "Profissional", "Médio", "Universitário", "ND")
_LVL14 = ("Sem nível", "EBU (ensino básico unificado)", "Secundário", "Outros", "ND")


def _num(s):
    return float(s.replace(",", "."))


def _rec(topic, cat, pop, sex, res, measure, value, unit, table):
    if res == "Total":
        br, bl, ch, loc = "total", "Total", "Total", "all"
    else:
        br, bl, ch, loc = "residence", "Meio de residência", res, {"Urbano": "urban", "Rural": "rural"}[res]
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop,
        "sex": sex, "age_group": "6+", "breakdown": br, "breakdown_label": bl,
        "characteristic": ch, "geography": "Total country", "locality": loc,
        "period": "2009", "reference_period": "2009", "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _total_row(text, title):
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if l.strip() == title)
    for l in lines[i + 1:]:
        if re.match(r"^Total \d", l):      # not the "Total % Frequenta %" header
            return [_num(x) for x in l.split()[1:]]
    raise ValueError(f"{title}: Total row not found")


def _emit(out, topic, cats, pop, sex, res, vals, table):
    """vals = [total, 100, n1, p1, n2, p2, ...]; check and emit counts + shares."""
    tot, parts = vals[0], vals[2:]
    counts, pcts = parts[0::2], parts[1::2]
    if len(counts) != len(cats) or sum(counts) != tot:
        raise ValueError(f"{table} {sex} {res}: {counts} vs {tot}")
    out.append(_rec(topic, "Total", pop, sex, res, "count", int(tot), "persons", table))
    out.append(_rec(topic, "Total", pop, sex, res, "share", vals[1], "percent", table))
    for c, n, p in zip(cats, counts, pcts):
        out.append(_rec(topic, c, pop, sex, res, "count", int(n), "persons", table))
        out.append(_rec(topic, c, pop, sex, res, "share", p, "percent", table))


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = {i: pdf.pages[i].extract_text() or "" for i in range(40, 62)}
    page = lambda q: next(t for t in texts.values() if re.search(rf"^{q}\s*$", t, re.M))
    out = []
    _emit(out, "school_attendance", _ATT, _POP, "total", "Total", _total_row(page("Quadro 10"), "Quadro 10"),
          "Quadro 10")
    v = _total_row(page("Quadro 12"), "Quadro 12")
    if len(v) != 20:
        raise ValueError(f"Quadro 12 Total row: {len(v)} cells")
    _emit(out, "school_attendance", _ATT, _POP, "total", "Urbano", v[:10], "Quadro 12")
    _emit(out, "school_attendance", _ATT, _POP, "total", "Rural", v[10:], "Quadro 12")
    _emit(out, "attainment", _LVL13, _POP_EVER, "total", "Total", _total_row(page("Quadro 13"), "Quadro 13"),
          "Quadro 13")
    v = _total_row(page("Quadro 14"), "Quadro 14")
    if len(v) != 24:
        raise ValueError(f"Quadro 14 Total row: {len(v)} cells")
    _emit(out, "attainment", _LVL14, _POP_EVER, "male", "Total", v[:12], "Quadro 14")
    _emit(out, "attainment", _LVL14, _POP_EVER, "female", "Total", v[12:], "Quadro 14")
    return pd.DataFrame(out)


PARSERS = {"guinea_bissau_rgph_2009_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Guinea_Bissau/guinea_bissau_rgph_2009_caracteristicas_socio_culturais.pdf"
# Every row carries both a count and a share under the same key, so the
# replay's single-value CHECKS cannot address them; the parser itself asserts
# that the categories sum to each printed total. Empty CHECKS still replays.
CHECKS: dict = {}

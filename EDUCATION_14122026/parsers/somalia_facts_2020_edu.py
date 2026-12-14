"""Somalia NBS "Somalia Facts & Figures 2020" -> education rows (school year
2019/2020 -> period 2019).

Same PDF the trade indicator retains (indicators/trade/source_data/Somalia/
Somalia-Facts-Figures-2020.pdf), read in place. NBS publishes the tables; the
source line is the Federal Ministry of Education, Culture and Higher Education
(data_owner nso, survey_type admin).

COVERAGE: the tables list only the 10 regions of the federal member states
reporting to the federal ministry (Banadir, Galmudug, Hirshabelle, Jubaland,
South West) -- not Puntland or Somaliland -- so the "Total" is NOT a national
figure; the population label says so and the rows are region rows plus that
covered-area total (breakdown total, geography "Total country", population
naming the coverage).
  Table 1.14  primary enrolment by authority (private / public / total)
  Table 1.15  secondary enrolment by sex (female / male / total)
Checks: private + public = total and female + male = total on every row;
regions sum to the printed Total.
NOT READ: Table 1.16 NAR/GAR (the SHDS 2020 survey, a separate round); other
Facts & Figures editions -- coverage changes between editions, and the 2024
edition prints three irreconcilable primary totals (644,904 / 566,069 /
3,215,873) for one year, so it is withheld as self-contradictory.
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Somalia Education Statistics (NBS Facts & Figures)"
_COVER = "regions of the federal member states reporting to the Federal Ministry of Education"
POP = {
    "pri": f"Pupils enrolled in primary schools, {_COVER}",
    "pri_pvt": f"Pupils enrolled in private primary schools, {_COVER}",
    "pri_pub": f"Pupils enrolled in public primary schools, {_COVER}",
    "sec": f"Students enrolled in secondary schools, {_COVER}",
}
_REGIONS = ("Banadir", "Galguduud", "Mudug", "Hiiraan", "Middle Shabelle", "Gedo",
            "Lower Juba", "Bakool", "Bay", "Lower Shabelle")


def _rows(lines, k):
    out = {}
    for l in lines:
        lab, v = E.split(l)
        if len(v) != k:
            continue
        reg = next((r for r in _REGIONS if lab.endswith(r)), None)
        if reg:
            out[reg] = v
        elif lab.endswith("Total"):
            out["Total"] = v
    if len(out) != len(_REGIONS) + 1:
        raise ValueError(f"rows read: {sorted(out)}")
    return out


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(25, 31)]
    rows = []

    def add(key, sex, geo, v, tab):
        rows.append(E.rec(SURVEY, "enrolment", "primary" if key.startswith("pri") else "secondary",
                          POP[key], sex, 2019, "2019/2020", "count", v, "persons", tab,
                          geo="Total country" if geo == "Total" else geo))

    got = _rows(E.table(tx, r"^Table 1\.14 Primary Enrolment by Authority"), 5)
    for geo, (pvt, _p1, pub, _p2, tot) in got.items():
        if pvt + pub != tot:
            raise ValueError(f"1.14 {geo}: {pvt}+{pub} != {tot}")
        add("pri", "total", geo, tot, "Table 1.14")
        add("pri_pvt", "total", geo, pvt, "Table 1.14")
        add("pri_pub", "total", geo, pub, "Table 1.14")
    if sum(got[r][4] for r in _REGIONS) != got["Total"][4]:
        raise ValueError("1.14 regions do not sum to Total")
    got = _rows(E.table(tx, r"^Table 1\.15 Secondary Enrolment by Authority"), 5)
    for geo, (f, _p1, m, _p2, tot) in got.items():
        if f + m != tot:
            raise ValueError(f"1.15 {geo}: {f}+{m} != {tot}")
        for sex, v in (("female", f), ("male", m), ("total", tot)):
            add("sec", sex, geo, v, "Table 1.15")
    if sum(got[r][4] for r in _REGIONS) != got["Total"][4]:
        raise ValueError("1.15 regions do not sum to Total")
    return pd.DataFrame(rows)


PARSERS = {"somalia_facts_2020_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Somalia/Somalia-Facts-Figures-2020.pdf"
CHECKS = {
    ("enrolment", "primary", POP["pri"], "total", "Total", "2019"): 317881,
    ("enrolment", "primary", POP["pri_pvt"], "total", "Total", "2019"): 179109,
    ("enrolment", "secondary", POP["sec"], "female", "Total", "2019"): 49669,
}

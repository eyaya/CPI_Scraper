"""Côte d'Ivoire AIS 2005 final report (INS, with ORC Macro) -> tidy health rows.

Official name: "Enquête sur les Indicateurs du Sida, Côte d'Ivoire 2005"
(EIS-CI 2005), an AIDS Indicator Survey (survey_type "ais"). Implemented by the
Institut National de la Statistique (INS) with the Ministère de la Lutte contre
le Sida (and the Projet RETRO-CI for HIV testing), with ORC Macro (MEASURE
DHS). French-language report (2006). Fieldwork August - October 2005, so
period = reference_period = "2005".

Source: INS's own file (www.ins.ci/EDS & MICS/EIS2005_Rapport_final.pdf),
retrieved from a Wayback `id_` capture (see sources/cote_divoire_ais_2005.yaml).

Geography: 11 régions statistiques (incl. Ville d'Abidjan) printed under
"Région" -> breakdown `region`, kept as printed ("Centre Nord" and
"Centre-Nord" both occur, table by table).

Topics: ITN household ownership (Table 2.9, households with at least one
MII), children under 5 who slept under an MII (2.10), ANC from a health
professional (4.10), ANC 4+ (4.11, by residence only: read directly), facility
delivery (4.12), assistance by a health professional (4.13), NMR by 5-year
period (5.1) and 10-year by background (5.2, 5.3), MMR 543 for the 7 years
0-6 before the survey (6.4, read directly), HIV prevalence women / men / both
15-49 by age (13.3) and socio-demographic characteristics (13.4).

NOT IN THIS ROUND'S REPORT (an AIS: no such modules; nothing is derived):
contraception, demand for family planning, vaccination, childhood illness
treatment (ARI, diarrhoea), anthropometry, breastfeeding, anaemia, low birth
weight, postnatal care, health insurance.

Workarounds kept in this module (the shared engine is unchanged):
* Thousands are printed with a POINT in some cells ("1.671" = 1 671); a token
  of the form d.ddd (never a percentage, which has one decimal) is joined.
  One cell is misprinted ",1,7" (Table 4.10, 4-5 rank): read as 1.7.
* Several tables print no "Note :" line and are followed directly by prose:
  a "Note" line is inserted after each "Ensemble" data row not followed by
  another data row.
* A group heading wrapped over two lines whose first half is itself a heading
  ("Niveau d'instruction" / "de la mère") is joined.
* Table 4.11 (ANC visits) is transposed and set in a text column: its "4+"
  line is read directly; the MMR line of Table 6.4 ("maternelle (TMM)2 543")
  likewise.
* HIV national rows are taken from Table 13.4; Table 13.3's "Ensemble" repeats
  them and is dropped.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Côte d'Ivoire AIS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"
SURVEY_TYPE = "ais"

HEADINGS = {
    "quintile de bien-être economique": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "niveau d'instruction de la mère": "education",
    "lieu d'accouchement": "place_of_delivery",
    "situation d'emploi": "employment",
    "ethnie": "ethnicity",
    "religion": "religion",
}
WRAPPED: set = set()

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_F = dict(sex="female", age_group="15-49")
_NN = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    """Women / men / both sexes 15-49: % positive and number tested."""
    return [TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                      population=_HIV[sex], sex=sex, age_group="15-49", **kw)
            for i, sex in enumerate(("female", "male", "total"))]


SPECS = [
    # any net: % >=1, % >1, mean | treated net: % >=1, % >1, mean | ITN (MII): % >=1, % >1,
    # mean | N households
    TableSpec("2.9", "Possession de moustiquaires", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households",
              header_end=r"^Caractéristique\b"),
    # slept under any net, treated net, MII, N children
    TableSpec("2.10", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # Doctor, Nurse/midwife, TBA, Other, No one, Missing, Total, % health professional, N women
    TableSpec("4.10", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W5, **_F),
    # Public, Private, Home, Missing, No one(?), Total, % in health centre, N births
    TableSpec("4.12", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/midwife, TBA, Relative/other, No one, DK/missing, Total,
    # % health professional, % caesarean, N births
    TableSpec("4.13", "Assistance lors de l", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_LB5),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("5.1", "Mortalité des enfants de moins de cinq ans", 5, _NN,
              population="Births in the 5-year period indicated", header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("5.2", "Mortalité des enfants selon certaines", 5, _NN, population=_NMR10),
    TableSpec("5.3", "Taux de mortalité des enfants selon certaines", 5, _NN, population=_NMR10,
              header_end=r"^démographique \(NN\)"),
    *_hiv("13.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges positifs",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("13.4", "Prévalence du VIH selon certaines caractéristiques socio"),
]

_HMAP = {**ENGINE_HEADINGS, **HEADINGS}
_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3}\)?)(?![\w.,])")
# the national row ends a table: prose that follows it (no Note line is printed
# under several tables) must not be read as table text
_ENSEMBLE_ROW = re.compile(r"^Ensemble(?: [^\d\s]\S*)*(?: \(?[\d.]+\)?)+$")
_FOOTMARK = re.compile(r"(?<=[^\W\d_])\d+(?:,\d+)*$")


def _join_headings(lines: list[str]) -> list[str]:
    """Join a group heading wrapped over two label-only lines when the joined
    text is a known heading and the second half is not one by itself."""
    out: list[str] = []
    for l in lines:
        if out and not re.search(r"\d", _FOOTMARK.sub("", l)) and not re.search(r"\d\S*$", out[-1]):
            prev = out[-1]
            if (_norm_heading(prev) in _HMAP and _norm_heading(prev + " " + l) in _HMAP
                    and _norm_heading(l) not in _HMAP):
                out[-1] = prev + " " + l
                continue
        out.append(l)
    return out


def read_pages(path: str) -> list[list[str]]:
    pages = read_pdf_lines(path, lang="fr")
    out = []
    for pg in pages:
        lines = []
        for l in pg:
            l = l.replace(" ,1,7 ", " 1.7 ")
            l = _THOUSANDS.sub(r"\1\2", l)
            if (lines and _ENSEMBLE_ROW.match(lines[-1])
                    and not re.search(r"\d\)?$", l) and not l.startswith(("Note", "(")) ):
                lines.append("Note : fin du tableau")
            lines.append(l)
        out.append(_join_headings(lines))
    return out


def _rec(topic, population, value, table, code, breakdown=None, **kw):
    slug, label, val = breakdown or ("total", "Total", "Total")
    r = {"topic": topic, "population": population, "sex": "total", "age_group": "Total",
         "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
         "geography": "Total country", "value": value, "unit": "percent",
         "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
         "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _direct(pages) -> list[dict]:
    """ANC 4+ from the transposed Table 4.11 (Urbain, Rural, Total) and the MMR
    line of Table 6.4."""
    out = []
    for lines in pages:
        if any("Tableau 4.11 Nombre" in l for l in lines) and not out:
            for l in lines:
                m = re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", l)
                if m:
                    for v, col in zip(m.groups(), ("Urbain", "Rural", None)):
                        bd = ("residence", "Résidence", col) if col else None
                        out.append(_rec("anc_4plus_visits", _W5, float(v), "4.11", "T4.11:4+",
                                        breakdown=bd, **_F))
                    break
    if len(out) != 3:
        raise ValueError(f"Table 4.11 direct read failed: {len(out)} rows")
    for lines in pages:
        if any(l.startswith("Tableau 6.4 Estimation directe") for l in lines):
            for l in lines:
                m = re.match(r"^maternelle \(TMM\)\d?\s+(\d+)$", l)
                if m:
                    return out + [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "6.4",
                                       "T6.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 6.4: MMR line not found")


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 13.3" and r["breakdown"] == "total":
                continue
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"cote_divoire_ais_2005": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Cote_dIvoire", "cote_divoire_ais_2005_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", "Households"): 2.5,
    ("itn_use_children", _ITNC): 1.3,
    ("anc_skilled_provider", _W5): 87.3,
    ("anc_4plus_visits", _W5): 45.3,
    ("facility_delivery", _LB5): 55.5,
    ("skilled_birth_attendance", _LB5): 55.1,
    ("maternal_mortality_ratio", _MMR): 543.0,
    ("hiv_prevalence", _HIV["female"]): 6.4,
    ("hiv_prevalence", _HIV["male"]): 2.9,
    ("hiv_prevalence", _HIV["total"]): 4.7,
}

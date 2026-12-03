"""Gabon DHS 2000-01 final report (DGSEE, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé, Gabon 2000" (EDSG-I),
DHS-4, report in French (2001). Implemented by the Direction Générale de la
Statistique et des Études Économiques (DGSEE, Ministère de la Planification,
now INSTAT Gabon) with the Fonds des Nations Unies pour la Population (FNUAP)
and ORC Macro (MEASURE DHS+). Fieldwork July 2000 - January 2001, so
period = 2000, reference_period = "2000/01".

Source: the DHS Program's copy (FR122) AS A FALLBACK - no copy on an NSO
domain exists (see sources/gabon_dhs_2000.yaml).

Geography: the report's five survey regions (Libreville/Port-Gentil, Nord,
Est, Ouest, Sud) printed under "Région" -> breakdown `region`. Residence is
printed as Libreville/Port-Gentil / Autres villes / Ensemble urbain / Rural.

Topics and tables (DHS-4 numbering):
  4.6  CPR any / modern, currently married women (TRANSPOSED: read directly)
  8.1  ANC from trained personnel ("Ensemble du personnel formé": doctor,
       midwife, nurse AND trained matrone/birth attendant, as printed)
  8.2  ANC 4+ visits, national only (transposed: "4 ou plus" read directly)
  8.7  delivery assisted by trained personnel (same definition as 8.1)
  8.10 low birth weight (<2.5 kg) among ALL live births in the 5 years
  8.15 DTP3, measles, all basic vaccinations (card or mother's report)
  8.16 ARI: % taken to a health provider/facility
  8.20 diarrhoea: ORS packets
  9.2  exclusive breastfeeding by age (no 0-5 month total: rows 0-1, 2-3,
       4-5 and "Moins de 4 mois" kept as age rows, no national row)
  9.5  stunting / wasting / underweight (children of interviewed women,
       NCHS/CDC/WHO reference)
  10.1 NMR by 5-year period (0-4 row = the 5-year national rate)
  10.2 / 10.3 NMR, 10-year period, by background (rows footnoted as 5-year
       rates - "Assistance à l'accouchement", "Taille à la naissance" -
       are dropped)
  11.4 MMR 519 per 100,000 for 0-6 years before the survey (read directly)

NOT IN THIS ROUND'S REPORT (nothing is derived):
* facility delivery - Table 8.6 prints public / parapublic / private columns
  but no "% in a health facility" summary;
* demand satisfied by modern methods - Table 7.5 prints total demand
  satisfied (any method) only;
* postnatal check within 2 days - Table 8.11 prints the timing of the first
  check for births OUTSIDE a facility as a share of all births;
* HIV prevalence, anaemia (no testing), ITN (no net questions), health
  insurance, overweight, zinc / ORS+zinc, newborn PNC (not tabulated).

Module workarounds (the shared engine is unchanged):
* French report: read_pdf_lines(lang="fr"); a rule line of underscores
  under a data row becomes a "Note :" line (it closes the table; Table 10.1
  has no note), other rule lines are dropped; total rows printed as "Ensemble des naissances / des enfants /
  des enfants avec diarrhée" become "Ensemble"; "Feminin" -> "Féminin".
* Table 10.2: the "Niveau d'instruction de la mère" rows are printed one line
  BELOW their numbers (the numbers sit on the heading's second line); the
  numbers are shifted down to their labels.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Gabon DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000/01"

HEADINGS = {
    "âge de l'enfant": "age",
    "âge de l'enfant (mois)": "age",
    "milieu de residence": "residence",
    "intervalle entre naissances": "birth_interval",
    "assistance à l'accouchement": "delivery_assistance",
    "âge de la mère à la naissance": "mother_age",
    "visites prénatales": "anc_visits",
}
WRAPPED: set = set()

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 of interviewed women (measured)"
_EBF = "Youngest children under age 3"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_HDR = r"^Caract[ée]ristique\b"

SPECS = [
    # Doctor, Midwife, Nurse, Trained matrone, All trained personnel, Other, No one, Total,
    # % with maternity card, N births
    TableSpec("8.1", "Soins prénatals", 10, [Col(4, "anc_skilled_provider", 9)],
              population=_W5, header_end=_HDR, **_F),
    # Doctor, Midwife, Nurse, Trained matrone, All trained, TBA, Relatives/other, No one, Total, N
    TableSpec("8.7", "Assistance lors de l", 10, [Col(4, "skilled_birth_attendance", 9)],
              population=_LB5, header_end=_HDR),
    # % premature, % caesarean | weight: <2.5, 2.5+, DK, Total | size: very small, smaller,
    # average+, DK, Total | N births
    TableSpec("8.10", "Caractéristiques de l", 12, [Col(2, "low_birth_weight", 11)],
              population=_LB5, header_end=_HDR),
    # BCG, DTCoq 1-3, Polio 0-3, Measles, All, None, Yellow fever, % card, N
    TableSpec("8.15", "Vaccinations selon les caract", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)],
              population=_CH, age_group="12-23 months", header_end=_HDR),
    # % ARI, N children, % taken to consultation, N with ARI
    TableSpec("8.16", "Prévalence et traitement des infections respiratoires", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months",
              header_end=_HDR),
    # Consulted, ORS packets, Home solution, ORS/home, More liquids, Neither, Pill/syrup,
    # Injection, Traditional, Other, Nothing, DK, N with diarrhoea
    TableSpec("8.20", "Traitement de la diarrhée", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months", header_end=_HDR),
    # Not breastfed, Exclusive, +water, +other liquids, +foods, Total, N
    TableSpec("9.2", "Type d", 7, [Col(1, "exclusive_breastfeeding", 6)], population=_EBF,
              header_end=r"^en mois allait", default_breakdown=("age", "Âge en mois")),
    # HAZ <-3, <-2, WHZ <-3, <-2, WAZ <-3, <-2, N
    TableSpec("9.5", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months", header_end=_HDR),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("10.1", "Mortalité des enfants de moins de cinq ans", 5, _NMR, population=_NMR5,
              header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("10.2", "Mortalité des enfants par caractéristiques de la mère", 5, _NMR,
              population=_NMR10, header_end=r"^Caract[ée]ristique \(NN\)"),
    TableSpec("10.3", "Mortalité des enfants par caractéristiques démographiques", 5, _NMR,
              population=_NMR10, header_end=r"^démographique \(NN\)"),
]

_RULE = re.compile(r"^[_\s]+$")
# a data row ends in a decimal or count after at least two other numbers
_ROW_END = re.compile(r"(?:\s(?:\(?-?\d[\d.]*\)?|\*|NA)){2}\s\(?\d+(?:\.\d+)?\)?$")
_TOTAL = re.compile(r"^Ensemble des (?:naissances|enfants)(?: avec diarrhée)?(?= [\d(*])")
_HMAP = {**ENGINE_HEADINGS, **HEADINGS}
_NUMS = re.compile(r"^(.*?)((?:\s+(?:\(?-?\d[\d.]*\)?|\*|NA))+)$")


def _fix_page(lines: list[str]) -> list[str]:
    out: list[str] = []
    for l in lines:
        if _RULE.match(l):
            # the rule under the last data row closes the table; header rules are dropped
            if out and _ROW_END.search(out[-1]):
                out.append("Note : (rule)")
            continue
        # "Ensemble des enfants" / "avec diarrhée 32.6 ..." -> one total row
        if out and out[-1] == "Ensemble des enfants" and l.startswith("avec diarrhée "):
            out[-1] = "Ensemble " + l[len("avec diarrhée "):]
            continue
        l = _TOTAL.sub("Ensemble", l)
        l = re.sub(r"^Feminin\b", "Féminin", l)
        out.append(l)
        # Table 10.1 is followed directly by text (no rule, no note)
        if l.startswith("15-19 ") and any(x.startswith("Tableau 10.1 Mortalité") for x in out):
            out.append("Note : (end of Table 10.1)")
    return _shift_rows(out)


def _shift_rows(lines: list[str]) -> list[str]:
    """Table 10.2: "Niveau d'instruction" / "de la mère 40.8 ..." / "Aucun 29.7 ..." /
    "Primaire 32.3 ..." / "Secondaire ou plus": each label sits one line below its
    numbers. Move every number block down one line."""
    for k in range(1, len(lines)):
        m = _NUMS.match(lines[k])
        if not m or not m.group(1) or _norm_heading(lines[k - 1] + " " + m.group(1)) not in _HMAP:
            continue
        if re.search(r"\d", lines[k - 1]):
            continue
        # find the label-only line that closes the block
        j = k + 1
        while j < len(lines) and _NUMS.match(lines[j]) and _NUMS.match(lines[j]).group(1):
            j += 1
        if j >= len(lines) or re.search(r"\d", lines[j]) or j == k + 1:
            continue
        labels = [m.group(1)] + [_NUMS.match(lines[i]).group(1) for i in range(k + 1, j)] + [lines[j]]
        nums = [_NUMS.match(lines[i]).group(2) for i in range(k, j)]
        # only when the closing line is a plain label and the first "label" completes the heading
        new = [lines[k - 1] + " " + labels[0]] + [labels[i + 1] + nums[i] for i in range(len(nums))]
        return lines[:k - 1] + new + _shift_rows(lines[j + 1:])
    return lines


def read_pages(path: str) -> list[list[str]]:
    return [_fix_page(pg) for pg in read_pdf_lines(path, lang="fr")]


def _rec(topic, population, value, table_ref, code, unit="percent", sex="total",
         age_group="Total", breakdown=None):
    slug, label, val = breakdown or ("total", "Total", "Total")
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
            "geography": val if slug == "region" else "Total country", "value": value,
            "unit": unit, "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
            "table_ref": table_ref, "series_code": code}


# Table 4.6 is printed sideways and transposed: one line per method with 18 values
_CPR_COLS = [("residence", "Milieu de résidence", "Libreville/Port-Gentil"),
             ("residence", "Milieu de résidence", "Autres villes"),
             ("residence", "Milieu de résidence", "Ensemble urbain"),
             ("residence", "Milieu de résidence", "Rural"),
             ("region", "Région", "Libreville/Port-Gentil"), ("region", "Région", "Nord"),
             ("region", "Région", "Est"), ("region", "Région", "Ouest"), ("region", "Région", "Sud"),
             ("education", "Niveau d'instruction", "Aucun"),
             ("education", "Niveau d'instruction", "Primaire"),
             ("education", "Niveau d'instruction", "Secondaire ou plus"),
             ("living_children", "Nombre d'enfants vivants", "Aucun"),
             ("living_children", "Nombre d'enfants vivants", "1"),
             ("living_children", "Nombre d'enfants vivants", "2"),
             ("living_children", "Nombre d'enfants vivants", "3"),
             ("living_children", "Nombre d'enfants vivants", "4 ou plus"),
             None]
_CPR_RE = re.compile(r"^N'importe quelle méthode( moderne)?((?: \d+\.\d){18})$")


def _direct(pages) -> list[dict]:
    out: list[dict] = []
    cpr = anc = mmr = 0
    for lines in pages:
        text = "\n".join(lines)
        if "Tableau" in text and "4.6" in text and "Utilisation" in text:
            for l in lines:
                m = _CPR_RE.match(l.replace("’", "'"))
                if not m:
                    continue
                topic = "contraceptive_prevalence_modern" if m.group(1) else "contraceptive_prevalence_any"
                for v, bd in zip(m.group(2).split(), _CPR_COLS):
                    out.append(_rec(topic, _CMW, float(v), "Table 4.6",
                                    f"T4.6:{'modern' if m.group(1) else 'any'}", breakdown=bd, **_F))
                    cpr += 1
        if any(l.startswith("Tableau 8.2 Nombre de visites") for l in lines):
            for l in lines:
                if (m := re.match(r"^4 ou plus (\d+\.\d)$", l)):
                    out.append(_rec("anc_4plus_visits", _W5, float(m.group(1)), "Table 8.2", "T8.2:4+", **_F))
                    anc += 1
        if any(l.startswith("Tableau 11.4 Estimation directe") for l in lines):
            for l in lines:
                if (m := re.match(r"^Taux de mortalité maternelle (\d+)$", l)):
                    out.append(_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "Table 11.4",
                                    "T11.4:TMM", unit="per_100000_live_births"))
                    mmr += 1
    if (cpr, anc, mmr) != (36, 1, 1):
        raise ValueError(f"direct reads failed: CPR {cpr}/36, ANC4+ {anc}/1, MMR {mmr}/1")
    return out


_EBF_AGES = {"0-1", "2-3", "4-5", "Moins de 4 mois"}
_FIVE_YEAR = {"delivery_assistance", "size_at_birth"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if spec.table == "9.2" and r["breakdown_value"] not in _EBF_AGES:
                continue
            if spec.table in ("10.2", "10.3") and r["breakdown"] in _FIVE_YEAR:
                continue          # 5-year rates (footnote 1) inside a 10-year table
            if spec.table == "10.3" and r["breakdown"] == "total":
                continue          # same national row as Table 10.2
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"gabon_dhs_2000": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Gabon", "gabon_dhs_2000_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 32.7,
    ("contraceptive_prevalence_modern", _CMW): 11.8,
    ("anc_skilled_provider", _W5): 95.1,
    ("anc_4plus_visits", _W5): 63.3,
    ("skilled_birth_attendance", _LB5): 87.3,
    ("low_birth_weight", _LB5): 11.8,
    ("vaccination_dtp3", _CH): 37.6,
    ("vaccination_mcv1", _CH): 54.8,
    ("fully_vaccinated_basic", _CH): 16.8,
    ("ari_care_sought", _ARI): 47.7,
    ("diarrhoea_ors", _DIAR): 24.8,
    ("stunting", _ANTH): 20.6,
    ("wasting", _ANTH): 2.7,
    ("underweight", _ANTH): 11.9,
    ("neonatal_mortality_rate", _NMR10): 31.8,
    ("maternal_mortality_ratio", _MMR): 519.0,
}

"""Guinea DHS 2024 final report (INS, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé 2024-2025" (EDS-G 2024-2025, the
sixth EDS, EDS VI) final report, Institut National de la Statistique (INS),
Conakry, and The DHS Program, ICF (2026); the INS's own file on
stat-guinee.org (see sources/guinea.yaml). French-language report. Fieldwork
2024-2025 -> period 2024, reference_period "2024/25".

DHS-8 layout (as Ghana 2022): ANC, delivery and PNC tables are for the 2 years
preceding the survey and print NAISSANCES VIVANTES / MORT-NÉS / NAISSANCES
VIVANTES ET MORT-NÉS blocks, each kept as its own population (the English
strings Ghana uses). This round did NOT test for HIV (hepatitis B instead) or
anaemia, and Table 10.1 prints no "% < 2.5 kg" column (no low birth weight).

Departures from the engine defaults handled here (the shared engine is unchanged):
* Table 8.1 prints CIs as "32 (IC : 27–37)": rewritten to "32 [27, 37]" so
  the engine's ci=True reads them.
* Landscape table pages end with "À suivre…" and the running head split over
  lines; continuation titles follow part of the running head (handled as in
  the 2018 module).
* Men's insurance prints "Ensemble 15–49" then "Ensemble 15–59": the first
  becomes the Total, the 15–59 row is dropped.
* Residence is printed as Conakry / Autres villes / Ensemble urbain / Rural,
  all kept (breakdown residence); Région = 8 rows incl. Conakry.
* MMR (Table 17.4) is a key-figure list: "Rapport de mortalité maternelle
  (RMM)2 501 368 635" read with a regex (value, CI).
"""
from __future__ import annotations

import re

from indicators.health.parsers.dhs_report import HEADINGS as _BASE_HEADINGS
from indicators.health.parsers.dhs_report import (Col, TableSpec, _norm_heading, _table_pages,
                                                  parse_table, read_pdf_lines, to_frame)

SURVEY = "Guinea DHS 2024"
REFERENCE_PERIOD = "2024/25"
PERIOD = "2024"

HEADINGS = {
    "intervalle intergénésique en mois": "birth_interval",
    "combustible et équipement pour cuisiner": "cooking_fuel",
    "statut tabagique de la mère": "smoking_status",
    "quintiles de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère": "mother_age",
    "age en mois": "age",
    "visites prénatales": "anc_visits",
    "lieu de l'accouchement": "place_of_delivery",
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "intervalle avec la naissance précédente": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
}
WRAPPED = {"non vu ou n'a plus de", "ne sait pas/", "moyen ou plus gros que", "mère non",
           "pas de repas préparé dans", "combustible et équipement"}

_BIRTHS_2Y = {
    "NAISSANCES VIVANTES": "Live births in the 2 years preceding the survey",
    "MORT-NÉS": "Stillbirths in the 2 years preceding the survey",
    "MORT-NES": "Stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Live births and stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NES": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "NAISSANCES VIVANTES": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "MORT-NÉS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "MORT-NES": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NES": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_WLB2 = _WOMEN_RECENT["NAISSANCES VIVANTES"]
_LB2 = _BIRTHS_2Y["NAISSANCES VIVANTES"]
_EBF = "Youngest children age 0-5 months living with their mother"
_MW = "Currently married women age 15-49"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Any, Modern, Stér.fém, DIU, Inj, Impl, Pilule, Condom m., Condom f., Urgence, MJF, MAMA,
    # Autre mod., Trad., Rythme, Retrait, Autre, N'utilise pas, Total, Effectif
    TableSpec("7.4", "Utilisation actuelle de la contraception selon certaines", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections={"FEMMES ACTUELLEMENT EN UNION": _MW,
                        "FEMME NON EN UNION SEXUELLEMENT ACTIVE": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Non satisfaits (x3), satisfaits (x3), demande (x3), N, % satisfaite, % satisfaite moderne
    TableSpec("7.13.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_MW, sex="female", age_group="15-49"),
    # (label carries the calendar years) NN, PNN, 1q0, 4q1, 5q0 with 95% CI
    TableSpec("8.1", "Quotient de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^précédant l", ci=True,
              default_breakdown=("years_preceding_survey", "Nombre d’années précédant l’enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    # Médecin, Inf/SF, ATS, ASC, Accoucheuse, Autre, Pas de soins, Total, % qualifié, N femmes
    TableSpec("9.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Aucune, 1, 2-3, 4-7, 8+, NSP, Ens., 4+, Pas de soins, <4, 4-6, 7+, NSP, Ens., N, médiane, N
    TableSpec("9.2", "Nombre de visites prénatales", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Privé, ONG, Maison, Autre, Total, % établissement, N naissances
    TableSpec("9.7", "Lieu d", 8, [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Médecin, SF, ATS, Accoucheuse, ASC, Autres, Personne, Total, % qualifié, N, % peau, N
    TableSpec("9.9", "Assistance au cours de l", 12,
              [Col(8, "skilled_birth_attendance", 9)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, N femmes
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, N naissances
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DPT1-3, VPO0-3, VPI, Rougeole1, Base, Fièvre jaune, National, Aucun, N 12-23 |
    # Méningite, Rougeole2, National, N 24-35
    TableSpec("10.4", "Vaccinations selon certaines", 19,
              [Col(3, "vaccination_dtp3", 14), Col(9, "vaccination_mcv1", 14),
               Col(10, "fully_vaccinated_basic", 14), Col(12, "fully_vaccinated_national", 14)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N enfants, % conseils/traitement, % même jour, N avec IRA
    TableSpec("10.6", "Enfants avec des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, Zinc, SRO+zinc, ... , N avec diarrhée (16)
    TableSpec("10.11", "Thérapie de réhydratation par voie orale", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # % exclusif, % mixte, N 0-5 | % allaité 12-23, N | % biberon, N
    TableSpec("11.4", "Allaitement selon l", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # % any, % MII, moy., moy. MII, N ménages, % 1/2 pers. any, MII, N
    TableSpec("12.1", "Possession de moustiquaires", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any, % MII, N enfants | ménages avec MII: % MII, N
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Sécurité sociale, employeur, communautaire, privée, Autre, Aucune, Toute assurance, N
    TableSpec("3.7.1", "Couverture médicale : Femme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.7.2", "Couverture médicale : Homme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]

# The engine's default header end also matches a CAPTION line that wraps at
# "caractéristiques sociodémographiques, EDS-G"; exclude the comma.
_HDR = r"^(background\s+)?characteristic\b|^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

_TOTAL_1549 = [("3.7.2", "Couverture médicale : Homme")]
_DROP_TOTAL: set = set()
_NO_TOTAL = {"8.1", "8.3"}   # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _edit_table(pages, table, title):
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59|Intervalle de$|confiance \[IC\])", s):
                continue
            s = re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s)
            out.append(s)
        pages[pi] = out


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


_CONT = re.compile(r"^.*?(Tableau \d+(?:\.\d+)+\s*[—–-]\s*Suite)")


def _line(s: str) -> str:
    if re.match(r"^.{0,40}[ÀÁ] suivre", s):
        return "Note : à suivre"
    # footnote the engine's pattern misses ("1 Y compris ...", "2 À l'exclusion ...")
    if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
        return "Note : " + s
    # abbreviation key below a table ("SRO = Sels de réhydratation ...")
    if re.match(r"^[A-Z][A-Za-z/]+ = \S", s):
        return "Note : " + s
    m = _CONT.match(s)
    if m:
        return m.group(1)
    s = re.sub(r"\(<0\.1\)|<0\.1", "na", s)
    # heading with a footnote marker printed after a space ("Région 4")
    m = re.match(r"^(\D*[^\W\d_)]) (\d)$", s)
    if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
        s = m.group(1) + m.group(2)
    return s


def _join_headings(lines: list[str]) -> list[str]:
    """A heading that is itself a known heading AND the start of a longer one
    ("Niveau d'instruction" / "de la mère"): the engine would take the first
    line as the heading and fail on the second, so join them."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    for s in lines:
        if out and out[-1].endswith("-") and _norm_heading(out[-1] + s) in hmap:
            out[-1] = out[-1] + s          # "Quintiles de bien-" / "être économique"
        elif out and _norm_heading(out[-1]) in hmap and _norm_heading(out[-1] + " " + s) in hmap:
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


# Landscape pages print the running head (chapter title + "•" + page number)
# down the margin, one word per line, interleaved with the table's last lines.
_RUNNING = {"•", "Santé", "de", "l’enfant", "l'enfant", "Planification", "familiale", "Nutrition",
            "des", "enfants", "et", "adultes", "maternelle", "Paludisme"}


def _drop_running_head(lines: list[str]) -> list[str]:
    if "•" not in lines:
        return lines
    out = []
    for s in lines:
        if s in _RUNNING or re.fullmatch(r"\d{1,3}", s):
            continue
        # a running-head word on the same baseline as a label ("des Ensemble urbain")
        head, _, rest = s.partition(" ")
        if head in _RUNNING and rest[:1].isupper():
            s = rest
        out.append(s)
    return out


def _line2024(s: str) -> str:
    if s.startswith("IC : Intervalle de confiance"):
        return "Note : " + s
    # Table 8.1 CIs "32 (IC : 27–37)" -> "32 [27, 37]" (engine ci=True format)
    s = re.sub(r"\(IC\s*:\s*(\d+)\s*[–-]\s*(\d+)\)", r"[\1, \2]", s)
    return _line(s)


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings(_drop_running_head([_line2024(s) for s in p]))
             for p in read_pdf_lines(local_path, lang="fr")]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    return pages


def _mmr(pages):
    """Table 17.4 key figures: 'Rapport de mortalité maternelle (RMM)2 501 368 635'."""
    pi, li = _table_pages(pages, TableSpec("17.4", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+(\d+)\s+(\d+)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "17.4", "T17.4:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 17.4: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a background table
    emits must reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"guinea_dhs_2024": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Guinea", "guinea_dhs_2024_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MW): 8.2,
    ("contraceptive_prevalence_modern", _MW): 7.4,
    ("fp_demand_satisfied_modern", _MW): 20.2,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 32.0,
    ("anc_skilled_provider", _WLB2): 88.2,
    ("anc_4plus_visits", _WLB2): 46.6,
    ("facility_delivery", _LB2): 63.3,
    ("skilled_birth_attendance", _LB2): 77.2,
    ("vaccination_dtp3", "Children age 12-23 months"): 39.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 40.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 25.5,
    ("stunting", "Children under age 5 (de facto, measured)"): 34.0,
    ("exclusive_breastfeeding", _EBF): 39.5,
    ("itn_household_ownership", "Households"): 41.4,
    ("health_insurance_coverage", "Men age 15-49"): 2.4,
    ("maternal_mortality_ratio", MMR_POP): 501.0,
}

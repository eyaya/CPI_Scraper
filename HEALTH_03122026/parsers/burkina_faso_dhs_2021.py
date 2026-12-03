"""Burkina Faso DHS 2021 final report (INSD, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé du Burkina Faso 2021" (EDSBF-V,
EDS 2021) final report, Institut National de la Statistique et de la
Démographie (INSD) and ICF, August 2023 (file dated 09-07-2024), INSD's own
copy (insd.bf/sites/default/files/2024-11/Burkina Faso 2021 DHS Final Report
09072024.pdf, via its Wayback `id_` capture; = DHS Program FR378). French.
Fieldwork July - December 2021 -> period 2021, reference_period "2021".
See sources/burkina_faso.yaml.

DHS-8 layout (2-year windows for ANC, delivery, PNC and birth weight; births
tables split into NAISSANCES VIVANTES / MORT-NÉS / NAISSANCES VIVANTES ET
MORT-NÉS sections, as in Ghana 2022). Population strings are Ghana's English
ones; breakdown labels and values stay as printed in French.

NOT IN THIS ROUND: HIV prevalence (the EDS 2021 did no HIV testing; Chapter
13 covers knowledge and behaviour only). Health insurance is in Tables
3.9.1/3.9.2. MMR from Table 14.5 (7-year period, with CI).

Report-specific handling (shared engine unchanged), in read_pages():
* residence is printed as "Ensemble urbain" / "Ouagadougou" / "Autres villes"
  / "Rural"; "Ensemble" wraps above "urbain". Labels split in the narrow label
  column ("Ouaga-" / "dougou", "Ouagadou" / "gou", "Centre-" / "Ouest",
  "d'instruc-" / "tion") are re-joined; "Niveau d'instruction" / "de la mère"
  is kept as one heading.
* "• Tableau ..." (margin bullet) is stripped; "À suivre…" is dropped; an
  abbreviation key under a table ("SRO = ...") ends it like a note.
* Table 3.9.2 (men) prints "Ensemble 15–49", then "50–59" / "Ensemble 15–59":
  the first is the Total, the 15-59 block is dropped.
* header_end per spec where the header ends in "graphique ..." (from
  "sociodémo- / graphique"), "démographique", "BCG ..." (10.4 continuation),
  or where a caption line itself starts with "sociodémographiques," (11.12).
* 8.1 (by 5-year period) and 8.3 (10-year rates) print no Total row.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Burkina Faso DHS 2021"
REFERENCE_PERIOD = "2021"
PERIOD = "2021"

HEADINGS = {
    "utilise un diu": "using_iud",
    "age de la mère": "mother_age",
    "grosseur à la naissance": "size_at_birth",
    "intervalle intergénésique en mois": "birth_interval",
    "combustible et équipement pour cuisiner": "cooking_fuel",
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "interview de la mère": "mother_interview_status",
    "âge en années": "age",
    "nombre d'enfants déjà nés": "children_ever_born",
    "maternité": "maternity_status",
}
# label text printed on the line above the rest of its row
WRAPPED = {"ensemble", "autres", "boucle du", "secondaire", "le plus", "première",
           "mère non", "moyen ou plus gros", "ne sait pas/", "non vu/n'en",
           "fume des cigarettes/", "établissement de", "secteur médical privé",
           "pas de repas préparé dans le"}

_BIRTHS_2Y = {
    "NAISSANCES VIVANTES": "Live births in the 2 years preceding the survey",
    "MORT-NÉS": "Stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "NAISSANCES VIVANTES": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "MORT-NÉS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_LB2 = _BIRTHS_2Y["NAISSANCES VIVANTES"]
_WLB2 = _WOMEN_RECENT["NAISSANCES VIVANTES"]
_GRAPH = r"^graphique\b"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("7.4", "Utilisation actuelle de la contraception selon", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              sections={"FEMMES ACTUELLEMENT EN UNION": "Currently married women age 15-49",
                        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49", header_end=_GRAPH),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # (label carries the calendar period) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^avant l",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Doctor, Health counsellor, Midwife, Nurse, Auxiliary midwife, CHW, Other, No ANC, Total,
    # % skilled, N women
    TableSpec("9.1", "Soins prénatals", 11,
              [Col(9, "anc_skilled_provider", 10)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Nombre de visites prénatales", 16,
              [Col(7, "anc_4plus_visits", 13), Col(4, "anc_8plus_visits", 13)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49", header_end=_GRAPH),
    # Public, Private (non-NGO), Private NGO, Home, Other, Total, % in facility, N births
    TableSpec("9.7", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor, Counsellor, Midwife, Nurse, Aux. midwife, CHW, Relative/other, No one, Total,
    # % skilled, N births, % skin-to-skin, N most recent live births
    TableSpec("9.9", "Assistance au cours de l", 13,
              [Col(9, "skilled_birth_attendance", 10)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; weight reported: written, mother, either;
    # N births; % < 2.5 kg; N births with reported weight
    TableSpec("10.1", "Taille et poids de l", 11,
              [Col(9, "low_birth_weight", 10)],
              population="Live births in the 2 years preceding the survey with a reported birth weight"),
    # BCG, DPT-HepB-Hib 1-3, OPV 0-3, IPV, PCV 1-3, Rota 1-3, Measles 1, Yellow fever,
    # fully basic, fully national, none, N(12-23m) | Measles 2, MenAfriVac, fully national, N(24-35m)
    TableSpec("10.4", "Vaccinations selon certaines", 25,
              [Col(3, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population="Children age 12-23 months", age_group="12-23 months",
              header_end=r"^(sociodémographique\s+)?BCG\b"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Enfants avec des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ReSoMal, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF,
    # Antibiotic, Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea
    TableSpec("10.11", "Thérapie de réhydratation par voie orale", 17,
              [Col(0, "diarrhoea_ors", 16), Col(1, "diarrhoea_zinc", 16),
               Col(3, "diarrhoea_ors_zinc", 16)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Allaitement selon l", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months"),
    # Any, mild, moderate, severe, N
    TableSpec("11.12", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=r"^sociodémographique \("),   # the caption wraps at "sociodémographiques,"
    TableSpec("11.17", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Social security, employer, mutual/community, private, Other, None, Any, N
    TableSpec("3.9.1", "Couverture médicale : Femme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Couverture médicale : Homme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]

_NO_TOTAL = {"8.1", "8.3"}   # printed without a Total row


_WORD_HYPHEN = r"[^\W\d_](?:[^\W\d_]|['’�])*-"   # one word ending in a hyphen ("d’instruc-")


def _clean_page(lines: list[str]) -> list[str]:
    out: list[str] = []
    for s in lines:
        if re.match(r"^À suivre", s):
            continue
        s = re.sub(r"^•\s+(?=Tableau\s)", "", s)   # "• Tableau 7.4 ..." (margin bullet)
        # an abbreviation key under a table ("SRO = Sels de ...") ends it like a note
        if re.match(r"^[A-Z]{2,5}\s=\s", s):
            s = "Note : " + s
        # "Niveau d’instruction" / "de la mère": the first line alone is already a
        # known heading, so the engine would stop there; keep the heading whole.
        if out and re.fullmatch(r"de la mère\d?", s) and not re.search(r"\d", out[-1]):
            out[-1] += " " + s
            continue
        # a label split over two lines in a narrow label column:
        # "Ouaga-" / "dougou 37.1 ..." -> "Ouagadougou 37.1 ..." (also "Ouagadou" / "gou"),
        # "Centre-" / "Ouest 31.8 ..." -> "Centre-Ouest 31.8 ..."
        if out and re.match(r"^[^\W\d_]", s):
            if re.fullmatch(_WORD_HYPHEN, out[-1]) and s[0].islower():
                out[-1] = out[-1][:-1] + s
                continue
            if re.fullmatch(r"Ouaga\w*", out[-1]) and s[0].islower():
                out[-1] += s
                continue
            if re.fullmatch(_WORD_HYPHEN, out[-1]) and s[0].isupper():
                out[-1] += s
                continue
        out.append(s)
    return out


def _edit_men(pages, table, title):
    """Men's tables print "Ensemble 15–49", then a men-only "50–59" and
    "Ensemble 15–59": keep the first as the Total, drop the 15-59 block."""
    from .dhs_report import _table_pages
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59)\s", s):
                continue
            out.append(re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s))
        pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_clean_page(p) for p in read_pdf_lines(local_path, lang="fr")]
    _edit_men(pages, "3.9.2", "Couverture médicale : Homme")
    return pages


def _rec(topic, population, value, table, code, unit, lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": "female", "age_group": "15-49",
            "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": None, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _mmr(pages):
    """Table 14.5: 'Rapport de mortalité maternelle (RMM)2 198 (137 – 259)'."""
    from .dhs_report import _table_pages
    pi, li = _table_pages(pages, TableSpec("14.5", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+\((\d+)\s*[-–]\s*(\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "14.5", "T14.5:mmr",
                         "per_100000_live_births", lo, hi)]
    raise ValueError("Table 14.5: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a table emits must
    reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"burkina_faso_dhs_2021": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Burkina_Faso", "burkina_faso_dhs_2021_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 22.6,
    ("wasting", "Children under age 5 (de facto, measured)"): 10.6,
    ("underweight", "Children under age 5 (de facto, measured)"): 17.8,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 51.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 88.3,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 31.5,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 63.9,
    ("skilled_birth_attendance", _LB2): 95.8,
    ("facility_delivery", _LB2): 94.2,
    ("anc_4plus_visits", _WLB2): 72.1,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 55.6,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 71.9,
    ("itn_household_ownership", "Households"): 82.8,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 18.0,
    ("maternal_mortality_ratio", MMR_POP): 198.0,
}

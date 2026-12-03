"""Mali DHS 2023 final report (INSTAT, with CPS/SS-DS-PF and ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé du Mali 2023-2024" (EDSM-VII) final
report, INSTAT's own file
(instat-mali.org/laravel-filemanager/files/shares/pub/eds7-2023-2024_pub.pdf;
see sources/mali.yaml). Fieldwork 2023-2024 -> period 2023, reference_period
"2023/24". French-language DHS-8 report: lines are read with lang="fr".

NOT IN THIS ROUND: HIV prevalence (no HIV testing), maternal mortality ratio
(no adult/maternal mortality chapter), low birth weight (Table 10.1 prints only
the share of births with a reported weight, not the share under 2.5 kg).

Departures handled here (the shared engine is unchanged):
* Kidal is printed with "†" in every cell (not representative); "†" is read
  as a suppressed cell, so Kidal emits no values (the 8 other regions do).
* Residence is printed Bamako / Autre urbain / Ensemble urbain / Rural:
  "Ensemble urbain" is a residence row, not the Total ("Ensemble").
* Table 8.1 prints CIs as "29 (IC : 26–33)", rewritten to "29 [26, 33]".
* Men's insurance prints "Ensemble 15–49" then a "50–64" / "Ensemble 15–64"
  block: the first becomes "Ensemble", the 15-64 block is dropped.
* "À suivre..." continuation markers, "† ..." and "XX = ..." legend lines are
  removed / turned into notes so they never reach a table body.
"""
from __future__ import annotations

import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Mali DHS 2023"
REFERENCE_PERIOD = "2023/24"
PERIOD = "2023"

HEADINGS = {
    "quintile de bien-être éco- nomique": "wealth_quintile",
    "fume des cigarettes/du tabac": "smoking_status",
    "utilise un diu": "using_iud",
    "maternité": "maternity_status",
    "quintile de bien-être écono- mique": "wealth_quintile",
    "grosseur à la naissance": "size_at_birth",
    "combustible et équipement pour cuisiner": "cooking_fuel",
    "statut tabagique de la mère": "smoking_status",
    "nombre d'enfants vivants": "living_children",
    "nombre d'enfants déjà nés": "children_ever_born",
    "intervalle intergénésique en mois": "birth_interval",
    "interview de la mère": "mother_interview_status",
    "statut d'interview de la mère": "mother_interview_status",
    "état matrimonial": "marital_status",
    "sexe de l'enfant": "sex",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "taille de l'enfant à la naissance": "size_at_birth",
    "état de grossesse": "maternity_status",
    "statut de grossesse": "maternity_status",
    "statut d'allaitement": "breastfeeding_status",
    "consommation de tabac": "smoking_status",
    "possession de mii dans le ménage": "itn_in_household",
    "existence de mii dans le ménage": "itn_in_household",
    "nombre de personnes dans le ménage": "household_size",
    "taille du ménage": "household_size",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "nombre de visites prénatales": "anc_visits",
    "carnet de vaccination": "vaccination_card",
    "emploi (12 derniers mois)": "employment",
    "âge de la mère": "mother_age",
}
WRAPPED = {"combustible et équipement", "pas de repas préparé dans le", "ensemble", "non vu ou n'a plus", "n'a jamais eu de", "ne sait", "secondaire ou", "mère non interviewée", "mère non interviewée et vivant",
           "mère non interviewée et ne", "établissement de", "secteur", "sage-femme",
           "pas d'allaitement", "non enceinte", "4 visites", "1-3 visites", "aucune visite"}

LB2 = "Live births in the 2 years preceding the survey"
_BIRTHS_2Y = {
    "NAISSANCES VIVANTES": LB2,
    "MORT-NÉS": "Stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Live births and stillbirths in the 2 years preceding the survey",
}
W_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_WOMEN_RECENT = {
    "NAISSANCES VIVANTES": W_LB2,
    "MORT-NÉS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
MARRIED = "Currently married women age 15-49"
U5 = "Children under age 5 (de facto, measured)"
EBF = "Youngest children age 0-5 months living with their mother"

SPECS = [
    # Any, Any modern, F.ster, IUD, Inj, Impl, Pill, M.condom, EC, SDM, LAM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("7.4", "Utilisation actuelle de la contraception selon certaines", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              sections={"FEMMES ACTUELLEMENT EN UNION": MARRIED,
                        "FEMME NON EN UNION SEXUELLEMENT ACTIVE": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=MARRIED, sex="female", age_group="15-49"),
    # (label carries the calendar years) NN (CI), PNN (CI), 1q0 (CI), 4q1 (CI), 5q0 (CI)
    TableSpec("8.1", "Quotient de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^avant l", ci=True,
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    # NN, PNN, 1q0, 4q1, 5q0 (sex and residence only)
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    # Doctor, Nurse/midwife, Matrone, CHW, Trained TBA, TBA, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2, 3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Nombre de visites prénatales", 18,
              [Col(8, "anc_4plus_visits", 15), Col(5, "anc_8plus_visits", 15)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Private, NGO, Home, Other, Total, % in facility, N births
    TableSpec("9.7", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, Matrone, CHW, Trained TBA, TBA, Relatives, No one, Total,
    # % skilled, N births | % skin-to-skin, N most recent live births
    TableSpec("9.9", "Assistance au cours de l", 13,
              [Col(9, "skilled_birth_attendance", 10)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DTC1-3, VPO0, VPO1-3, VPI1-2, PCV1-3, Rota1-3, RR1, YF, MenA, fully basic,
    # fully national, none, N(12-23m) | RR2, fully national (24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations selon certaines", 26,
              [Col(3, "vaccination_dtp3", 22), Col(16, "vaccination_mcv1", 22),
               Col(19, "fully_vaccinated_basic", 22), Col(20, "fully_vaccinated_national", 22)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Enfants avec des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea
    TableSpec("10.11", "Thérapie de réhydratation", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=r"^graphique\s"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population=U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Allaitement selon l", 7,
              [Col(0, "exclusive_breastfeeding", 2)], population=EBF, age_group="0-5 months"),
    # Any, mild, moderate, severe, N
    TableSpec("11.12", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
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
    # Social security, employer, community mutual, private, Other, None, Any, N
    TableSpec("3.9.1", "Couverture médicale : Femme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Couverture médicale : Homme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]

# A caption line wrapping as "sociodémographiques, EDSM-VII ..." must not end the
# header (the default header_end would match it): require no comma after the word.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?![\w,])"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
SPECS = [dataclasses.replace(s, header_end=_HDR) if s.header_end == _DEFAULT_HDR else s
         for s in SPECS]

_NO_TOTAL = {"8.1", "8.3"}     # 8.1 is by period, 8.3 prints no Total row


def _line(s: str) -> str:
    if re.match(r"^(†|IC\s*:|[A-Z]{2,5}\d?\s*=\s)", s):           # legends below a table
        return "Note : " + s
    s = re.sub(r"(?<!\S)†(?!\S)", "*", s)                        # Kidal: not shown
    s = re.sub(r"\(IC\s*:\s*(\d+)\s*[–-]\s*(\d+)\)", r"[\1, \2]", s)   # 8.1 CIs
    return s


def _men_total(pages):
    """3.9.2: 'Ensemble 15–49' is the Total; drop the 50-64 / 15-64 rows."""
    for pi, li in _table_pages(pages, TableSpec("3.9.2", "Couverture médicale : Homme", 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]64|Ensemble 15[-–]64)\b", s):
                continue
            out.append(re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s))
        pages[pi] = out


def _join_headings(lines: list[str]) -> list[str]:
    """A heading wrapped over lines whose leading part is itself a known heading
    ("Niveau d’instruction" / "de la mère") would be taken as the short heading,
    leaving the rest as an unread line: join the parts (no numbers in any) when
    the joined text is a known heading and a shorter leading part also is."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    i = 0
    while i < len(lines):
        for n in (3, 2):
            part = lines[i:i + n]
            if (len(part) == n
                    and any(_norm_heading(" ".join(part[:k])) in hmap for k in range(1, n))
                    and not any(re.search(r"\s\d", p) for p in part)
                    and _norm_heading(" ".join(part)) in hmap):
                out.append(" ".join(part))
                i += n
                break
        else:
            out.append(lines[i])
            i += 1
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings([_line(s) for s in p if not s.startswith("À suivre")])
             for p in read_pdf_lines(local_path, lang="fr")]
    _men_total(pages)
    return pages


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
    return to_frame(parse_specs(read_pages(local_path), SPECS), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mali_dhs_2023": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mali", "mali_dhs_2023_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", MARRIED): 20.9,
    ("contraceptive_prevalence_any", MARRIED): 22.2,
    ("fp_demand_satisfied_modern", MARRIED): 44.2,
    ("skilled_birth_attendance", LB2): 65.5,
    ("stunting", U5): 25.1,
    ("wasting", U5): 5.4,
    ("underweight", U5): 15.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 29.0,
    ("facility_delivery", LB2): 80.7,
    ("anc_skilled_provider", W_LB2): 69.3,
    ("anc_4plus_visits", W_LB2): 51.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 73.4,
    ("vaccination_mcv1", "Children age 12-23 months"): 69.4,
    ("exclusive_breastfeeding", EBF): 40.4,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 73.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 52.7,
    ("itn_household_ownership", "Households"): 88.6,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 67.5,
    ("health_insurance_coverage", "Women age 15-49"): 6.0,
    ("health_insurance_coverage", "Men age 15-49"): 6.2,
}

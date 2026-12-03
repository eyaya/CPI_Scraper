"""Mali DHS 2018 final report (INSTAT, with CPS/SS-DS-PF and ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé au Mali 2018" (EDSM-VI) final
report, INSTAT's own file
(instat-mali.org/laravel-filemanager/files/shares/pub/eds6-18_pub.pdf; see
sources/mali_dhs_2018.yaml). Fieldwork 2018 -> period 2018, reference_period
"2018". French-language DHS-7 report: lines are read with lang="fr".

DHS-7 windows: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; postnatal checks for the most recent birth in the 2
years. The round has a maternal mortality chapter (Table 15.5).
NOT IN THIS ROUND: HIV prevalence (no HIV testing in EDSM-VI), ANC 8+ visits
(not tabulated).

Departures handled here (the shared engine is unchanged):
* Kidal is a region row like the others in this round. "ac" (aucun cas, no
  cases) is read as a suppressed cell.
* Residence is printed Bamako / Autres villes / Ensemble urbain / Rural:
  "Ensemble urbain" is a residence row, not the Total ("Ensemble").
* Some continuation pages carry no "Tableau X.Y (suite)" title (7.4): one is
  inserted when the table page says "À suivre" and the next page has no title.
* Table 9.2 (ANC visits) is printed by residence only, transposed: the "4+"
  row and "Effectif de femmes" are read directly.
* Table 11.3 (breastfeeding by age): exclusive breastfeeding kept for the
  0-1, 2-3, 4-5 month rows and the "0-5" row (emitted as the Total).
* Table 10.3 prints "Tous les vaccins appropriés pour le groupe d'âges"
  (national schedule) -> fully_vaccinated_national.
* Men's insurance prints "Ensemble 15-49" then "50-59" / "Ensemble 15-59":
  the first becomes "Ensemble", the 15-59 block is dropped.
* MMR (Table 15.5) is a key-figure list: "325 IC : (245 405)" read with a regex.
"""
from __future__ import annotations

import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Mali DHS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

HEADINGS = {
    "province": "region",
    "utilisation de cigarettes": "smoking_status",
    "combustible de cuisson": "cooking_fuel",
    "consommation de tabac/ cigarettes par la mère": "smoking_status",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "lieu de l'accouche- ment": "place_of_delivery",
    "nombre d'enfants vivants": "living_children",
    "nombre d'enfants déjà nés": "children_ever_born",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "intervalle intergénésique en mois": "birth_interval",
    "interview de la mère": "mother_interview_status",
    "age en mois": "age",
    "maternité": "maternity_status",
    "grosseur à la naissance": "size_at_birth",
    "statut tabagique de la mère": "smoking_status",
    "carnet de vaccination": "vaccination_card",
    "utilise un diu": "using_iud",
    "état nutritionnel de la mère": "mother_nutritional_status",
}
WRAPPED = {"en surpoids/ obèse (imc", "moyen ou plus gros que", "mère non interviewée mais", "pas de repas préparé dans le", "non vu/pas de", "fume cigarettes/", "établissement", "établissement de", "ensemble", "ne sait", "secondaire ou", "mère non interviewée", "non vu ou n'a plus",
           "n'a jamais eu de"}

LB5 = "Live births in the 5 years preceding the survey"
W_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
W_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
LBW_POP = "Live births in the 5 years preceding the survey with a reported birth weight"
MARRIED = "Currently married women age 15-49"
U5 = "Children under age 5 (de facto, measured)"
EBF = "Youngest children age 0-5 months living with their mother"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, SDM, LAM, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N women
    TableSpec("7.4", "Utilisation actuelle de la contraception selon certaines", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              sections={"FEMMES ACTUELLEMENT EN UNION": MARRIED,
                        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.11.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=MARRIED, sex="female", age_group="15-49"),
    # (label carries the calendar years) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\s+Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    # NN, PNN, 1q0, 4q1, 5q0 (sex and residence only)
    TableSpec("8.2", "Quotients de mortalité des enfants de moins de 5 ans sur une période de 5", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants de moins de 5 ans sur une période de 10", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 125-250 unweighted cases", header_end=r"^sociodémographiques \(NN\)"),
    # Doctor, Nurse/midwife, Matrone, TBA, CHW/relais, No ANC, Total, % trained provider, N women
    TableSpec("9.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=W_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=LB5),
    # Doctor, Nurse/midwife, Matrone, Trained TBA, TBA, CHW, Relatives, No one, Total,
    # % trained provider, % skin-to-skin, N births
    TableSpec("9.6", "Assistance au cours de l", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=W_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)], population=LBW_POP),
    # BCG, DTC1-3, Polio0-3, VPI, PCV1-3, Rota1-3, RR, MenA, YF, all basic, all age-appropriate,
    # none, N(12-23m) | all age-appropriate (24-35m), N(24-35m)
    TableSpec("10.3", "Vaccinations par caractéristique", 24,
              [Col(3, "vaccination_dtp3", 21), Col(15, "vaccination_mcv1", 21),
               Col(18, "fully_vaccinated_basic", 21), Col(19, "fully_vaccinated_national", 21)],
              population="Children age 12-23 months", age_group="12-23 months",
              header_end=r"^graphique\s"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, ORT+CF, Antibiotic, Antimotility,
    # IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.10", "Thérapie de Réhydratation", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=U5, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=EBF, age_group="0-5 months",
              header_end=r"^Âge en mois Non allaité", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^Caractéristique quelconque"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Social security, employer, community mutual, private, None, Any, N
    TableSpec("3.9.1", "Couverture médicale : Femmes", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # Social security, employer, community mutual, private, Other, None, Any, N
    TableSpec("3.9.2", "Couverture médicale : Hommes", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]

# A caption line wrapping as "sociodémographiques, EDSM-VI ..." must not end the
# header (the default header_end would match it): require no comma after the word.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?![\w,])"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
SPECS = [dataclasses.replace(s, header_end=_HDR) if s.header_end == _DEFAULT_HDR else s
         for s in SPECS]

_NO_TOTAL = {"8.1", "8.3"}     # 8.1 is by period, 8.3 prints no Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _line(s: str) -> str:
    if re.match(r"^(IC\s*:|[A-Z]{2,5}\d?\s*=\s)", s):              # legends below a table
        return "Note : " + s
    if re.match(r"^ac\s*=", s):                                   # "ac = Aucun cas" legend
        return "Note : " + s
    s = re.sub(r"(?<=\S )ac(?= |$)", "*", s)                       # ac = no cases
    if s == "en mois":                                            # 12.7: "Âge" printed in the header block
        return "Âge en mois"
    return s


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


def _add_suite(pages, specs):
    """Insert 'Tableau X—Suite' on an untitled continuation page: the table's
    page says 'À suivre' and the next page carries no 'Tableau' title."""
    for spec in specs:
        pi, li = _table_pages(pages, spec)[-1]
        if (any(s.startswith("À suivre") for s in pages[pi][li:]) and pi + 1 < len(pages)
                and not any(s.startswith("Tableau ") for s in pages[pi + 1])):
            pages[pi + 1].insert(0, f"Tableau {spec.table}—Suite")


def _men_total(pages):
    """3.9.2: 'Ensemble 15-49' is the Total; drop the 50-59 / 15-59 rows."""
    for pi, li in _table_pages(pages, TableSpec("3.9.2", "Couverture médicale : Hommes", 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59)\b", s):
                continue
            out.append(re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s))
        pages[pi] = out


def _edit_ebf(pages):
    """Table 11.3: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.3", "Type d", 1, []))[0]
    out, body = pages[pi][:li + 1], False
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.match(r"^\d+-\d+$", age) and len(s.split()) > 5:
            body = True
            if age == "0-5":
                out.append("Ensemble " + s.split(" ", 1)[1])
            elif age in _EBF_AGES:
                out.append(s)
            continue
        out.append(s)
    if not body:
        raise ValueError("Table 11.3: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings([_line(s) for s in p]) for p in read_pdf_lines(local_path, lang="fr")]
    _add_suite(pages, SPECS)
    pages = [[s for s in p if not s.startswith("À suivre")] for p in pages]
    _men_total(pages)
    _edit_ebf(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = [s for s in lines if s == "stade de la grossesse Bamako Autres villes urbain Rural Ensemble"]
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (hdr and len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Bamako", "residence", "Résidence"), ("Autres villes", "residence", "Résidence"),
            ("Ensemble urbain", "residence", "Résidence"), ("Rural", "residence", "Résidence"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", W_LB5, val, "9.2", "T9.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 15.5 key figures: 'Rapport de mortalité maternelle (RMM)2 325 IC : (245 405)'."""
    pi, li = _table_pages(pages, TableSpec("15.5", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+IC\s*:\s*\((\d+)\s+(\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "15.5", "T15.5:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 15.5: MMR line not found")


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
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mali_dhs_2018": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mali", "mali_dhs_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", MARRIED): 16.4,
    ("contraceptive_prevalence_any", MARRIED): 17.2,
    ("fp_demand_satisfied_modern", MARRIED): 39.9,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 33.0,
    ("anc_skilled_provider", W_LB5): 79.5,
    ("anc_4plus_visits", W_LB5): 43.3,
    ("facility_delivery", LB5): 66.8,
    ("skilled_birth_attendance", LB5): 67.3,
    ("postnatal_check_mother_2days", W_LB2): 56.1,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 54.3,
    ("low_birth_weight", LBW_POP): 14.9,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 70.9,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 21.4,
    ("exclusive_breastfeeding", EBF): 40.4,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 81.9,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 63.4,
    ("itn_household_ownership", "Households"): 89.8,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 79.1,
    ("health_insurance_coverage", "Women age 15-49"): 5.3,
    ("health_insurance_coverage", "Men age 15-49"): 6.0,
    ("maternal_mortality_ratio", MMR_POP): 325.0,
}

"""Senegal DHS 2023 final report (ANSD, with MSAS and ICF) -> tidy health rows.

Official name: "Sénégal : Enquête Démographique et de Santé Continue (EDS-Continue)
2023" (EDS-C 2023, the eighth year of the continuous EDS), DHS-8 questionnaire,
French-language tables report ("Tableaux", Juillet 2024). Fieldwork 2023 -> period
2023, reference_period "2023".

Source: ANSD's own file on ansd.sn
(sites/default/files/2024-07/Rapport-tableaux-EDS-C_2023_1.pdf, 484 pages, byte-for-byte
the same size as the DHS Program's FR390); see sources/senegal.yaml. ANSD also posted a
narrative "Rapport final" (2025-10/EDSC 2023_Rapport final_30_Octobre_2025_OK.pdf), but
several tables needed here (9.2, 10.4, 10.11) are set as rotated text in it, so the
tables report is used: same tables, same numbers.

Breakdowns as printed: Résidence (Urbain/Rural), Région (14 regions -> `region`),
Niveau d'instruction, Quintile de bien-être économique, age, birth order, ...

DHS-8 windows: ANC, delivery, PNC for births in the 2 years preceding the survey, with
NAISSANCES VIVANTES / MORT-NÉS / NAISSANCES VIVANTES ET MORT-NÉS blocks (each its own
population, as for Ghana 2022).

NOT IN THIS ROUND: low birth weight (Table 10.1 prints only the share of births with a
reported weight, not the share < 2.5 kg); anaemia (no haemoglobin testing in EDS-C
2023); HIV prevalence (no HIV testing). Household-population insurance not taken (only
women/men tables 3.10.1/3.10.2).

Module-level workarounds (the shared engine is unchanged):
* Confidence intervals print as "23 IC : (19, 27)" (Table 8.1): rewritten to the
  engine's "23 [19, 27]" form.
* "MORT-NéS" (lower-case é in one heading) is upper-cased so it reads as a section.
* "Ensemble 15–49" (men's 3.10.2) is the Total; "50–59" / "Ensemble 15–59" are dropped.
* Table 11.5 (breastfeeding type) is by age only: 0-1, 2-3, 4-5 months kept as age rows,
  the 0-5 row as the national figure.
* MMR (Table 14.4) is a 4-line key-figure list: read with a regex.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Senegal DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023"

HEADINGS = {
    "quintile de bien- être économique": "wealth_quintile",
    "âge de la mère à la naissance": "mother_age",
    "rang de naissance": "birth_order",
    "nombre d'enfants vivants": "living_children",
    "niveau d'instruction de la mère": "education",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "statut tabagique de la mère": "smoking_status",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "grosseur à la naissance": "size_at_birth",
    "statut d'interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "statut de l'interview de la mère": "mother_interview_status",
    "maternité": "maternity_status",
    "existence de mii dans le ménage": "itn_in_household",
    "possession de carnet de vaccination": "vaccination_card",
    "carnet de vaccination": "vaccination_card",
    "chef du ménage": "household_head_sex",
    "combustible et équipement pour cuisiner": "cooking_fuel",
    "interview de la mère": "mother_interview_status",
    "âge de la mère": "mother_age",
}
WRAPPED = {"moyen/secondaire ou", "moyen/secondaire", "marié ou vivant", "première",
           "fume des cigarettes/", "établissement de", "secteur médical",
           "non vu ou n'a plus", "n'a jamais eu de", "combustible et", "pas de repas préparé dans",
           "moyen ou plus gros", "mère non"}

_CMW = "Currently married women age 15-49"
_BIRTHS_2Y = {
    "NAISSANCES VIVANTES": "Live births in the 2 years preceding the survey",
    "MORT-NÉS": "Stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Live births and stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉ": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "NAISSANCES VIVANTES": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "MORT-NÉS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉ": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
# Default header end, but not the caption's last line ("sociodémographiques, EDS-C
# Sénégal 2023"), which also starts with "sociodémographiques".
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*EDS)"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Mutuelle/communautaire, employeur, sécurité sociale, privée commerciale, Autre, Aucune,
    # Une assurance médicale, Effectif
    TableSpec("3.10.1", "Couverture médicale : Femme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.10.2", "Couverture médicale : Homme", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Une méthode, moderne, F.stér, DIU, Inj, Impl, Pilule, Condom m, MJF, MAMA, Une trad,
    # Rythme, Retrait, Autre, N'utilise pas, Total, Effectif (17). First block (no section
    # line) = femmes en union; then FEMMES NON EN UNION SEXUELLEMENT ACTIVES.
    TableSpec("7.4.2", "Utilisation actuelle de la contraception selon certaines", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW,
              sections={"FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande (x3), Effectif,
    # % satisfaite, % satisfaite par méthodes modernes
    TableSpec("7.14.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_CMW, sex="female", age_group="15-49"),
    # (années avant l'enquête, période) NN [IC], PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^avant l",
              ci=True,
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    # Médecin, Sage-femme, Infirmière/ICP, Matrone, Acc. trad., Pas de SPN, Total,
    # % prestataire qualifié, Effectif
    TableSpec("9.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visites: Aucune, 1, 2-3, 4-7, 8+, NSP, Ensemble, 4+ | mois à la 1re visite: Pas de SPN,
    # <4, 4-6, 7+, NSP, Ensemble | Effectif | médiane | Effectif (17)
    TableSpec("9.2", "Nombre de visites prénatales", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Privé, Privé (ONG), Maison, Autre, Total, % établissement, Effectif
    TableSpec("9.7", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Médecin, SF, Inf/ICP, Matrone, Acc. trad., Autre, Personne, Total, % qualifié,
    # Effectif | % peau-à-peau, Effectif
    TableSpec("9.9", "Assistance au cours de l", 12,
              [Col(8, "skilled_birth_attendance", 9)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, Effectif
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, Effectif
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, HepB0, DTP 1-3, VPO 0-3, VPI, Pneumo 1-3, Rota 1-2, RR1, Fièvre jaune,
    # complet (base), complet (national), aucun, Effectif | RR2, national 24-35, Effectif (24)
    TableSpec("10.4", "Vaccinations selon certaines", 24,
              [Col(4, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, Effectif | % conseils/traitement, % même jour, Effectif
    TableSpec("10.6", "Enfants avec des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, Zinc, SRO+zinc, SRO+alim, SRO+zinc+alim, SRO ou liquides, SMR, TRO, alim+TRO,
    # Antibiotiques, anti-motilité, remède maison, NSP, aucun, Effectif (15)
    TableSpec("10.11", "Thérapie de réhydratation par voie orale", 15,
              [Col(0, "diarrhoea_ors", 14), Col(1, "diarrhoea_zinc", 14),
               Col(2, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moy, N | P/T: <-3, <-2, >+2, moy, N | P/A: <-3, <-2, moy, N (13)
    TableSpec("11.1", "État nutritionnel des enfants", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population=_ANTH, age_group="0-59 months"),
    # Exclusif, +eau, +liquides, +lait, +aliments, Non allaité, NSP, Total, Effectif (9)
    TableSpec("11.5", "Type d'allaitement selon l", 9,
              [Col(0, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^Âge en mois\b",
              default_breakdown=("age", "Âge en mois")),
    # % une moustiquaire, % MII, moy., moy. MII, Effectif, % 1/2 pers., % MII 1/2 pers., Effectif
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % moustiquaire, % MII, Effectif | % MII (ménages avec MII), Effectif
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_CI_RE = re.compile(r"(\d+(?:\.\d+)?) IC : \((\d+(?:\.\d+)?), (\d+(?:\.\d+)?)\)")
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+\(IC : (\d+)[–-](\d+)\)$")
_EBF_AGES = {"0–1", "2–3", "4–5"}
# A footnote line: "1 Y compris ...", "2 Non compris ..." (the engine's own footnote
# test wants "1 Xx..."). Never a data row: those end in numbers.
_FOOTNOTE_RE = re.compile(r"^\d{1,2},?\d? [A-ZÀ-Ý]")
_AC_RE = re.compile(r"(?<= )ac(?= ac| [\d(*]| ?$)")
_ROW_END = re.compile(r"(?:\s\(?[\d.*]+\)?){3}$")


def _prepare(pages):
    """Normalise CI notation and a mis-cased section; read the MMR line."""
    extra, out = [], []
    for lines in pages:
        new = []
        for l in lines:
            l = _CI_RE.sub(r"\1 [\2, \3]", l)
            l = l.replace("MORT-NéS", "MORT-NÉS")
            l = _AC_RE.sub("*", l)         # "ac" = aucun cas: no figure, like "*"
            if re.match(r"^IC\s?: [Ii]nterval|^[A-Za-z]{2,6}\s?= [^\W\d_]", l):
                l = "Note : " + l          # legend ("IC = ...", "ONG = ...") ends the table
            if _FOOTNOTE_RE.match(l) and not _ROW_END.search(l):
                l = "Note : " + l          # footnote "1 Y compris ..." ends the table
            if re.match(r"^[ÀA] suivre", l):
                continue                   # continued-table marker
            if m := _MMR_RE.match(l):
                extra.append({
                    "topic": "maternal_mortality_ratio", "population": MMR_POP, "sex": "female",
                    "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
                    "breakdown_value": "Total", "geography": "Total country",
                    "value": float(m.group(1)), "unit": "per_100000_live_births",
                    "ci_low": float(m.group(2)), "ci_high": float(m.group(3)), "base_n": None,
                    "flag": "", "table_ref": "Table 14.4", "series_code": "T14.4:mmr"})
            if new and re.fullmatch(r"de la mère\d?", l) and re.fullmatch(r"Niveau d.instruction", new[-1]):
                new[-1] += " " + l         # "Niveau d'instruction" / "de la mère" is one heading
                continue
            new.append(l)
        out.append(new)
    if len(extra) != 1:
        raise ValueError(f"MMR line (Table 14.4) read {len(extra)} times")
    return out, extra


def _fix(r: dict) -> dict | None:
    v = r["breakdown_value"].replace("–", "-")
    if r["table_ref"] == "Table 3.10.2" and v in ("50-59", "Ensemble 15-59"):
        return None
    if v == "Ensemble 15-49":
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", age_group="15-49")
    if r["table_ref"] == "Table 11.5":
        if r["breakdown_value"] == "0–5":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif r["breakdown_value"] not in _EBF_AGES:
            return None
    return r


def parse_records(local_path: str) -> list[dict]:
    pages, extra = _prepare(read_pdf_lines(local_path, lang="fr"))
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + extra


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2023": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2023_tableaux.pdf")
CHECKS = {
    ("stunting", _ANTH): 17.5,
    ("wasting", _ANTH): 10.2,
    ("underweight", _ANTH): 16.2,
    ("exclusive_breastfeeding", _EBF): 34.4,
    ("contraceptive_prevalence_modern", _CMW): 25.6,
    ("fp_demand_satisfied_modern", _CMW): 56.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 82.6,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 93.5,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 92.3,
    ("itn_household_ownership", "Households"): 60.6,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 23.0,
    ("maternal_mortality_ratio", MMR_POP): 153.0,
}

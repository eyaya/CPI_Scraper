"""Côte d'Ivoire DHS 2021 final report (INS / ANStat, with ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé de Côte d'Ivoire 2021"
(EDS-CI 2021), DHS-8, in French. Fieldwork 8 September - 30 December 2021, so
period = 2021, reference_period = "2021" (the biomarker tables are captioned
"2021–22").

Source: the copy hosted by the national statistics office. The Institut
National de la Statistique (INS) was dissolved and replaced by the Agence
Nationale de la Statistique (ANStat), whose site serves the report at
www.anstat.ci/assets/projet/EDS2021.pdf (ins.ci itself never published the
2021 report and now shows a hosting default page). The file is read through
its Wayback `id_` capture (the live site sits behind a Cloudflare browser
challenge); it is the same 766-page report as the DHS Program's FR385.
See sources/cote_divoire.yaml.

Geography: 14 districts (2 autonomous districts Abidjan and Yamoussoukro + 12
others) printed under "Région" -> breakdown `region`, labels as printed (the
report spells some inconsistently: "Bas-Sassandra" / "Bas Sassandra",
"Gôh-Djiboua" / "Goh-Djiboua", "Sassandra-Marahoué" / "Sassandra-Marahoue").

Text extraction (module-level workarounds, the shared engine is unchanged):
* Many table pages have damaged content streams: PyMuPDF keeps the figures
  but loses the row labels and titles (while still finding > 40 words, so the
  engine's own pdfplumber fallback does not trigger). An unrotated page with
  3 or more number-only lines is re-read with pdfplumber when pdfplumber finds
  more words.
* 14 landscape pages (/Rotate 270) lose their labels the same way; pdfplumber
  returns their characters reversed, so its characters are rotated into
  reading order here and grouped into words and lines (French number
  normalisation applied as in read_pdf_lines).
* "À suivre…" lines are dropped; footnotes starting with a one-letter word
  ("2 Y compris ...") are marked as notes so they end the table.
* Table 3.9.2 (men's insurance) ends "Ensemble 15–49", "50–59",
  "Ensemble 15–59": the first is the national row, the others are dropped.
* Table 11.5 (breastfeeding of children 0-5 months) prints only age bands; its
  "0–5" row is the national figure (as Rwanda 2014).
* MMR (Table 15.5) is read from its line "Rapport de mortalité maternelle
  (RMM)2 385 (276–493)".

NOT IN THIS ROUND: HIV prevalence (the EDS 2021 did not test for HIV); low
birth weight (Table 10.1 prints size at birth and the share with a reported
weight, no "% < 2.5 kg" column).
"""
from __future__ import annotations

import re

from .dhs_report import _FR_DECIMAL, _NUM, Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Côte d'Ivoire DHS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

HEADINGS = {
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "combustible et équipement pour cuisiner": "cooking_fuel",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "âge de la mère": "mother_age",
    "nombre d'enfants déjà nés": "children_ever_born",
    "maternité": "maternity_status",
    "utilise un diu": "using_iud",
    "sexe de l'enfant": "sex",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "quintiles de bien- être économique": "wealth_quintile",
}
WRAPPED = {"ne sait pas/", "établissement de", "secteur médical",
           "fume des cigarettes/", "combustible et équipement", "pas de repas préparé dans le",
           "mère non interviewée", "moyen ou plus gros que la"}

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
_CPR = {
    "FEMMES ACTUELLEMENT EN UNION": "Currently married women age 15-49",
    "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49",
}
_CMW = "Currently married women age 15-49"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_C1223 = "Children age 12-23 months"
_MMR_POP = "Live births in the 7 years preceding the survey"

_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Sécurité sociale, Employeur, Mutuelle/communautaire, Privée, Autre, Aucune,
    # Une assurance médicale, Effectif
    TableSpec("3.9.1", "Couverture médicale : Femme", 8,
              [Col(6, "health_insurance_coverage", 7)], population="Women age 15-49", **_W),
    # Sécurité sociale, Employeur, Mutuelle/communautaire, Privée, Aucune, Une assurance, Effectif
    TableSpec("3.9.2", "Couverture médicale : Homme", 7,
              [Col(5, "health_insurance_coverage", 6)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    # Une méthode, Moderne, Stér. fém., Stér. masc., DIU, Injectables, Implants, Pilule,
    # Condom masc., Condom fém., Contraception d'urgence, MJF, MAMA, Autre, Traditionnelle,
    # Rythme, Retrait, Autre, N'utilise pas, Total, Effectif
    TableSpec("7.4.2", "Utilisation actuelle de la contraception selon certaines", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)], sections=_CPR, **_W),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande totale (x3), Effectif,
    # % demande satisfaite, % satisfaite par méthodes modernes
    TableSpec("7.14.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_W),
    # Nombre d'années avant l'enquête | NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^l.enqu[êe]te\s+\(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d’années avant l’enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted person-years"),
    # Médecin, Infirmière/sage-femme, Aide-soignante, Agent comm./de terrain, Accoucheuse trad.,
    # Pas de soins, Total, % prestataire qualifié, Effectif de femmes
    TableSpec("9.1", "Soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, **_W),
    # Visites: Aucune, 1, 2–3, 4–7, 8+, NSP, Total, 4+ | mois à la 1re: Pas de soins, <4, 4–6, 7+,
    # Total | Effectif, médiane, Effectif ayant reçu des soins
    TableSpec("9.2", "Nombre de visites prénatales", 16,
              [Col(7, "anc_4plus_visits", 13), Col(4, "anc_8plus_visits", 13)],
              sections=_WOMEN_RECENT, **_W),
    # Public, Privé médical (non-ONG), Privé (ONG), Maison, Autre, Total, % établissement, Effectif
    TableSpec("9.7", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Médecin, Infirmière/SF, SF auxiliaire/aide-soignante, Accoucheuse trad., Agent comm.,
    # Famille/connaissance, Autre, Personne, Total, % qualifié, Effectif | % peau-à-peau, Effectif
    TableSpec("9.9", "Assistance au cours de l", 13,
              [Col(9, "skilled_birth_attendance", 10)], sections=_BIRTHS_2Y),
    # <4h, 4–23h, 1–2j, 3–6j, 7–41j, NSP, Pas d'examen, Total, % dans les 2 jours, Effectif
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_W),
    # <1h, 1–3h, 4–23h, 1–2j, 3–6j, NSP, Pas d'examen, Total, % dans les 2 jours, Effectif
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # BCG, DTC-HepB-Hib 1-3, VPO 0-3, VPI, Pneumo 1-3, Rota 1-2, Rougeole, Complètement
    # (base), Complètement (calendrier national), Aucun, Effectif
    TableSpec("10.4", "Vaccinations selon certaines", 19,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_C1223, age_group="12-23 months"),
    # % IRA, Effectif | % conseils recherchés, % même jour/lendemain, Effectif avec IRA
    TableSpec("10.6", "Enfants avec des symptômes d", 5, [Col(2, "ari_care_sought", 4)],
              population=_ARI, age_group="0-59 months"),
    # SRO, Zinc, SRO+zinc, SRO+alim., SRO+zinc+alim., SRO ou liquides, SMR, TRO, alim.+TRO,
    # Antibiotiques, Antimotilité, IV, Remède maison, NSP, Aucun traitement, Effectif
    TableSpec("10.11", "Thérapie de réhydratation par voie orale", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)], population=_DIA, age_group="0-59 months"),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, >+2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    # Allaité seulement, +eau, +non lactés, +lait, +aliments, Non allaité, NSP, Total, Effectif
    TableSpec("11.5", "Type d", 9, [Col(0, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois\s+ent\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, Effectif
    TableSpec("11.12", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.17", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, **_W),
    # % ≥1 moustiquaire, % ≥1 MII | moyenne x2 | Effectif | % 1 pour 2 x2 | Effectif
    TableSpec("12.1", "Possession de moustiquaires", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^Caract[ée]ristique\s+quelconque"),
    # % quelconque, % MII, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
]

# The default header end also matches a caption line "sociodémographiques, EDS
# Côte d'Ivoire 2021": require a column header (not a comma) after the word.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\s+\S"
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_FOOTNOTE_FR = re.compile(r"^\d{1,2}\s+[A-ZÀ-Ý]\s")
_NO_TOTAL = {"8.1", "8.3"}


def _numeric_only(line: str) -> bool:
    t = line.split()
    return len(t) >= 3 and all(_NUM.match(x) for x in t)


def _lines(words) -> list[str]:
    return [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(words, merge_thousands=True)]


def _raw_pages(local_path: str) -> list[list[str]]:
    """Engine lines, with damaged and rotated pages re-read (see docstring)."""
    import pdfplumber
    import pdfplumber.utils as pu
    import pymupdf
    pages = read_pdf_lines(local_path, lang="fr")
    with pymupdf.open(local_path) as doc:
        rots = [p.rotation for p in doc]
    with pdfplumber.open(local_path) as pdf:
        for i, rot in enumerate(rots):
            if rot == 270:
                # characters run bottom-to-top: rotate each box into reading order
                p = pdf.pages[i]
                h = float(p.height)
                cs = []
                for c in p.chars:
                    if c.get("upright"):
                        continue        # the horizontal running header
                    c = dict(c)
                    c["x0"], c["x1"], c["top"], c["bottom"] = h - c["bottom"], h - c["top"], c["x0"], c["x1"]
                    c["doctop"], c["upright"] = c["top"], True
                    cs.append(c)
                ws = pu.extract_words(cs)
                pages[i] = _lines([(w["x0"], w["top"], w["x1"], w["bottom"], w["text"]) for w in ws])
            elif rot:
                raise ValueError(f"page {i + 1}: unexpected /Rotate {rot}")
            elif sum(_numeric_only(l) for l in pages[i]) >= 3:
                ws = pdf.pages[i].extract_words()
                if len(ws) > sum(len(l.split()) for l in pages[i]):
                    pages[i] = _lines([(w["x0"], w["top"], w["x1"], w["bottom"], w["text"]) for w in ws])
    return pages


# a group heading printed over two lines whose first line is itself a heading
# ("Niveau d'instruction" / "de la mère"): joined so the engine sees one heading
_HEADING_TAIL = re.compile(r"^(de la |la )?mère\d*$")


def read_pages(local_path: str) -> list[list[str]]:
    return _clean(_raw_pages(local_path))


def _clean(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Tableau "):
                m = re.match(r"^Tableau ([A-]*[\d.]*\d)", s)
                tid = m.group(1) if m else None
            if re.match(r"^À\s+suivre", s, re.I):
                continue
            if _FOOTNOTE_FR.match(s) and len(re.findall(r"(?<!\S)[\d.]+(?!\S)", s)) < 3:
                s = "Note : " + s
            if tid == "3.9.2":
                if s.startswith("Ensemble 15–49 "):
                    s = "Ensemble " + s[len("Ensemble 15–49 "):]
                elif s.startswith(("50–59 ", "Ensemble 15–59 ")):
                    continue
            if tid == "11.5" and s.startswith("0–5 "):
                s = "Ensemble " + s[len("0–5 "):]
            if tid == "10.4" and s.startswith("Ensemble "):
                # the national number of children is misprinted "1,819" (read as 1.819)
                s = re.sub(r" (\d)\.(\d{3})$", r" \1\2", s)
            if new and _HEADING_TAIL.match(s) and new[-1].startswith("Niveau d"):
                new[-1] = new[-1] + " " + s
                continue
            if new and re.fullmatch(r"[^\W\d_]+-", new[-1]):
                new[-1] = new[-1] + s     # "Sassandra-" / "Marahoue ..." -> "Sassandra-Marahoue ..."
                continue
            new.append(s)
        out.append(new)
    return out


def _mmr(pages) -> list[dict]:
    hits = [p for p in pages if sum("...." in l for l in p) < 3
            and any(l.startswith("Tableau 15.5 Rapport de mortalité maternelle") for l in p)]
    if not hits:
        raise ValueError("Table 15.5 not found")
    for s in hits[-1]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d? (\d+) \((\d+)[–-](\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [{
                "topic": "maternal_mortality_ratio", "population": _MMR_POP,
                "sex": "female", "age_group": "15-49", "breakdown": "total",
                "breakdown_label": "Total", "breakdown_value": "Total",
                "geography": "Total country", "value": v, "unit": "per_100000_live_births",
                "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
                "table_ref": "Table 15.5", "series_code": "T15.5:mmr",
            }]
    raise ValueError("Table 15.5: RMM line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, with a guard: every population a background table
    emits must reach its Ensemble (Total) row, so a table cut short raises."""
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


PARSERS = {"cote_divoire_dhs_2021": parse}
SOURCE_FILE = ("Cote_dIvoire", "cote_divoire_dhs_2021_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 23.4,
    ("wasting", _ANTH): 8.4,
    ("underweight", _ANTH): 14.0,
    ("contraceptive_prevalence_modern", _CMW): 17.9,
    ("contraceptive_prevalence_any", _CMW): 21.0,
    ("fp_demand_satisfied_modern", _CMW): 41.4,
    ("anc_skilled_provider", _WOMEN_RECENT["NAISSANCES VIVANTES"]): 95.4,
    ("anc_4plus_visits", _WOMEN_RECENT["NAISSANCES VIVANTES"]): 56.3,
    ("facility_delivery", _BIRTHS_2Y["NAISSANCES VIVANTES"]): 80.9,
    ("postnatal_check_mother_2days", _WOMEN_RECENT["NAISSANCES VIVANTES"]): 73.6,
    ("postnatal_check_newborn_2days", _NB_2Y): 72.2,
    ("diarrhoea_ors", _DIA): 17.3,
    ("ari_care_sought", _ARI): 66.9,
    ("anaemia_children", _ANC): 68.4,
    ("itn_household_ownership", "Households"): 72.1,
    ("itn_use_children", _ITNC): 58.5,
    ("health_insurance_coverage", "Women age 15-49"): 7.0,
    ("health_insurance_coverage", "Men age 15-49"): 10.4,
    ("maternal_mortality_ratio", _MMR_POP): 385.0,
}

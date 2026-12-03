"""Niger ENAFEME 2021 final report (INS) -> tidy health rows.

Source: "Enquête Nationale sur la Fécondité et la Mortalité des Enfants de
Moins de Cinq Ans (ENAFEME) 2021", Institut National de la Statistique (INS),
Niamey, with Utica International (technical support under a service contract
with the INS), March 2022. Carried out April - August 2021 by the INS in
collaboration with the technical services of the Ministère de la Santé
Publique, de la Population et des Affaires Sociales; financed by the
Government of Niger and the World Bank (PDQPD project). INS's own copy,
served live at stat-niger.org/wp-content/uploads/rapport_enquete/
Rapport_ENAFEME_2021.pdf (8.7 MB, 405 pp, text layer). French. Fieldwork
April - August 2021 -> period 2021, reference_period "2021". See
sources/niger_enafeme_2021.yaml.

A DHS-style national survey produced by the statistics office without ICF
(like Cabo Verde IDSR, Eritrea EPHS and Somalia SHDS), so survey_type stays
"dhs", the engine default. Its tables follow the DHS-7 layout, read with the
shared French engine; the module only cleans the page text.

Geography: 8 regions (Niamey both a region and a residence category, printed
in both blocks as published). Residence = Niamey / Autres villes / Ensemble
urbain / Rural.

NOT IN THIS ROUND: anthropometry (stunting, wasting, overweight,
underweight -- the survey asked mothers about nutrition but took no
measurements), anaemia, HIV and maternal mortality (not measured), ANC 8+
(only "4+" printed), the national-schedule vaccination indicator (the 9.3
caption mentions it but no column is printed), health insurance (not
tabulated), and children's ITN use is kept but households' "one ITN per two
persons" is not a collected topic. Table 11.3's "Taille à la naissance" rows
are 5-year rates inside a 10-year table and are not emitted.

Report-specific handling (shared engine unchanged), in read_pages():
* rotated landscape tables (8.6, 9.3, 9.10) leave chapter-tab words
  ("Santé", "de", "la", "mère", "l'enfant", "•") and page numbers on their own
  lines; label-less lines of 1-2 such words are dropped.
* in Table 8.6 the urban total is printed "Ensemble" (not "Ensemble urbain")
  directly below "Autres villes": restored, so it is not read as the Total.
* a chapter tab printed before a title ("Planification Tableau 7.4 ...").
* Table 8.2 is transposed by residence: the "4+" row and "Effectif de femmes"
  are read directly (as Niger DHS 2012).
* Table 10.2 is by age only: exclusive breastfeeding is kept for the 0-1,
  2-3, 4-5 month rows and the "0-5" row (emitted as the Total).
* Table 11.1 (5-year periods, no Total): NMR for 0-4, 5-9, 10-14 years.
"""
from __future__ import annotations

import re

from .dhs_report import (HEADINGS as _SHARED_HEADINGS, Col, TableSpec, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Niger ENAFEME 2021"
REFERENCE_PERIOD = "2021"
PERIOD = "2021"

HEADINGS = {
    "âge à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "rang de naissance": "birth_order",
    "nombre d'enfants vivants": "living_children",
    "visites prénatales": "anc_visits",
    "lieu d'accouchement": "place_of_delivery",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "sexe de l'enfant": "sex",
    "intervalle avec la naissance précédente": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "age en mois": "age",
    "âge en mois": "age",
    "groupe d'âges": "age",
    "source d'eau de boisson": "drinking_water_source",
    "type de toilettes": "toilet_type",
    "combustible pour cuisiner": "cooking_fuel",
}
# label text printed on the line above the rest of its row
WRAPPED = {"âge de la mère à la", "moyen/secondaire ou"}
# end of a row label printed on the line BELOW its numbers
_LABEL_TAILS = {"ou plus", "plus", "ménage"}

_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_MARRIED = "Currently married women age 15-49"
_EBF = "Youngest children age 0-5 months living with their mother"
_NMR5 = "Births in the 5-year period indicated"
_NMR5_BG = "Births in the 5 years preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, MJF, MAMA, Any trad,
    # Withdrawal, Other, Not using, Total, N women
    TableSpec("7.4", "Utilisation actuelle de la contraception selon certaines", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              population=_MARRIED, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N women, % satisfied,
    # % satisfied by modern methods
    TableSpec("7.9.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_MARRIED, sex="female", age_group="15-49"),
    # Doctor, Midwife, Nurse, CHW, TBA, Other, No ANC, Total, % trained, N women
    TableSpec("8.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("8.5", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Midwife, Nurse/aux. midwife, Matrone, TBA, CHW, Other, No one, DK, Total,
    # % trained, N births
    TableSpec("8.6", "Assistance au cours de l", 12,
              [Col(10, "skilled_birth_attendance", 11)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("8.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("8.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % weight reported, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("9.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, HepB0, Penta 1-3, Polio 0-3, Pneumo 1-3, Rota 1-2, RR1, All basic, None, N
    # (12-23 months) | RR2, N (24-35 months)
    TableSpec("9.3", "Vaccinations par caractéristique sociodémographique", 20,
              [Col(4, "vaccination_dtp3", 17), Col(14, "vaccination_mcv1", 17),
               Col(15, "fully_vaccinated_basic", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or more fluids, ORT, cont. feeding+ORT,
    # Antibiotics, Antimotility, IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("9.10", "Thérapie de Réhydratation par voie orale", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Not bf, Excl., +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows; "0-5" -> Total)
    TableSpec("10.2", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months",
              header_end=r"^mois allaité allaité",
              default_breakdown=("age", "Âge en mois")),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year, by sex and residence, with Total)
    TableSpec("11.2", "Quotients de mortalité des enfants sur une période de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_NMR5_BG),
    # NN, PNN, 1q0, 4q1, 5q0 (10-year, no Total)
    TableSpec("11.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_NMR10,
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Any net, ITN: % >=1 | mean any, ITN | N hh | 1 per 2: any, ITN | N hh
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^démographique moustiquaire"),
    # % any net, % ITN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 6,
              [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_NO_TOTAL = {"11.3"}
_EBF_AGES = {"0-1", "2-3", "4-5"}
# chapter-tab words printed on their own line on rotated pages
_TAB_WORDS = {"santé", "de", "la", "mère", "l'enfant", "l’enfant", "•", "planification",
              "familiale", "paludisme", "allaitement", "et", "état", "nutritionnel"}


def _is_cell(tok: str) -> bool:
    return bool(re.fullmatch(r"\(?-?\d+(?:\.\d+)?\)?|\*|na", tok))


def _clean_page(lines: list[str]) -> list[str]:
    known = {_norm_heading(h) for h in (*_SHARED_HEADINGS, *HEADINGS)}
    out: list[str] = []
    for s in lines:
        s = s.strip()
        if not s:
            continue
        # a group heading wrapped over two lines ("Niveau d'instruction de la" /
        # "mère"): joined when the two make a known heading
        if out and not re.search(r"\d", out[-1]) and not re.search(r"\d", s)                 and _norm_heading(out[-1] + " " + s) in known:
            out[-1] = out[-1] + " " + s
            continue
        # a row label's tail printed below its numbers ("Moyen/Secondaire 9.6 ..." / "ou plus")
        if s in _LABEL_TAILS and out and _is_cell(out[-1].split()[-1]):
            toks = out[-1].split()
            k = next(i for i, t in enumerate(toks) if _is_cell(t))
            out[-1] = " ".join(toks[:k] + [s] + toks[k:])
            continue
        # a line made only of chapter-tab words or a bare page number
        words = s.split()
        if len(words) <= 2 and all(w.lower() in _TAB_WORDS or re.fullmatch(r"\d{1,3}", w)
                                   for w in words):
            continue
        # chapter tab printed before a title ("Planification Tableau 7.4 ...")
        s = re.sub(r"^(?:\S{1,14}\s+){1,2}(?=Tableau\s+\d+\.\d+(?:\.\d+)?\s+[A-ZÀ-Ý])", "", s)
        # 8.6: the urban total printed "Ensemble" just below "Autres villes"
        if out and out[-1].startswith("Autres villes ") and re.match(r"^Ensemble \(?\d", s):
            s = "Ensemble urbain " + s[len("Ensemble "):]
        # an abbreviation key ("SRO = Sels de réhydratation ...") ends the table
        if re.match(r"^[A-Z]{2,5} = ", s):
            out.append("Note : " + s)
            continue
        # running page foot ("Santé de la mère • 137", "124 • Planification familiale")
        if re.match(r"^\d{1,3}\s*•\s*\D+$|^\D+•\s*\d{1,3}$", s):
            out.append("Note : " + s)
            continue
        out.append(s)
    return out


def _edit_ebf(pages):
    """Table 10.2: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("10.2", "Type d", 1, []))[0]
    out, seen = pages[pi][:li + 1], set()
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.fullmatch(r"\d+-\d+", age) and len(s.split()) == 12:
            if age == "0-5":
                out.append("Total " + s.split(" ", 1)[1])
                seen.add(age)
            elif age in _EBF_AGES and age not in seen:
                out.append(s)
                seen.add(age)
            continue
        out.append(s)
    if seen != _EBF_AGES | {"0-5"}:
        raise ValueError(f"Table 10.2: age rows found {sorted(seen)}")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_clean_page(p) for p in read_pdf_lines(local_path, lang="fr")]
    _edit_ebf(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = [s for s in lines if s.startswith("Nombre de visites prénatales et stade de la grossesse Niamey")]
    four = [s for s in lines if re.fullmatch(r"4\+( \d+\.\d){4}", s)]
    num = [s for s in lines if re.fullmatch(r"Effectif de femmes( \d+){4}", s)]
    if len(hdr) != 1 or len(four) != 1 or len(num) != 1:
        raise ValueError(f"Table 8.2: unexpected layout {hdr} / {four} / {num}")
    v = [float(x) for x in four[0].split()[1:]]
    n = [float(x) for x in num[0].split()[3:]]
    cols = [("Niamey", "residence", "Résidence"), ("Autres villes", "residence", "Résidence"),
            ("Rural", "residence", "Résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _nmr_periods(pages):
    """Table 11.1 (5-year periods, no Total): '0-4 43 29 72 55 123'."""
    pi, li = _table_pages(pages, TableSpec("11.1", "Quotients de mortalité des enfants de moins", 1, []))[0]
    out = []
    for s in pages[pi][li:]:
        m = re.fullmatch(r"(0-4|5-9|10-14)((?: \d+){5})", s)
        if m:
            out.append(_rec("neonatal_mortality_rate", _NMR5, float(m.group(2).split()[0]), "11.1",
                            "T11.1:c0", "years_preceding_survey",
                            "Nombre d'années ayant précédé l'enquête", m.group(1),
                            unit="per_1000_live_births"))
        if s.startswith(("Table 11.2", "Tableau 11.2")):
            break
    if [r["breakdown_value"] for r in out] != ["0-4", "5-9", "10-14"]:
        raise ValueError(f"Table 11.1: periods not found {[r['breakdown_value'] for r in out]}")
    return out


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
        if spec.table == "11.3":
            got = [r for r in got if r["breakdown"] != "size_at_birth"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _nmr_periods(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"niger_enafeme_2021": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Niger", "niger_enafeme_2021_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 11.1,
    ("contraceptive_prevalence_modern", _MARRIED): 10.0,
    ("fp_demand_satisfied_modern", _MARRIED): 41.2,
    ("anc_skilled_provider", _WOMEN_LB5): 84.0,
    ("anc_4plus_visits", _WOMEN_LB5): 37.3,
    ("facility_delivery", _LB5): 44.6,
    ("skilled_birth_attendance", _LB5): 43.7,
    ("postnatal_check_mother_2days", _WOMEN_LB2): 33.9,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 33.9,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 18.2,
    ("vaccination_dtp3", "Children age 12-23 months"): 63.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 52.8,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 32.8,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 60.4,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 41.2,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 29.3,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 20.7,
    ("exclusive_breastfeeding", _EBF): 14.0,
    ("neonatal_mortality_rate", _NMR5_BG): 43.0,
    ("itn_household_ownership", "Households"): 77.3,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 33.6,
}

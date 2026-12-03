"""Madagascar DHS 2003-04 final report (INSTAT, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé de Madagascar (EDSMD-III)
2003-2004", Institut National de la Statistique (INSTAT) with ORC Macro
(MEASURE DHS); rapport final, February 2005. French-language report, DHS-4
layout. Fieldwork November 2003 - March 2004 -> period 2003,
reference_period "2003/04".

Source: INSTAT's own file
(www.instat.mg/documents/upload/main/INSTAT_EDSMD-III_2003-2004_28-02-2005.pdf,
live on the INSTAT site; see sources/madagascar_dhs_2003.yaml).

Geography: the 6 provinces of the time ("Province") -> breakdown `region`.
Residence is printed as Capitale / Autres villes / Ensemble urbain / Rural.

Topics: CPR any / modern (5.5), ANC 4+ (8.2, transposed, by residence only),
postnatal check of the mother within 2 days for the most recent
NON-INSTITUTIONAL birth (8.8), births under 2.5 kg among ALL births (8.7:
the table prints the weight distribution including "not weighed", so the
figure's base is all live births), DTP3 / measles / all basic vaccinations
(8.11), care sought for ARI and/or fever (8.13), ORS (8.21), exclusive
breastfeeding (9.2, by age only), anaemia children / women (9.10, 9.11),
stunting / wasting / underweight (9.14: background rows are children under
3; the table also prints totals for children under 3 and under 5), NMR by
5-year period (10.1) and 10-year by background (10.2, 10.3; no national row
there), MMR 469 for the 5 years (0-4) preceding the survey (11.4).

NOT IN THIS ROUND'S REPORT (nothing is derived):
* ANC from a skilled provider, facility delivery, skilled birth attendance
  -- Tables 8.1, 8.5, 8.6 print the distribution by provider / place only
  (doctor, nurse/midwife, ... ; public, private, home), no summary column;
* demand satisfied by modern methods -- Table 7.4 prints total demand
  satisfied only;
* ITN ownership / children under ITN -- Table 8.14 covers mosquito nets of
  any kind (no insecticide-treated net indicator);
* HIV prevalence -- EDSMD-III tested for syphilis, not HIV;
* overweight, zinc, ORS+zinc, newborn PNC, health insurance, ANC 8+,
  national-schedule vaccination: not tabulated.

Workarounds kept in this module (shared engine unchanged):
* French report: read_pdf_lines(lang="fr"); the last header line starts
  "Caractéristique"; group headings wrapped over two lines are joined;
  footnote markers after headings dropped; "( )" / "*" legends and "1 ..."
  footnotes end a table.
* Table 8.2 is transposed: its "4 ou +" line and the counts printed above
  "Effectif de femmes" are read directly. Table 11.4's MMR line is read
  directly.
* Table 9.2 is by age only: EBF kept for <2, 2-3, 4-5 months; the "<6" row is
  the national figure (age 0-5 months); its "Ensemble" (all children under
  3) is dropped.
* Table 9.14: "Ensemble des enfants de moins de trois ans" is the Total for
  children under 3, "... de cinq ans" the Total for children under 5.
* Table 10.3's "Taille de la naissance" rows are 5-year rates (footnote 1) in
  a 10-year table: dropped.
* Tables 9.10 / 9.14 print "Enfants des mères enquêtées / non enquêtées" rows
  without a group heading: "Statut d'interview de la mère" is inserted.
* A "Graphique ..." caption straight after a table (Table 10.1) ends it.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Madagascar DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003/04"

HEADINGS = {
    "province": "region",
    "taille de la naissance": "size_at_birth",
    "statut de grossesse/ allaitement au sein": "maternity_status",
    "statut de grossesse/allaitement au sein": "maternity_status",
    "utilise diu": "using_iud",
    "niveau de bien-être": "wealth_quintile",
    "intervalle de naissance": "birth_interval",
    "intervalle de naissance en mois": "birth_interval",
    "intervalle de naissance précédent": "birth_interval",
    "statut de grossesse/allaitement": "maternity_status",
    "statut d'anémie de la mère": "mother_anaemia_status",
    "âge de la mère": "mother_age",
    "âge à la naissance": "mother_age",
    "âge des mères à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "âge de l'enfant en mois": "age",
    "âge des enfants en mois": "age",
    "âge en mois": "age",
    "age": "age",
    "nombre d'enfants vivants": "living_children",
    "enfants nés vivants": "children_ever_born",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "grosseur à la naissance": "size_at_birth",
    "sexe de l'enfant": "sex",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "quintile de bien-être": "wealth_quintile",
    "état de la femme": "maternity_status",
    "statut d'enquête de la mère": "mother_interview_status",
    "situation de la mère": "mother_interview_status",
    "interview de la mère": "mother_interview_status",
    "statut de la femme": "maternity_status",
    "lieu d'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "nombre de visites prénatales": "anc_visits",
}
WRAPPED = {"enfants des mères", "mère ne vivant pas", "enfants des mères non", "ensemble des enfants de moins", "secondaire ou", "mère non enquêtée mais",
           "mère non enquêtée, pas"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANAC = "Children age 6-59 months tested for anaemia"
_ANAW = "Women age 15-49 tested for anaemia"
_ANTH3 = "Children under age 3 (de facto, measured)"
_ANTH = "Children under age 5 (de facto, measured)"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 5-year period preceding the survey"
_W = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_HDR = r"^Caractéristique\b"

SPECS = [
    # Any, Modern, Pill, IUD, Injectables, Condom, F.ster, Implants, LAM, Any trad,
    # Periodic abstinence, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_W),
    # Caesarean | weight: not weighed, <2.5 kg, 2.5+, DK, Total | size: very small,
    # smaller, average+, DK, Total | N births
    TableSpec("8.7", "Caractéristiques de l", 12, [Col(2, "low_birth_weight", 11)],
              population=_LBW),
    # within 2 days, 3-6 days, 7-41 days, DK, no visit, Total, N (non-institutional)
    TableSpec("8.8", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_W),
    # BCG, DTC1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("8.11", "Vaccinations selon les caractéristiques", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % ARI, % fever, N children, % treated in a facility / by a health agent, N ARI or fever
    TableSpec("8.13", "Prévalence et traitement des Infections", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Facility, ORS, Home solution, ORS or home, More fluids, ORT or more fluids,
    # Pills/syrup, Injection, IV, Home remedy, None, N
    TableSpec("8.21", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based/juice, +other milk, +complementary, Total,
    # N youngest, % bottle, N all <3
    TableSpec("9.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              header_end=r"^mois pas au sein", default_breakdown=("age", "Âge en mois")),
    # Any, Mild, Moderate, Severe, N
    TableSpec("9.10", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_ANAC, age_group="6-59 months"),
    TableSpec("9.11", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)], population=_ANAW, **_W),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("9.14", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH3, age_group="0-35 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("10.1", "Mortalité des enfants de moins", 5, _NMR, population=_NMR5,
              header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("10.2", "Mortalité des enfants par caractéristiques", 5, _NMR, population=_NMR10),
    TableSpec("10.3", "Mortalité des enfants par caractéristiques", 5,
              _NMR, population=_NMR10),
]
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"<2", "2-3", "4-5"}


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new: list[str] = []
        for s in lines:
            t = s.strip()
            if not t:
                continue
            t = re.sub(r"(?<=\s)-(?=\s|$)", "na", t)          # "-" = no cases
            if re.match(r"^(\( ?\)|\*) ?(B|b)as|^[A-Z]{2,5} = |^na ?=|^Graphique \d", t):
                t = "Note: " + t
            # a footnote "1 Quotients pour ..." (the engine wants a lower-case 2nd letter)
            if re.match(r"^\d{1,2} [A-ZÀ-Ý]", t) and len(t) > 30 and not re.search(r"\d\)?$", t):
                t = "Note: " + t
            # running text straight after a table's last (Ensemble) row ends the table
            if (new and re.match(r"^(Ensemble|Total)\b.*\d$", new[-1]) and len(t) > 60
                    and not re.search(r"\d\)?$", t)):
                t = "Note: " + t
            # footnote markers after a heading: "Rang de naissance1, 2", "en mois2 , 3"
            bare = re.sub(r"(?<=[^\W\d_])\s?\d(?:\s?,\s?\d)*$", "", t)
            if bare != t and not re.search(r"\d", bare) and (
                    _ALLH.get(_norm_heading(bare))
                    or (new and _ALLH.get(_norm_heading(f"{new[-1]} {bare}")))):
                t = bare
            if new and not re.search(r"\d", t) and not re.search(r"\d\S*$", new[-1]):
                joined = new[-1] + t if new[-1].endswith("-") else f"{new[-1]} {t}"
                if _ALLH.get(_norm_heading(joined)) and not _ALLH.get(_norm_heading(t)):
                    new[-1] = joined
                    continue
            if t == "Enfants des mères":       # rows printed without a group heading
                new.append("Statut d'interview de la mère")
            new.append(t)
        out.append(new)
    return out


def _rec(topic, population, value, table, code, base=None, breakdown=None, **kw):
    slug, label, val = breakdown or ("total", "Total", "Total")
    r = {"topic": topic, "population": population, "sex": "total", "age_group": "Total",
         "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
         "geography": "Total country", "value": value, "unit": "percent",
         "ci_low": None, "ci_high": None, "base_n": base, "flag": "",
         "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _anc4(pages) -> list[dict]:
    """Table 8.2 is transposed: Capitale, Autres villes, Ensemble urbain, Rural, Ensemble."""
    lines = _last_page(pages, "Tableau 8.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.match(rf"^4 ou \+ {n} {n} {n} {n} {n}$", s))]
    k = lines.index("Effectif de femmes") if "Effectif de femmes" in lines else -1
    nw = re.match(r"^(\d+) (\d+) (\d+) (\d+) (\d+)$", lines[k - 1]) if k > 0 else None
    if len(four) != 1 or nw is None:
        raise ValueError("Table 8.2: '4 ou +' row or women counts not found")
    out = []
    for i, lab in enumerate(("Capitale", "Autres villes", "Ensemble urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Milieu de résidence", lab)
        out.append(_rec("anc_4plus_visits", _W5, float(four[0].group(i + 1)), "8.2", "T8.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 11.4 Estimation directe")
    for s in lines:
        m = re.match(r"^Taux de mortalité maternelle \(TMM\)\d? = (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "11.4",
                         "T11.4:mmr", unit="per_100000_live_births", **_W)]
    raise ValueError("Table 11.4: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 10.3" and r["breakdown"] == "size_at_birth":
        return None
    if r["breakdown"] == "mother_interview_status":
        r["breakdown_value"] = re.sub(r" \d$", "", v)
    if t == "Table 9.2":
        if v == "<6":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif v in _EBF_AGES:
            r["age_group"] = f"{v} months"
        else:
            return None          # older ages and "Ensemble" (all children under 3)
    if t == "Table 9.14" and v.startswith("Ensemble des enfants de moins de"):
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
        if v.endswith("cinq ans"):
            r.update(population=_ANTH, age_group="0-59 months")
        elif not v.endswith("trois ans"):
            raise ValueError(f"Table 9.14: unexpected total row {v!r}")
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(read_pdf_lines(local_path, lang="fr"))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    recs = parse_records(local_path)
    # Table 9.14 prints the mother's interview-status rows straight after the
    # mother's-age block with no heading of their own: file them under
    # mother_interview_status, not mother_age (found 2026-11-27).
    for r in recs:
        if r.get("breakdown") == "mother_age" and ("enquêt" in r["breakdown_value"]
                                                   or "ménage" in r["breakdown_value"]):
            r["breakdown"] = "mother_interview_status"
            r["breakdown_label"] = "Statut d'interview de la mère"
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"madagascar_dhs_2003": parse}
SOURCE_FILE = ("Madagascar", "madagascar_dhs_2003_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 27.1,
    ("contraceptive_prevalence_modern", _CMW): 18.3,
    ("anc_4plus_visits", _W5): 39.9,
    ("low_birth_weight", _LBW): 4.6,
    ("postnatal_check_mother_2days", _PNC): 32.1,
    ("vaccination_dtp3", _V): 61.4,
    ("vaccination_mcv1", _V): 59.0,
    ("fully_vaccinated_basic", _V): 52.9,
    ("ari_care_sought", _ARI): 39.3,
    ("diarrhoea_ors", _DIAR): 12.4,
    ("anaemia_children", _ANAC): 68.3,
    ("anaemia_women", _ANAW): 46.0,
    ("stunting", _ANTH3): 44.8,
    ("stunting", _ANTH): 47.7,
    ("wasting", _ANTH): 12.8,
    ("underweight", _ANTH): 41.9,
    ("exclusive_breastfeeding", _EBF): 67.2,
    ("maternal_mortality_ratio", _MMR): 469.0,
}

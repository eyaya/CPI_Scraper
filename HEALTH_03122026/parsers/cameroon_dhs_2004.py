"""Cameroon DHS 2004 final report (INS, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Cameroun 2004" (EDSC-III),
DHS-4, French-language report (2005). Implemented by the Institut National de
la Statistique (INS), Ministère de la Planification, de la Programmation du
Développement et de l'Aménagement du Territoire, with ORC Macro (MEASURE DHS).
Fieldwork February - August 2004, so period = reference_period = "2004".

Source: the INS's own file on its former domain statistics-cameroon.org
(pdf/EDS III/EDS Cameroun 2004/EDS doc uniq.pdf), retrieved from a Wayback
`id_` capture (see sources/cameroon_dhs_2004.yaml).

Geography: 12 survey regions printed under "Région" (the 10 provinces, with
Douala and Yaoundé shown apart from Littoral and Centre) -> breakdown
`region`, as printed. Residence is printed as Yaoundé/Douala / Autres villes
/ Ensemble urbain / Rural.

Topics: CPR any / modern for women in union (5.5), ANC from trained personnel
(8.1), ANC 4+ (8.2, transposed by residence: read directly), skilled
assistance at delivery (8.6), postnatal check within 2 days for births outside
a facility (8.8), DTP3 / measles / all basic (8.11), care sought for ARI
and/or fever (8.13), ORS sachets for diarrhoea (8.16), ITN household
ownership and children under ITN (9.1, 9.2; MII definition of the time),
exclusive breastfeeding (10.2), anaemia children / women (10.8, 10.9),
stunting / wasting / underweight (10.11), NMR by 5-year period (11.1) and
10-year by background (11.2, 11.3), MMR 669 for the 7 years 0-6 before the
survey (12.4, read directly; no CI printed), HIV prevalence women 15-49 /
men 15-49 and 15-59 / both 15-49 by age (16.3) and socio-demographic
characteristics (16.4).

NOT IN THIS ROUND'S REPORT (nothing is derived):
* facility delivery -- Table 8.5 prints public / private / home shares
  without a "% in a health facility" column;
* demand satisfied by modern methods -- Table 7.3 prints total demand
  satisfied only;
* overweight, low birth weight (Table 8.7 is a distribution with no
  "< 2.5 kg among weighed births" column read here), zinc, ORS+zinc, the
  newborn postnatal check, health insurance: not tabulated in this round.

Workarounds kept in this module (the shared engine is unchanged):
* Thousands are sometimes printed with a POINT ("1.209" = 1 209, base counts
  only); a d.ddd token (never a one-decimal percentage) is joined.
* "na = ..." / "ND = ..." legends become "Note :" lines so they end a table;
  a "Note" line is also inserted after an "Ensemble" data row followed by
  prose.
* A group heading wrapped over two lines whose first half is itself a heading
  is joined.
* Table 10.2 (breastfeeding by age) has no background breakdown: the <2, 2-3,
  4-5 month rows are kept as age rows and "Moins de 6 mois" is the national
  figure (age 0-5 months).
* HIV: national 15-49 rows from Table 16.4 ("Ensemble 15-49"); Table 16.3
  keeps its age rows, 50-54 / 55-59 and "Ensemble 15-59 ans" as men 15-59.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Cameroon DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004"

HEADINGS = {
    "milieu de residence": "residence",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "âge à la naissance": "mother_age",
    "âge des enfants (en mois)": "age",
    "âge (en mois)": "age",
    "âge de l'enfant en mois": "age",
    "quintile de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "enfants nés vivants": "children_ever_born",
    "situation par rapport à l'emploi": "employment",
    "ethnie": "ethnicity",
    "religion": "religion",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "intervalle avec la naissance précédente": "birth_interval",
    "taille de l'enfant à la naissance": "size_at_birth",
    "état matrimonial": "marital_status",
    "statut de la mère": "maternity_status",
    "état de grossesse": "maternity_status",
    "statut tabagique": "smoking_status",
    "intervalle intergénésique en mois": "birth_interval",
    "âge de la mère": "mother_age",
    "enfants de mère non enquêtée": "mother_interview_status",
    "état de la femme": "maternity_status",
}
WRAPPED = {"arabe-choa/peulh/", "ne travaille pas", "mère ne vivant pas dans le"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_EBF3 = "Youngest children under age 3 living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_M59 = "Men age 15-59 tested for HIV"
_F = dict(sex="female", age_group="15-49")
_NN = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    """Women / men / both sexes: % positive and number tested."""
    return [TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                      population=_HIV[sex], sex=sex, age_group="15-49", **kw)
            for i, sex in enumerate(("female", "male", "total"))]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, Any trad, LAM, Periodic abst,
    # Withdrawal, Other, Not using, Total, N (women in union)
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_F),
    # Doctor, Nurse/midwife/aide, TBA/other, Total trained personnel, No one, Total, N women
    TableSpec("8.1", "Soins prénatals", 7, [Col(3, "anc_skilled_provider", 6)], population=_W5, **_F),
    # Doctor, Nurse/midwife/aide, Total trained, TBA, Relative/other, No one, Total, N births
    TableSpec("8.6", "Assistance lors de l", 8,
              [Col(2, "skilled_birth_attendance", 7)], population=_LB5),
    # 0-2 days, 3-6 days, 7-41 days, No postnatal visit, Total, N women
    TableSpec("8.8", "Examens postnatals", 6,
              [Col(0, "postnatal_check_mother_2days", 5)], population=_PNC, **_F),
    # BCG, DTC 1-3, Polio 0-3, Measles, All (without yellow fever), None, Yellow fever,
    # All with yellow fever, % card, N children
    TableSpec("8.11", "Vaccinations selon les caractéristiques", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_CH, age_group="12-23 months",
              header_end=r"^démographique BCG\b"),
    # % ARI symptoms, % fever, N children, % treatment sought (ARI and/or fever), N
    TableSpec("8.13", "Prévalence et traitement des Infections", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Treatment sought, ORS sachets, Home solution, ORS or home solution, Increased fluids,
    # ORT or increased fluids, Pills/syrup, Injection, IV, Home remedy/other, None, N
    TableSpec("8.16", "Traitement de la diarrhée", 12,
              [Col(1, "diarrhoea_ors", 11)], population=_DIAR, age_group="0-59 months",
              header_end=r"^démographique un traitement"),
    # % >=1 net, % >1 net, mean nets, % >=1 treated net, % >=1 ITN (MII), N households
    TableSpec("9.1", "Possession de moustiquaires", 6,
              [Col(4, "itn_household_ownership", 5)], population="Households"),
    # slept under any net, ever-treated net, MII, N children
    TableSpec("9.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based liquids, +other milk, +complementary, Total, N,
    # % bottle, N
    TableSpec("10.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF3,
              header_end=r"^mois au sein\b", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("10.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("10.9", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # H/A <-3, <-2 | W/H <-3, <-2 | W/A <-3, <-2 | N
    TableSpec("10.11", "État nutritionel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("11.1", "Taux de mortalité des enfants de moins de cinq ans", 5, _NN,
              population="Births in the 5-year period indicated", header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("11.2", "Taux de mortalité des enfants selon certaines caractéristiques socio", 5, _NN,
              population=_NMR10, header_end=r"^socio-démographique \(NN\)",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    TableSpec("11.3", "Taux de mortalité des enfants selon certaines caractéristiques démo", 5, _NN,
              population=_NMR10, header_end=r"^démographique \(NN\)",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    *_hiv("16.3", "Prévalence du VIH selon l", header_end=r"^Âge positifs",
          default_breakdown=("age", "Âge")),
    *_hiv("16.4", "Prévalence du VIH selon certaines caractéristiques socio"),
]

# Header end: the last header line starts "socio-démographique" (hyphenated,
# which the engine default does not match) or "démographique".
_HDR = r"^(?:socio-\s?)?d[ée]mographiques?\b(?!\s*,)"
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_HMAP = {**ENGINE_HEADINGS, **HEADINGS}
_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3}\)?)(?![\w.,])")
# the national row ends a table: prose that follows it must not be read as table text
_ENSEMBLE_ROW = re.compile(r"^Ensemble\d?(?: [^\d\s]\S*)*(?: (?:\(?[\d.]+\)?|na|\*))+$")
_ROW_END = re.compile(r"(?:\d\)?|\bna|\*)$")
_FOOTMARK = re.compile(r"(?<=[^\W\d_])\d+(?:,\d+)*$")


def _join_headings(lines: list[str]) -> list[str]:
    """Join a group heading wrapped over two label-only lines when the joined
    text is a known heading and the second half is not one by itself."""
    out: list[str] = []
    for l in lines:
        if out and not re.search(r"\d", _FOOTMARK.sub("", l)) and not re.search(r"\d\S*$", out[-1]):
            prev = out[-1]
            if prev.endswith("-") and _norm_heading(prev + l) in _HMAP:
                out[-1] = prev + l          # "Quintile de bien-" + "être économique"
                continue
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
        lines: list[str] = []
        for l in pg:
            l = _THOUSANDS.sub(r"\1\2", l)
            if re.match(r"^(?:ND|na|NA) = |^\( \) Bas|^\* Bas", l):
                l = "Note : " + l
            if (lines and _ENSEMBLE_ROW.match(lines[-1]) and not _ROW_END.search(l)
                    and not l.startswith("Note")):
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


_ANC4_COLS = ("Yaoundé/Douala", "Autres villes", "Ensemble urbain", "Rural", None)


def _direct(pages) -> list[dict]:
    """ANC 4+ from the transposed Table 8.2 and the MMR line of Table 12.4."""
    out: list[dict] = []
    for lines in pages:
        if any(l.startswith("Tableau 8.2 Nombre de visites") for l in lines):
            for l in lines:
                m = re.match(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
                if m:
                    for v, col in zip(m.groups(), _ANC4_COLS):
                        bd = ("residence", "Milieu de résidence", col) if col else None
                        out.append(_rec("anc_4plus_visits", _W5, float(v), "8.2", "T8.2:4+",
                                        breakdown=bd, **_F))
                    break
            break
    if len(out) != 5:
        raise ValueError(f"Table 8.2 direct read failed: {len(out)} rows")
    for lines in pages:
        if any(l.startswith("Tableau 12.4 Estimation directe") for l in lines):
            for l in lines:
                m = re.match(r"^maternelle \(TMM\)1 (\d+) \d+$", l)
                if m:
                    return out + [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "12.4",
                                       "T12.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 12.4: MMR line not found")


_EBF_AGES = {"<2", "2-3", "4-5"}


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 10.2":
        if v == "Moins de 6 mois":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     population=_EBF, age_group="0-5 months")
        elif v not in _EBF_AGES:
            return None
    if t == "Table 11.3" and r["breakdown"] == "size_at_birth":
        return None          # 5-year rates (footnote 3) in a 10-year table
    if v.startswith("Enfants de") or v.startswith("Enfants des"):
        # "Enfants des mères enquêtées" is printed at the end of the mother's
        # age group, before the "Enfants de mère non enquêtée" heading
        r.update(breakdown="mother_interview_status", breakdown_label="Statut d'interview de la mère")
    if r["topic"] == "hiv_prevalence":
        if v in ("Ensemble 15-49 ans", "Ensemble 15-49"):
            if t != "Table 16.4":
                return None
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country")
        elif v in ("Ensemble 15-59 ans", "50-54", "55-59"):
            r.update(population=_HIV_M59)
            if v.startswith("Ensemble"):
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="15-59")
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if (r := _fix(r)) is not None:
                recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cameroon_dhs_2004": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Cameroon", "cameroon_dhs_2004_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 26.0,
    ("contraceptive_prevalence_modern", _CMW): 12.5,
    ("anc_skilled_provider", _W5): 83.4,
    ("anc_4plus_visits", _W5): 60.4,
    ("skilled_birth_attendance", _LB5): 61.8,
    ("vaccination_dtp3", _CH): 65.4,
    ("vaccination_mcv1", _CH): 64.8,
    ("fully_vaccinated_basic", _CH): 48.2,
    ("exclusive_breastfeeding", _EBF): 23.5,
    ("postnatal_check_mother_2days", _PNC): 28.9,
    ("itn_household_ownership", "Households"): 1.4,
    ("itn_use_children", _ITNC): 0.9,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 68.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 44.9,
    ("stunting", _ANTH): 31.7,
    ("wasting", _ANTH): 5.0,
    ("underweight", _ANTH): 18.1,
    ("diarrhoea_ors", _DIAR): 16.8,
    ("ari_care_sought", _ARI): 39.9,
    ("maternal_mortality_ratio", _MMR): 669.0,
    ("hiv_prevalence", _HIV["female"]): 6.8,
    ("hiv_prevalence", _HIV["male"]): 4.1,
    ("hiv_prevalence", _HIV["total"]): 5.5,
    ("hiv_prevalence", _HIV_M59): 3.9,
}

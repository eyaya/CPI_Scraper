"""Senegal DHS 2005 final report (CRDH for the Ministry of Health, with DPS) -> tidy health rows.

Official name: "Enquête Démographique et de Santé Sénégal 2005" (EDS-IV, DHS-4), Salif
Ndiaye and Mohamed Ayad, Avril 2006. Fieldwork February - June 2005 -> period 2005,
reference_period "2005".

IMPLEMENTING AGENCIES: carried out by the Centre de Recherche pour le Développement Humain
(CRDH) on behalf of the Ministère de la Santé et de la Prévention Médicale, with ORC Macro
(MEASURE DHS+) technical assistance. The national statistics office of the time, the
Direction de la Prévision et de la Statistique (DPS, ANSD's predecessor), is named in the
report as responsible for the sampling (its RGPH-2002 frame, Annexe A.2), the household
listing and the supervision of the interviewers (Remerciements; DPS staff listed as
"Échantillonnage" and field "Superviseurs" in the personnel annex). It is not on the cover.

Source: ANSD's own copy on ansd.sn (sites/default/files/2023-05/FR177.pdf, 487 pages,
linked from ansd.sn/enquete); see sources/senegal_dhs_2005.yaml.

Geography: the 11 administrative regions of 2005 -> breakdown `region`.

DHS-4 layout, handled by the specs:
* Tables 8.1 (ANC provider), 8.5 (place of delivery) and 8.6 (assistance at delivery)
  print distributions only, with NO "skilled provider" or "health facility" column:
  those topics are not emitted (never derived).
* Birth weight (8.7) is printed as a share of ALL births (38 % not weighed), not of
  births with a reported weight: not emitted (as ghana_dhs_2003, senegal_dhs_2023).
* The mother's postnatal check (8.8) is for the most recent NON-INSTITUTIONAL live birth
  in the 5 years ("0-2 jours après accouchement").
* ANC 4+ (8.2) is a transposed table (columns Urbain / Rural / Ensemble) set inside
  running text: the "4+" and "Effectif de femmes" figures are read from the line ends.
* ARI (8.13): care sought for children with symptoms of ARI AND/OR fever.
* Diarrhoea (8.17): "Sachets de SRO" -> diarrhoea_ors; no zinc column.
* Breastfeeding (10.2) is for youngest children under 3 by age: "<2", "2-3", "4-5" kept
  as age rows, "Moins de 6 mois" is the national exclusive breastfeeding figure.
* Anthropometry (10.13) uses the NCHS/CDC/WHO reference (DHS-4), not the 2006 WHO
  standard; no weight-for-height > +2 SD column (no overweight).
* HIV: 15.3 (by age) carries the totals ("Ensemble 15-49 ans"); 15.4 has no total row.
  Men 50-54 / 55-59 / "Ensemble 15-54 ans" are not emitted. In 15.4 the row
  "Pas enceinte/pas sûre/ND" is printed below the employment group but belongs to
  "Grossesse actuelle": it is re-assigned.
* Maternal mortality (12.4): direct sisterhood estimate for 0-6 years before the survey,
  "Taux de mortalité maternelle (TMM) 401" per 100,000 live births (no interval printed).

Printed typos corrected (documented, values unchanged otherwise):
* 8.13 national row prints "40 6" (comma missing) for 40.6 % care sought.
* "Féninin" (8.11, 11.3) is the female row: label kept as printed, sex set to female.

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance, facility
delivery (see above); low birth weight (see above); demand satisfied by MODERN methods
(7.4 prints demand satisfied by any method only); zinc / ORS+zinc; overweight; postnatal
check of the newborn; health insurance (no table); ANC 8+; fully vaccinated by national
schedule ("Tous les vaccins" = basic only).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table, to_frame

SURVEY = "Senegal DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

HEADINGS = {
    "nombre d'enfants vivants": "living_children",
    "âge à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "âge des mères à la naissance": "mother_age",
    "âge de la mère": "mother_age",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction de la mère": "education",
    "quintile bien-être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "visites de soins prénatals": "anc_visits",
    "âge des enfants en mois": "age",
    "âge de l'enfant en mois": "age",
    "âge en mois": "age",
    "mère fume": "smoking_status",
    "emploi": "employment",
    "intervalle de naissance en mois": "birth_interval",
    "intervalle de naissance précédent": "birth_interval",
    "relation avec la mère": "mother_interview_status",
    "enfants de mères non enquêtées": "mother_interview_status",
    "enfants de mère non enquêtée": "mother_interview_status",
    "enfants nés vivants": "children_ever_born",
    "état de la femme enceinte/ allaite": "maternity_status",
    "utilise le diu": "using_iud",
    "taille à la naissance": "size_at_birth",
    "taille de la naissance": "size_at_birth",
    "grossesse actuelle": "maternity_status",
    "situation par rapport à l'emploi": "employment",
}
WRAPPED = {"ne fume pas", "mère ne vivant pas dans le", "ne travaille pas"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_HDR = r"^(caract[ée]ristiques?\s+)?(sociod[ée]mographiques?|démographiques?)\b(?!.*S[ée]n[ée]gal)"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv_age():
    # per sex: % VIH-1, % VIH-2, % les deux (= VIH-1 et/ou VIH-2), Effectif (x3 = 12)
    kw = dict(header_end=r"^Groupe d.âges", default_breakdown=("age", "Groupe d'âges"))
    return [
        TableSpec("15.3", "Prévalence du VIH selon l", 12, [Col(2, "hiv_prevalence", 3)],
                  population=HIV_W, sex="female", **kw),
        TableSpec("15.3", "Prévalence du VIH selon l", 12, [Col(6, "hiv_prevalence", 7)],
                  population=HIV_M, sex="male", **kw),
        TableSpec("15.3", "Prévalence du VIH selon l", 12, [Col(10, "hiv_prevalence", 11)],
                  population=HIV_T, **kw),
    ]


def _hiv_bg():
    # Femmes: %, Effectif | Hommes: idem | Ensemble: idem (6)
    t = "Prévalence du VIH selon certaines caractéristiques socio"
    return [
        TableSpec("15.4", t, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, **_F),
        TableSpec("15.4", t, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male",
                  age_group="15-49"),
        TableSpec("15.4", t, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, age_group="15-49"),
    ]


SPECS = [
    # Toute méthode, moderne, Pilule, DIU, Inj, Diaphragme, Mousse, Condom f, Condom m,
    # Stér f, Implants, MAMA, trad, Continence, Retrait, Populaire, Non utilisatrice,
    # Total, Effectif (19)
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population=_CMW, **_F),
    # 0-2 jours, 3-6 jours, 7-41 jours, NSP/ND, Aucune visite, Total, Effectif (7)
    TableSpec("8.8", "Soins postnatals", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DTCoq 1-3, Polio 0-3, Rougeole, Fièvre jaune, Tous, Aucune, % carte, Effectif (14)
    TableSpec("8.11", "Vaccinations selon les caractéristiques", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)],
              population=_CH, age_group="12-23 months"),
    # % IRA, % fièvre, Effectif | % traités (IRA ou fièvre), Effectif (5)
    TableSpec("8.13", "Prévalence et traitement des Infections Respiratoires", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % centre, Sachets SRO, Solution maison, SRO ou SM, Augm. liquides, TRO ou augm.,
    # Gélules/sirop, Injection, Perfusion, Remède, ND, Aucun, Effectif (13)
    TableSpec("8.17", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12)], population=_DIA, age_group="0-59 months"),
    # (au moins une, plus d'une, moy.) x moustiquaire / imprégnée / MII, Effectif (10)
    TableSpec("9.1", "Possession de moustiquaires", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % moustiquaire, % imprégnée, % MII, Effectif (4)
    TableSpec("9.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN_CH, age_group="0-59 months"),
    # Non allaité, Allaité seulement, Eau, Liquides/jus, Autre lait, Complément, Total,
    # Effectif derniers nés, % biberon, Effectif (10)
    TableSpec("10.2", "Type d'allaitement selon l", 10,
              [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              header_end=r"^mois\b", default_breakdown=("age", "Âge en mois")),
    # Anémié, Légère, Modérée, Sévère, Effectif (5)
    TableSpec("10.10", "Prévalence de l'anémie chez les enfants", 5,
              [Col(0, "anaemia_children", 4)], population=_AN_CH, age_group="6-59 months"),
    TableSpec("10.11", "Prévalence de l'anémie chez les femmes", 5,
              [Col(0, "anaemia_women", 4)], population=_AN_W, **_F),
    # T/A <-3, <-2 | P/T <-3, <-2 | P/A <-3, <-2 | Effectif (7)
    TableSpec("10.13", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0 (5)
    TableSpec("11.1", "Taux de mortalité des enfants de moins de cinq ans", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^ayant précédé",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("11.2", "Taux de mortalité des enfants selon certaines caractéristiques socio", 5,
              _NMR, population=_NMR10, header_end=r"^sociodémographique\s+\(NN\)"),
    TableSpec("11.3", "Taux de mortalité des enfants selon certaines caractéristiques démo", 5,
              _NMR, population=_NMR10, header_end=r"^démographique\s+\(NN\)"),
    *_hiv_age(),
    *_hiv_bg(),
]

_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$")
_THOUSANDS = re.compile(r"(?<!\S)([1-9]\d{0,2})\.(\d{3})(?!\S)")


def _page_words(p):
    """Words of a PyMuPDF page in reading order; rotated-text pages turned back."""
    import pymupdf
    blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
    dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                               for b in blocks for l in b.get("lines", []))
    words = p.get_text("words")
    if not dirs or dirs.most_common(1)[0][0] not in ((0, -1), (0, 1)):
        return [w[:5] for w in words]
    d = dirs.most_common(1)[0][0]
    H, W = p.rect.height, p.rect.width
    out = []
    for w in words:
        if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
            continue           # page number printed horizontally
        x0, y0, x1, y1 = w[:4]
        out.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                   else (y0, W - x1, y1, W - x0, w[4]))
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = []
            for s in _group_lines(_page_words(p), merge_thousands=True):
                lines.append(_THOUSANDS.sub(r"\1\2", _FR_DECIMAL.sub(r"\1.\2", s)))
            pages.append(_prepare(lines))
    return pages


_FOOTNOTE_RE = re.compile(r"^\d{1,2}\.? ?[A-ZÀ-Ý]")
_ROW_END = re.compile(r"(?:\s\(?[\d.*]+\)?){3}$")
_NUM_END = re.compile(r"\s\(?[\d.*]+\)?$")


def _prepare(lines):
    out = []
    for l in lines:
        if re.fullmatch(r"\d{1,3}", l):
            continue                   # bare page number
        if l == "Ensemble 13.2 29.8 9709 40 6 3304":
            l = "Ensemble 13.2 29.8 9709 40.6 3304"      # 8.13: comma missing in print
        if l.startswith("Ensemble 15-54 ans na na"):
            continue                   # 15.3: men 15-54 total (not emitted), legend glued on
        if re.match(r"^\d+\.\d+\.\d+ [A-ZÉ]", l) or re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]|^Calculé par", l) \
                or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l)):
            l = "Note : " + l          # section heading / legend / footnote ends the table
        if (out and re.match(r"^Ensemble\b", out[-1]) and _NUM_END.search(out[-1])
                and not _NUM_END.search(l) and not l.startswith("Note")):
            out.append("Note : (fin du tableau)")   # text after the Total row
        if out and re.fullmatch(r"(?:de )?la mère\d?|de l.enfant|économique", l) \
                and not _NUM_END.search(out[-1]) and len(out[-1]) < 45:
            out[-1] += " " + l         # group heading wrapped over two lines
            continue
        out.append(l)
    return out


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         sex="total", age_group="Total", base=None, unit="percent"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed, set in running text): columns Urbain, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    if not any(s.endswith("prénatales Urbain Rural Ensemble") for s in lines):
        raise ValueError("Table 8.2: unexpected column header")
    four = next(m for s in lines if (m := re.search(r"\s4\+ (\d+\.\d) (\d+\.\d) (\d+\.\d)$", s)))
    num = next(m for s in lines if (m := re.match(r"^Effectif de femmes (\d+) (\d+) (\d+)$", s)))
    v = [float(x) for x in four.groups()]
    n = [float(x) for x in num.groups()]
    cols = [("Urbain", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _W5, val, "8.2", "T8.2:4plus", slug,
                 "Total" if slug == "total" else "Milieu de résidence", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 12.4: 'Taux de mortalité maternelle (TMM) 2 401' (0-6 years before the survey)."""
    pi, li = _table_pages(pages, TableSpec("12.4", "Estimation directe de la mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 40]:
        m = re.match(r"^Taux de mortalité maternelle \(TMM\) \d? ?(\d{3,4})$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "12.4",
                         "T12.4:MMR", unit="per_100000_live_births")]
    raise ValueError("Table 12.4: MMR line not found")


_EBF_AGES = {"<2", "2-3", "4-5"}
_MEN_OLD = {"50-54", "55-59"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    # the 12.4 title is printed without a space ("Tableau12.4")
    pages = [[re.sub(r"^Tableau(\d)", r"Tableau \1", l) for l in pg] for pg in pages]
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            t = r["table_ref"]
            if t == "Table 10.2":
                if v == "Moins de 6 mois":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if t == "Table 15.3":
                if v in _MEN_OLD:
                    continue
                if v == "Ensemble 15-49 ans":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="15-49")
                elif r["breakdown"] == "total":
                    raise ValueError("Table 15.3: unexpected total row")
            if t == "Table 15.4" and v == "Pas enceinte/pas sûre/ND":
                r.update(breakdown="maternity_status", breakdown_label="Grossesse actuelle")
            if v == "Féninin":
                r["sex"] = "female"   # misprint of Féminin (label kept as printed)
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2005": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2005_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 11.8,
    ("contraceptive_prevalence_modern", _CMW): 10.3,
    ("anc_4plus_visits", _W5): 39.8,
    ("postnatal_check_mother_2days", _PNC): 27.5,
    ("vaccination_dtp3", _CH): 78.3,
    ("vaccination_mcv1", _CH): 73.5,
    ("fully_vaccinated_basic", _CH): 58.7,
    ("ari_care_sought", _ARI): 40.6,
    ("diarrhoea_ors", _DIA): 15.0,
    ("itn_household_ownership", "Households"): 20.2,
    ("itn_use_children", _ITN_CH): 7.1,
    ("exclusive_breastfeeding", _EBF): 34.1,
    ("anaemia_children", _AN_CH): 82.6,
    ("anaemia_women", _AN_W): 59.1,
    ("stunting", _ANTH): 16.3,
    ("wasting", _ANTH): 7.6,
    ("underweight", _ANTH): 17.3,
    ("hiv_prevalence", HIV_T): 0.7,
    ("hiv_prevalence", HIV_W): 0.9,
    ("maternal_mortality_ratio", _MMR_POP): 401.0,
}

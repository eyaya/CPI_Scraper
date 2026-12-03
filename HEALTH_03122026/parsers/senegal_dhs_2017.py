"""Senegal DHS 2017 final report (ANSD, with MSAS and ICF) -> tidy health rows.

Official name: "Sénégal : Enquête Démographique et de Santé Continue (EDS-Continue)
2017" (Septembre 2018; fifth year of the continuous EDS, DHS-7 questionnaire, with HIV
testing, haemoglobin testing of children, women and men, and a maternal mortality
module). Fieldwork April - December 2017 -> period 2017, reference_period "2017".

IMPLEMENTING AGENCIES: Agence Nationale de la Statistique et de la Démographie (ANSD), in
collaboration with the Ministère de la Santé et de l'Action Sociale (MSAS); ICF (The
DHS Program) technical assistance.

Source: ANSD's own file on ansd.sn (sites/default/files/2023-05/FR345.pdf, 432 pages,
linked from ansd.sn/enquete); see sources/senegal_dhs_2017.yaml. ANSD also hosts a
644-page "Rapport Final EDS 2017" with the same chapters.

GEOGRAPHY: the 2017 sample is representative of the 14 administrative regions ->
breakdown `region` (geography = the region as printed).

DHS-7 windows: ANC and delivery for births in the 5 years preceding the survey; postnatal
checks for the most recent live birth in the 2 years. Neonatal mortality by sex and
residence (8.2) is for the 5-year period, by other characteristics (8.3) for 10 years.

HIV: 14.3 (by age) carries the national totals ("Ensemble 15-49"); 14.4 (ethnicity,
religion, employment, residence, region, education, wealth) repeats them, so its total
row is not emitted; men 50-59 / 15-59 rows are dropped. 14.5 (demographic
characteristics) is not read: several of its rows print women-only figures in the
"Ensemble" columns (e.g. "Soins prénatals dans un établissement de santé public na na
na na 0.3 2491"), so its columns cannot be assigned reliably.

Maternal mortality (15.4): "Rapport de Mortalité Maternelle (RMM) 236 (IC : 168-305)",
direct estimate for 0-6 years before the survey, per 100,000 live births.

NOT IN THIS ROUND'S REPORT: health insurance "any" (2.17 prints scheme types and
"Aucune" only; 100 - Aucune would be derived); ANC 8+ (DHS-7).

Module-level workarounds (the shared engine is unchanged):
* Rotated-text pages are re-read from PyMuPDF words in reading order (read_pages()).
* A wrapped row label whose cells are split between its two printed lines is merged
  back into one row by x position (as senegal_dhs_2019).
* Table 7.11.1 prints its national row's label "Ensemble" on the line after the figures:
  rejoined.
* Table 9.2 is transposed (rows = visit counts, columns = Urbain/Rural/Ensemble): the
  "4+" line is read directly.
* Table 11.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and the
  0-5 row as the national figure.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table, to_frame

SURVEY = "Senegal DHS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017"

HEADINGS = {
    "quintile de bien-être": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "niveau d'instruction de la mère": "education",
    "âge en mois": "age",
    "age en mois": "age",
    "âge de l'enfant en mois": "age",
    "âge (en mois)": "age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique en mois 3": "birth_interval",
    "intervalle avec la naissance précédente": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "taille à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "lieu d'accouchement": "place_of_delivery",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "sexe de l'enfant": "sex",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "grossesse, allaitement": "maternity_status",
    "utilise un diu": "using_iud",
    "statut tabagique": "smoking_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "statut d'anémie de la mère": "mother_anaemia_status",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
}
WRAPPED = {"mère non interviewée", "moyen ou plus gros que", "soins prénatals dans un établissement",
           "accouchement dans un établissement", "moyen/secondaire", "n'a pas allaité au",
           "non enceinte ou n'allaite", "fume des cigarettes/"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_NB2 = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_HDR = r"^(caract[ée]ristiques?\s+)?soci(o-?)?(d[ée]mographiques?|économiques?)\b(?!.*S[ée]n[ée]gal)"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    # Femme: %, Effectif | Homme: idem | Ensemble: idem (6)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, **_F, **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male",
                  age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


SPECS = [
    # Toute, moderne, Stér f, Pilule, DIU, Inj, Implants, Condom m, MJF, MAMA, Autre mod.,
    # trad, Rythme, Retrait, Autre, N'utilise pas, Total, Effectif (18)
    TableSpec("7.4.1", "Utilisation actuelle de la contraception selon", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_F),
    # Non satisfaits (x3), satisfaits (x3), demande (x3), Effectif, % satisfaite, % modernes (12)
    TableSpec("7.11.1", "Besoins et demande en matière de planification familiale", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (5)
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de cinq ans", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\s+\(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants de moins de cinq ans selon", 5,
              _NMR, population=_NMR5, header_end=r"^sociodémographiques\s+\(NN\)",
              default_breakdown=("sex", "Sexe")),
    TableSpec("8.3", "Quotients de mortalité des enfants de moins de cinq pour", 5,
              _NMR, population=_NMR10, header_end=r"^sociodémographiques\s+\(NN\)"),
    # Médecin, Sage-femme, Infirmière, Matrone, Autre, Pas de soins, Total, % qualifié,
    # Effectif (9)
    TableSpec("9.1", "Soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)], population=_W5, **_F),
    # Public, Privé, Maison, Autre, Total, % établissement, Effectif (7)
    TableSpec("9.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médecin, SF, Infirmière, Matrone, Parents/Autre, Personne, Total, % qualifié, Effectif (9)
    TableSpec("9.6", "Assistance au cours de l", 9, [Col(7, "skilled_birth_attendance", 8)],
              population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, Effectif (10)
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, Effectif (10)
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB2),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, Effectif | % < 2.5 kg,
    # Effectif (9)
    TableSpec("10.1", "Taille et poids de l", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, HepB0, Penta 1-3, Polio 0-3, Pneumo 1-3, Rota 1-2, RR1, tous de base, tous
    # appropriés, aucun, Effectif | RR2, appropriés 24-35, Effectif (22)
    TableSpec("10.3", "Vaccinations par caractéristique", 22,
              [Col(4, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_CH, age_group="12-23 months"),
    # % IRA, Effectif | % conseil/traitement, % même jour/lendemain, Effectif (5)
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # SRO, SMR, SRO ou SMR, Zinc, SRO et zinc, augm., TRO ou augm., poursuite+TRO,
    # Antibiotiques, Antimotilité, Intraveineuse, Remède, Manquant, Aucun, Effectif (15)
    TableSpec("10.10", "Thérapie de Réhydratation par voie orale", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)], population=_DIA, age_group="0-59 months"),
    # T/A: <-3, <-2, moy, Eff | P/T: <-3, <-2, >+2, moy, Eff | P/A: <-3, <-2, >+2, moy, Eff (14)
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    # Non allaité, Exclusif, +eau, +liquides, +laits, +complément, Total, % allaité,
    # Effectif, % biberon, Effectif (11)
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Âge en mois Non", default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, Effectif (5)
    TableSpec("11.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("11.12.1", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # % moustiquaire, % MII, moy., moy. MII, Effectif, % pour 2 (x2), Effectif (8)
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^socioéconomique\b"),
    # % moustiquaire, % MII, Effectif | % MII (ménages MII), Effectif (5)
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITN_CH, age_group="0-59 months"),
    *_hiv("14.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio",
          header_end=r"^socio-économique\b"),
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


def _lines(ws, tol=2.5):
    """Group words into printed lines (same rule as the engine), keeping the words."""
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines, ys = [], []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    return [sorted(l, key=lambda w: w[0]) for l in lines], ys


def _nnum(line):
    return sum(bool(_NUMTOK.match(w[4])) for w in line[1:])


def _has_num(line):
    return any(_NUMTOK.match(w[4]) for w in line[1:])  # numbers after the first word


def _merge_split_rows(ws):
    """A label wrapped over two lines whose cells are split between them:
    'Moyen/Secondaire 99.4 90.7 ...' / 'ou plus 71.6 770' -> one row."""
    lines, ys = _lines(ws)
    out, i = [], 0
    while i < len(lines):
        a = lines[i]
        if i + 1 < len(lines):
            b = lines[i + 1]
            h = a[0][3] - a[0][1]
            t = b[0][4]
            if (t[:1].islower() and not t.startswith("sociod") and not _NUMTOK.match(a[0][4])
                    and abs(b[0][0] - a[0][0]) < 8 and ys[i + 1] - ys[i] < 1.6 * h
                    and sum(_has_num([None, w]) for w in a + b) >= 3 and _nnum(a) != _nnum(b)):
                la = [w for w in a if not _NUMTOK.match(w[4])]
                lb = [w for w in b if not _NUMTOK.match(w[4])]
                nums = [w for w in a + b if _NUMTOK.match(w[4]) and w not in la + lb]
                y0, y1 = a[0][1], a[0][3]
                x = max(w[2] for w in la)
                merged = [(w[0], y0, w[2], y1, w[4]) for w in la]
                merged += [(x + 1 + k, y0, x + 2 + k, y1, w[4]) for k, w in enumerate(lb)]
                merged += [(w[0], y0, w[2], y1, w[4]) for w in sorted(nums, key=lambda w: w[0])]
                out.append(merged)
                i += 2
                continue
        out.append(a)
        i += 1
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = []
            for l in _merge_split_rows(_page_words(p)):
                s = " ".join(_group_lines(l, merge_thousands=True))
                lines.append(_THOUSANDS.sub(r"\1\2", _FR_DECIMAL.sub(r"\1.\2", s)))
            pages.append(_prepare(lines))
    return pages


_FOOTNOTE_RE = re.compile(r"^\d{1,2}\.? ?[A-ZÀ-Ý]")
_ROW_END = re.compile(r"(?:\s\(?[\d.*]+\)?){3}$")
_NUM_END = re.compile(r"\s\(?[\d.*]+\)?$")


def _prepare(lines):
    out = []
    for l in lines:
        if re.match(r"^[ÀA] suivre", l) or re.fullmatch(r"\d{1,3}", l):
            continue                   # continued marker / bare page number
        if re.fullmatch(r"[-–]( [-–*])+", l):
            continue                   # unlabelled all-suppressed row
        if l == "Ensemble" and out and re.fullmatch(r"[\d. ()*]+", out[-1]):
            out[-1] = "Ensemble " + out[-1]   # label printed after the row (7.11.1)
            continue
        if (re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]|^Calculé par|^Les valeurs entre parenthèses|^Un astérisque", l)
                or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l))):
            l = "Note : " + l          # legend / footnote ends the table
        if (out and re.match(r"^Ensemble\d?\b", out[-1]) and _NUM_END.search(out[-1])
                and not _NUM_END.search(l) and not l.startswith("Note")):
            out.append("Note : (fin du tableau)")   # text after the Total row
        if out and re.fullmatch(r"(?:de )?la mère\d?|économique|être économique|mois\d?|vivants|"
                                r"palustre\d?|naissance|naissance de l.enfant|naissance précédente\d?", l) \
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


def _anc4(pages, table="9.2"):
    """Table 9.2 (transposed): columns Urbain, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec(table, "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:li + 60]
    if not any(s.endswith(" Urbain Rural Ensemble") for s in lines):
        raise ValueError(f"Table {table}: unexpected column header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table {table}: unexpected layout {four!r} / {num!r}")
    cols = [("Urbain", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _W5, val, table, f"T{table}:4plus", slug,
                 "Total" if slug == "total" else "Résidence", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


_EBF_TABLE = "Table 11.3"
_EBF_TOTAL = {"0-5"}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == _EBF_TABLE:
                if r["breakdown_value"] in _EBF_TOTAL:
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            if r["topic"] == "hiv_prevalence":
                v = r["breakdown_value"]
                if v in ("50-59", "Total 15-59"):
                    continue           # men age 50-59 / 15-59
                if v == "Ensemble 15-49":
                    if r["table_ref"] != "Table 14.3":
                        continue       # 14.4 repeats 14.3's totals
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="15-49")
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


_MMR_RE = re.compile(r"^Rapport de Mortalité Maternelle \(RMM\)\d?\s+(\d+)\s+\(IC : (\d+)[–-](\d+)\)$")


def _mmr(pages):
    """Table 15.4: 'Rapport de Mortalité Maternelle (RMM)4 236 (IC : 168-305)'."""
    pi, li = _table_pages(pages, TableSpec("15.4", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 40]:
        if m := _MMR_RE.match(s):
            r = _rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "15.4", "T15.4:mmr",
                     unit="per_100000_live_births")
            r.update(ci_low=float(m.group(2)), ci_high=float(m.group(3)))
            return [r]
    raise ValueError("Table 15.4: MMR line not found")


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2017": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2017_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 27.8,
    ("contraceptive_prevalence_modern", _CMW): 26.3,
    ("fp_demand_satisfied_modern", _CMW): 53.0,
    ("anc_skilled_provider", _W5): 97.1,
    ("anc_4plus_visits", _W5): 57.0,
    ("skilled_birth_attendance", _LB5): 68.4,
    ("facility_delivery", _LB5): 78.2,
    ("postnatal_check_mother_2days", _W2): 77.2,
    ("postnatal_check_newborn_2days", _NB2): 78.2,
    ("low_birth_weight", _LBW): 12.3,
    ("vaccination_dtp3", _CH): 92.0,
    ("vaccination_mcv1", _CH): 88.1,
    ("fully_vaccinated_basic", _CH): 74.7,
    ("fully_vaccinated_national", _CH): 36.1,
    ("ari_care_sought", _ARI): 59.6,
    ("diarrhoea_ors", _DIA): 27.9,
    ("diarrhoea_zinc", _DIA): 26.9,
    ("diarrhoea_ors_zinc", _DIA): 18.0,
    ("stunting", _ANTH): 16.5,
    ("wasting", _ANTH): 9.0,
    ("underweight", _ANTH): 14.4,
    ("exclusive_breastfeeding", _EBF): 42.1,
    ("anaemia_children", _AN_CH): 70.9,
    ("anaemia_women", _AN_W): 54.1,
    ("itn_household_ownership", "Households"): 84.2,
    ("itn_use_children", _ITN_CH): 60.7,
    ("hiv_prevalence", HIV_W): 0.5,
    ("hiv_prevalence", HIV_M): 0.4,
    ("hiv_prevalence", HIV_T): 0.5,
    ("maternal_mortality_ratio", _MMR_POP): 236.0,
}

"""Senegal DHS 2010 final report (ANSD, with ICF Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé à Indicateurs Multiples Sénégal
(EDS-MICS) 2010-2011" (fifth EDS, combined with MICS; DHS-6), Rapport final, Février
2012. Fieldwork October 2010 - April 2011 -> period 2010, reference_period "2010/11".

Source: ANSD's own file on ansd.sn
(sites/default/files/2022-11/EDS-MICS_2010-11_Rapport_final_0.pdf, 520 pages); see
sources/senegal_dhs_2010.yaml.

Breakdowns as printed: Milieu de résidence, Région (14 regions -> `region`), Niveau
d'instruction, Quintile de bien-être économique, age, ...

DHS-6 windows: ANC, delivery and birth weight for births in the 5 years preceding the
survey; postnatal checks for the most recent birth in the 2 years. Neonatal mortality
by background characteristics is for the 10-year period (8.2, 8.3).

NOT IN THIS ROUND'S REPORT (as tabulated): health insurance (Table 3.8 prints types of
insurance and "Sans assurance" but no "any insurance" column; not derived), ORS+zinc
(10.9 prints SRO and zinc separately only), "fully vaccinated per national schedule"
(10.3 has "tous les vaccins" = basic only), ANC 8+ (DHS-6). Maternal mortality: the
report has only an INDIRECT sisterhood estimate (Table 15.4, TMM 392, referring to
roughly 7-13 years before the survey), not the direct 7-year MMR this project takes -
not emitted.

Module-level workarounds (the shared engine is unchanged):
* Tables set as rotated text on portrait pages (10.9) are re-read from PyMuPDF words
  in reading order (read_pages()).
* A wrapped row label whose cells are split between its two printed lines is merged
  back into one row by x position.
* Table 9.2 is transposed (rows = visit counts, columns = Urbain/Rural/Total): the "4+"
  line is read directly.
* Table 11.2 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and
  the 0-5 row as the national figure.
* HIV: Table 14.4 carries the national totals ("Ensemble 15-49"); 14.3 (by age) and
  14.5 repeat them, so their Total rows are not emitted; men age 50-59 / 15-59 rows
  dropped.
* Table 7.9.1 misprints Kédougou as "Kéougou": breakdown_value kept as printed,
  geography corrected.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table, to_frame

SURVEY = "Senegal DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

HEADINGS = {
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "age (en mois)": "age",
    "age": "age",
    "groupe d'âges": "age",
    "niveau d'instruction de la mère": "education",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "statut d'interview de la mère": "mother_interview_status",
    "enfants de mères non enquêtées": "mother_interview_status",
    "enfants de mère non enquêtée": "mother_interview_status",
    "relation avec la mère": "mother_interview_status",
    "lieu d'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "consommation de tabac/cigarettes par le mère": "smoking_status",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "consommation de tabac/cigarettes": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "intervalle entre naissance en mois": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "enfants nés vivants": "children_ever_born",
    "maternité": "maternity_status",
    "utilise le diu": "using_iud",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "statut d'anémie de la mère": "mother_anaemia_status",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "existence de mii dans le ménage": "itn_in_household",
    "quintile de bien être économique": "wealth_quintile",
    "consommation de tabac/ cigarettes par le mère": "smoking_status",
    "niveau instruction de la mère": "education",
    "etat nutritionnel de la mère": "mother_nutritional_status",
    "actuellement enceinte": "maternity_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
}
WRAPPED = {"moyen/secondaire", "moyen ou plus gros que", "mère non", "soins prénatals dans un établissement"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_HDR = r"^(caract[ée]ristiques?\s+)?(sociod[ée]mographiques?|socio-économique|démographique)\b(?!.*S[ée]n[ée]gal)"


def _hiv(table, title, **kw):
    # Femme: % VIH positif, Effectif | Homme: idem | Ensemble: idem (6)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W,
                  sex="female", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M,
                  sex="male", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


def _hiv_age():
    # per sex: % VIH-1, % VIH-2, % VIH-1 ou VIH-2, Effectif (x3 = 12)
    kw = dict(header_end=r"^Groupe d.âges", default_breakdown=("age", "Groupe d'âges"))
    return [
        TableSpec("14.3", "Prévalence du VIH selon l", 12, [Col(2, "hiv_prevalence", 3)],
                  population=HIV_W, sex="female", **kw),
        TableSpec("14.3", "Prévalence du VIH selon l", 12, [Col(6, "hiv_prevalence", 7)],
                  population=HIV_M, sex="male", **kw),
        TableSpec("14.3", "Prévalence du VIH selon l", 12, [Col(10, "hiv_prevalence", 11)],
                  population=HIV_T, **kw),
    ]


SPECS = [
    # Toutes, moderne, F.stér, Pilule, DIU, Inj, Impl, Condom m, Autres, trad, rythme,
    # Retrait, Autres, Non utilisatrice, Total, Effectif (16)
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              population=_CMW, sex="female", age_group="15-49"),
    # Non satisfaits (x3), satisfaits (x3), demande (x3), % satisfaite, % satisfaite
    # par méthodes modernes, Effectif (12)
    TableSpec("7.9.1", "Besoins en matière de planification familiale des femmes", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49"),
    # (années avant l'enquête) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    TableSpec("8.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^Caractéristique démographique"),
    # Médecin, Sage-femme, Infirmière, Matrone, Autre, Manquant, Total, % formé, Effectif (9)
    TableSpec("9.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Total, % établissement, Effectif (7)
    TableSpec("9.5", "Lieu de l", 7,
              [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médecin, SF, Inf/ICP, Matrone, Parents/Autre, Personne, NSP, Total, % formé,
    # % césarienne, Effectif (11)
    TableSpec("9.6", "Assistance lors de l", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, Effectif (10)
    TableSpec("9.7", "Soins postnatals", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas de soins, Total, % 2 jours, Effectif (10)
    TableSpec("9.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % poids déclaré | <2.5 kg, 2.5+, Total, Effectif | Très petit, Plus petit, Moyen+,
    # NSP, Total, Effectif (11)
    TableSpec("10.1", "Taille et poids de l", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, Penta 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, % carnet, Effectif (13)
    TableSpec("10.3", "Vaccinations selon certaines", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, Effectif | % conseil/traitement, Effectif (4)
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 4,
              [Col(2, "ari_care_sought", 3)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % conseil, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides, Antibiotique,
    # Anti-motilité, Zinc, Intraveineuse, Remède/Autre, Manquant, Aucun, Effectif (14)
    TableSpec("10.9", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Non allaités, Exclusif, +eau, +jus, +lait, +complément, Total, % allaité, Effectif,
    # % biberon, Effectif (11)
    TableSpec("11.2", "Type d'allaitement selon l", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^mois\b", default_breakdown=("age", "Age en mois")),
    # Anémiés, Légère, Modérée, Sévère, Effectif (5)
    TableSpec("11.9", "Prévalence de l'anémie chez les enfants", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.10", "Prévalence de l'anémie chez les femmes", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # T/A: <-3, <-2 | P/T: <-3, <-2, >+2 | P/A: <-3, <-2, >+2 | Effectif (9)
    TableSpec("11.13", "État nutritionnel des enfants", 9,
              [Col(1, "stunting", 8), Col(3, "wasting", 8), Col(4, "overweight", 8),
               Col(6, "underweight", 8)],
              population=_ANTH, age_group="0-59 months"),
    # Toute moustiquaire (>=1, >1, moy.) | MII (>=1, >1, moy.) | MILDA (>=1, >1, moy.) | Effectif
    TableSpec("12.1.1", "Possession de moustiquaires par les ménages", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # % moustiquaire, % MII, % MILDA, % MII ou PID, Effectif | % MII (ménages MII), Effectif
    TableSpec("12.4", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio",
          header_end=r"^socio-économique"),
    *_hiv("14.5", "Prévalence du VIH selon certaines caractéristiques démo",
          header_end=r"^Caractéristique démographique"),
    *_hiv_age(),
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
                s = _group_lines(l, merge_thousands=True)
                s = " ".join(s)
                s = _THOUSANDS.sub(r"\1\2", _FR_DECIMAL.sub(r"\1.\2", s))
                lines.append(s)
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
        l = re.sub(r"(?<= )-(?= |$)", "*", l)      # "-" = no case: no figure, like "*"
        if (re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]|^Calculé par", l)
                or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l))):
            l = "Note : " + l          # legend / footnote ends the table
        if (out and re.match(r"^Ensemble\b", out[-1]) and _NUM_END.search(out[-1])
                and not _NUM_END.search(l) and not l.startswith("Note")):
            out.append("Note : (fin du tableau)")   # footnote text after the Total row
        if out and re.fullmatch(r"de l.enfant", l) and out[-1].startswith("Age de la mère"):
            out[-1] += " " + l
            continue
        if out and re.fullmatch(r"de la mère\d?", l) and re.fullmatch(r"Niveau d.instruction\d?", out[-1]):
            out[-1] += " " + l
            continue
        out.append(l)
    return out


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         sex="total", age_group="Total", base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": "percent", "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed): columns Urbain, Rural, Total."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    if not any(s == "Visites prénatales Urbain Rural Total" for s in lines):
        raise ValueError("Table 9.2: unexpected column header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbain", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_5Y, val, "9.2", "T9.2:4plus", slug,
                 "Total" if slug == "total" else "Résidence", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


_EBF_AGES = {"0-1", "2-3", "4-5"}
_NO_TOTAL = {"Table 14.3", "Table 14.5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            if r["table_ref"] == "Table 11.2":
                if v == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if r["topic"] == "hiv_prevalence":
                if v in ("50-59", "Ensemble 15-59"):
                    continue           # men age 50-59 / 15-59
                if v == "Ensemble 15-49":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             geography="Total country", age_group="15-49")
            if r["geography"] == "Kéougou":
                r["geography"] = "Kédougou"   # misprint in Table 7.9.1 (label kept as printed)
            if r["breakdown"] == "total" and r["table_ref"] in _NO_TOTAL:
                continue
            recs.append(r)
    return recs + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2010": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2010_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 12.1,
    ("fp_demand_satisfied_modern", _CMW): 28.3,
    ("anc_4plus_visits", _WOMEN_5Y): 50.0,
    ("skilled_birth_attendance", _LB5): 65.1,
    ("facility_delivery", _LB5): 72.8,
    ("vaccination_dtp3", "Children age 12-23 months"): 82.6,
    ("stunting", _ANTH): 26.5,
    ("wasting", _ANTH): 10.1,
    ("exclusive_breastfeeding", _EBF): 39.0,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 76.4,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 54.3,
    ("itn_household_ownership", "Households"): 62.9,
    ("hiv_prevalence", HIV_T): 0.7,
}

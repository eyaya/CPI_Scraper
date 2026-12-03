"""Senegal DHS 2016 final report (ANSD, with MSAS and ICF) -> tidy health rows.

Official name: "Sénégal : Enquête Démographique et de Santé Continue (EDS-Continue)
2016" (Août 2017; fourth year of the continuous EDS, DHS-7 questionnaire). Fieldwork
March - November 2016 -> period 2016, reference_period "2016".

IMPLEMENTING AGENCIES: Agence Nationale de la Statistique et de la Démographie (ANSD), with
the Ministère de la Santé et de l'Action Sociale; ICF (The DHS Program) technical
assistance.

Source: ANSD's own file on ansd.sn (sites/default/files/2022-11/EDS-C%202016_0.pdf, 380
pages; earlier at ansd.sn/ressources/rapports/EDS-C%202016.pdf, Wayback 20171025094749);
see sources/senegal_dhs_2016.yaml.

GEOGRAPHY: the 2016 sample is representative of 4 "grandes régions" (Nord, Ouest,
Centre, Sud), groups of the 14 administrative regions -> breakdown `zone` (label and
values as printed), geography "Total country", as in senegal_dhs_2019. Malaria tables
also print "Type de saison" (survey_period) and "Profil épidémiologique palustre"
(malaria_endemicity_zone).
The report's Annexe F ("Résultats régionaux (2015-2016)", from p.327) prints 14-region
tables for the POOLED 2015 and 2016 samples, reusing the chapter table numbers; they are
not this round's estimates and are not read (main-chapter tables are looked up only in
the pages before Annexe F).

Windows: ANC and delivery for births in the 5 years preceding the survey; postnatal
checks for the most recent live birth in the 2 years. Neonatal mortality by background
characteristics is for the 10-year period (6.2, 6.3).

NOT IN THIS ROUND'S REPORT: low birth weight (birth weight is tabulated only in the
pooled 2015-2016 Annexe F, Table 8.10), ORS+zinc (8.16 prints SRO and zinc separately
only), anaemia in women (only children tested), HIV prevalence (no testing), maternal
mortality, health insurance (no table), ANC 8+, fully vaccinated by national schedule
(8.12 prints "Tous les vaccins" = basic, and basic + yellow fever only).

Module-level workarounds (the shared engine is unchanged):
* Rotated-text pages are re-read from PyMuPDF words in reading order (read_pages()).
* Narrow tables set beside running text (6.1, 6.2, 6.3, 8.2, 9.8): on their page only the
  words right of / below the table title are kept, so text lines are not merged into
  table rows.
* A wrapped row label whose cells are split between its two printed lines is merged
  back into one row by x position (as senegal_dhs_2019).
* Table 8.2 is transposed (rows = visit counts, columns = Urbain/Rural/Ensemble): the
  "4+" line is read directly.
* Table 9.2 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and the
  0-5 row as the national figure.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table, to_frame

SURVEY = "Senegal DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

HEADINGS = {
    "grande région": "zone",
    "grandes régions": "zone",
    "quintile de bien-être": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "niveau d'instruction de la mère": "education",
    "âge en mois": "age",
    "age en mois": "age",
    "âge (en mois)": "age",
    "age (en années)": "age",
    "âge (en années)": "age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique en mois 3": "birth_interval",
    "grosseur à la naissance 3": "size_at_birth",
    "intervalle avec la naissance précédente": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "taille à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "type de saison": "survey_period",
    "profil épidémiologique palustre": "malaria_endemicity_zone",
    "profil épidémiologique palustre 3": "malaria_endemicity_zone",
    "lieu d'accouchement": "place_of_delivery",
    "lieu de l'accouchement": "place_of_delivery",
    "visites prénatales": "anc_visits",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "sexe de l'enfant": "sex",
}
WRAPPED = {"mère non interviewée", "moyen ou plus gros que",
           "saison des pluies", "saison sèche", "soins prénatals dans un établissement",
           "accouchement dans un établissement", "moyen/secondaire"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_NB2 = "Most recent live births in the 2 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*S[ée]n[ée]gal)"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # NN, PNN, 1q0, 4q1, 5q0 (5)
    TableSpec("6.1", "Quotients de mortalité des enfants de moins de cinq ans", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\s+\(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("6.2", "Quotients de mortalité des enfants selon certaines caractéristiques", 5,
              _NMR, population=_NMR10, header_end=r"^économique\s+\(NN\)"),
    TableSpec("6.3", "Quotients de mortalité des enfants selon certaines caractéristiques", 5,
              _NMR, population=_NMR10, header_end=r"^démographique\s+\(NN\)"),
    # Toute, moderne, Stér f, Pilule, DIU, Inj, Implants, Condom m, MAMA, Autre, trad,
    # Rythme, Retrait, Autre, N'utilise pas, Total, Effectif (17)
    TableSpec("7.2", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)], population=_CMW, **_F),
    # Non satisfaits (x3), satisfaits (x3), demande (x3), % satisfaite, % modernes, Effectif (12)
    TableSpec("7.5", "Besoins en matière de planification familiale des femmes", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_F),
    # Médecin, Sage-femme, Infirmière, Accoucheuse, Pas de soins, Total, % formé, Effectif (8)
    TableSpec("8.1", "Soins prénatals", 8, [Col(6, "anc_skilled_provider", 7)], population=_W5, **_F),
    # Public, Privé, Maison, Autre, Total, % établissement, Effectif (7)
    TableSpec("8.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médecin, SF, Infirmière, Accoucheuse, Parents/Autre, Personne, Total, % formé,
    # % césarienne, Effectif (10)
    TableSpec("8.6", "Assistance durant l", 10, [Col(7, "skilled_birth_attendance", 9)],
              population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, Effectif (10)
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas de soins, Total, % 2 jours, Effectif (10)
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB2),
    # BCG, Penta 1-3, Polio 0-3, Rougeole, Tous, Aucun, Fièvre jaune, Tous + FJ, % carnet,
    # Effectif (15)
    TableSpec("8.12", "Vaccinations selon certaines", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_CH, age_group="12-23 months"),
    # % IRA, Effectif | % conseil/traitement, % antibiotiques, Effectif (5)
    TableSpec("8.13", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % conseil, SRO, SMR, SRO ou SMR, liquides augm., TRO ou liquides, Antibiotique,
    # Antimotilité, Zinc, Remède/Autre, Aucun, Effectif (12)
    TableSpec("8.16", "Traitement de la diarrhée", 12,
              [Col(1, "diarrhoea_ors", 11), Col(8, "diarrhoea_zinc", 11)],
              population=_DIA, age_group="0-59 months"),
    # Non allaités, Exclusif, +eau, +liquides, +laits, +complément, Total, % allaités,
    # Effectif, % biberon, Effectif (11)
    TableSpec("9.2", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^(Âge en |Age en )?mois\b", default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, Effectif (5)
    TableSpec("9.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    # T/A: <-3, <-2, moy | P/T: <-3, <-2, >+2, moy | P/A: <-3, <-2, >+2, moy | Effectif (12)
    TableSpec("9.10", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # % moustiquaire, % MII, % MIILDA, moy. x3, Effectif | % pour 2 personnes x3, Effectif (11)
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households",
              header_end=r"^Caractéristique ou non"),
    # % moustiquaire, % MII, % MIILDA, % MII ou PID, Effectif | % MII (ménages MII), Effectif (7)
    TableSpec("10.6", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)], population=_ITN_CH, age_group="0-59 months"),
]

# Narrow tables printed beside running text: keep only the words right of / below the title.
_CROP = {"6.1", "6.2", "6.3", "8.2", "9.8"}


def _crop(ws):
    """On the page of a _CROP table, drop the running text left of / above it."""
    for i, w in enumerate(ws[:-1]):
        if (w[4] == "Tableau" and ws[i + 1][4] in _CROP and w[0] > 200
                and abs(ws[i + 1][1] - w[1]) < 3):
            x, y = w[0] - 8, w[1] - 2
            return [v for v in ws if v[0] >= x and v[1] >= y]
    return ws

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
            for l in _merge_split_rows(_crop(_page_words(p))):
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


def _anc4(pages, table="8.2"):
    """Table 8.2 (transposed): columns Urbain, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec(table, "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:li + 60]
    if not any(s == "Visites prénatales Urbain Rural Ensemble" for s in lines):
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


_EBF_TABLE = "Table 9.2"
_EBF_TOTAL = {"0-5"}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    # Annexe F (pooled 2015-2016 regional tables) reuses the chapter table numbers
    annex = next(i for i, pg in enumerate(pages) if i > len(pages) // 2
                 and any(l.startswith("RÉSULTATS RÉGIONAUX (2015-2016)") for l in pg))
    pages = pages[:annex]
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
            recs.append(r)
    return recs + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2016": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2016_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 25.1,
    ("contraceptive_prevalence_modern", _CMW): 23.1,
    ("fp_demand_satisfied_modern", _CMW): 47.3,
    ("anc_skilled_provider", _W5): 95.9,
    ("anc_4plus_visits", _W5): 53.8,
    ("anaemia_children", _AN_CH): 66.1,
    ("skilled_birth_attendance", _LB5): 58.6,
    ("facility_delivery", _LB5): 75.9,
    ("postnatal_check_mother_2days", _W2): 75.3,
    ("postnatal_check_newborn_2days", _NB2): 52.8,
    ("vaccination_dtp3", _CH): 89.5,
    ("vaccination_mcv1", _CH): 80.6,
    ("fully_vaccinated_basic", _CH): 69.8,
    ("ari_care_sought", _ARI): 48.1,
    ("diarrhoea_ors", _DIA): 20.5,
    ("diarrhoea_zinc", _DIA): 6.8,
    ("exclusive_breastfeeding", _EBF): 36.4,
    ("stunting", _ANTH): 17.0,
    ("wasting", _ANTH): 7.2,
    ("underweight", _ANTH): 13.5,
    ("itn_household_ownership", "Households"): 82.4,
    ("itn_use_children", _ITN_CH): 66.6,
}

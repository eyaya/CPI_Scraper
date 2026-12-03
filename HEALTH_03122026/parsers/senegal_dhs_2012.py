"""Senegal DHS 2012 report (ANSD, with MSAS and ICF International) -> tidy health rows.

Official name: "Enquête Démographique et de Santé Continue au Sénégal (EDS-Continue)
2012-2013, Rapport final 1ère année" (Juillet 2013; first year of the continuous EDS,
DHS-6 questionnaire). Fieldwork September 2012 - June 2013 -> period 2012,
reference_period "2012/13".

IMPLEMENTING AGENCIES: Agence Nationale de la Statistique et de la Démographie (ANSD), with
the Ministère de la Santé et de l'Action Sociale; ICF International (MEASURE DHS)
technical assistance.

Source: ANSD's own file on ansd.sn (sites/default/files/2022-11/EDS-continue_2012-2013_0.pdf,
215 pages; earlier at ansd.sn/ressources/rapports/EDS-continue_2012-2013.pdf, Wayback
20140920011206); see sources/senegal_dhs_2012.yaml.

This first-year report is a key-indicators style report (short chapters, one table per
indicator group: 4.3, 5.1, 6.1-6.3, 7.1, 7.3, 7.4, 8.1, 8.4).

GEOGRAPHY: the year-1 sample is representative of 4 "grandes régions" (Nord, Ouest,
Centre, Sud), groups of the 14 administrative regions, printed under "Grande(s)
région(s)". As in senegal_dhs_2019 they get breakdown `zone` (label and values as
printed) and geography "Total country"; no 14-region figures exist for this round.
Table 8.4 prints the third zone as "Est" where the other tables print "Centre" (same
row position and figures as the "Zone II" row); values kept as printed.
Malaria tables also print "Période de collecte" (survey_period) and "Profil
épidémiologique palustre" (malaria_endemicity_zone).

DHS-6 windows: ANC for the most recent live birth and delivery for live births in the 5
years preceding the survey.

NOT IN THIS ROUND'S REPORT: demand for family planning satisfied (no unmet-need table),
postnatal checks (mother or newborn), low birth weight, zinc and ORS+zinc (Table 6.3
prints SRO and TRO only), anaemia in women (only children tested for haemoglobin in the
tables), HIV prevalence (no testing), maternal mortality, health insurance, ANC 4+ (no
visits table), ANC 8+, fully vaccinated by national schedule, neonatal mortality by
background characteristics (only the 5-year periods of Table 4.3).

Module-level workarounds (the shared engine is unchanged):
* Rotated-text pages are re-read from PyMuPDF words in reading order (read_pages()).
* A wrapped row label whose cells are split between its two printed lines is merged
  back into one row by x position (as senegal_dhs_2019).
* Table 6.1's national row prints its last figure (Effectif de naissances, 6391) on a
  line of its own after the table: it is put back on the row.
* All-suppressed rows without a label ("- * *", Table 7.3) are dropped.
* Table 7.1 (breastfeeding) is by age only: <2, 2-3, 4-5 months kept as age rows and the
  "< 6" row as the national figure.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, to_frame

SURVEY = "Senegal DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012/13"

HEADINGS = {
    "grande région": "zone",
    "grandes régions": "zone",
    "région": "zone",
    "quintile de bien-être": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "age de la mère à la naissance": "mother_age",
    "niveau d'instruction de la mère": "education",
    "groupe d'âges en mois": "age",
    "age en mois": "age",
    "age (en mois)": "age",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "période de collecte": "survey_period",
    "période d'enquête": "survey_period",
    "profil épidémiologique palustre": "malaria_endemicity_zone",
    "profil épidémio- logique palustre": "malaria_endemicity_zone",
}
WRAPPED = {"mère non interviewée et ne", "moyen ou plus gros que"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*S[ée]n[ée]gal)"

SPECS = [
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period (5)
    TableSpec("4.3", "Quotients de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\s+\(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    # Toute, moderne, Stér f, Pilule, DIU, Inj, Implant, Condom m, MAMA, Autre, trad,
    # Collier, Retrait, Autre, N'utilise pas, Total, Effectif (17)
    TableSpec("5.1", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, **_F),
    # Femmes: % SPN formé, % tétanos, % fer, Effectif | Naissances: % assisté formé,
    # % établissement, Effectif (7)
    TableSpec("6.1", "Indicateurs de santé maternelle", 7,
              [Col(0, "anc_skilled_provider", 3)], population=_W5, **_F),
    TableSpec("6.1", "Indicateurs de santé maternelle", 7,
              [Col(4, "skilled_birth_attendance", 6), Col(5, "facility_delivery", 6)],
              population=_LB5),
    # BCG, Penta 1-3, Polio 0-3, Rougeole, Fièvre jaune, Tous, Aucun, % carnet, Effectif (14)
    TableSpec("6.2", "Vaccinations selon certaines", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)],
              population=_CH, age_group="12-23 months"),
    # IRA: % traitement, Effectif | Fièvre: idem | Diarrhée: % traitement, % SRO, % TRO,
    # Effectif (8)
    TableSpec("6.3", "Traitement des Infections Respiratoires", 8,
              [Col(0, "ari_care_sought", 1)], population=_ARI, age_group="0-59 months"),
    TableSpec("6.3", "Traitement des Infections Respiratoires", 8,
              [Col(5, "diarrhoea_ors", 7)], population=_DIA, age_group="0-59 months"),
    # Non allaités, Exclusif, +eau, +liquides, +laits, +complément, Total, % allaités,
    # Effectif, % biberon, Effectif (11)
    TableSpec("7.1", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^mois\b", default_breakdown=("age", "Age en mois")),
    # T/A: <-3, <-2, moy | P/T: <-3, <-2, >+2, moy | P/A: <-3, <-2, >+2, moy | Effectif (12)
    TableSpec("7.3", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # Anémie, légère, modérée, sévère, Effectif (5)
    TableSpec("7.4", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months",
              header_end=r"^Caractéristique sociodémographique"),
    # (>=1, >1, moy.) x moustiquaire / MII / MILDA, Effectif (10)
    TableSpec("8.1", "Possession de moustiquaires par les ménages", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # % moustiquaire, % MII, % MILDA, % MII ou PID, Effectif | % MII (ménages MII), Effectif (7)
    TableSpec("8.4", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)], population=_ITN_CH, age_group="0-59 months"),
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
            continue                   # unlabelled all-suppressed row (Table 7.3)
        if l == "Ensemble 94.5 81.8 93 4200 50.5 71.3":
            l += " 6391"               # Table 6.1: last cell printed after the table
        if (re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]|^Calculé par", l)
                or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l))):
            l = "Note : " + l          # legend / footnote ends the table
        if (out and re.match(r"^Ensemble\d?\b", out[-1]) and _NUM_END.search(out[-1])
                and not _NUM_END.search(l) and not l.startswith("Note")):
            out.append("Note : (fin du tableau)")   # text after the Total row
        if out and re.fullmatch(r"(?:de )?la mère\d?|économique|mois|vivants|logique palustre", l) \
                and not _NUM_END.search(out[-1]) and len(out[-1]) < 45:
            out[-1] += " " + l         # group heading wrapped over two lines
            continue
        out.append(l)
    return out


_EBF_AGES = {"<2", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 7.1":
                if r["breakdown_value"] == "< 6":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            recs.append(r)
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2012": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2012_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 17.8,
    ("contraceptive_prevalence_modern", _CMW): 16.1,
    ("anc_skilled_provider", _W5): 94.5,
    ("skilled_birth_attendance", _LB5): 50.5,
    ("facility_delivery", _LB5): 71.3,
    ("vaccination_dtp3", _CH): 88.5,
    ("vaccination_mcv1", _CH): 77.8,
    ("fully_vaccinated_basic", _CH): 70.2,
    ("ari_care_sought", _ARI): 53.0,
    ("diarrhoea_ors", _DIA): 17.2,
    ("exclusive_breastfeeding", _EBF): 37.5,
    ("stunting", _ANTH): 18.7,
    ("wasting", _ANTH): 8.8,
    ("underweight", _ANTH): 15.7,
    ("anaemia_children", _AN_CH): 71.2,
    ("itn_household_ownership", "Households"): 72.8,
    ("itn_use_children", _ITN_CH): 45.8,
}

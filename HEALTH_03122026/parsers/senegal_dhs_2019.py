"""Senegal DHS 2019 report (ANSD, with MSAS and ICF) -> tidy health rows.

Official name: "Sénégal : Enquête Démographique et de Santé Continue (EDS-Continue)
2019 - Rapport sur les Indicateurs Clés" (sixth year of the continuous EDS, DHS-7;
published as the round's final report, DHS Program FR368). Fieldwork 2019 -> period
2019, reference_period "2019".

Source: ANSD's own file on ansd.sn (sites/default/files/2022-11/FR368_2.pdf, 208 pages
incl. questionnaires); see sources/senegal_dhs_2019.yaml.

This is a key-indicators style report: 19 numbered tables ("Tableau 7", "Tableau 10"...)
instead of the DHS chapter tables. Breakdowns as printed: Résidence, Région, Niveau
d'instruction, Quintile(s) de bien-être économique, age, ...

GEOGRAPHY: the continuous EDS 2019 sample is representative of 4 ZONES only, printed
under "Région" as Nord / Ouest / Centre / Sud (groups of the 14 administrative
regions). They are NOT the first-level admin unit, so they get breakdown `zone` (label
"Région" and values as printed) and geography "Total country"; no 14-region figures
exist for this round.

DHS-7 windows: ANC, delivery for births in the 5 years preceding the survey; postnatal
check of the mother for the most recent live birth in the 2 years.

NOT IN THIS ROUND'S REPORT: health insurance, postnatal check of the newborn, low birth
weight, anaemia (no tables in the KIR), HIV prevalence (no testing), maternal mortality
(no adult/maternal mortality chapter), ANC 8+ (DHS-7 stops at 4+), neonatal mortality
by background characteristics (only the 3 five-year periods of Tableau 9).

Module-level workarounds (the shared engine is unchanged):
* Five tables (7, 11, 13) are set as ROTATED TEXT on portrait pages, which the
  engine's reader returns scrambled: read_pages() re-reads every page from PyMuPDF
  words, turning rotated pages back into reading order.
* A row label wrapped over two lines ("Moyen/Secondaire" / "ou plus") sometimes has
  its cells split between the two printed lines; such pairs (second line starts in
  lower case, one of them carries numbers) are merged back into one row by x position.
* Thousands printed with a comma ("2,302") become "2.302" under the French decimal
  rule: rejoined.
* Tableau 14 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and
  the 0-5 row as the national figure.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, to_frame

SURVEY = "Senegal DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

HEADINGS = {
    "région": "zone",                       # 4 zones, not admin-1 regions (see docstring)
    "âge": "age",
    "âge de la mère à la naissance": "mother_age",
    "âge de l'enfant en mois": "age",
    "niveau d'instruction de la mère": "education",
    "quintiles de bien- être économique": "wealth_quintile",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique en mois 3": "birth_interval",   # spaced footnote marker
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
}
WRAPPED = {"moyen ou plus gros que", "mère non interviewée"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*S[ée]n[ée]gal)"

SPECS = [
    # N'importe quelle, moderne, F.stér, M.stér, Pilule, DIU, Inj, Impl, Condom m,
    # Pilule lendemain, MJF, MAMA, Une trad, Rythme, Retrait, Autre, N'utilise pas,
    # Total, Effectif (19)
    TableSpec("7", "Utilisation actuelle de la contraception selon certaines", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population=_CMW, sex="female", age_group="15-49"),
    # Non satisfaits, satisfaits (toutes, modernes), demande totale, Effectif,
    # % satisfaite (toutes, modernes)
    TableSpec("8", "Besoins et demande pour des services de planification", 7,
              [Col(6, "fp_demand_satisfied_modern", 4)],
              population=_CMW, sex="female", age_group="15-49"),
    # (années avant l'enquête) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("9", "Quotients de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    # Femmes (5 ans): % SPN formé, % 4+ visites, % protégée tétanos, Effectif |
    # Naissances (5 ans): % assisté formé, % établissement, Effectif |
    # Femmes (2 ans): % PNC 2 jours, Effectif (9)
    TableSpec("10", "Indicateurs de santé maternelle", 9,
              [Col(0, "anc_skilled_provider", 3), Col(1, "anc_4plus_visits", 3)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    TableSpec("10", "Indicateurs de santé maternelle", 9,
              [Col(4, "skilled_birth_attendance", 6), Col(5, "facility_delivery", 6)],
              population=_LB5),
    TableSpec("10", "Indicateurs de santé maternelle", 9,
              [Col(7, "postnatal_check_mother_2days", 8)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # BCG, HepB0, DTC 1-3, Polio 0-3, Pneumo 1-3, Rota 1-2, RR1, tous de base,
    # tous appropriés pour l'âge, aucun, Effectif | RR2, appropriés 24-35, Effectif (22)
    TableSpec("11", "Vaccinations par caractéristique", 22,
              [Col(4, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # IRA: % conseil/traitement, Effectif | Fièvre: idem | Diarrhée: % conseil, % SRO,
    # % zinc, % SRO+zinc, Effectif (9)
    TableSpec("12", "Traitement des Infections Respiratoires", 9,
              [Col(0, "ari_care_sought", 1)], population=_ARI, age_group="0-59 months"),
    TableSpec("12", "Traitement des Infections Respiratoires", 9,
              [Col(5, "diarrhoea_ors", 8), Col(6, "diarrhoea_zinc", 8),
               Col(7, "diarrhoea_ors_zinc", 8)], population=_DIA, age_group="0-59 months"),
    # T/A: <-3, <-2, moy, N | P/T: <-3, <-2, >+2, moy, N | P/A: <-3, <-2, >+2, moy, N (14)
    TableSpec("13", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=_ANTH, age_group="0-59 months"),
    # Non allaité, Exclusif, +eau, +liquides, +laits, +complément, Total, % allaité,
    # Effectif, % biberon, Effectif (11)
    TableSpec("14", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Âge en mois\b", default_breakdown=("age", "Âge en mois")),
    # % une moustiquaire, % MII, moy., moy. MII, Effectif, % 1/2 pers., % MII 1/2, Effectif
    TableSpec("15", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # Enfants: % MII, Effectif | ménages avec MII: % MII, Effectif | Femmes enceintes (x2)
    TableSpec("16", "Utilisation des Moustiquaires", 8,
              [Col(0, "itn_use_children", 1)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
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


def _prepare(lines):
    out = []
    for l in lines:
        if re.match(r"^[ÀA] suivre", l) or re.fullmatch(r"\d{1,3}", l):
            continue                   # continued marker / bare page number
        if re.fullmatch(r"(?:NSP/)?(?:Ne sait pas/)?[Mm]anquant(?: (?:\*|\d+))+", l):
            continue                   # all-suppressed "missing" row (Tableau 10 drops a cell)
        if re.match(r"^[A-Za-z]{2,6}\s?= [^\W\d_]", l) or (_FOOTNOTE_RE.match(l) and not _ROW_END.search(l)):
            l = "Note : " + l          # legend / footnote ends the table
        if out and re.fullmatch(r"de la mère\d?", l) and re.fullmatch(r"Niveau d.instruction\d?", out[-1]):
            out[-1] += " " + l
            continue
        out.append(l)
    return out


_EBF_AGES = {"0-1", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 14":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            recs.append(r)
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"senegal_dhs_2019": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Senegal", "senegal_dhs_2019_kir.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 25.5,
    ("fp_demand_satisfied_modern", _CMW): 52.6,
    ("anc_4plus_visits", _WOMEN_5Y): 55.5,
    ("skilled_birth_attendance", _LB5): 74.5,
    ("facility_delivery", _LB5): 80.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 92.1,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 77.4,
    ("stunting", _ANTH): 17.9,
    ("wasting", _ANTH): 8.1,
    ("exclusive_breastfeeding", _EBF): 40.8,
    ("itn_household_ownership", "Households"): 81.0,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 65.4,
}

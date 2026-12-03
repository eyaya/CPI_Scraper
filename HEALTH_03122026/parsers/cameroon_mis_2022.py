"""Cameroon MIS 2022 final report (INS, with PNLP and ICF) -> tidy health rows.

Official name: "Enquête sur les Indicateurs du Paludisme au Cameroun 2022"
(EIPC 2022), a Malaria Indicator Survey (survey_type "mis"). Implemented by the
Institut National de la Statistique (INS) in close collaboration with the
Programme National de Lutte contre le Paludisme (PNLP), with ICF (The DHS
Program). French edition of the final report (September 2023; an English
edition exists). Fieldwork 22 August - 1 December 2022, so period =
reference_period = "2022".

Source: the INS's own file (ins-cameroun.cm/wp-content/uploads/2025/06/
Cameroon-MIS-2022-Final-Report-FR-FINAL-14Sep2023-For-Web.pdf; see
sources/cameroon_mis_2022.yaml).

Geography: 12 survey regions printed under "Région" (the 10 regions, with
Douala and Yaoundé shown apart from Littoral and Centre) -> breakdown
`region`, as printed. Residence: Yaoundé/Douala / Autre urbain / Ensemble
urbain / Rural.

Topics: ITN household ownership (Table 3.1), children under 5 who slept under
an ITN (3.6), ANC from a skilled provider (3.9) and ANC 4+ visits (3.10), for
women with a live birth in the 2 years preceding the survey.

NOT IN THIS ROUND'S REPORT (a malaria indicator survey; nothing is derived):
anaemia (Table 4.10 prints only haemoglobin < 8.0 g/dl, not the anaemia
indicator), contraception, delivery care, postnatal care, vaccination,
diarrhoea / ARI treatment, nutrition, mortality, HIV, health insurance.
Malaria prevalence, fever treatment and IPTp are not schema topics.

Workarounds kept in this module (the shared engine is unchanged):
* Many table pages carry their text in a form PyMuPDF cannot read; the
  engine re-reads unrotated ones with pdfplumber. Table 3.10 sits on a
  LANDSCAPE page (/Rotate 270), which the engine leaves alone: such pages
  (fewer than 40 MuPDF words) are rebuilt here from pdfplumber characters
  turned back to reading order, then grouped by the engine's _group_lines.
* "Rang de naissance 2" carries a spaced footnote marker: listed as a heading.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Cameroon MIS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"
SURVEY_TYPE = "mis"

HEADINGS = {
    "rang de naissance 2": "birth_order",
    "âge à la naissance": "mother_age",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # % any net, % ITN, mean any net, mean ITN, N households, % 1 net per 2 persons (any, ITN),
    # N households with a de facto member
    TableSpec("3.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # all households: % any net, % ITN, N children | households with ITN: % ITN, N
    TableSpec("3.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
    # Doctor, Nurse/midwife, Auxiliary midwife, CHW, TBA, Other, No ANC, Total, % skilled, N women
    TableSpec("3.9", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ | months at first visit: No ANC, <4, 4-6, 7+,
    # DK, Total | N women, median months, N women with ANC
    TableSpec("3.10", "Nombre de visites prénatales et stade", 17,
              [Col(7, "anc_4plus_visits", 14)], population=_W2, **_F),
]


def _rotated_words(page) -> list[tuple]:
    """pdfplumber characters of a /Rotate 270 page as word boxes in reading
    order (text there runs bottom to top in display coordinates)."""
    H = page.height
    lines: dict[float, list] = {}
    for c in page.chars:
        b = (H - c["bottom"], c["x0"], H - c["top"], c["x1"], c["text"])
        yc = (b[1] + b[3]) / 2
        key = next((k for k in lines if abs(k - yc) <= 1.5), yc)
        lines.setdefault(key, []).append(b)
    words = []
    for bs in lines.values():
        bs.sort(key=lambda b: b[0])
        cur = None
        for b in bs:
            if b[4].isspace():
                if cur:
                    words.append(cur)
                cur = None
                continue
            if cur and b[0] - cur[2] <= 1.0:
                cur = (cur[0], min(cur[1], b[1]), b[2], max(cur[3], b[3]), cur[4] + b[4])
            else:
                if cur:
                    words.append(cur)
                cur = b
        if cur:
            words.append(cur)
    return words


def read_pages(path: str) -> list[list[str]]:
    import pdfplumber
    import pymupdf
    pages = read_pdf_lines(path, lang="fr")
    with pymupdf.open(path) as doc:
        weak = [i for i, p in enumerate(doc) if p.rotation == 270 and len(p.get_text("words")) < 40]
    if weak:
        with pdfplumber.open(path) as pdf:
            for i in weak:
                ws = _rotated_words(pdf.pages[i])
                if len(ws) >= 40:
                    pages[i] = [_FR_DECIMAL.sub(r"\1.\2", l)
                                for l in _group_lines(ws, merge_thousands=True)]
    return pages


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"cameroon_mis_2022": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Cameroon", "cameroon_mis_2022_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", "Households"): 72.3,
    ("itn_use_children", _ITNC): 57.5,
    ("anc_skilled_provider", _W2): 88.7,
    ("anc_4plus_visits", _W2): 64.6,
}

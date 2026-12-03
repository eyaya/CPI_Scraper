"""Benin DHS 2001 final report (INSAE, now INStaD, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé, Bénin 2001" (EDSB-II), DHS-4,
report in French (2002). Implemented by the Institut National de la Statistique
et de l'Analyse Économique (INSAE, Ministère Chargé du Plan, de la Prospective
et du Développement; now INStaD) with ORC Macro (MEASURE DHS+). Fieldwork
August - November 2001, so period = 2001, reference_period = "2001".

Source: INSAE's own file on its former domain insae-bj.org
(/2012/jupiter/metho/Enquêtes/EDS/EDSB2/Rapport EDSB-2.pdf), retrieved from a
Wayback `id_` capture (see sources/benin_dhs_2001.yaml).

Geography: the six départements of the time printed under "Département" ->
breakdown `region`; Atlantique is printed three ways ("Ensemble Atlantique" =
the département incl. Cotonou, "Atlantique" = without Cotonou, "Cotonou"), all
kept as printed. Residence: Ensemble urbain / Cotonou / Autres villes / Rural.

Topics and tables (DHS-4 numbering of this report):
  5.5  CPR any / modern, currently married women (section FEMMES EN UNION;
       the men's section is not read)
  8.1  NMR by 5-year period (0-4 row = the 5-year national rate)
  8.3 / 8.4  NMR, 10-year period, by background
  9.2  ANC 4+ visits by residence (transposed: "4 ou plus" read directly)
  9.7  low birth weight (<2.5 kg, measured) among ALL live births in the 5
       years (births not weighed are in the denominator, as printed)
  9.8  postnatal check within 2 days, women whose most recent birth was not
       delivered in a health facility
  9.10 DTP3, measles, all basic vaccinations
  9.12 ARI: % treated at a health centre or by a health worker
  9.15 children under five who slept under an insecticide-treated net the
       night before the survey (children of interviewed women)
  9.20 diarrhoea: ORS packets
  10.2 exclusive breastfeeding (<2, 2-3, 4-5 month rows; "<6" = national)
  10.10 / 10.11 anaemia, children 6-59 months / women 15-49
  10.13 stunting / wasting / underweight (de facto children, NCHS/CDC/WHO)

NOT IN THIS ROUND'S REPORT (nothing is derived):
* ANC from a skilled provider, facility delivery, skilled birth attendance:
  Tables 9.1, 9.5 and 9.6 print one column per provider / place but no
  "skilled" or "health facility" summary column;
* demand satisfied by modern methods - Table 7.3 prints any-method only;
* ITN household ownership - Table 9.14 prints ownership of any net;
* maternal mortality (no sibling-survival module), HIV (no testing), health
  insurance, overweight, zinc, newborn postnatal check.

Workarounds kept in this module (the shared engine is unchanged), as in
benin_dhs_2011.py: landscape tables drawn SIDEWAYS on unrotated pages are
rebuilt from PyMuPDF words turned back to reading order; "À suivre" closes a
table page; footnote markers alone on a line end the table; wrapped group
headings are joined.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re
from collections import Counter

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Benin DHS 2001"
REFERENCE_PERIOD = "2001"
PERIOD = "2001"

HEADINGS = {
    "taille à la naissance": "size_at_birth",
    "consommation de tabac/ cigarettes": "smoking_status",
    "grossesse/allaitement": "maternity_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "age (en années)": "age",
    "type de diarrhée": "diarrhoea_type",
    "consommation de tabac/ cigarettes par le mère": "smoking_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "interview de la mère": "mother_interview_status",
    "utilisation de cigarettes": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "lieu d'accouchement": "place_of_delivery",
    "département": "region",
    "utilise diu": "using_iud",
    "statut de grossesse/ allaitement au sein": "maternity_status",
    "statut de grossesse/allaitement au sein": "maternity_status",
    "âge de la mère": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "groupe d'âges": "age",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "sexe de l'enfant": "sex",
    "carnet de vaccination": "vaccination_card",
    "nombre de visites prénatales": "anc_visits",
    "maternité": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "utilise un diu": "using_iud",
    "statut tabagique de la mère": "smoking_status",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
    "département": "region",
    "éducation": "education",
    "âge de l'enfant en mois": "age",
    "nombre d'enfants en vie": "living_children",
    "enfants nés vivants": "children_ever_born",
    "age (en années)": "age",
    "ethnie": "ethnicity",
    "religion": "religion",
}
WRAPPED = {"secondaire ou", "ensemble", "enfants des mères non enquêtées"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 whose most recent live birth in the 5 years preceding the survey was "
        "delivered outside a health facility")
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ITN = "Children under age 5 of interviewed women"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
# last header line of most tables: "socio-démographique <column words>"
_SD = r"^socio-?\s?d[ée]mographique\s"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implant, M.condom, Diaphragm, Foam, LAM,
    # Any trad, Periodic abst, Withdrawal, Other, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 18,
              [Col(0, "contraceptive_prevalence_any", 17), Col(1, "contraceptive_prevalence_modern", 17)],
              sections={"FEMMES EN UNION": _CMW}, skip_sections=("HOMMES EN UNION",),
              header_end=_SD, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Taux de mortalité des enfants", 5, _NMR, population=_NMR5,
              header_end=r"^précédant l.enquête néonatale",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("8.3", "Mortalité des enfants par caractéristiques socio-économiques", 5, _NMR,
              population=_NMR10, header_end=r"^socio-économique néonatale"),
    TableSpec("8.4", "Mortalité des enfants par caractéristiques démographiques", 5, _NMR,
              population=_NMR10, header_end=r"^socio-démographique néonatale"),
    # Caesarean | weight: not weighed, <2.5, 2.5+, DK, Total | size: very small, smaller,
    # average+, DK, Total | N births
    TableSpec("9.7", "Caractéristiques de l", 12, [Col(2, "low_birth_weight", 11)],
              population=_LB5, header_end=r"^démographique riennes"),
    # Within 2 days, 3-6 days, 7-41 days, DK, Not examined, Total, N
    TableSpec("9.8", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, header_end=_SD, **_F),
    # BCG, DTCoq 1-3, Polio 0-3, Measles, All, None, % card, N
    TableSpec("9.10", "Vaccinations selon les caract", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_CH, age_group="12-23 months", header_end=_SD),
    # % ARI, N, % treated at health centre / by health worker, N with ARI
    TableSpec("9.12", "Prévalence et traitement des infections respiratoires", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months",
              header_end=_SD),
    # Usually sleeps under net, Slept under net, Net treated at purchase, Treated after
    # purchase, Slept under treated net last night, N children
    TableSpec("9.15", "Pourcentage des enfants de moins de cinq ans qui dorment", 6,
              [Col(4, "itn_use_children", 5)], population=_ITN, age_group="0-59 months",
              header_end=_SD),
    # Taken to health centre, ORS packets, Home solution, ORS or home, Increased fluids,
    # ORT or increased, Pills/syrup, Injection, Drip, Home remedy/other, Missing, None, N
    TableSpec("9.20", "Traitement de la diarrhée", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months", header_end=_SD),
    # Not bf, Exclusive, +water, +water-based liquids, +other milk, +complementary, Total,
    # N youngest <3 living with mother, % bottle, N all <3
    TableSpec("10.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              header_end=r"^mois au sein\b", default_breakdown=("age", "Âge en mois")),
    # Any anaemia, mild, moderate, severe, N
    TableSpec("10.10", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months", header_end=_SD),
    TableSpec("10.11", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, header_end=_SD, **_F),
    # HAZ <-3, <-2, WHZ <-3, <-2, WAZ <-3, <-2, N
    TableSpec("10.13", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months", header_end=_SD),
]

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label


def read_pages(path: str) -> list[list[str]]:
    """read_pdf_lines(lang="fr"), then rebuild any page whose text runs in more
    than one direction: drop the vertical chapter sidebar and turn a table
    drawn sideways on an unrotated page back to reading order."""
    import pymupdf
    pages = read_pdf_lines(path, lang="fr")
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            lines, chars = [], Counter()
            for b in p.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    dr = tuple(round(x) for x in l["dir"])
                    n = sum(len(s["text"].strip()) for s in l["spans"])
                    lines.append((dr, l["bbox"], n))
                    chars[dr] += n
            if not chars or (len([d for d, c in chars.items() if c]) < 2 and (1, 0) in chars):
                continue
            main = chars.most_common(1)[0][0]
            side = [pymupdf.Rect(bb) for dr, bb, n in lines if dr != main and n]
            words = [w for w in p.get_text("words")
                     if not any(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) in r for r in side)]
            # a landscape table drawn sideways on an unrotated page: turn the
            # word boxes so that lines run left to right again
            W, H = p.rect.width, p.rect.height
            if main == (0, -1):      # text runs bottom to top
                words = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in words]
            elif main == (0, 1):     # text runs top to bottom
                words = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in words]
            if len(words) >= 40:
                pages[i] = [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(words, merge_thousands=True)]
    # "À suivre…" (to be continued) closes a table page like a note does
    pages = [["Note : à suivre" if _SUIVRE.match(l) else l for l in pg] for pg in pages]
    return [_join_headings(_merge_split_rows(_fix_lines(pg))) for pg in pages]


def _fix_lines(lines: list[str]) -> list[str]:
    """"Tableau12.2" -> "Tableau 12.2"; a footnote marker printed on its own
    line ("1" / "Calculé par ...") makes its text a "Note :" line, so it ends
    the table - unless table rows follow within three lines, in which case the
    marker belongs to a group heading ("3" / "Intervalle intergénésique") and
    is dropped."""
    out: list[str] = []
    for k, l in enumerate(lines):
        l = re.sub(r"^Tableau(?=\d)", "Tableau ", l)
        l = re.sub(r"(?<=\s)na-(?=\s|$)", "na", l)      # "na-" = not applicable
        # a "<0.1" cell is a bound, not a value: not emitted (read like "*")
        l = re.sub(r"(?<=\s)<0\.\d(?=\s|$)", "*", l)
        if re.fullmatch(r"[`'’´]+", l.strip()):           # stray accent mark
            continue
        if out and re.fullmatch(r"\d{1,2}", out[-1]) and re.match(r"[A-ZÀ-Ý]", l):
            rows_follow = any(len(t := x.split()) >= 4 and all(_NUMTOK.match(y) for y in t[-3:])
                              for x in lines[k + 1:k + 4])
            out[-1] = l if rows_follow else f"Note : {l}"
            continue
        if (len(out) > 1 and re.fullmatch(r"\d{1,2}", out[-1]) and l[:1].islower()
                and not re.search(r"\d\)?$", out[-2])):
            out[-1] = l       # footnote marker between the two halves of a heading
            continue
        out.append(l)
    return out


_NUMTOK = re.compile(r"^\(?-?\d[\d.,]*\)?$|^\*$")


def _split_text_nums(line: str):
    """("cigarettes", "7903") for a line of words followed by numbers, else None."""
    toks = line.split()
    k = len(toks)
    while k > 0 and _NUMTOK.match(toks[k - 1]):
        k -= 1
    if k == 0 or k == len(toks) or any(re.search(r"\d", t) for t in toks[:k]):
        return None
    return " ".join(toks[:k]), " ".join(toks[k:])


def _merge_split_rows(lines: list[str]) -> list[str]:
    """A two-line row label printed vertically centred splits the row in three:
    "Ne fume pas des" / "57.6 25.6 30.2 1.8" / "cigarettes 7903". Rebuild it as
    "Ne fume pas des cigarettes 57.6 25.6 30.2 1.8 7903"."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if (out and i + 1 < len(lines) and l.split() and all(_NUMTOK.match(t) for t in l.split())
                and not any(_NUMTOK.match(t) for t in out[-1].split())
                and (m := _split_text_nums(lines[i + 1]))
                and m[0][:1].islower()):
            out[-1] = f"{out[-1]} {m[0]} {l} {m[1]}"
            i += 2
            continue
        out.append(l)
        i += 1
    return out


_HMAP = {**ENGINE_HEADINGS, **HEADINGS}
_FOOTMARK = re.compile(r"(?<=[^\W\d_])\d+(?:,\d+)*$")   # "en mois3"


def _join_headings(lines: list[str]) -> list[str]:
    """Join a group heading wrapped over two label-only lines when the first
    half is itself a heading ("Niveau d’instruction" + "de la mère") or ends
    in a hyphen ("Quintiles de bien-" + "être économique"); otherwise the
    engine takes the first half and rejects the second."""
    out: list[str] = []
    for l in lines:
        if out and not re.search(r"\d", _FOOTMARK.sub("", l)) and not re.search(r"\d\S*$", out[-1]):
            prev = out[-1]
            for joined in (prev + l, prev + " " + l):
                if _norm_heading(joined) in _HMAP and _norm_heading(l) not in _HMAP:
                    out[-1] = joined
                    break
            else:
                out.append(l)
            continue
        out.append(l)
    return out


def _rec(topic, population, value, table_ref, code, unit="percent", sex="total",
         age_group="Total", breakdown=None, ci=(None, None)):
    slug, label, val = breakdown or ("total", "Total", "Total")
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
            "geography": "Total country", "value": value, "unit": unit,
            "ci_low": ci[0], "ci_high": ci[1], "base_n": None, "flag": "",
            "table_ref": table_ref, "series_code": code}




_ANC4_LINE = re.compile(r"^4 ou plus ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$")
_ANC4_RES = ["Ensemble urbain", "Cotonou", "Autres villes", "Rural", None]


def _direct(pages):
    """ANC 4+ read off the transposed Table 9.2 (columns: Ensemble urbain,
    Cotonou, Autres villes, Rural, Ensemble)."""
    extra = []
    for lines in pages:
        if not any(l.startswith("Tableau 9.2 Nombre de visites prénatales") for l in lines):
            continue
        for l in lines:
            if (m := _ANC4_LINE.match(l)):
                for v, col in zip(m.groups(), _ANC4_RES):
                    bd = ("residence", "Milieu de résidence", col) if col else None
                    extra.append(_rec("anc_4plus_visits", _W5, float(v), "Table 9.2",
                                      "T9.2:4+", sex="female", age_group="15-49", breakdown=bd))
    if len(extra) != 5:
        raise ValueError(f"Table 9.2 direct read failed: {len(extra)} rows")
    return extra


_EBF_ROWS = {"<2", "2-3", "4-5", "<6"}


_FOOTLINE = re.compile(r"^\d{1,2} [A-ZÀ-Ý]\S* \D.{30,}[^\d\s)]$")


def _footnotes(lines: list[str]) -> list[str]:
    """A footnote such as "1 Y compris les femmes ..." (one-letter first word,
    which the engine's footnote pattern misses) closes the table."""
    out: list[str] = []
    for k, l in enumerate(lines):
        if l.startswith("Enfants des mères enquêtées "):
            # rows printed without a group heading (anaemia / nutrition tables)
            out.append("Statut d'interview de la mère")
        out.append(f"Note : {l}" if _FOOTLINE.match(l) else l)
        # a table that ends on its "Ensemble" row and runs straight into the
        # text (a sub-section title or a paragraph) is closed there
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        if (_ENSEMBLE_ROW.match(l)
                and (_SUBSECTION.match(nxt) or (len(nxt) > 60 and not re.search(r"\d\)?$", nxt)))):
            out.append("Note : (end of table)")
    return out


_ENSEMBLE_ROW = re.compile(r"^Ensemble(?: \(?[\d.]+\)?| \*){3,}$")
_SUBSECTION = re.compile(r"^\d{1,2}\.\d{1,2}(?:\.\d{1,2})? [A-ZÀ-Ý]")


def parse_records(local_path: str) -> list[dict]:
    pages = [_footnotes(pg) for pg in read_pages(local_path)]
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 10.2":
                if r["breakdown_value"] not in _EBF_ROWS:
                    continue
                if r["breakdown_value"] == "<6":
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
            if r["table_ref"] == "Table 8.4" and r["breakdown"] == "total":
                continue          # same national row as Table 8.3
            if r["breakdown"] != "total":
                r["breakdown_value"] = _UNWRAP.sub(r"\1", r["breakdown_value"])
                if r["breakdown"] == "region":
                    r["geography"] = r["breakdown_value"]
            if _GLUED_INSIDE.search(r["breakdown_value"]):
                raise ValueError(f"{r['table_ref']}: numbers inside label {r['breakdown_value']!r}")
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"benin_dhs_2001": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Benin", "benin_dhs_2001_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 18.6,
    ("contraceptive_prevalence_modern", _CMW): 7.2,
    ("anc_4plus_visits", _W5): 61.6,
    ("neonatal_mortality_rate", _NMR10): 41.4,
    ("low_birth_weight", _LB5): 7.7,
    ("postnatal_check_mother_2days", _PNC): 12.2,
    ("vaccination_dtp3", _CH): 72.5,
    ("vaccination_mcv1", _CH): 68.0,
    ("fully_vaccinated_basic", _CH): 59.0,
    ("ari_care_sought", _ARI): 29.3,
    ("itn_use_children", _ITN): 7.4,
    ("diarrhoea_ors", _DIAR): 23.3,
    ("exclusive_breastfeeding", _EBF): 37.9,
    ("anaemia_children", _ANC): 81.9,
    ("anaemia_women", _ANW): 64.3,
    ("stunting", _ANTH): 30.7,
    ("wasting", _ANTH): 7.5,
    ("underweight", _ANTH): 22.9,
}

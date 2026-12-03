"""Congo DHS 2011-12 final report (CNSEE, with the Ministry of Health and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Congo (EDSC-II)
2011-2012", Centre National de la Statistique et des Études Économiques
(CNSEE, now the Institut National de la Statistique, INS) with the Ministère
de la Santé et de la Population and ICF International (2013). French-language
report, DHS-6. Fieldwork September 2011 - February 2012 -> period 2011,
reference_period "2011/12".

SOURCE: the CNSEE's own copy, cnsee.org/pdf/EDSC2012.pdf (Wayback `id_`
capture, 2013-11-13; every capture 2013-2017 has the same digest). It is the
same 454-page FR267 file as the DHS Program's, but DAMAGED: pages 158-171
(Tables 9.4 - 9.13: tetanus, place of delivery, assistance at delivery,
postnatal care, fistula) carry text from other pages or none at all, in both
MuPDF and pdfminer. Those tables are therefore not read; the rest of the file
is intact. The INS's current site (ins-congo.cg) lists only the EDSC-III 2025
key indicators. See sources/congo.yaml.

DHS-6 windows: ANC (most recent birth), delivery and birth weight for the 5
years preceding the survey; postnatal checks for the most recent birth in
the 2 years. Geography: the 12 départements (heading "Département") ->
breakdown `region`.

Topics: CPR any/modern (7.4), demand satisfied by modern methods (7.8,
currently married women), neonatal mortality (13.1 by 5-year period; 13.2
socio-economic and 13.3 demographic characteristics, 10-yr), ANC skilled
(9.1), ANC 4+ (9.2, by residence only), low birth weight (10.1), DTP3, measles, all basic vaccinations (10.3), ARI care
sought (10.5), ORS (10.8), stunting / wasting / overweight / underweight
(11.1), exclusive breastfeeding (11.3, by age only), anaemia children/women
(11.6, 11.10), ITN ownership and children under ITN (12.1, 12.4: the round's
ITN is the long-lasting net, MIILDA, as printed), MMR (14.3, 7 years
preceding the survey, no CI printed).

NOT READ FROM THE SOURCE FILE: facility delivery (9.6), skilled birth
attendance (9.7), PNC within 2 days mother/newborn (9.8, 9.10) - their pages
are damaged in the CNSEE copy (the ICF copy, FR267, prints them intact).

NOT IN THIS ROUND'S REPORT: HIV prevalence (no HIV testing in EDSC-II; HIV
was measured by the separate 2009 ESISC); zinc and ORS+zinc for diarrhoea
(not tabulated); ANC 8+; fully vaccinated per the national schedule (only
"Tous les vaccins" = basic); health insurance (Tables 3.8.1/3.8.2 print each
insurance type and "Aucune", no "any insurance" column; 100 - "Aucune" would
be derived).

Workarounds kept in this module (the shared engine is unchanged):
* Landscape tables (7.4, 10.3, 10.8, ...) are typeset as ROTATED TEXT on
  /Rotate 0 pages: those pages are re-read from the rotated words.
* Table 9.2 is transposed (rows = visit counts, columns = Urbain/Rural/
  Ensemble) and set beside body text: its "4+" and "Effectif de femmes"
  lines are read directly.
* Table 11.3 (breastfeeding) is by age only: exclusive breastfeeding kept for
  0-1, 2-3, 4-5 months; the "0-5" row is the Total.
* Table 7.8 prints FEMMES EN UNION / NOT IN UNION / ALL WOMEN blocks: only the
  currently-married block is kept (the brief's SDG 3.7.1 population).
* Footnote markers printed on their own line ("1" above the footnote text)
  end a table; inside a wrapped heading they are dropped. MMR (Table 14.3) is
  read from its summary line. Table 13.3's "Taille à la naissance" rows are
  5-year rates (footnote 3) in a 10-year table: dropped.
* The département is printed both "Lekoumou" and "Lékoumou": geography is
  always "Lékoumou" (breakdown_value stays as printed).

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Congo DHS 2011"
REFERENCE_PERIOD = "2011/12"
PERIOD = "2011"

HEADINGS = {
    "combustible pour cuisiner": "cooking_fuel",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "consommation de tabac/cigarettes": "smoking_status",
    "département": "region",
    "quintiles de bien- être économique": "wealth_quintile",
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "âge (en années)": "age",
    "interview de la mère": "mother_interview_status",
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "utilise un diu": "using_iud",
    "type de diarrhée": "diarrhoea_type",
}
WRAPPED = {"établissement de", "mère non interviewée", "moyen ou plus gros", "ne sait pas/",
           "secondaire 2nd cycle", "ensemble des femmes", "en surpoids/ obèse"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_MW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EBF = "Youngest children age 0-5 months living with their mother"
_MMR_POP = "Live births in the 7 years preceding the survey"

# The default header end also matches a caption line wrapping at
# "caractéristiques sociodémographiques, Congo 2011-2012": exclude the comma.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"
_HDR2 = r"^Caractéristique sociodémographique\b"     # one-line header (10.1, 10.8)

SPECS = [
    # Any, Modern, F.ster, Pill, Inj, Impl, M.condom, F.condom, Other modern, Trad, Rythme,
    # Retrait, Autre, N'utilise pas, Total, N femmes
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              population=_MW, header_end=_HDR, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied,
    # % satisfied by modern methods, N women
    TableSpec("7.8", "Besoins en matière de planification familiale", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              sections={"FEMMES EN UNION": _MW},
              skip_sections=("FEMMES QUI NE SONT PAS ACTUELLEMENT EN UNION", "ENSEMBLE DES FEMMES"),
              header_end=_HDR, **_F),
    # Period label (years + calendar years): NN, PNN, 1q0, 4q1, 5q0
    TableSpec("13.1", "Quotients de mortalité des enfants de moins", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    # 10-year rates, no Total row
    TableSpec("13.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^socio-?économique\b", paren_flag="based on 250-499 unweighted children"),
    TableSpec("13.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^démographique\b", paren_flag="based on 250-499 unweighted children"),
    # Médecin, Sage-femme, Assistante, Infirmière, Autre/Manquant, Pas de soins, Total,
    # % prestataire formé, N femmes
    TableSpec("9.1", "Soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, header_end=_HDR, **_F),
    # % poids déclaré | <2.5 kg, 2.5+, Total, N avec poids | Très petit, Plus petit, Moyen+, NSP,
    # Total, N naissances
    TableSpec("10.1", "Taille et poids de l", 11, [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight",
              header_end=_HDR2),
    # BCG, DTCoq 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, Fièvre jaune,
    # Hépatite/Hib 1-3, % carnet, N enfants
    TableSpec("10.3", "Vaccinations selon certaines", 17,
              [Col(3, "vaccination_dtp3", 16), Col(8, "vaccination_mcv1", 16),
               Col(9, "fully_vaccinated_basic", 16)],
              population="Children age 12-23 months", age_group="12-23 months", header_end=_HDR),
    # % IRA, N enfants | % conseils/traitement, % antibiotiques, N avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # % conseils/traitement, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides,
    # comprimés/sirops, injection, autre, manquant, aucun, N avec diarrhée
    TableSpec("10.8", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR2),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | N enfants
    TableSpec("11.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=_HDR),
    # Non allaités, Exclusif, +eau, +liquides non lactés, +autres laits, +compléments, Total,
    # % allaités, N derniers-nés | % biberon, N (rows: age in months)
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, N
    TableSpec("11.6", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=_HDR),
    TableSpec("11.10", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", header_end=_HDR, **_F),
    # % any net, % MIILDA, avg any, avg MIILDA, N hh | 1 per 2 persons: any, MIILDA, N hh
    TableSpec("12.1", "Possession de moustiquaires", 8, [Col(1, "itn_household_ownership", 4)],
              population="Households", header_end=_HDR),
    # % any net, % MIILDA, N children | in hh with MIILDA: % MIILDA, N
    TableSpec("12.4", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=_HDR),
]

_NO_TOTAL = {"13.1", "13.2", "13.3"}      # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}
_MMR_RE = re.compile(r"Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$")


def _rotated_pages(path: str) -> dict[int, list[str]]:
    """Lines of pages whose text is typeset rotated (landscape tables on
    /Rotate 0 pages), rebuilt in reading order."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    out = {}
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                continue
            blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
            dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                                       for b in blocks for l in b.get("lines", []))
            if not dirs:
                continue
            d = dirs.most_common(1)[0][0]
            if d not in ((0, -1), (0, 1)):
                continue
            H, W = p.rect.height, p.rect.width
            ws = []
            for w in p.get_text("words"):
                if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
                    continue   # page header/footer printed horizontally
                x0, y0, x1, y1 = w[:4]
                ws.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                          else (y0, W - x1, y1, W - x0, w[4]))
            out[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]
    return out


def _join_headings(lines: list[str]) -> list[str]:
    """A heading that is itself a known heading AND the start of a longer one
    ("Niveau d'instruction" / "de la mère"): join them."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    for s in lines:
        if out and out[-1].endswith("-") and _norm_heading(out[-1] + s) in hmap:
            out[-1] = out[-1] + s          # "Quintiles de bien-" / "être économique"
        elif out and _norm_heading(out[-1]) in hmap and _norm_heading(out[-1] + " " + s) in hmap:
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def _line(s: str) -> str:
    if re.match(r"^.{0,3}À suivre", s, re.I):
        return "Note : à suivre"            # landscape page break inside a table
    if re.match(r"^[A-Z][A-Za-z/]{1,8} [:=] [A-ZÀ-Þ]", s):
        return "Note : " + s                # abbreviation key
    if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
        return "Note : " + s                # footnote the engine misses ("1 Y compris ...")
    return s


def _lone_markers(lines: list[str]) -> list[str]:
    """A footnote marker printed on its own line: inside a wrapped heading
    ("Intervalle avec la naissance" / "2" / "précédente") or of the Total
    row ("2" / "Ensemble 13.7 ...") it is dropped; above
    the footnote text it ends the table."""
    out = []
    for i, s in enumerate(lines):
        if re.fullmatch(r"\d", s):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt[:1].islower() or nxt.startswith("Ensemble "):
                continue                    # marker of a heading or of the Total row
            s = "Note : " + s
        out.append(s)
    return out


def _edit_ebf(pages):
    """Table 11.3: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.3", "Type d", 1, []))[0]
    out, body = pages[pi][:li + 1], False
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.match(r"^\d+-\d+$", age) and len(s.split()) > 5:
            body = True
            if age == "0-5":
                out.append("Ensemble " + s.split(" ", 1)[1])
            elif age in _EBF_AGES:
                out.append(s)
            continue
        out.append(s)
    if not body:
        raise ValueError("Table 11.3: no age rows found")
    pages[pi] = out


def _edit_total_7_8(pages):
    """Table 7.8: the currently-married Total is printed "Ensemble des femmes" /
    "en union <numbers>": make it the engine's "Ensemble" row."""
    pi, li = _table_pages(pages, TableSpec("7.8", "Besoins en matière de planification familiale", 1, []))[0]
    lines = pages[pi]
    for i in range(li, len(lines) - 1):
        if lines[i] == "Ensemble des femmes" and lines[i + 1].startswith("en union "):
            pages[pi] = lines[:i] + ["Ensemble " + lines[i + 1][len("en union "):]] + lines[i + 2:]
            return
    raise ValueError("Table 7.8: 'Ensemble des femmes en union' row not found")


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    for i, lines in _rotated_pages(local_path).items():
        pages[i] = lines
    pages = [_join_headings(_lone_markers([_line(s) for s in p])) for p in pages]
    _edit_ebf(pages)
    _edit_total_7_8(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown=("total", "Total", "Total"),
         sex="total", age_group="Total", unit="percent", base=None):
    slug, label, bval = breakdown
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2 (transposed, by residence, beside body text): '4+' and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:li + 60]
    if not any(s.endswith("Visites prénatales Urbain Rural Ensemble") for s in lines):
        raise ValueError("Table 9.2: column header Urbain / Rural / Ensemble not found")
    four = [m for s in lines if (m := re.fullmatch(r"4\+ ([\d.]+) ([\d.]+) ([\d.]+)", s))]
    num = [m for s in lines if (m := re.search(r"Effectif de femmes (\d+) (\d+) (\d+)$", s))]
    if len(four) != 1 or len(num) != 1:
        raise ValueError("Table 9.2: '4+' / 'Effectif de femmes' lines not found exactly once")
    cols = [("residence", "Résidence", "Urbain"), ("residence", "Résidence", "Rural"),
            ("total", "Total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, float(v), "9.2", "T9.2:4plus", bd,
                 base=float(n), **_F)
            for bd, v, n in zip(cols, four[0].groups(), num[0].groups())]


def _mmr(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("14.3", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 40]:
        if m := _MMR_RE.search(s):
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "14.3",
                         "T14.3:mmr", sex="female", unit="per_100000_live_births")]
    raise ValueError("Table 14.3: MMR line not found")


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        for r in got:
            if r["table_ref"] == "Table 13.3" and r["breakdown"] == "size_at_birth":
                continue        # 5-year rates (footnote 3) in a 10-year table
            if r["geography"] == "Lekoumou":
                r["geography"] = "Lékoumou"     # printed with and without the accent
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"congo_dhs_2011": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Congo", "congo_dhs_2011_12_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _MW): 20.0,
    ("anc_4plus_visits", _WOMEN_LB5): 78.9,
    ("stunting", "Children under age 5 (de facto, measured)"): 24.4,
    ("wasting", "Children under age 5 (de facto, measured)"): 5.9,
    ("underweight", "Children under age 5 (de facto, measured)"): 11.6,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 54.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 66.7,
    ("itn_household_ownership", "Households"): 26.6,
    ("maternal_mortality_ratio", _MMR_POP): 426.0,
}

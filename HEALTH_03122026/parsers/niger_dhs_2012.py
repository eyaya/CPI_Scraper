"""Niger DHS 2012 final report (INS, with ICF International) -> tidy health rows.

Source: "Enquête Démographique et de Santé et à Indicateurs Multiples du
Niger 2012" (EDSN-MICS IV) final report, Institut National de la Statistique
(INS) and ICF International, September 2013, INS's own copy
(stat-niger.org/wp-content/uploads/2020/06/EDS_MICS_IV_Niger_2012.pdf;
= DHS Program FR277). French. Fieldwork 10 February - 24 June 2012 ->
period 2012, reference_period "2012". See sources/niger.yaml.

This is Niger's most recent DHS: the DHS Program lists no later DHS round
(only a 2021 Malaria Indicator Survey). INS's ENAFEME 2021 is a DHS-style
fertility/child-mortality survey, not an EDS; it is built as niger_enafeme_2021.

DHS-6 layout: ANC, delivery and birth weight are for births in the 5 years
preceding the survey (ANC for the most recent birth); postnatal checks for the
most recent birth in the 2 years. The round tested for HIV (Chapter 15) and
has a maternal mortality table (13.3, 7-year period, with CI).

NOT IN THIS ROUND: ANC 8+ visits, the national-schedule vaccination
indicator, ORS+zinc, and health insurance coverage (Tables 3.8.1/3.8.2 print
insurance types and "Aucune" but no "any insurance" column; 100 - "none" is
not derived). Child mortality by background (12.2, 12.3) is for the 10 years
preceding the survey and has no Total row; the national 5-year NMR is the
"0-4" row of Table 12.1 (whose page interleaves a text column, so it is read
with a regex).

Report-specific handling (shared engine unchanged), in read_pages():
* landscape tables printed with ROTATED TEXT on unrotated pages are re-read
  with word coordinates turned 90 degrees (engine's _group_lines).
* a chapter tab printed before a title is stripped; footnote numbers printed
  on their own line are attached to their text (and end the table like a
  note); "na-" and "-" cells read as "na"; split labels are re-joined.
* Table 8.2 (ANC visits) is printed by residence only, transposed: the "4+"
  row and "Effectif de femmes" are read directly.
* Table 11.2 (breastfeeding) is by age only: exclusive breastfeeding is kept
  for the 0-1, 2-3, 4-5 month rows and the "0-5" row (emitted as the Total).
* HIV tables print "Ensemble 15-49", then men-only "50-59" / "Ensemble 15-59":
  the first is the Total, the 15-59 block is dropped. 15.3 and 15.5 repeat
  15.4's national totals; their Total rows are read but not emitted.
* Table 12.3 "Taille à la naissance" rows are 5-year rates in a 10-year table:
  not emitted.
"""
from __future__ import annotations

import re

from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table,
                         read_pdf_lines, to_frame)

SURVEY = "Niger DHS 2012"
REFERENCE_PERIOD = "2012"
PERIOD = "2012"

HEADINGS = {
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "maternity_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "utilise un diu": "using_iud",
    "consommation de tabac/cigarettes": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de bien- être économique": "wealth_quintile",
    "âge (en années)": "age",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "interview de la mère": "mother_interview_status",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "lieu d'accouchement": "place_of_delivery",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
}
# label text printed on the line above the rest of its row
WRAPPED = {"en surpoids/", "ensemble", "maigre", "moyen ou plus", "mère non",
           "n'a jamais eu de rapports", "normal (bmi", "pas de repas préparé dans le",
           "pas de soins prénatals", "première", "secondaire", "soins prénatals dans un",
           "établissement de"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_EBF = "Youngest children age 0-5 months living with their mother"
_NMR5 = "Births in the 5-year period indicated"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"


def _hiv(table, title, header_end, **extra):
    # Women: % HIV positive, N | Men: % HIV positive, N | Total: % HIV positive, N
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, LAM, Other modern, Any trad,
    # Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("5.4", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("5.9", "Besoins en matière de planification familiale", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # (10 years, no Total) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^Caractéristique socio-économique\b",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^démographique néonatale\b",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Doctor, Nurse/midwife, CHW, TBA, Other, Missing, No ANC, Total, % trained, N women
    TableSpec("8.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("8.5", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/midwife, TBA, Relative/other, No one, DK/missing, Total, % trained,
    # % caesarean, N births
    TableSpec("8.6", "Assistance durant l", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % PNC in 2 days, N births
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % weight reported, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("9.1", "Poids et taille de l", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTP1-3, Polio 0-3, Measles, All basic, None, % card seen, N
    TableSpec("9.3", "Vaccinations selon certaines", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % antibiotics, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % care sought, ORS, RHF, ORS or RHF, Increased fluids, ORT or fluids, Antibiotic, Zinc,
    # IV, Home remedy/other, Missing, No treatment, N with diarrhoea
    TableSpec("9.8", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(7, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.11", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusively bf, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.2", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois Non allaités",
              default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.6", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.7.1", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # Any net, ITN, LLIN: % >=1 | mean nets, ITN, LLIN | N hh | 1 per 2 persons: any, ITN, LLIN | N hh
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, % ITN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("10.6", "Utilisation des moustiquaires par les enfants", 6,
              [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("15.3", "Prévalence du VIH selon l", r"^Groupe d.âges VIH positif\b",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio",
          r"^Caractéristique socio-économique VIH\b"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociod", None),
]

# Captions here often wrap at "caractéristiques sociodémographiques, Niger
# 2012", which the default header end would take for the header's last line:
# require that "sociodémographique(s)" is not followed by a comma.
_HEADER_END = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"
_DEFAULT_HEADER_END = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end in (_DEFAULT_HEADER_END, None):
        _s.header_end = _HEADER_END

_NO_TOTAL = {"12.2", "12.3"}             # printed without a Total row
_DROP_TOTAL = {"15.3", "15.5"}           # repeat 15.4's national totals
_HIV_TABLES = [("15.3", "Prévalence du VIH selon l"),
               ("15.4", "Prévalence du VIH selon certaines caractéristiques socio"),
               ("15.5", "Prévalence du VIH selon certaines caractéristiques sociod")]
_EBF_AGES = {"0-1", "2-3", "4-5"}
_WORD_HYPHEN = r"[^\W\d_](?:[^\W\d_]|['’�])*-"   # one word ending in a hyphen ("d’instruc-")


def _rotated_pages(path: str) -> dict[int, list[str]]:
    """Lines for pages whose text runs bottom-to-top on an unrotated page."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    out = {}
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            up = side = 0
            for b in p.get_text("dict")["blocks"]:
                for line in b.get("lines", []):
                    if round(line["dir"][1]) == -1:
                        up += 1
                    else:
                        side += 1
            if up > side:
                h = p.rect.height
                ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in p.get_text("words")]
                out[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]
    return out


_PAGE_FOOT = re.compile(r"^\d{1,3}\s.*•\s*\d{1,3}$|^\d{1,3}\s*•\s*\D+$|^\D+•\s*\d{1,3}$")


def _clean_page(lines: list[str]) -> list[str]:
    out: list[str] = []
    for s in lines:
        s = re.sub(r"(?<=\s)na-(?=\s|$)", "na", s)    # "na-" (Table 15.5)
        if re.match(r"^na\s*=", s, re.I):         # "na=non applicable" key ends a table
            s = "Note : " + s
        if re.match(r"^À suivre", s):    # "to be continued": the rest is the page foot / chapter tab
            break
        # a word of the chapter tab "Allaitement et état nutritionnel" printed
        # at the start of a row or header line ("nutritionnel Niamey 7.4 ...")
        s = re.sub(r"^(?:Allaitement|et|état|nutritionnel) (?=[A-ZÀ-Ý])", "", s)
        # page foot ("73 Planification familiale • 73" on rotated pages): the
        # chapter-tab words just above it ("Planification", "familiale", "•")
        # are not table text; end the table there.
        if _PAGE_FOOT.match(s):
            while out and (out[-1] == "•" or (len(out[-1].split()) <= 3
                                               and not re.search(r"\d", out[-1]))):
                out.pop()
            out.append("Note : " + s)
            continue
        # chapter tab or margin bullet printed before a title ("la Tableau 8.6 ...")
        s = re.sub(r"^(?:\S{1,12}\s+){1,2}(?=Tableau\s+\d+\.\d+\.?\s+[A-ZÀ-Ý])", "", s)
        # "-" printed for a cell with no cases ("... ménage * 12 - - 0") -> "na"
        if re.search(r"\s-(?=\s)", s) and re.search(r"\d$", s):
            s = re.sub(r"(?<=\s)-(?=\s)", "na", s)
        # a heading's footnote number printed on its own line inside the heading
        # ("Intervalle avec la" / "2" / "naissance précédente"): dropped
        if out and re.fullmatch(r"\d", out[-1]) and re.match(r"^[a-zà-ÿ]", s):
            out.pop()
        # a footnote number printed on its own line above the footnote text
        # ("1" / "Y compris ..."): ends the table like a note
        if out and re.fullmatch(r"\d{1,2}", out[-1]) and re.match(r"^[A-ZÀ-Ý](?:[a-zà-ÿ]|\s)", s):
            if re.search(r"\d\)?$", s):      # a footnote marker above a row ("2" / "Ensemble 63.6 ...")
                out[-1] = s
            else:
                out[-1] = "Note : " + out[-1] + " " + s
            continue
        if re.match(r"^\d{1,2}\s+[A-ZÀ-Ý]\S*\s+[a-zà-ÿ]", s) and not re.search(r"\d\)?$", s):
            s = "Note : " + s
        # "Âge de la mère à la naissance" / "de l'enfant": keep the heading whole
        if out and re.fullmatch(r"de (?:la mère|l['’]enfant)\d?", s) and not re.search(r"\d", out[-1]):
            out[-1] += " " + s
            continue
        # "Centre-" / "Ouest ..." or "d’instruc-" / "tion": re-join a split label
        if out and re.fullmatch(_WORD_HYPHEN, out[-1]) and re.match(r"^[^\W\d_]", s):
            out[-1] = (out[-1][:-1] if s[0].islower() else out[-1]) + s
            continue
        # chapter-tab words of a rotated page ("Santé") left just above a note
        if s.startswith("Note"):
            while out and len(out[-1].split()) <= 2 and not re.search(r"\d", out[-1]):
                out.pop()
        out.append(s)
    return out


def _edit_hiv(pages, table, title):
    """'Ensemble 15-49' is the Total; drop the men-only 50-59 / 15-59 rows."""
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59)\s", s):
                continue
            out.append(re.sub(r"^Ensemble 15[-–]49\d? ", "Ensemble ", s))
        pages[pi] = out


def _edit_ebf(pages):
    """Table 11.2: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.2", "Type d", 1, []))[0]
    out, body = pages[pi][:li + 1], False
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.match(r"^\d+-\d+$", age) and len(s.split()) > 5:
            body = True
            if age == "0-5":
                out.append("Total " + s.split(" ", 1)[1])
            elif age in _EBF_AGES:
                out.append(s)
            continue
        out.append(s)
    if not body:
        raise ValueError("Table 11.2: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    for i, lines in _rotated_pages(local_path).items():
        pages[i] = lines
    pages = [_clean_page(p) for p in pages]
    for table, title in _HIV_TABLES:
        _edit_hiv(pages, table, title)
    _edit_ebf(pages)
    return pages




def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = next(s for s in lines if s.startswith("Visites prénatales Niamey villes urbain Rural Ensemble"))
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if re.fullmatch(r"Effectif de femmes( \d+){5}", s))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (hdr and len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Niamey", "residence", "Résidence"), ("Autres villes", "residence", "Résidence"),
            ("Ensemble urbain", "residence", "Résidence"), ("Rural", "residence", "Résidence"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _nmr(pages):
    """Table 12.1 (5-year periods, no Total): the page interleaves a text
    column, so rows are found as '... 0-4 24 26 51 81 127' at a line end."""
    pi, li = _table_pages(pages, TableSpec("12.1", "Quotients de mortalité des enfants de moins", 1, []))[0]
    out = []
    for s in pages[pi][li:]:
        m = re.search(r"(?:^|\s)(0-4|5-9|10-14)((?:\s\d+){5})$", s)
        if m:
            nn = float(m.group(2).split()[0])
            out.append(_rec("neonatal_mortality_rate", _NMR5, nn, "12.1", "T12.1:c0",
                            "years_preceding_survey", "Nombre d'années ayant précédé l'enquête",
                            m.group(1), unit="per_1000_live_births"))
    if [r["breakdown_value"] for r in out] != ["0-4", "5-9", "10-14"]:
        raise ValueError(f"Table 12.1: periods not found {[r['breakdown_value'] for r in out]}")
    return out


def _mmr(pages):
    """Table 13.3: 'Rapport de mortalité maternelle (RMM)3 535 [425 ; 645]'."""
    pi, li = _table_pages(pages, TableSpec("13.3", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+\[(\d+)\s*;\s*(\d+)\]$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "13.3", "T13.3:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 13.3: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a table emits must
    reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        if spec.table == "12.3":
            got = [r for r in got if r["breakdown"] != "size_at_birth"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _nmr(pages) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"niger_dhs_2012": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Niger", "niger_dhs_2012_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 43.9,
    ("wasting", "Children under age 5 (de facto, measured)"): 18.0,
    ("underweight", "Children under age 5 (de facto, measured)"): 36.4,
    ("exclusive_breastfeeding", _EBF): 23.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 68.1,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 12.2,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 40.8,
    ("skilled_birth_attendance", _LB5): 29.3,
    ("facility_delivery", _LB5): 29.8,
    ("anc_4plus_visits", _WOMEN_LB5): 32.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 45.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 73.4,
    ("itn_household_ownership", "Households"): 61.3,
    ("hiv_prevalence", HIV_W): 0.4,
    ("hiv_prevalence", HIV_M): 0.4,
    ("hiv_prevalence", HIV_T): 0.4,
    ("maternal_mortality_ratio", MMR_POP): 535.0,
}

"""Equatorial Guinea DHS 2011 final report (EDSGE-I) -> tidy health rows.

Official name: "Encuesta Demográfica y de Salud (EDSGE-I) 2011", República de Guinea
Ecuatorial: Ministerio de Sanidad y Bienestar Social and Ministerio de Economía,
Planificación e Inversiones Públicas (the ministry that then housed the Dirección General de
Estadística, now INEGE, and where data entry and processing were done), with ICF
International; informe final, Noviembre 2012 (Spanish; DHS FR271). Fieldwork late July - mid
November 2011 -> period 2011, reference_period "2011".

Source: the report as served from INEGE's OWN domain, inege.gq/publicaciones/DHS%202011.pdf,
read through the Internet Archive's `id_` capture of 2017-03-16 (original bytes, 3,151,539
bytes, 464 pages, text layer present); see sources/equatorial_guinea_dhs_2011.yaml. The file
is the ICF-typeset FR271 edition, posted by the NSO.

Geography: the report's only regional breakdown is the two regions, Insular (Bioko, Annobón)
and Continental (Río Muni) -> `region`. Provinces are not tabulated.

SPANISH, HANDLED IN THIS MODULE (the shared engine has no Spanish and is unchanged):
* "Cuadro X.Y" titles are rewritten as "Quadro X.Y" (a title the engine knows) and
  "—Continuación" as "—Continuação".
* Thousands printed with a POINT ("1.819") are joined first; decimal commas ("4,3") then
  become points. No percentage or rate in these tables is printed with a point.
* A cell printed "-" (no cases) is read as not applicable ("na").
* A footnote mark printed alone on its line ("1" / "Calculada como ...") is joined to its
  text so the engine recognises the footnote and ends the table.
* Spanish group headings (HEADINGS below), wrapped headings joined when the joined text is
  known, and wrapped row labels (WRAPPED).
* Tables 8.2 / 8.3 (10-year mortality) print no Total row: they end at their footnotes.

Topics: CPR any / modern (7.4), demand satisfied by modern methods (7.8.1), NMR by 5-year
period (8.1; 0-4 years = 5-year rate) and for the 10-year period by background (8.2, 8.3;
no national 10-year row printed), ANC skilled (9.1), ANC 4+ (9.2, transposed by residence),
facility delivery (9.5), SBA (9.6), PNC mother / newborn within 2 days (9.7, 9.9), low birth
weight (10.1), Penta 3 (-> vaccination_dtp3: pentavalent contains DTP) / measles / all basic
(10.3), ARI care sought (10.5), ORS (SRO or pre-packaged liquid) and zinc (10.8),
stunting / wasting / overweight / underweight (11.1), EBF (11.3; 0-5 months = national),
anaemia children / women (11.7, 11.10.1), ITN ownership (12.1) and children under ITN
(12.4), HIV women 15-49 / men 15-49 / total 15-49 (14.4, 14.3 by age), maternal mortality
ratio 308 for the 10 years (0-9) before the survey (15.4).

NOT IN THIS ROUND'S REPORT: health insurance coverage as a figure (3.8.1 / 3.8.2 print the
insurance TYPES and "Ninguno" only, no "any insurance" column; 100 - Ninguno is not
computed), ORS + zinc (not tabulated), fully vaccinated per national schedule (basic only),
ANC 8+.

Printed as is: Table 7.8.1 prints the urban / rural bases as 1.971 / 198 (the women's
distribution elsewhere is 971 / 1.198); the base_n is kept as printed. Table 9.9's newborn
PNC within 2 days is 6.0%, as printed.
"""
from __future__ import annotations

import re

from .cabo_verde_dhs_2018 import _page_words
from .dhs_report import (_FR_DECIMAL, HEADINGS as _SHARED, Col, TableSpec, _group_lines,
                         _norm_heading, _table_pages, parse_table, to_frame)

SURVEY = "Equatorial Guinea DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

HEADINGS = {
    "edad": "age",
    "edad en meses": "age",
    "edad (en años)": "age",
    "residencia": "residence",
    "región": "region",
    "educación": "education",
    "nivel de instrucción": "education",
    "nivel de instrucción de la madre": "education",
    "quintil de riqueza": "wealth_quintile",
    "número de hijos vivos": "living_children",
    "número de hijos nacidos vivos": "children_ever_born",
    "edad de la madre al nacimiento": "mother_age",
    "orden de nacimiento": "birth_order",
    "sexo": "sex",
    "sexo del niño/a": "sex",
    "intervalo del nacimiento anterior": "birth_interval",
    "intervalo del nacimiento en meses": "birth_interval",
    "tamaño al nacer": "size_at_birth",
    "tamaño al nacimiento": "size_at_birth",
    "visitas de atención prenatal": "anc_visits",
    "lugar del parto": "place_of_delivery",
    "condición de fumar de la madre": "smoking_status",
    "combustible para cocinar": "cooking_fuel",
    "tipo de diarrea": "diarrhoea_type",
    "estatus de entrevista de la madre": "mother_interview_status",
    "estado nutricional de la madre": "mother_nutritional_status",
    "situación de maternidad": "maternity_status",
    "empleo (en los últimos 12 meses)": "employment",
}
WRAPPED = {"establecimiento de", "no sabe/sin", "no entrevistada pero", "no entrevistada y no en",
           "con sobrepeso/obesa", "no cocinan alimentos en el"}
_KNOWN = {**_SHARED, **HEADINGS}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LB5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_VAC = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_AN_C = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_ITN_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 10 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    # Mujeres: % positivo, Número | Hombres: idem | Total: idem (6)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W,
                  sex="female", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M,
                  sex="male", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


SPECS = [
    # Algún, moderno, Ester. fem., Píldora, DIU, Inyectables, Implantes, Condón masc., MELA,
    # Otro mod., Algún trad., Ritmo, Retiro, Otro, No usa, Total, Número (17)
    TableSpec("7.4", "Uso actual de métodos anticonceptivos por características seleccionadas", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, sex="female", age_group="15-49", header_end=r"^socio-demogr"),
    # Insatisfecha (3), satisfecha (3), demanda (3), % satisfecha, % modernos, Número (12)
    TableSpec("7.8.1", "Necesidad y demanda de servicios de planificación entre las mujeres en unión", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49", header_end=r"^socio-demogr"),
    # NN, PNN, 1q0, 4q1, 5q0 (5)
    TableSpec("8.1", "Tasas de mortalidad infantil y en la niñez", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^a la encuesta",
              default_breakdown=("years_preceding_survey", "Años anteriores a la encuesta")),
    TableSpec("8.2", "Tasas de mortalidad infantil y en la niñez por características socioecon", 5, _NMR,
              population=_NMR10, header_end=r"^socioecon\w* \(NN\)"),
    TableSpec("8.3", "Tasas de mortalidad infantil y en la niñez por características demogr", 5, _NMR,
              population=_NMR10),
    # Médico, Ginecólogo, Otro esp., Especialidad desc., Enfermera/partera, Otro, Sin inf.,
    # Sin APN, Total, % calificado, Número (11)
    TableSpec("9.1", "Atención prenatal", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Público, Privado, Casa, Otro, Sin inf., Total, % establecimiento, Número (8)
    TableSpec("9.5", "Lugar del parto", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Médico, Ginecólogo, Otro esp., Esp. desc., Enfermera/comadrona, Partera trad., Amiga,
    # Total, % calificado, % cesárea, Número (11)
    TableSpec("9.6", "Asistencia durante el parto", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, NS, No recibió, Total, % 2 días, Número (10)
    TableSpec("9.7", "Momento del primer control postnatal", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # 1-3h, 4-23h, 1-2d, 3-6d, NS, Sin, Total, % 2 días, Número (9)
    TableSpec("9.9", "Momento del primer control postnatal para el recién nacido", 9,
              [Col(7, "postnatal_check_newborn_2days", 8)], population=_NB_2Y),
    # % peso informado, <2.5 kg, 2.5+, Total, Número | Muy pequeño, Menor, Promedio+, NS,
    # Total, Número (11)
    TableSpec("10.1", "Peso y tamaño al nacer", 11, [Col(1, "low_birth_weight", 4)],
              population=_LBW, header_end=r"^sociodemogr"),
    # BCG, Penta 1-3, Polio 0-3, Sarampión, Todas básicas, Ninguna, % carné, Número (13)
    TableSpec("10.3", "Vacunación por características seleccionadas", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_VAC, age_group="12-23 months"),
    # % IRA, Número | % consejo, % antibióticos, Número (5)
    TableSpec("10.5", "Prevalencia y tratamiento de infecciones respiratorias agudas", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months",
              header_end=r"^Característica síntomas"),
    # % consejo, SRO, SCR, SRO o SCR, Aumento, TRO o aumento, Antibióticos, Antimotílicos,
    # Zinc, IV, Remedio, Sin inf., Ninguno, Número (14)
    TableSpec("10.8", "Tratamiento de la diarrea", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population=_DIAR, age_group="0-59 months"),
    # T/E: <-3, <-2, media | P/T: <-3, <-2, >+2, media | P/E: <-3, <-2, >+2, media | N (12)
    TableSpec("11.1", "Estado de nutrición de los niños/as", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # No lacta, Exclusiva, Agua, Líquidos, Otra leche, Complementarios, Total, % lactando,
    # Número, % biberón, Número (11)
    TableSpec("11.3", "Situación de lactancia por edad", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^meses\b", default_breakdown=("age", "Edad en meses")),
    # Total, Leve, Moderada, Severa, Número (5)
    TableSpec("11.7", "Prevalencia de anemia en niños/as", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_C, age_group="6-59 months"),
    TableSpec("11.10.1", "Prevalencia de anemia en mujeres", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, sex="female", age_group="15-49"),
    # % cualquier, % MII, % MILD, promedios (3), Número | por 2 personas (3), Número (11)
    TableSpec("12.1", "Posesión de mosquiteras en los hogares", 11,
              [Col(1, "itn_household_ownership", 6)], population=_ITN_HH),
    # % mosquitera, % MII, % MILD, % MII o RRI, Número | % MII, Número (7)
    TableSpec("12.4", "Uso de mosquiteras por los niños/as", 7,
              [Col(1, "itn_use_children", 4)], population=_ITN_CH, age_group="0-59 months"),
    *_hiv("14.3", "Prevalencia de VIH por edad", header_end=r"^Edad positivo",
          default_breakdown=("age", "Edad")),
    *_hiv("14.4", "Prevalencia de VIH según ciertas características socio-econ"),
]

_THOUSANDS = re.compile(r"(?<![\S])(\(?[1-9]\d{0,2})\.(\d{3}\)?)(?!\S)")
_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$|^na$")


def _label_only(s: str) -> bool:
    return not any(_NUMTOK.match(t) for t in s.split()[1:])


def _prepare(lines):
    out = []
    for l in lines:
        l = re.sub(r"^Cuadro (\d+(?:\.\d+)*)", r"Quadro \1", l)
        l = re.sub(r"—\s*Continuación", "—Continuação", l)
        while _THOUSANDS.search(l):
            l = _THOUSANDS.sub(r"\1\2", l)
        l = _FR_DECIMAL.sub(r"\1.\2", l)
        l = re.sub(r"(?<=\s)-(?=\s|$)", "na", l)
        if out and re.fullmatch(r"\d{1,2}", out[-1]) and l[:1].isupper():
            out[-1] = f"{out[-1]} {l}"          # footnote mark alone on its line
            continue
        if out and _label_only(l) and _label_only(out[-1]) and not out[-1].startswith("Quadro "):
            joined = out[-1] + ("" if out[-1].endswith("-") else " ") + l
            j = _norm_heading(joined)
            if any(k == j or k.startswith(j + " ") for k in _KNOWN):
                out[-1] = joined
                continue
        out.append(l)
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_prepare(_group_lines(_page_words(p))) for p in doc]


def _rec(topic, population, value, table, code, slug, label, bval, base, unit="percent",
         sex="female", age_group="15-49"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed): columns Urbana, Rural, Total."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Número de visitas para atención prenatal", 1, []))[0]
    L = pages[pi][li:]
    if not any(s.endswith("Urbana Rural Total") for s in L[:20]):
        raise ValueError("Table 9.2: unexpected column header")
    four = next(s for s in L if s.startswith("4+ "))
    num = next(s for s in L if s.startswith("Número de mujeres "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbana", "residence", "Residencia"), ("Rural", "residence", "Residencia"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_5Y, val, "9.2", "T9.2:4plus", slug, label, bval, base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 15.4: 'Razón de mortalidad materna (RMM)2 308' (per 100,000, 0-9 years)."""
    pi, li = _table_pages(pages, TableSpec("15.4", "Estimación directa de la mortalidad materna", 1, []))[0]
    L = pages[pi][li:]
    if not any("0-9" in s for s in L[:5]):
        raise ValueError("Table 15.4: reference period 0-9 years not found")
    m = next(re.match(r"^Razón de mortalidad materna \(RMM\)\d?\s+(\d+)$", s) for s in L
             if s.startswith("Razón de mortalidad materna"))
    if not m:
        raise ValueError("Table 15.4: MMR line not read")
    return [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "15.4", "T15.4:MMR",
                 "total", "Total", "Total", None, unit="per_100000_live_births")]


_EBF_AGES = {"0-1", "2-3", "4-5"}
_SEX_ES = {"hombre": "male", "mujer": "female", "masculino": "male", "femenino": "female"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            t = r["table_ref"]
            if t == "Table 11.3":
                if v == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if r["topic"] == "hiv_prevalence":
                if v.startswith("50-") or v.startswith("Total 15-5"):
                    continue                     # men 50-59 / 15-59
                if v == "Total 15-49":
                    if t == "Table 14.3":
                        continue                 # repeated in Table 14.4
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="15-49")
            if r["breakdown"] == "sex" and v.lower() in _SEX_ES:
                r["sex"] = _SEX_ES[v.lower()]
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"equatorial_guinea_dhs_2011": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Equatorial_Guinea", "equatorial_guinea_dhs_2011_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 12.6,
    ("contraceptive_prevalence_modern", _CMW): 9.6,
    ("fp_demand_satisfied_modern", _CMW): 20.6,
    ("anc_skilled_provider", _WOMEN_5Y): 91.3,
    ("anc_4plus_visits", _WOMEN_5Y): 66.9,
    ("facility_delivery", _LB5): 67.3,
    ("skilled_birth_attendance", _LB5): 68.3,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 44.2,
    ("postnatal_check_newborn_2days", _NB_2Y): 6.0,
    ("low_birth_weight", _LBW): 11.7,
    ("vaccination_dtp3", _VAC): 42.1,
    ("vaccination_mcv1", _VAC): 44.4,
    ("fully_vaccinated_basic", _VAC): 26.5,
    ("ari_care_sought", _ARI): 54.3,
    ("diarrhoea_ors", _DIAR): 40.4,
    ("diarrhoea_zinc", _DIAR): 0.2,
    ("stunting", _ANTH): 26.2,
    ("wasting", _ANTH): 3.1,
    ("overweight", _ANTH): 9.7,
    ("underweight", _ANTH): 5.6,
    ("exclusive_breastfeeding", _EBF): 7.4,
    ("anaemia_children", _AN_C): 67.1,
    ("anaemia_women", _AN_W): 48.7,
    ("itn_household_ownership", _ITN_HH): 37.9,
    ("itn_use_children", _ITN_CH): 23.0,
    ("hiv_prevalence", HIV_W): 8.3,
    ("hiv_prevalence", HIV_M): 3.7,
    ("hiv_prevalence", HIV_T): 6.2,
    ("maternal_mortality_ratio", _MMR): 308.0,
}

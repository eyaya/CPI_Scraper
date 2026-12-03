"""Mozambique AIS 2015 final report (MISAU, INE and ICF) -> tidy health rows.

Official name: "Inquérito de Indicadores de Imunização, Malária e HIV/SIDA em
Moçambique (IMASIDA) 2015", Relatório Final (MISAU, INE e ICF, February 2018; DHS
Program AIS12). Implemented by the Ministry of Health (MISAU / INS) with INE. Not a
full DHS: an AIS-type survey with added immunization, malaria and reproductive-health
modules, so survey_type "ais". Fieldwork June 2015 - February 2016 -> period 2015,
reference_period "2015/16".

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK -- no copy exists on INE's domain
(neither the current Liferay portal nor any Wayback capture of ine.gov.mz); MISAU and
INS are Ministry of Health hosts, not the NSO. See sources/mozambique_ais_2015.yaml.

COVERS (in scope): CPR any/modern (Quadro 7.2), demand satisfied by modern methods
(7.3.1), ANC skilled provider / ANC 4+ (8.1, 8.2), facility delivery and SBA (8.3,
8.4), postnatal check of the newborn within 2 days (8.5), DTP3 / measles / all basic
vaccinations (9.2.1), ARI care sought (9.4), ORS and zinc (9.7), anaemia in children
6-59 months (9.9), ITN household ownership (10.1), children under ITN (10.6). Windows:
births in the 2 years preceding the survey.

NOT IN THIS REPORT: HIV prevalence -- chapters 12-14 were REMOVED from the posted final
report ("Aviso de revisão do relatório", p. 177) and republished, revised with
antiretroviral biomarker results, in the separate Relatório Suplementar (AIS12_SP);
anthropometry, breastfeeding, women's anaemia, maternal and neonatal mortality, low
birth weight, postnatal check of the mother, health insurance, ORS+zinc and the
national-schedule vaccination indicator (no such tables in IMASIDA).

Breakdowns as printed: Residência, Província (11, incl. Maputo Província and Maputo
Cidade -> `region`), Nível de escolaridade (da mãe), Quintil de riqueza, age, sex, ...

Module-level workarounds (the shared engine is unchanged): rotated pages read back
into reading order; thousands printed with a POINT ("4.565") rejoined; footnotes
("1 Demanda total ...", including ones starting with an accented capital) and
"Notas:" turned into notes that end a table.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import (HEADINGS as _SHARED, _FR_DECIMAL, Col, TableSpec, _group_lines,
                         _norm_heading, parse_table, to_frame)

SURVEY = "Mozambique AIS 2015"
SURVEY_TYPE = "ais"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

HEADINGS = {
    "número de filhos sobreviventes": "living_children",
    "idade da mãe ao nascer": "mother_age",
    "ordem de nascimento": "birth_order",
    "consultas pré- natais": "anc_visits",
    "consultas de cuidados pré-natais": "anc_visits",
    "local do parto": "place_of_delivery",
    "combustível para cozinhar": "cooking_fuel",
    "resultado da entrevista da mãe": "mother_interview_status",
    "província": "region",
}
WRAPPED = {"não sabe/sem", "presente, mas não", "não presente e não"}
_KNOWN = {**_SHARED, **HEADINGS}

_CMW = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB2 = "Live births in the 2 years preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"

SPECS = [
    # Algum, moderno, F.ester, Pílula, DIU, Inj, Impl, Pres m, MAL, Outro, Tradicional,
    # Ritmo, Coito int., Outro, Não usa, Total, N (17)
    TableSpec("7.2", "Uso actual de métodos contraceptivos por características", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, sex="female", age_group="15-49"),
    # Não satisfeita (esp, lim, tot), satisfeita (x3), demanda (x3), % satisf., % modernos, N
    TableSpec("7.3.1", "Necessidade e demanda de planeamento familiar entre as mulheres", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49"),
    # Médico, Enfermeira, Parteira, P. tradicional, Outro, Sem resposta, Sem CPN, Total,
    # % qualificado, N (10)
    TableSpec("8.1", "Consultas pré-natais", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, sex="female", age_group="15-49"),
    # Nenhuma, 1, 2-3, 4+, NS, Total, N (7)
    TableSpec("8.2", "Número de consultas pré-natais", 7,
              [Col(3, "anc_4plus_visits", 6)], population=_W2, sex="female", age_group="15-49"),
    # Público, Privado, Em casa, Outro, Sem resposta, Total, % unidade sanitária, N (8)
    TableSpec("8.3", "Local do parto", 8, [Col(6, "facility_delivery", 7)], population=_LB2),
    # Médico, Enfermeira, Parteira, P. tradicional, Familiares/outro, Ninguém, NS, Total,
    # % qualificado, N (10)
    TableSpec("8.4", "Assistência ao parto", 10,
              [Col(8, "skilled_birth_attendance", 9)], population=_LB2),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, NS, Sem consulta, Total, % 2 dias, N (10)
    TableSpec("8.5", "Tempo da primeira consulta pós-natal para o recém-nascido", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DPT1-3, Pólio0-3, Sarampo, Todas, Nenhuma, % cartão, N (13)
    TableSpec("9.2.1", "Vacinação por características seleccionadas", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N | % procurou, % antibióticos, N
    TableSpec("9.4", "Prevalência e tratamento dos sintomas de IRA", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % procurou, SRO, FCR, SRO ou FCR, Aumento, TRO ou aumento, Antibióticos,
    # Antimotílicos, Zinco, IV, Caseiro, Sem resposta, Nenhum, N (14)
    TableSpec("9.7", "Tratamento da diarreia", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population=_DIA, age_group="0-59 months"),
    # Alguma, ligeira, moderada, grave, N
    TableSpec("9.9", "Prevalência da anemia nas crianças", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    # % qualquer, % RTI, % REMILD, médias x3, N | 1/2 pessoas x3, N | meses, N (13)
    TableSpec("10.1", "Posse de redes mosquiteiras tratadas", 13,
              [Col(1, "itn_household_ownership", 6)], population="Households",
              header_end=r"^Característica mosquiteira"),
    # % qualquer, % RTI, % REMILD, % RTI ou PIDOM, N | em AF com RTI: % RTI, N (7)
    TableSpec("10.6", "Uso de mosquiteiros por crianças", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]


# ------------------------------------------------------------------ reading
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


_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3})(?:\.(\d{3}))?(\)?)(?![\w.,])")


def _prepare(lines: list[str]) -> list[str]:
    out: list[str] = []
    for l in lines:
        s = l.strip()
        if not s or re.fullmatch(r"Continua(?:…|\.\.\.)?", s):
            continue
        s = _THOUSANDS.sub(lambda m: m.group(1) + m.group(2) + (m.group(3) or "") + m.group(4), s)
        s = re.sub(r"^Notas\s?:", "Nota:", s)
        if (re.match(r"^[A-Za-z]{2,6}:?\s?= ?[^\W\d_]", s)                  # legend
                or re.match(r"^\d{1,2} [A-ZÀ-Ú][a-zà-ú]", s)                 # footnote
                or re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-ZÀ-Ú]{2}", s)):       # next section
            s = "Nota: " + s
        if out:
            prev = out[-1]
            if re.fullmatch(r"\d{1,2}", prev) and re.match(r"[A-ZÀ-Ú]", s):
                out[-1] = "Nota: " + prev + " " + s   # footnote marker on its own line
                continue
            if _norm_heading(prev) in _KNOWN and _norm_heading(prev + " " + s) in _KNOWN:
                out[-1] = prev + " " + s
                continue
        out.append(s)
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = _group_lines(_page_words(p), merge_thousands=True)
            pages.append(_prepare([_FR_DECIMAL.sub(r"\1.\2", l) for l in lines]))
    return pages


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        pops = {r["population"] for r in got}
        done = {r["population"] for r in got if r["breakdown"] == "total"}
        if pops - done:
            raise ValueError(f"Quadro {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(got)
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"mozambique_ais_2015": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mozambique", "mozambique_imasida_2015_relatorio_final.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 25.3,
    ("contraceptive_prevalence_any", _CMW): 27.1,
    ("fp_demand_satisfied_modern", _CMW): 50.4,
    ("anc_skilled_provider", _W2): 92.6,
    ("anc_4plus_visits", _W2): 54.6,
    ("facility_delivery", _LB2): 70.3,
    ("skilled_birth_attendance", _LB2): 73.0,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 28.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 81.6,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 65.8,
    ("diarrhoea_ors", _DIA): 45.9,
    ("diarrhoea_zinc", _DIA): 30.9,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 63.8,
    ("itn_household_ownership", "Households"): 66.0,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 47.9,
}

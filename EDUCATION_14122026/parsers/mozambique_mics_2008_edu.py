"""Mozambique MICS 2008 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mozambique/
mozambique_mics_2008_final_report.pdf -- UNICEF's MICS copy, the UNICEF MICS
FALLBACK, INE's portal no longer carrying it), read in place through
`discover: shared_copy`. MICS3, Portuguese; fieldwork 2008 -> period 2008.
Read with the shared MICS reader (lang="pt"): the Total row is printed first and
group headings sit on their own lines.

Tables (all background characteristics as printed: residence, 11 provinces,
sex, age, mother's education, wealth quintile):
  10.2a  net attendance ratio, primary school (age 6-12), by sex
  10.3a  net attendance ratio, secondary school (age 13-17), by sex (the
         "Sem info" sex column is not read: every cell is suppressed)
  10.3b  secondary-school-age children attending primary school, by sex
  10.4   survival: % of grade-1 entrants who reach grade 5 and grade 7 (the
         grade-to-grade transition columns are not read)
  10.5   net primary completion rate (children of completion age) and
         transition rate to secondary school
  10.6   gender parity indices of the primary and secondary NARs
  10.7a  % literate, women 15-24 (+ % with status unknown)
  10.7b  literacy status of the household population 15+ (can read and write /
         read only / cannot / DK), both sexes, men and women

Typography handled in SUBS / FIXES (no figure is changed): thousands printed
with a point ("13.190") are joined; a lone "," marks an empty cell and is read
as "na"; 10.4's rotated column headings, which extract as word salad, are
dropped (the columns are identified by the published arithmetic: grade-5
survival = the product of the four grade-to-grade rates, 94.5 x 95.2 x 93.2 x
92.1 = 77.2). Suppressed cells ("*") are not emitted.

NOT IN THIS ROUND: 10.1a (net intake into grade 1) and 10.2b/10.2c (share who
ever repeated a grade) -- not schema topics; 12.12 (attendance of orphans).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Mozambique MICS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008"

HEADINGS = {
    "área de residência": "residence",
    "província": "region",
    "sexo": "sex",
    "idade": "age",
    "grupo etário": "age",
    "idade ao início do ano escolar": "age",
    "educação da mãe": "education",
    "educação": "education",
    "quintil de riqueza": "wealth_quintile",
}

_PRI = "Children of primary school age (6-12 years)"
_SEC = "Children of secondary school age (13-17 years)"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school-age population ({ages} years)"
_W1524 = "Women age 15-24"
_P15 = "Household population age 15 and over"
_M15 = "Male household population age 15 and over"
_F15 = "Female household population age 15 and over"
_LIT = ["Sabe ler e escrever", "Só sabe ler", "Não sabe ler nem escrever", "SR/NS"]
_LIT_COLS = [ecol(i, "literacy_status", category=c, base=5) for i, c in enumerate(_LIT)]


def _mf_t(topic, level, cat="Total", sem_info=False):
    """Masculino | Feminino | [Sem info] | Total, each rate + N."""
    t = 6 if sem_info else 4
    return [ecol(0, topic, level, cat, base=1, sex="male"),
            ecol(2, topic, level, cat, base=3, sex="female"),
            ecol(t, topic, level, cat, base=t + 1)]


SPECS = [
    TableSpec("10.2a", "Taxa de frequência da escola primária", 6,
              _mf_t("net_attendance_ratio", "primary"), population=_PRI, age_group="6-12"),
    TableSpec("10.3a", "Taxa líquida de frequência da escola secundária", 8,
              _mf_t("net_attendance_ratio", "secondary", sem_info=True),
              population=_SEC, age_group="13-17"),
    TableSpec("10.3b", "Crianças com idade para frequentar o ensino secundário", 8,
              _mf_t("current_attendance", "all", "Ensino primário", sem_info=True),
              population=_SEC, age_group="13-17"),
    # grade 1->2, 2->3, 3->4, 4->5, reach grade 5, 5->6, 6->7, reach grade 7
    TableSpec("10.4", "Crianças que alcançaram o ensino primário", 8,
              [ecol(4, "survival_rate", "primary",
                    population="Children who entered grade 1, reaching grade 5"),
               ecol(7, "survival_rate", "primary",
                    population="Children who entered grade 1, reaching grade 7")],
              population="(per column)"),
    # completion rate, N | transition rate, N
    TableSpec("10.5", "Taxa líquida de conclusão do ensino primário", 4,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of primary school completion age (12 years)",
                    age_group="12"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school "
                               "the previous year")],
              population="(per column)"),
    # NAR girls, NAR boys, GPI (primary) | NAR girls, NAR boys, GPI (secondary)
    TableSpec("10.6", "Paridade de género na educação", 6,
              [ecol(2, "gender_parity_index", "primary",
                    population=_GPI.format(lvl="primary", ages="6-12")),
               ecol(5, "gender_parity_index", "secondary",
                    population=_GPI.format(lvl="secondary", ages="13-17"))],
              population="(per column)"),
    # % literate, % status unknown, N
    TableSpec("10.7a", "Alfabetização", 3,
              [ecol(0, "literacy_rate", base=2),
               ecol(1, "literacy_status", category="Situação não conhecida", base=2)],
              population=_W1524, sex="female", age_group="15-24"),
    # 4 categories, Total, N -- three blocks (both sexes, HOMENS, MULHERES), each
    # with its Total FIRST. The shared reader cuts a Total-last page at its last
    # Total, which would truncate every block after the first, so each sex block
    # is read as its own (pseudo-)table: SUBS turn the "HOMENS" / "MULHERES"
    # block lines into titles "Table LH.1" / "Table LF.1" (ids the reader also
    # treats as the end of the block before them); table_ref is restored to
    # "Table 10.7b" in parse().
    TableSpec("10.7b", "Alfabetismo", 6, _LIT_COLS, population=_P15, age_group="15+"),
    TableSpec("LH.1", "Alfabetismo homens", 6, _LIT_COLS, population=_M15, sex="male",
              age_group="15+"),
    TableSpec("LF.1", "Alfabetismo mulheres", 6, _LIT_COLS, population=_F15, sex="female",
              age_group="15+"),
]

SUBS = [
    (r"(?<!\S)(\(?\d{1,3})\.(\d{3}\)?)(?!\S)", r"\1\2"),
    (r"(?<=\s),(?=\s|$)", "na"),
    # each block's last header line is unique to it ("HOMENS" alone also occurs
    # in another table): the pseudo-title goes there
    (r"^escrever escrever \(homens\)$",
     "Table LH.1: Alfabetismo homens\nCaracterísticas seleccionadas"),
    (r"^escrever escrever \(mulheres\)$",
     "Table LF.1: Alfabetismo mulheres\nCaracterísticas seleccionadas"),
    # the men's block runs onto an untitled page (its Província rows first, then
    # the MULHERES block): mark the continuation before its first row
    (r"^(Niassa 48\.9 8\.2 39\.5 3\.4 100\.0 936)$", "Table LH.1 (cont'd)\nProvíncia\n\\1"),
]
# the block line and the first two header lines of the next block, left above
# each pseudo-title, end the block before it
_NEXT_BLOCK = {"Sabe ler e Não sabe ler nem Total": None,
               "Características seleccionadas Só sabe ler SR/NS Total": None}
FIXES = {
    "10.7b": {"HOMENS": None, **_NEXT_BLOCK},
    # For LH.1 only the SECOND occurrence (the women's header, page 124) is
    # dropped: deleting the first one, which sits above LH.1's own title on
    # page 123, would shift the reader's start line past the men's Total row.
    "LH.1": {"Continua )": None, "98": None, "MULHERES": None,
             **{(k, 2): v for k, v in _NEXT_BLOCK.items()}},
    "LF.1": {"99": None},     # page number
}
# this report's footnotes ("* MICS indicador 55; ODM indicador 2.1", "** MICS
# indicator 58", the 25-49 cases note) end a table
END_PATTERNS = [r"^\*+ ?MICS [Ii]ndica", r"^\*+ ?ODM", r"^Percentagem entre par"]


def parse(local_path: str):
    df = parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, lang="pt",
                    headings=HEADINGS, fixes=FIXES, subs=SUBS,
                    end_patterns=END_PATTERNS)
    df.loc[df["table_ref"].isin(["Table LH.1", "Table LF.1"]), "table_ref"] = "Table 10.7b"
    return df


PARSERS = {"mozambique_mics_2008_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mozambique/mozambique_mics_2008_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 81.2,
    ("net_attendance_ratio", "primary", _PRI, "female"): 80.2,
    ("net_attendance_ratio", "secondary", _SEC): 20.4,
    ("current_attendance", "all", _SEC, "total", "Ensino primário"): 43.9,
    ("survival_rate", "primary", "Children who entered grade 1, reaching grade 5"): 77.2,
    ("survival_rate", "primary", "Children who entered grade 1, reaching grade 7"): 60.2,
    ("completion_rate", "primary", "Children of primary school completion age (12 years)"): 15.3,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 72.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="6-12")): 0.97,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary", ages="13-17")): 0.98,
    ("literacy_rate", "all", _W1524, "female"): 47.2,
    ("literacy_status", "all", _P15, "total", "Sabe ler e escrever"): 46.9,
    ("literacy_status", "all", _M15, "male", "Sabe ler e escrever"): 63.2,
}

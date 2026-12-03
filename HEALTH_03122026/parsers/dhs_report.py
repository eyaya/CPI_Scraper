"""Engine for DHS / MICS final-report tables ("according to background
characteristics").

Every DHS-8 report table has the same shape:

    Table 9.7 Place of delivery                     <- title
    <caption, column headings>                      <- ends with "... characteristic ..."
    LIVE BIRTHS                                     <- optional SECTION (all caps)
    Mother's age at birth                           <- GROUP heading (no numbers)
    <20 83.0 5.0 0.3 11.1 0.7 100.0 88.2 358        <- ROW: label + exactly N numbers
    ...
    Total 75.8 10.2 0.3 12.9 0.9 100.0 86.2 3,638
    Note: ... / 1 footnote ...                      <- end

A country parser describes each table it wants with a `TableSpec` (table id,
title, number of numeric columns, and which column is which topic) and this
engine turns the printed rows into tidy records. It is offline and pure.

TEXT EXTRACTION: PyMuPDF words, grouped into lines by baseline. DHS reports
print wide tables on LANDSCAPE pages (/Rotate 270); pdfplumber returns those
character-reversed one word per line, PyMuPDF returns them in reading order.

Loud failures by design:
* a label-only line inside a table must be a KNOWN group heading or a known
  wrapped-label prefix ("More than" + "secondary"); anything else raises, so a
  new heading can never be glued silently onto the next row's label;
* an unknown all-caps SECTION raises;
* a spec whose table is not found raises.
"""
from __future__ import annotations

import dataclasses
import re

# ---------------------------------------------------------------- headings
# group heading (lower-cased, footnote digits and punctuation normalised)
# -> canonical breakdown slug. Extend as new reports are added.
HEADINGS = {
    "residence": "residence",
    "region": "region",
    "education": "education",
    "mother's education": "education",
    "respondent's education": "education",
    "wealth quintile": "wealth_quintile",
    "age": "age",
    "age in months": "age",
    # the MOTHER's age, in tables whose population is births or children: not
    # "age" (which also sets age_group, the population's own age band)
    "age at birth": "mother_age",
    "mother's age at birth": "mother_age",
    "mother's age": "mother_age",
    "sex": "sex",
    "child's sex": "sex",
    "birth order": "birth_order",
    "number of living children": "living_children",
    "number of children ever born": "children_ever_born",
    "antenatal care visits": "anc_visits",
    "place of delivery": "place_of_delivery",
    "vaccination card": "vaccination_card",
    "mother's smoking status": "smoking_status",
    "smoking status": "smoking_status",
    "birth interval in months": "birth_interval",
    "previous birth interval": "birth_interval",
    "mother's interview status": "mother_interview_status",
    "maternity status": "maternity_status",
    "marital status": "marital_status",
    "employment status": "employment",
    "employment": "employment",
    "size at birth": "size_at_birth",
    "mother's nutritional status": "mother_nutritional_status",
    "mother's bmi": "mother_nutritional_status",
    "mother's anaemia status": "mother_anaemia_status",
    "breastfeeding status": "breastfeeding_status",
    "type of cooking fuel": "cooking_fuel",
    "cooking fuel": "cooking_fuel",
    "number of persons in household": "household_size",
    "household size": "household_size",
    "existence of itn in household": "itn_in_household",
    "cooking fuels and technologies": "cooking_fuel",
    "using iud": "using_iud",
    "years preceding the survey": "years_preceding_survey",
    # ---- French-language reports (EDS) ----
    "milieu de résidence": "residence",
    "résidence": "residence",
    "région": "region",
    "niveau d'instruction": "education",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "groupe d'âges": "age",
    "âge": "age",
    "âge en mois": "age",
    "âge de la mère à la naissance": "mother_age",
    "âge à la naissance": "mother_age",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "rang de naissance": "birth_order",
    "nombre d'enfants vivants": "living_children",
    "état matrimonial": "marital_status",
    "emploi dans les 12 derniers mois": "employment",
    "visites prénatales": "anc_visits",
    "lieu de l'accouchement": "place_of_delivery",
    "intervalle avec la naissance précédente": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "statut d'interview de la mère": "mother_interview_status",
    "années ayant précédé l'enquête": "years_preceding_survey",
    "années précédant l'enquête": "years_preceding_survey",
    # ---- Portuguese-language reports (IDS / IIMS) ----
    "área de residência": "residence",
    "residência": "residence",
    "província": "region",
    "região": "region",
    "nível de escolaridade": "education",
    "escolaridade": "education",
    "nível de escolaridade da mãe": "education",
    "quintil de riqueza": "wealth_quintile",
    "quintis de riqueza": "wealth_quintile",
    "quintil de bem-estar económico": "wealth_quintile",
    "quintil de bem-estar": "wealth_quintile",
    "idade": "age",
    "grupo etário": "age",
    "idade em meses": "age",
    "idade da mãe ao nascimento": "mother_age",
    "idade da mãe no nascimento": "mother_age",
    "sexo": "sex",
    "sexo da criança": "sex",
    "ordem de nascimento": "birth_order",
    "estado civil": "marital_status",
}

# Text that wraps onto the line ABOVE a row label (the row then carries the rest).
WRAPPED_PREFIXES = {
    "more than", "smokes", "not interviewed",   # prefix match: "not interviewed but in" ...
    "private medical sector", "private medical", "not seen or no longer",
    # region names split over two lines in narrow label columns
    "western", "greater", "bono", "upper", "north",
}

_SEX = {"male": "male", "female": "female", "masculin": "male", "féminin": "female",
        "homme": "male", "hommes": "male", "femme": "female", "femmes": "female",
        "garçon": "male", "garçons": "male", "fille": "female", "filles": "female",
        "masculino": "male", "feminino": "female", "homens": "male", "mulheres": "female",
        "rapaz": "male", "rapazes": "male", "rapariga": "female", "raparigas": "female",
        "menino": "male", "meninos": "male", "menina": "female", "meninas": "female"}
_NUM = re.compile(r"^\(?[−–-]?\d[\d,]*(?:\.\d+)?\)?$")
_MISSING = {"*", "na", "Na", "NA", "nc"}   # nc = no cases
_FOOTER = re.compile(r"^\d{1,3}\s*\W{1,3}\s*[^\W\d_](?:[^\W\d_]|[ ,’'-])+$|^[^\W\d_](?:[^\W\d_]|[ ,’'-])+\s*\W{1,3}\s*\d{1,3}$")
_FOOTNOTE = re.compile(r"^\d{1,2}\s+[A-Z][a-z]")


def _group_lines(ws: list, tol: float = 2.5, merge_thousands: bool = False) -> list[str]:
    """Words (x0, y0, x1, y1, text, ...) -> one string per printed line.

    merge_thousands: French reports separate thousands with a SPACE ("3 200").
    The separator is word-spacing wide (about 2pt) while columns are 18pt+
    apart, so a digits word followed at word spacing by an exactly-3-digit
    word is one number."""
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list] = []
    ys: list[float] = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    out = []
    for l in lines:
        l = sorted(l, key=lambda w: w[0])
        toks: list[str] = []
        prev = None
        for w in l:
            t = w[4]
            if (merge_thousands and prev is not None and toks
                    and re.fullmatch(r"\(?\d{1,3}(?:\d{3})*", toks[-1])
                    and re.fullmatch(r"\d{3}\)?", t)
                    and w[0] - prev[2] <= 0.45 * (w[3] - w[1])):
                toks[-1] += t
            else:
                toks.append(t)
            prev = w
        out.append(" ".join(toks))
    return out


def page_lines(page, tol: float = 2.5, merge_thousands: bool = False) -> list[str]:
    """One string per printed line, words in reading order (PyMuPDF page)."""
    return _group_lines(page.get_text("words"), tol, merge_thousands)


# a stand-alone French decimal ("42,3", "(8,1)", "−0,5"); French thousands use spaces
_FR_DECIMAL = re.compile(r"(?<![\w,.])(\(?[−–-]?\d+),(\d+\)?)(?![\w,.])")


def read_pdf_lines(path: str, lang: str = "en") -> list[list[str]]:
    """Page lines for a whole report.

    DAMAGED CONTENT STREAMS: on some reports (Côte d'Ivoire EDS 2021) MuPDF
    repairs a table page but loses its text, while pdfminer (pdfplumber) reads
    it. An unrotated page where PyMuPDF finds fewer than 40 words is re-read
    with pdfplumber, whose words are used if there are at least twice as many
    (rotated pages are left alone: pdfplumber reverses /Rotate pages).

    lang="fr" or "pt": decimal commas become points ("42,3" -> 42.3) and
    space-separated thousands are joined ("3 200" -> 3200)."""
    import pymupdf
    # DHS PDFs carry damaged vector-drawing streams; MuPDF repairs them and the
    # text is intact, but it prints one console line per glitch.
    pymupdf.TOOLS.mupdf_display_errors(False)
    fr = lang in ("fr", "pt")
    pages: list[list[str]] = []
    counts: list[int] = []
    weak: list[int] = []
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            words = p.get_text("words")
            if len(words) < 40 and p.rotation == 0:
                weak.append(i)
            pages.append(_group_lines(words, merge_thousands=fr))
            counts.append(len(words))
    if weak:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for i in weak:
                ws = [(w["x0"], w["top"], w["x1"], w["bottom"], w["text"])
                      for w in pdf.pages[i].extract_words()]
                if len(ws) >= max(40, 2 * counts[i]):
                    pages[i] = _group_lines(ws, merge_thousands=fr)
    if fr:
        pages = [[_FR_DECIMAL.sub(r"\1.\2", l) for l in pg] for pg in pages]
    return pages


# ---------------------------------------------------------------- specs
@dataclasses.dataclass
class Col:
    index: int                 # 0-based among the row's numeric columns
    topic: str
    base: int | None = None    # index of the "Number of ..." column for this figure
    unit: str = "percent"


@dataclasses.dataclass
class TableSpec:
    table: str                 # "9.7"
    title: str                 # "Place of delivery" (start of the printed title)
    ncols: int                 # numeric columns per data row
    cols: list[Col]
    population: str = ""       # used when the table has no SECTIONS
    sections: dict | None = None   # {"LIVE BIRTHS": population, ...}
    sex: str = "total"
    age_group: str = "Total"
    header_end: str = r"^(background\s+)?characteristic\b|^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!\s*,)|^caracter[íi]sticas?\b(?!\s*,)"
    paren_flag: str = "based on 25-49 unweighted cases"
    default_breakdown: tuple | None = None   # (slug, label) when rows precede any heading
    ci: bool = False           # values printed as "17 [14, 21]"
    skip_sections: tuple = ()  # sections to read past without emitting


def _norm_heading(text: str) -> str:
    t = text.replace("’", "'").replace("‘", "'").replace("�", "'")
    t = re.sub(r"(?<=[^\W\d_]|\))\d+(?:,\d+)*$", "", t.strip())   # footnote marker(s) "3,5"
    return re.sub(r"\s+", " ", t).strip().lower()


def _clean_label(text: str) -> str:
    t = text.replace("�", "'").replace("’", "'")
    t = re.sub(r"(?<=[^\W\d_]|\))\d$", "", t.strip())        # "Not pregnant1"
    return re.sub(r"\s+", " ", t).strip()


def _num(tok: str) -> tuple[float | None, bool]:
    """(value, parenthesised). None for suppressed / not applicable."""
    if tok in _MISSING:
        return None, False
    paren = tok.startswith("(") and tok.endswith(")")
    t = tok.strip("()").replace(",", "").replace("−", "-").replace("–", "-")
    return float(t), paren


def _is_section(text: str) -> bool:
    t = re.sub(r"\d+$", "", text.strip())
    return (len(t) >= 3 and t.upper() == t
            and re.fullmatch(r"[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ '’/-]*", t) is not None)


def _tokens(line: str, ci: bool) -> list:
    """Split a line into tokens; with ci=True, '17 [14, 21]' -> ('17', 14, 21)."""
    if not ci:
        return line.split()
    out: list = []
    # "17 [14, 21]" (DHS-8) or "17 (CI: 14, 21)" (Zambia/Malawi/Tanzania/Rwanda)
    for tok in re.findall(r"\[[^\]]*\]|\(CI:[^)]*\)|\S+", line):
        m = re.fullmatch(r"(?:\[|\(CI:)\s*([\d.,]+?)\s*,\s*([\d.,]+?)\s*[\])]", tok)
        if m and out and isinstance(out[-1], str) and _NUM.match(out[-1]):
            out[-1] = (out[-1], float(m.group(1).replace(",", "")),
                       float(m.group(2).replace(",", "")))
        else:
            out.append(tok)
    return out


def _split_row(line: str, spec: TableSpec):
    """(label, numeric tokens) if the line is a data row, else None."""
    toks = _tokens(line, spec.ci)
    if len(toks) < spec.ncols:
        return None
    tail = toks[-spec.ncols:]
    for t in tail:
        s = t[0] if isinstance(t, tuple) else t
        if not (_NUM.match(s) or s in _MISSING):
            return None
    label = " ".join(t if isinstance(t, str) else t[0] for t in toks[:-spec.ncols])
    return label, tail


def _table_pages(pages: list[list[str]], spec: TableSpec) -> list[tuple[int, int]]:
    """(page index, line index of the title) for the table's first page and
    every continuation page.

    The title can be printed more than once before the table itself: in the
    table of contents (pages of dotted leaders, skipped) and in the report's
    "Reading and understanding tables" guide, which reprints a sample table
    (Ghana 2022 reprints Table 10.6). The real table is the LAST titled
    occurrence; its continuation pages follow it directly."""
    tid = re.escape(spec.table)
    first = re.compile(rf"^(?:Table(?:au)?|Quadro|Tabela)\s+{tid}(?![\d.])\s+{re.escape(spec.title)}", re.I)
    cont = re.compile(rf"^(?:Table(?:au)?|Quadro|Tabela)\s+{tid}(?![\d.])\W*(?:Continued|\(?suite|\(?continua[çc][ãa]o)", re.I)

    def find(pi, rx):
        for li, line in enumerate(pages[pi]):
            if rx.match(line):
                return li
        return None

    starts = [(pi, li) for pi in range(len(pages))
              if sum("...." in l for l in pages[pi]) < 3
              and (li := find(pi, first)) is not None]
    if not starts:
        raise ValueError(f"Table {spec.table} '{spec.title}' not found")
    found = [starts[-1]]
    pi = found[0][0] + 1
    while pi < len(pages) and (li := find(pi, cont)) is not None:
        found.append((pi, li))
        pi += 1
    return found


def _row_follows(lines: list[str], line: str, spec: "TableSpec") -> bool:
    """True if a data row comes after `line` on the page. _FOOTER ("12 Chapter
    title" / "Title 12") also matches table text such as a heading with a
    spaced footnote ("Birth order 2"); a real footer is never followed by rows.
    Without this check such a heading silently cut the table short (Zambia
    2024 Table 9.1)."""
    after = lines[lines.index(line) + 1:]
    return any(_split_row(l.strip(), spec) is not None for l in after)


# A row label ending in a stand-alone decimal or thousands number ("Rural 12.3",
# "Total (1,204)") means the row has more numbers than ncols. Range labels
# ("Normal (BMI 18.5- 24.9)", "Thin (BMI < 18.5)") are not caught: the number
# there follows "-"/"<" or sits inside an open parenthesis.
_GLUED = re.compile(r"(?<![-–<>(])\s(?:\(\s*[−-]?(?:\d+\.\d+|\d{1,3}(?:,\d{3})+)\s*\)|[−-]?(?:\d+\.\d+|\d{1,3}(?:,\d{3})+))$")


def parse_table(pages: list[list[str]], spec: TableSpec,
                headings: dict | None = None, wrapped: set | None = None) -> list[dict]:
    """Tidy records for one table spec.

    `headings` / `wrapped` ADD country-specific group headings ("county" ->
    "region") and wrapped-label prefixes to the shared HEADINGS /
    WRAPPED_PREFIXES, so a country parser stays self-contained."""
    hmap = {**HEADINGS, **(headings or {})}
    prefixes = WRAPPED_PREFIXES | set(wrapped or ())
    recs: list[dict] = []
    section = None
    group = spec.default_breakdown        # (slug, label)
    hdr_re = re.compile(spec.header_end, re.I)
    for pi, start in _table_pages(pages, spec):
        lines = pages[pi]
        i = start + 1
        while i < len(lines) and not hdr_re.match(lines[i]):
            i += 1
        if i == len(lines):
            raise ValueError(f"Table {spec.table} p{pi + 1}: header end not found")
        pending: list[str] = []
        for line in lines[i + 1:]:
            s = line.strip()
            if (re.match(r"^(Notes?\s?:|Notas?\s?:|na =|nd =|Table(au)?\s|Quadro\s|Tabela\s)", s) or re.match(r"^(continued|\(?suite|\(?continua[çc][ãa]o)", s, re.I)
                    or (_FOOTER.match(s) and _split_row(s, spec) is None
                        and not _row_follows(lines, line, spec))):
                break
            row = _split_row(s, spec)
            if row is None:
                if _FOOTNOTE.match(s):
                    break
                if _is_section(s):
                    section = re.sub(r"\d+$", "", s).strip()
                    if section not in (spec.sections or {}) and section not in spec.skip_sections:
                        raise ValueError(f"Table {spec.table}: unknown section {section!r}")
                    group, pending = spec.default_breakdown, []
                    continue
                pending.append(s)
                h = _norm_heading(" ".join(pending))
                if h in hmap:
                    group = (hmap[h], _clean_label(re.sub(r"\d+(?:,\d+)*$", "", " ".join(pending))))
                    pending = []
                continue
            label, tail = row
            if pending:
                pre = _norm_heading(" ".join(pending))
                if not any(pre == p or pre.startswith(p + " ") for p in prefixes):
                    raise ValueError(
                        f"Table {spec.table} p{pi + 1}: unrecognised label-only line(s) "
                        f"{pending!r} before row {label!r}; add the heading to "
                        f"HEADINGS or the prefix to WRAPPED_PREFIXES")
                label = " ".join(pending + [label])
                pending = []
            label = _clean_label(label)
            if _GLUED.search(label):
                raise ValueError(f"Table {spec.table} p{pi + 1}: row label {label!r} ends in a "
                                 f"number - the row has more than ncols={spec.ncols} numbers")
            if not label:
                raise ValueError(f"Table {spec.table} p{pi + 1}: data row without a label: {s!r}")
            if section in spec.skip_sections:
                continue
            population = (spec.sections or {}).get(section, spec.population) if section else spec.population
            if not population:
                raise ValueError(f"Table {spec.table}: no population for section {section!r}")
            if label.lower() in ("total", "ensemble"):
                slug, blabel, bval = "total", "Total", "Total"
            else:
                if group is None:
                    raise ValueError(f"Table {spec.table} p{pi + 1}: row {label!r} before any heading")
                slug, blabel, bval = group[0], group[1], label
            for c in spec.cols:
                tok = tail[c.index]
                lo = hi = None
                if isinstance(tok, tuple):
                    tok, lo, hi = tok
                v, paren = _num(tok)
                if v is None:
                    continue
                base = None
                if c.base is not None:
                    bt = tail[c.base]
                    base = _num(bt[0] if isinstance(bt, tuple) else bt)[0]
                sex = spec.sex
                if slug == "sex" and bval.lower() in _SEX:
                    sex = _SEX[bval.lower()]
                recs.append({
                    "topic": c.topic,
                    "population": population,
                    "sex": sex,
                    "age_group": bval if slug == "age" else spec.age_group,
                    "breakdown": slug,
                    "breakdown_label": blabel,
                    "breakdown_value": bval,
                    "geography": bval if slug == "region" else "Total country",
                    "value": v,
                    "unit": c.unit,
                    "ci_low": lo,
                    "ci_high": hi,
                    "base_n": base,
                    "flag": spec.paren_flag if paren else "",
                    "table_ref": f"Table {spec.table}",
                    "series_code": f"T{spec.table}:c{c.index}",
                })
        # Lines that never became a heading or a row mean the spec's column
        # count is wrong (or a heading is unknown): say so, never skip silently.
        if pending:
            raise ValueError(f"Table {spec.table} p{pi + 1}: unread line(s) {pending[:3]!r} "
                             f"(check ncols={spec.ncols})")
    if not recs:
        raise ValueError(f"Table {spec.table}: no rows read")
    return recs


def parse_report(path: str, specs: list[TableSpec], headings: dict | None = None,
                 wrapped: set | None = None, lang: str = "en") -> list[dict]:
    pages = read_pdf_lines(path, lang=lang)
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, headings, wrapped))
    return out


_URBAN = {"urban", "urbain", "urbaine", "urbana", "urbano", "ensemble urbain", "total urban"}
_RURAL = {"rural", "rurale", "ensemble rural", "total rural"}


def _locality(label: str) -> str:
    """urban / rural for the whole urban or rural area; other for a city or
    sub-stratum printed under residence ("Bamako", "Other urban", "Autres villes")."""
    s = re.sub(r"\s+", " ", str(label).strip().lower())
    return "urban" if s in _URBAN else "rural" if s in _RURAL else "other"


def to_frame(recs: list[dict], survey: str, period: str, reference_period: str,
             survey_type: str = "dhs"):
    """Attach the survey identity every health row carries, and name the
    columns as the other survey indicators (labour, poverty, MPI) do: the
    row label as printed is `characteristic`, and the urban/rural cut is also
    carried in `locality` / `locality_label` (records keep the engine's
    internal key `breakdown_value`)."""
    import pandas as pd
    df = pd.DataFrame(recs).rename(columns={"breakdown_value": "characteristic"})
    res = df["breakdown"] == "residence"
    df["locality"] = [_locality(c) if r else "all" for c, r in zip(df["characteristic"], res)]
    df["locality_label"] = df["characteristic"].where(res, "Total")
    df["survey"] = survey
    df["survey_type"] = survey_type
    df["period"] = period
    df["reference_period"] = reference_period
    df["frequency"] = "ad_hoc"
    return df

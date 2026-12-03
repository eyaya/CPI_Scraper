"""Somali Health and Demographic Survey 2020 report (Directorate of National Statistics) -> tidy health rows.

Official name: "The Somali Health and Demographic Survey 2020" (SHDS),
produced by the Directorate of National Statistics (DNS, now the Somalia
National Bureau of Statistics, SNBS) of the Ministry of Planning, Investment
and Economic Development, with the Ministry of Health and Human Services and
the statistical offices of the Federal Member States; UNFPA technical
support. Fieldwork 2018-2019 ("conducted from 2018-2019", Preface) -> period
2018, reference_period "2018/19". DHS-model questionnaire; women's
questionnaire for EVER-MARRIED women age 15-49, so most woman-level
populations say "ever-married". Source: the SNBS's own file
(nbs.gov.so/wp-content/uploads/2023/05/SHDS-Report-2020.pdf).

THE REPORT IS NOT AN ICF LAYOUT, and its tables leave empty cells BLANK, so a
row prints a varying count of numbers and the shared engine's fixed-count
row split cannot place them. This module therefore reads each table by
GEOMETRY: every number is assigned to the column whose right edge it sits
under, the column edges being taken from the page's complete rows (_grid).
A number that fits no column, or two numbers in one column, raises. Row
labels are read as printed; centred labels wrapped above / below their
numbers line are joined from the known fragments in PREFIXES / SUFFIXES (any
other label-only line raises). Pages printed sideways (4.18, 7.1, 7.3) are
read upright (gambia_dhs_2013's direction logic, re-implemented on words).

Tables read: CPR any / modern by age (4.18; the number of women prints on
the line below each row and is merged back), demand satisfied by modern
methods (4.20), skilled ANC (5.1), ANC 4+ by residence (5.2, transposed),
skilled birth attendance (5.5), facility delivery (5.6), PNC within 2 days
mother / newborn (5.7, 5.8), low birth weight (6.1), DPT3 / measles / all
basic (6.2), ARI care (6.3), stunting (7.1), EBF (7.3, the 0-5 row is the
national figure), disability prevalence (12.4) and the MMR (Table 13.4,
with its printed CI).

AS PUBLISHED, WITH THREE BLOCKS DROPPED (nothing derived or re-aligned):
* Table 5.6's "Number of ANC visits" block is misaligned IN THE PDF: the
  "None" label has no numbers and every following label carries the numbers
  of the row above (the "Type of residence" heading line carries the "Don't
  know/missing" figures). The block is dropped; the rest of 5.6 is read.
* Table 7.1's weight-for-height and weight-for-age blocks are internally
  inconsistent as printed (e.g. Total wasting "below -3 SD" 11.9 > "below
  -2 SD" 8.5, which is impossible; the report's own SDG summary gives
  wasting 11.9, i.e. the -3 column, and malnutrition 21), so the column a
  figure belongs to cannot be read from the table: wasting, overweight and
  underweight are NOT emitted. Height-for-age is consistent (below -3 <
  below -2 on every row; Total 26.9 = the SDG summary) and stunting is
  emitted.

NOT IN THIS ROUND: neonatal mortality (no early childhood mortality table is
printed), ORS / zinc (Table 6.5 prints only advice sought), health insurance
"any coverage" (Table 3.8 prints scheme types and None only), ITN indicators
(no net tables), anaemia, HIV (not tested), the national-schedule
vaccination (only the SDG summary), ANC 8+.
"""
from __future__ import annotations

import re
import statistics

from .dhs_report import to_frame

SURVEY = "Somalia SHDS 2020"
PERIOD = "2018"
REFERENCE_PERIOD = "2018/19"

HEADINGS = {
    "age": "age",
    "age in months": "age",
    "sex": "sex",
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "antenatal care visits": "anc_visits",
    "number of anc visits": "anc_visits",
    "place of delivery": "place_of_delivery",
    "type of residence": "residence",
    "type of place of residence": "residence",
    "education": "education",
    "highest education level": "education",
    "highest educational level": "education",
    "mother's education": "education",
    "wealth quintile": "wealth_quintile",
    "mother's smoking status": "smoking_status",
    "cooking fuel": "cooking_fuel",
    "size at birth": "size_at_birth",
    "mother's nutritional status": "mother_nutritional_status",
}
# label fragments printed on their own line ABOVE / BELOW the row's numbers
PREFIXES = {"smokes", "does not", "don't know/", "average or", "thin (bmi <", "normal (bmi",
            "overweight/", "straw/shrubs/", "no food cooked in"}
SUFFIXES = {"missing", "tobacco", "smoke", "larger", "18.5)", "18.5-24.9)", "obese (bmi",
            ">= 25)", "grass", "household", "cigarettes/"}

_SEX = {"male": "male", "female": "female"}

_CMW = "Currently married women age 15-49"
_EMW_LB5 = "Ever-married women age 15-49 with a live birth in the 5 years preceding the survey"
_W_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent live birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_W_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (last live birth)"
_NB2 = "Last live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_DIS = "Household members"
_MMR_POP = "Live births in the 2 years preceding the survey"
_W = dict(sex="female", age_group="15-49")


class Spec:
    def __init__(self, table, title, ncols, cols, population, sex="total", age_group="Total",
                 start=None, default=None, drop=None, total_age=None, unit="percent",
                 need_total=True):
        self.table, self.title, self.ncols, self.cols = table, title, ncols, cols
        self.population, self.sex, self.age_group = population, sex, age_group
        self.start = start            # regex of the first body line (default: a known heading)
        self.default = default        # (slug, label) for rows before any heading
        self.drop = drop              # (from-label regex, to-label regex): lines dropped, exclusive end
        self.total_age = total_age    # age_group written on the Total row
        self.unit = unit
        self.need_total = need_total  # False: the table has no Total row (7.3 ends at its Note)


# cols: (index, topic, base index)
SPECS = [
    # Any, Any modern, IUD, Inj, Impl, Pills, condom, LAM, Any trad, Rhythm, Not using, Total, N
    Spec("4.18", "Current use of contraception by age", 13,
         [(0, "contraceptive_prevalence_any", 12), (1, "contraceptive_prevalence_modern", 12)],
         _CMW, start=r"^15-19\b", default=("age", "Age"), **_W),
    # Unmet x3, Met x3, Demand x3, % satisfied, % satisfied by modern, N
    Spec("4.20", "Need and demand for birth spacing among currently married", 12,
         [(10, "fp_demand_satisfied_modern", 11)], _CMW, **_W),
    # Doctor/CO, Nurse/midwife, TBA/other, No ANC, Total, % skilled, N
    Spec("5.1", "Antenatal care", 7, [(5, "anc_skilled_provider", 6)], _EMW_LB5, **_W),
    # Doctor/CO, Nurse/midwife, TBA, Relative/other, No one, Total, % skilled, % CS, N
    Spec("5.5", "Assistance during delivery", 9, [(6, "skilled_birth_attendance", 8)], _LB5),
    # Public, Private, Home, Other, Total, % facility, N
    Spec("5.6", "Place of delivery", 7, [(5, "facility_delivery", 6)], _LB5,
         drop=(r"^Number of$", r"^residence$")),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % 2 days, N
    Spec("5.7", "Timing of first postnatal check-up for the mother", 10,
         [(8, "postnatal_check_mother_2days", 9)], _W_LB2, **_W),
    # 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % 2 days, N
    Spec("5.8", "Timing of first postnatal checkup for the newborn", 9,
         [(7, "postnatal_check_newborn_2days", 8)], _NB2),
    # v.small, smaller, average+, DK, Total, % with weight, N births, < 2.5 kg, N with weight
    Spec("6.1", "Child’s weight and size at birth", 9, [(7, "low_birth_weight", 8)], _LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, N
    Spec("6.2", "Vaccinations by background characteristics", 13,
         [(3, "vaccination_dtp3", 12), (8, "vaccination_mcv1", 12), (9, "fully_vaccinated_basic", 12)],
         _V, age_group="12-23 months"),
    # % ARI, N, % sought, % antibiotics, N with ARI
    Spec("6.3", "Prevalence and treatment of symptoms of ARI", 5, [(2, "ari_care_sought", 4)],
         _ARI, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ (4) | WAZ (4) | extra mean, N  -- only HAZ is read
    Spec("7.1", "Nutritional status of children", 14, [(1, "stunting", 3)], _ANTH,
         age_group="0-59 months", start=r"^(Age in months|Type of)$"),
    # Not bf, Excl., water, non-milk, other milk, compl., Total, % bf, N youngest, % bottle, N
    Spec("7.3", "Breastfeeding status by age", 11, [(1, "exclusive_breastfeeding", 8)], _EBF,
         age_group="0-5 months", start=r"^0-1\b", default=("age", "Age in months"), need_total=False),
    # Prevalence, N members, Sight, Hearing, Speech, Learning, Mobility, Self-care,
    # Mental, N with disabilities
    Spec("12.4", "Prevalence of disability and common types of disability", 10,
         [(0, "disability_prevalence", 1)], _DIS),
]

_NUM = re.compile(r"^\(?-?\d[\d,]*(?:\.\d+)?\)?$|^\*$")
_EBF_AGES = {"0-1", "2-3", "4-5"}


# ------------------------------------------------------------ page geometry
def _xform(d, b):
    x0, y0, x1, y1 = b
    if d == (1, 0):
        return x0, y0, x1, y1
    if d == (0, -1):
        return -y1, x0, -y0, x1
    if d == (0, 1):
        return y0, -x1, y1, -x0
    return None


def _page_words(page) -> list[tuple]:
    """Words (x0, y0, x1, y1, text) in the page's dominant text direction."""
    lines = [(tuple(round(v) for v in l["dir"]), l)
             for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])]
    if not lines:
        return []
    counts: dict = {}
    for d, _ in lines:
        counts[d] = counts.get(d, 0) + 1
    dom = max(counts, key=counts.get)
    words = []
    for d, l in lines:
        if d != dom or _xform(d, (0, 0, 0, 0)) is None:
            continue
        cur: list = []

        def flush():
            if cur:
                bs = [_xform(d, c["bbox"]) for c in cur]
                words.append((min(b[0] for b in bs), min(b[1] for b in bs),
                              max(b[2] for b in bs), max(b[3] for b in bs),
                              "".join(c["c"] for c in cur)))
                cur.clear()
        for s in l["spans"]:
            for c in s["chars"]:
                if c["c"].isspace():
                    flush()
                else:
                    cur.append(c)
        flush()
    return words


def _lines(words, tol: float = 2.5) -> list[list[tuple]]:
    words = sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    out: list[list] = []
    ys: list[float] = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if out and abs(ys[-1] - yc) <= tol:
            out[-1].append(w)
        else:
            out.append([w])
            ys.append(yc)
    return [sorted(l, key=lambda w: w[0]) for l in out]


def _text(line) -> str:
    return re.sub(r"\s+", " ", " ".join(w[4] for w in line)).strip()


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip().lower()


def _read(path: str) -> list[list[list[tuple]]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_lines(_page_words(p)) for p in doc]


# ------------------------------------------------------------ table reading
def _table_pages(pages, spec) -> list[tuple[int, int]]:
    first = re.compile(rf"^Table {re.escape(spec.table)} {re.escape(spec.title)}")
    cont = re.compile(rf"^Table {re.escape(spec.table)} Continued")
    starts = []
    for pi, lines in enumerate(pages):
        for li, l in enumerate(lines):
            if first.match(_text(l)):
                starts.append((pi, li))
                break
    if not starts:
        raise ValueError(f"Table {spec.table} '{spec.title}' not found")
    found = [starts[-1]]
    pi = found[0][0] + 1
    while pi < len(pages):
        hit = next((li for li, l in enumerate(pages[pi][:4]) if cont.match(_text(l))), None)
        if hit is None:
            break
        found.append((pi, hit))
        pi += 1
    return found


def _split(line, label_right: float):
    """(label words, numeric words): numbers sit right of the label column."""
    lab, nums = [], []
    for w in line:
        if _NUM.match(w[4]) and w[2] > label_right:
            nums.append(w)
        elif nums:
            raise ValueError(f"word {w[4]!r} after the numbers in {_text(line)!r}")
        else:
            lab.append(w)
    return lab, nums


def _columns(body, ncols: int) -> list[float]:
    """Right edges of the ncols columns, from the rows whose numbers fill every column."""
    full = []
    for line in body:
        toks = [w for w in line if _NUM.match(w[4])]
        # a full row: exactly ncols numbers after a non-numeric label (or ncols+1 with a
        # numeric label such as a birth order "1")
        if len(toks) == ncols and not _NUM.match(line[0][4]):
            full.append([w[2] for w in toks])
        elif len(toks) == ncols + 1 and _NUM.match(line[0][4]):
            full.append([w[2] for w in toks[1:]])
    if not full:
        raise ValueError("no complete row to take the column edges from")
    return [statistics.median(c) for c in zip(*full)]


def _assign(nums, edges, where):
    gaps = [b - a for a, b in zip(edges, edges[1:])]
    tol = 0.5 * min(gaps) if gaps else 20
    cells: dict[int, str] = {}
    for w in nums:
        j = min(range(len(edges)), key=lambda k: abs(edges[k] - w[2]))
        if abs(edges[j] - w[2]) > tol:
            raise ValueError(f"{where}: number {w[4]!r} fits no column")
        if j in cells:
            raise ValueError(f"{where}: two numbers in column {j} ({cells[j]!r}, {w[4]!r})")
        cells[j] = w[4]
    return cells


def _rows(pages, spec) -> list[dict]:
    """Rows {label, cells, group} of one table, all its pages."""
    rows: list[dict] = []
    group = spec.default
    done = False
    for pi, li in _table_pages(pages, spec):
        lines = pages[pi]
        # body start: the spec's start line, else the first known heading (which may be
        # printed over two or three lines: "Mother's age at" / "birth")
        st = None
        for k in range(li + 1, len(lines)):
            t = _text(lines[k])
            heads = [re.sub(r"\s?\d+$", "", _norm(" ".join(_text(x) for x in lines[k:k + n])))
                     for n in (1, 2, 3)]
            if (spec.start and re.match(spec.start, t)) or (
                    not spec.start and any(h in HEADINGS for h in heads)):
                st = k
                break
        if st is None:
            raise ValueError(f"Table {spec.table} p{pi + 1}: body start not found")
        body = []
        for line in lines[st:]:
            t = _text(line)
            if re.match(r"^(Note|\d\s?[A-Z][a-z]|\d [A-Z]|n/a =|LAM =|Figures in|Table )", t) and body:
                break
            body.append(line)
            if re.match(r"^Total\d?\b", t) and re.search(r"\d", t[5:]):
                done = True
                break
        edges = _columns(body, spec.ncols)
        label_right = edges[0] - 0.75 * min(b - a for a, b in zip(edges, edges[1:]))
        pending: list[str] = []
        dropping = False
        for line in body:
            lab, nums = _split(line, label_right)
            label = _text(lab)
            if spec.drop and re.match(spec.drop[0], label) and not nums:
                dropping = True
            if dropping:
                if re.match(spec.drop[1], label):
                    dropping = False
                    pending = []
                    label = "Type of residence"   # the heading the dropped block swallowed
                    group = (HEADINGS[_norm(label)], label)
                continue
            if not nums:
                n = _norm(label)
                full = _norm(" ".join(pending + [label]))
                full = re.sub(r"\s?\d+$", "", full)       # heading footnote ("Size at birth 3")
                if full in HEADINGS:
                    group = (HEADINGS[full], re.sub(r"\s?\d+$", "", " ".join(pending + [label])))
                    pending = []
                elif n in SUFFIXES and rows and not pending:
                    rows[-1]["label"] += " " + label
                elif any(_norm(" ".join(pending + [label])).startswith(p) for p in PREFIXES) \
                        or any(p.startswith(full) for p in HEADINGS):
                    pending.append(label)
                else:
                    raise ValueError(f"Table {spec.table} p{pi + 1}: unrecognised label-only line "
                                     f"{label!r} (pending {pending!r})")
                continue
            cells = _assign(nums, edges, f"Table {spec.table} p{pi + 1} row {label!r}")
            if not label and not pending and rows and not set(cells) & set(rows[-1]["cells"]):
                rows[-1]["cells"].update(cells)        # N printed on the line below (4.18)
                continue
            if pending:
                label = " ".join(pending + ([label] if label else []))
                pending = []
            if not label:
                raise ValueError(f"Table {spec.table} p{pi + 1}: numbers without a label")
            rows.append({"label": label, "cells": cells, "group": group})
        if pending:
            raise ValueError(f"Table {spec.table} p{pi + 1}: unread line(s) {pending!r}")
        if done:
            break
    if not done and spec.need_total:
        raise ValueError(f"Table {spec.table}: Total row not found")
    return rows


def _val(tok):
    if tok is None or tok == "*":
        return None, False
    paren = tok.startswith("(")
    return float(tok.strip("()").replace(",", "")), paren


def _records(pages, spec) -> list[dict]:
    recs = []
    for r in _rows(pages, spec):
        label = re.sub(r"\s+", " ", r["label"]).strip()
        if re.fullmatch(r"Total\d?", label):
            slug, blabel, bval = "total", "Total", "Total"
        else:
            if r["group"] is None:
                raise ValueError(f"Table {spec.table}: row {label!r} before any heading")
            slug, blabel, bval = r["group"][0], r["group"][1], label
        if spec.table == "7.3":
            if bval == "0-5":
                slug, blabel, bval = "total", "Total", "Total"
            elif bval not in _EBF_AGES and slug != "total":
                continue
        for idx, topic, base in spec.cols:
            v, paren = _val(r["cells"].get(idx))
            if v is None:
                continue
            b, _ = _val(r["cells"].get(base))
            sex = _SEX.get(bval.lower(), spec.sex) if slug == "sex" else spec.sex
            age = bval if slug == "age" else spec.age_group
            recs.append({
                "topic": topic, "population": spec.population, "sex": sex, "age_group": age,
                "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
                "geography": "Total country", "value": v, "unit": spec.unit,
                "ci_low": None, "ci_high": None, "base_n": b,
                "flag": "based on 25-49 unweighted cases" if paren else "",
                "table_ref": f"Table {spec.table}", "series_code": f"T{spec.table}:c{idx}",
            })
    if not recs:
        raise ValueError(f"Table {spec.table}: no rows read")
    return recs


def _rec(topic, population, slug, blabel, bval, value, table, code, unit="percent", base=None,
         lo=None, hi=None, **kw):
    r = {"topic": topic, "population": population, "sex": "total", "age_group": "Total",
         "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
         "geography": "Total country", "value": value, "unit": unit, "ci_low": lo, "ci_high": hi,
         "base_n": base, "flag": "", "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _page_text(pages, title) -> list[str]:
    hits = [pi for pi, lines in enumerate(pages) if any(_text(l).startswith(title) for l in lines)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return [_text(l) for l in pages[hits[-1]]]


def _anc4(pages) -> list[dict]:
    """Table 5.2 is transposed: columns Urban, Rural, Nomadic, Total."""
    lines = _page_text(pages, "Table 5.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    row = rf"{num} {num} {num} {num}"
    four = [m for m in (re.match(rf"^4\+ {row}$", s) for s in lines) if m]
    nw = [m for m in (re.match(rf"^Number of women {row}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 5.2: '4+' or 'Number of women' row not found once")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Nomadic", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Type of residence")
        out.append(_rec("anc_4plus_visits", _W_LB5, slug, bl, lab, float(four[0].group(i + 1)), "5.2",
                        "T5.2:4+", base=float(nw[0].group(i + 1).replace(",", "")), **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _page_text(pages, "Table 13.4 Female population")
    v = [m for m in (re.match(r"^MMR (\d+)$", s) for s in lines) if m]
    ci = [m for m in (re.match(r"^MMR CI (\d+)-(\d+)$", s) for s in lines) if m]
    if len(v) != 1 or len(ci) != 1:
        raise ValueError("Table 13.4: 'MMR' / 'MMR CI' lines not found once")
    return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total", float(v[0].group(1)),
                 "13.4", "T13.4:mmr", unit="per_100000_live_births", lo=float(ci[0].group(1)),
                 hi=float(ci[0].group(2)), **_W)]


def parse(local_path: str):
    pages = _read(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(_records(pages, spec))
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"somalia_shds_2020": parse}
SOURCE_FILE = ("Somalia", "somalia_shds_2020_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 5.7,
    ("contraceptive_prevalence_modern", _CMW): 0.7,
    ("fp_demand_satisfied_modern", _CMW): 2.1,
    ("anc_skilled_provider", _EMW_LB5): 31.1,
    ("anc_4plus_visits", _W_LB5): 8.2,
    ("skilled_birth_attendance", _LB5): 31.9,
    ("facility_delivery", _LB5): 20.8,
    ("postnatal_check_mother_2days", _W_LB2): 10.7,
    ("postnatal_check_newborn_2days", _NB2): 9.6,
    ("low_birth_weight", _LBW): 8.7,
    ("vaccination_dtp3", _V): 12.0,
    ("vaccination_mcv1", _V): 22.7,
    ("fully_vaccinated_basic", _V): 10.7,
    ("ari_care_sought", _ARI): 22.2,
    ("stunting", _ANTH): 26.9,
    ("exclusive_breastfeeding", _EBF): 33.3,
    ("disability_prevalence", _DIS): 4.7,
    ("maternal_mortality_ratio", _MMR_POP): 692.0,
}

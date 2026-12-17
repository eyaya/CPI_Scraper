"""Birth registration tables of DHS / MICS reports already retained by the health indicator.

The health indicator owns the reports, their survey identity and the table engines
(dhs_report, mics_report); a round here is one entry of rounds.ROUNDS naming the table and
its columns. Headings and wrapped labels are taken from the round's own health module.

THE ARITHMETIC PROVES THE COLUMNS: in every row the certificate parts must sum to the
printed registered total (0.15 tolerance; a row that does not is raised unless the round
lists it in `as_printed`). Layouts without parts are checked against the national total only.
"""
from __future__ import annotations

import os
import re

import pandas as pd

from indicators.health import parsers as health
from indicators.health.parsers import dhs_report as D, mics_report as M
from indicators.health.parsers.dhs_report import Col, TableSpec

RATE, CERT = "birth_registration_rate", "birth_certificate"
HAS, SEEN, UNSEEN, NOCERT = ("Has a birth certificate", "Birth certificate seen", "Birth certificate not seen",
                             "Registered, no birth certificate")
U5 = "Children under age 5"
# layout -> (number of printed columns, {column: category}, column of the registered total, base column)
LAYOUTS = {
    "dhs": (4, {0: HAS, 1: NOCERT}, 2, 3),
    "mics": (7, {0: SEEN, 1: UNSEEN, 2: NOCERT}, 3, 4),
    "mics5": (5, {0: SEEN, 1: UNSEEN, 2: NOCERT}, 3, 4),
}


# group headings these tables print beyond the shared vocabulary
HEADINGS = {
    "age de l'enfant": "age", "âge de l'enfant": "age", "age (mois)": "age", "âge (mois)": "age", "edad": "age",
    "âge de l'enfant en mois": "age", "âge de la mère à la naissance": "mother_age", "age of mother": "mother_age",
    "survie des parents": "parental_survival", "lga": "region", "state": "region", "district": "region",
    "département": "region", "departement": "region", "indice de bien-être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile", "quintiles de bien-être économique": "wealth_quintile",
    "wealth index quintiles": "wealth_quintile", "education/ mother's education": "education",
    "mother's functional difficulties (age 18-49 years)": "mother_functional_difficulty",
    "dificuldades funcionais da mãe (18-49 anos de idade)": "mother_functional_difficulty",
    "dificuldades funcionais da criança (2-4 anos de idade)": "functional_difficulty",
    "nível de educação da mãe": "education", "etnia do chefe do agregado familiar": "ethnicity",
    "idade (em meses)": "age", "meio de residência": "residence", "child's age in months": "age",
    "milieu": "residence", "milieu de résidence": "residence", "niveau d'instruction de la mère": "education",
    "instruction de la mère": "education", "zone": "zone", "ecological zone": "zone", "county": "region",
    "quintile de richesse": "wealth_quintile", "mainland/zanzibar": "mainland_zanzibar", "type of residence": "residence",
    "mother/caretaker's age": "mother_age", "niveau d'instruction de la mère": "education",
    "quintiles des indices de richesse": "wealth_quintile", "âge de la mère": "mother_age", "children's age": "age", "child's age": "age", "geo-political zone": "zone",
    "quintile du bien-être économique": "wealth_quintile", "indice de bem-estar económico": "wealth_quintile", "indice de bem- estar económico": "wealth_quintile",
    "nível de instrução da mãe": "education", "província": "zone", "langue du chef de ménage": "ethnicity",
    "niveau d'instruction de la mere": "education", "quintile du bien-etre economique": "wealth_quintile",
    "age de l'enfant (en mois)": "age", "wilaya": "region", "quintiles de bien-être économique du ménage": "wealth_quintile",
    "mother's functional difficulties (age 18-49 years)*": "mother_functional_difficulty", "area": "residence",
    "sexo": "sex", "residencia": "residence", "región": "region", "quintil de riqueza": "wealth_quintile",
    "quintiles de riqueza": "wealth_quintile", "nivel de educación": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "child's functional difficulty (age 2-4 years)": "functional_difficulty",
    "child's functional difficulties (age 2-4 years)": "functional_difficulty",
    "mother's functional difficulties": "mother_functional_difficulty", "sexe": "sex", "age": "age",
}


def _vocabulary(mod):
    """Group headings and wrapped-label prefixes declared by the round's health module."""
    heads, wrapped = {}, set()
    for k, v in vars(mod).items():
        if isinstance(v, dict) and v and all(isinstance(a, str) and isinstance(b, str) for a, b in v.items()):
            if all(re.fullmatch(r"[a-z_0-9]+", b) for b in v.values()):
                heads.update(v)
        elif isinstance(v, (set, frozenset)) and v and all(isinstance(a, str) for a in v):
            wrapped |= {a.lower() for a in v}
    return heads, wrapped


def source_file(name: str) -> str:
    return "/".join(("indicators/health/source_data", *health.MODULES[name].SOURCE_FILE))


def read_round(path: str, name: str, spec: dict) -> pd.DataFrame:
    mod = health.MODULES[name]
    heads, wrapped = _vocabulary(mod)
    heads = {**heads, **spec.get("headings", {})}
    wrapped |= set(spec.get("wrapped", ()))
    if isinstance(spec["layout"], str):
        ncols, parts, total, base = LAYOUTS[spec["layout"]]
    else:
        ncols, parts, total, base = spec["layout"]
    cols = [Col(i, f"{CERT}|{c}", base) for i, c in parts.items()]
    if total is not None:
        cols.append(Col(total, f"{RATE}|Total", base))
    lang = spec.get("lang", "en")
    pages = _read_pages(path, "pt" if lang == "es" else lang, {n for _, ps in spec["tables"] for n in ps},
                        spec.get("clip"))
    above = spec.get("label_above", False)
    subs = [(rf"^({h})\s+(?=\S.*\d)", r"\1\n") for h in spec.get("inline", ())] + list(spec.get("subs", ()))
    hmap = {**D.HEADINGS, **M.MICS_HEADINGS, **HEADINGS, **heads}
    prefixes = D.WRAPPED_PREFIXES | wrapped
    recs = []
    for table, pnos in spec["tables"]:
        ts = TableSpec(table, "x", ncols, cols, population=spec.get("population", U5),
                       age_group="Total")
        mini = []
        for k, pno in enumerate(pnos):
            body = _body(_subs(pages[pno], subs), table, ts, hmap, prefixes, lang, name, above)
            mini.append([f"Table {table} x" if k == 0 else f"Table {table} Continued", "characteristic", *body, "Note:"])
        _subs_used(pages, pnos, subs, name)
        group = None
        for pg in mini:                      # a continuation page may open in the middle of a group
            if group and pg[2:] and D._split_row(pg[2], ts) and D._split_row(pg[2], ts)[0].lower() not in _TOTAL:
                pg.insert(2, group)
            group = next((l for l in reversed(pg[2:-1]) if D._split_row(l, ts) is None
                          and D._norm_heading(l) in hmap), group)
        recs += D.parse_table(mini, ts, hmap, prefixes)
    # a table split over two printed tables repeats its Total row
    seen, out = {}, []
    for r in recs:
        k = (r["topic"], r["breakdown"], r["breakdown_label"], r["breakdown_value"], r["age_group"])
        if k in seen:
            if seen[k] != r["value"]:
                raise ValueError(f"{name}: {k} printed twice with different values")
            continue
        seen[k] = r["value"]
        out.append(r)
    if spec.get("prove", True) and total is not None:
        _prove(name, out, parts, spec.get("as_printed", ()))
    return _frame(out, mod, spec)


_TITLE = r"(?:Table(?:au)?|Tabela|Quadro|Cuadro)"
_TOTAL = ("total", "ensemble", "togo", "national")
_STOP = re.compile(rf"^(?:{_TITLE}\s+[A-Z]{{0,3}}[ .:]{{0,2}}\d|Notes?\s?:|Nota\s?:|\[?1\]?\s?(?:MICS|Indicat))", re.I)


def _read_pages(path, lang, pnos, clip):
    """{page: lines}; clip=(x0, x1) keeps the table column of a page with text beside it. A page is
    its 1-based number, or (number, clip) for one half of a two-page spread."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    fr = lang in ("fr", "pt")
    out = {}
    with pymupdf.open(path) as doc:
        for n in pnos:
            no, cl = n if isinstance(n, tuple) else (n, clip)
            hor, ver = M.page_words_upright(doc[no - 1], cl)
            lines = D._group_lines(hor, merge_thousands=fr)
            if ver:
                lines += D._group_lines(ver, merge_thousands=fr)
            if fr:
                lines = [D._FR_DECIMAL.sub(r"\1.\2", re.sub(r"(?<=\s),(?=\d)", "0,", l)) for l in lines]
            out[n] = [re.sub(r"(?<=\d)[\u2009\u202f](?=\d{3}\b)", "", re.sub("-\xad\u2010?|\xad\u2010", "-", l))
                      for l in lines]
    return out


def _subs(lines, subs):
    for a, b in subs:
        lines = [x for l in lines for x in re.sub(a, b, l).split("\n") if x.strip()]
    return lines


def _subs_used(pages, pnos, subs, name):
    dead = [a for a, _ in subs if not any(re.search(a, l) for p in pnos for l in pages[p])]
    if dead:
        raise ValueError(f"{name}: line substitution(s) never applied: {dead}")


def _clean(line, lang):
    """Cells printed as a dash, dagger or stray dot are 'not available'; pt/es thousands use a dot."""
    line = re.sub(r"^(\d+) [-–] (\d+)(?= )", r"\1-\2", line)      # an age band printed "2 – 4"
    toks = [re.sub(r"^(\(?)\.(?=\d)", r"\g<1>0.", t) for t in line.split()]
    k = len(toks)
    while k > 1 and (D._NUM.match(toks[k - 1]) or re.fullmatch(r"[-–—†*.]+|[xX]|\(\*\)|[nN][aA]|\(?\d+(?:[.,]\d+)?[.,]+\)?", toks[k - 1])):
        k -= 1
    cells = []
    for t in toks[k:]:
        if re.fullmatch(r"\(?\d+(?:[.,]\d+)?[.,]+\)?", t):      # "43,5." / "40.": a stray stop after the figure
            t = re.sub(r"[.,]+(?=\)?$)", "", t).replace(",", ".")
        elif not D._NUM.match(t):
            t = "na"
        elif lang in ("pt", "es") and re.fullmatch(r"\d{1,3}\.\d{3}", t):
            t = t.replace(".", "")
        cells.append(t)
    return " ".join(toks[:k] + cells)


def _cells(line):
    """Number of figures on a line that carries nothing but figures, else 0."""
    t = line.split()
    return len(t) if all(D._NUM.match(x) or x == "na" for x in t) else 0


def _known(text, hmap):
    h = D._norm_heading(text)
    for t in (h, re.sub(r"\s*(?:\[?[a-f1-9]\]?\s*,?\s*)+$", "", h), re.sub(r"(?<=[a-z\u00e0-\u00ff)])[a-f](?:,\s?[a-f])*$", "", h)):
        if t in hmap:
            return t
    return None


def _body(lines, table, ts, hmap, prefixes, lang, name, above=False):
    """The table's lines from its first group heading (or row) to its last row, headings normalised.

    Everything between two rows must be a known heading or part of a wrapped label: the engine
    raises on anything else. Lines after the last row (notes, running text) are dropped."""
    tid = re.escape(table).replace(r"\.", r"[.,:]\s?").replace(r"\ ", r"\s*")
    at = [i for i, l in enumerate(lines) if re.match(rf"^\W*(?:\[Tab[^\]]*\]\s*)?{_TITLE}\s+{tid}(?![\d])", l.strip(), re.I)]
    if not at:
        raise ValueError(f"{name}: Table {table} title not on the stated page")
    best = None
    for i in at:
        seg = []
        for l in lines[i + 1:]:
            if _STOP.match(l.strip()):
                break
            seg.append(_clean(l.strip(), lang))
        n = sum(D._split_row(x, ts) is not None for x in seg)
        if best is None or n > best[0]:
            best = (n, seg)
    n, seg = best
    if above:                                # each label printed on the line above its figures
        j = 1
        while j < len(seg):
            if re.match(r"^[\d(.*]|^na\b", seg[j]) and _cells(seg[j]) == ts.ncols and not _known(seg[j - 1], hmap):
                seg[j - 1:j + 1] = [f"{seg[j - 1]} {seg[j]}"]
            else:
                j += 1
    rows = [i for i, x in enumerate(seg) if D._split_row(x, ts) is not None]
    if not rows:
        raise ValueError(f"{name}: Table {table}: no row with {ts.ncols} cells")
    first = rows[0]
    start = first
    for k in (1, 2, 3):
        if first - k >= 0 and _known(" ".join(seg[first - k:first]), hmap):
            start = first - k
            break
    else:                                    # "... crianças" + "Idade" : heading glued after header words
        words = seg[first - 1].split() if first else []
        for k in range(1, 6):
            if len(words) > k and _known(" ".join(words[-k:]), hmap):
                seg[first - 1] = " ".join(words[-k:])
                start = first - 1
                break
    seg = seg[start:rows[-1] + 1 + _tail(seg, rows[-1], hmap, prefixes)]
    out, i = [], 0
    while i < len(seg):                      # headings, over one to three lines, in normal form
        for k in (3, 2, 1):
            part = seg[i:i + k]
            if len(part) == k and all(D._split_row(x, ts) is None for x in part) and _known(" ".join(part), hmap):
                h = _strip_mark(" ".join(part), hmap)
                out.append(h.capitalize() if h.upper() == h and len(h) > 2 else h)
                i += k
                break
        else:
            out.append(seg[i])
            i += 1
    return M.join_wrapped(out, ts, hmap, prefixes)


def _strip_mark(text, hmap):
    if D._norm_heading(text) in hmap:
        return text
    t = text
    while t and D._norm_heading(t) not in hmap:
        t = t[:-1].rstrip()
    return t


def _tail(seg, last, hmap, prefixes):
    """1 when the last row's label continues on the next line ("A une difficulté" / "fonctionnelle")."""
    lab = seg[last].split()
    return 0 if last + 1 >= len(seg) or lab[0].lower() in _TOTAL else int(
        bool(re.match(r"^[a-zà-ÿ(]+$", seg[last + 1].strip())))


def _prove(name, recs, parts, as_printed):
    if len(parts) < 2:
        return
    rows = {}
    for r in recs:
        rows.setdefault((r["breakdown_label"], r["breakdown_value"]), {})[r["topic"]] = r["value"]
    bad = []
    for k, v in rows.items():
        ps = [v.get(f"{CERT}|{c}") for c in parts.values()]
        tot = v.get(f"{RATE}|Total")
        if tot is not None and None not in ps and abs(sum(ps) - tot) > 0.151 and k[1] not in as_printed:
            bad.append((k, ps, tot))
    if bad:
        raise ValueError(f"{name}: certificate parts do not sum to the registered total: {bad[:4]}")


def _breakdown(r, regions):
    """The slug, put right where a health module's heading map lumps two cuts together."""
    b, lab = r["breakdown"], r["breakdown_label"].lower()
    if b == "functional_difficulty" and re.search(r"mother|mère|mãe|18-49", lab):
        return "mother_functional_difficulty"
    if b == "zone" and not regions and re.match(r"reg|rég|prov", lab):
        return "region"
    return b


_TOPIC = {HAS: ("birth_certificate_rate", "Total"), NOCERT: ("registered_no_certificate_rate", "Total"),
          "Hospital card only": ("registered_no_certificate_rate", "Hospital card only"),
          "Supplementary judgment": ("registered_no_certificate_rate", "Supplementary judgment"),
          SEEN: ("birth_certificate_rate", SEEN), UNSEEN: ("birth_certificate_rate", UNSEEN)}


def _frame(recs, mod, spec):
    rows = []
    regions = any(r["breakdown"] == "region" for r in recs)
    for r in recs:
        r["breakdown"] = _breakdown(r, regions)
    for r in recs:
        topic, category = _TOPIC.get(r["topic"].split("|")[1], r["topic"].split("|"))
        res = r["breakdown"] == "residence"
        if r["breakdown"] == "region" and r["geography"] == "Total country":
            r["geography"] = r["breakdown_value"]
        rows.append({
            "survey": mod.SURVEY, "survey_type": spec.get("survey_type") or _type(mod), "data_owner": "nso",
            "topic": topic, "category": category, "population": r["population"], "sex": r["sex"],
            "age_group": r["age_group"], "breakdown": r["breakdown"], "breakdown_label": r["breakdown_label"],
            "characteristic": r["breakdown_value"], "geography": spec["geography"] if spec.get("geography") and r["geography"] == "Total country" else r["geography"],
            "locality": D._locality(r["breakdown_value"]) if res else "all",
            "time_basis": "survey", "period": str(mod.PERIOD), "reference_period": str(mod.REFERENCE_PERIOD),
            "frequency": "ad_hoc", "measure": "share", "value": r["value"],
            "unit": "percent", "base_n": "" if r["base_n"] is None else r["base_n"], "flag": r["flag"],
            "table_ref": r["table_ref"], "series_code": r["series_code"],
        })
    return pd.DataFrame(rows)


def _type(mod):
    n = os.path.basename(mod.__file__)
    return "mics" if "_mics_" in n else "ais" if "_ais_" in n else "dhs" if "dhs" in n else "household_survey"

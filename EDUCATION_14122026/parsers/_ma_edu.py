"""Shared reader for the HCP "Annuaire statistique du Maroc" Excel editions,
chapter "Enseignement / Education et formation" (helper, not a round).

HCP publishes each edition as an archive of chapter workbooks: a ZIP (2025
edition) or a RAR (earlier editions, sometimes a RAR inside the RAR). The
chapter's "Données générales" sheets print, for the last 3-4 school years:
  * public primary / public secondary collégial / public secondary qualifiant:
    "Elèves" and the next "Féminin" row, first for "Urbain + Rural", then for
    "Milieu rural" (no urban block is printed; none is derived);
  * new entrants to the 1st year of public primary (total, girls; national,
    rural) -> new_entrants_first_grade;
  * pre-school (from the editions that print a "Total" row): pupils by type
    of pre-school (the printed types change across editions) with each
    type's "Féminin" row, and the Total.
Source line: Ministère de l'Education Nationale; published by the NSO (HCP)
-> data_owner nso, survey_type admin.

Editions OVERLAP (each reprints the previous years, sometimes revised), so
every edition module reads only the school years that no later edition
prints (`keep`): one survey label, no year read twice.

School year "2024-2025" (or "2025-2024" as the 2025 edition prints it) ->
period 2024, reference_period "2024-2025".

RAR archives are unpacked with the operating system's `tar` (bsdtar reads RAR
v4/v5; Windows 10+ ships it as C:\\Windows\\System32\\tar.exe).
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

import pandas as pd

SURVEY = "Morocco Education Statistics (HCP Annuaire statistique)"
POP = {
    "primary": ("primary", "Pupils enrolled in public primary education"),
    "lower_secondary": ("lower_secondary", "Pupils enrolled in public secondary collégial education"),
    "upper_secondary": ("upper_secondary", "Pupils enrolled in public secondary qualifiant education"),
    "pre_primary": ("pre_primary", "Children enrolled in pre-school education, by type of pre-school"),
}
NEW1 = "New entrants to the first year of public primary education"
# the sheet title wraps around its Arabic translation ("... de la 6ème" | arabic |
# "année du primaire ..."), so the exam is identified by two separate words
_EXAMS = [((r"6.me", r"primaire"), "primary", "Examen de la 6ème année du primaire"),
          ((r"3.me", r"coll.gial"), "lower_secondary", "Examen de la 3ème année du secondaire collégial")]
_SECTOR = {"Secteur Public": ("sector", "Secteur Public", "all"),
           "Secteur Privé": ("sector", "Secteur Privé", "all"),
           "Total des admis": ("total", "Total", "all"),
           "Admis ruraux": ("residence", "Milieu rural", "rural")}
_HEAD = [("pre_primary", r"pr[ée]scolaire"), ("primary", r"primaire public"),
         ("lower_secondary", r"coll[ée]gial public"), ("upper_secondary", r"qualifiant public")]
_YR = re.compile(r"^\s*((?:19|20)\d\d)\s*[-/]\s*((?:19|20)\d\d)\s*$")


def _tar():
    # bsdtar (libarchive) reads RAR; GNU tar (e.g. Git for Windows' on PATH) does not
    win = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
    return win if os.path.exists(win) else (shutil.which("bsdtar") or shutil.which("tar"))


def _unrar(path, dest):
    subprocess.run([_tar(), "-xf", path, "-C", dest], check=True, capture_output=True, timeout=300)
    for root, _, files in os.walk(dest):
        for f in files:
            if f.lower().endswith(".rar"):
                sub = os.path.join(root, "_x_" + os.path.splitext(f)[0])
                os.makedirs(sub, exist_ok=True)
                subprocess.run([_tar(), "-xf", os.path.join(root, f), "-C", sub],
                               check=True, capture_output=True, timeout=300)


def workbooks(path):
    """[(name, ExcelFile)] of the education workbooks in the edition archive."""
    out = []
    with open(path, "rb") as fh:
        head = fh.read(8)
    if head.startswith(b"PK"):
        z = zipfile.ZipFile(path)
        for n in z.namelist():
            base = os.path.basename(n)
            if re.match(r"^(1[01])[.\s-]", base) and re.search(r"(?i)enseign|educ", base):
                out.append((base, pd.ExcelFile(io.BytesIO(z.read(n)))))
        return out
    tmp = tempfile.mkdtemp(prefix="ma_asm_")
    try:
        _unrar(path, tmp)
        for root, _, files in os.walk(tmp):
            for f in sorted(files):
                full = os.path.join(root, f)
                if f.lower().endswith((".xls", ".xlsx")) and not f.startswith("~") and \
                        re.search(r"(?i)enseign|presco|primaire|coll[ée]gial|qualifiant", full):
                    out.append((f, pd.ExcelFile(io.BytesIO(open(full, "rb").read()))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def _num(v):
    if pd.isna(v):
        return None
    s = re.sub(r"[\s\u00a0]", "", str(v))
    if re.fullmatch(r"\d+(\.0+)?", s):
        return int(float(s))
    return None


def _sheet_level(df):
    top = " ".join(str(v) for v in df.head(8).fillna("").values.flatten())
    if not re.search(r"(?i)donn[ée]es g[ée]n[ée]rales", top):
        return None
    for lvl, rx in _HEAD:
        if re.search(rx, top, re.I) and not re.search(r"(?i)priv[ée]", top.split("Données")[0]):
            return lvl
    return None


def scan(path):
    """{level: (school years, {(block, label): [values]})} from the edition."""
    found = {}
    for name, x in workbooks(path):
        for s in x.sheet_names:
            df = x.parse(s, header=None)
            lvl = _sheet_level(df)
            if lvl is None or lvl in found:
                continue
            hdr = next((i for i in range(min(15, len(df)))
                        if sum(bool(_YR.match(str(v))) for v in df.iloc[i]) >= 2), None)
            if hdr is None:
                continue
            cols = [(c, _YR.match(str(v))) for c, v in enumerate(df.iloc[hdr]) if _YR.match(str(v))]
            years = []
            for c, m in cols:
                a, b = sorted((int(m.group(1)), int(m.group(2))))
                years.append((c, str(a), f"{a}-{b}"))
            rows, block, prev = {}, "all", None
            for i in range(hdr + 1, len(df)):
                lab = str(df.iat[i, 0]).strip() if pd.notna(df.iat[i, 0]) else ""
                if not lab:
                    continue
                if re.match(r"(?i)milieu rural", lab):
                    block = "rural"; prev = None; continue
                if re.match(r"(?i)evolution du nombre", lab) and lvl == "pre_primary":
                    break
                vals = [_num(df.iat[i, c]) for c, _, _ in years]
                if all(v is None for v in vals):
                    continue
                if lab.lower().startswith("féminin") or lab.lower().startswith("feminin"):
                    if prev is not None and (block, prev, "F") not in rows:
                        rows[(block, prev, "F")] = vals
                    continue
                prev = lab
                rows.setdefault((block, lab, "T"), vals)
            found[lvl] = (years, rows, f"{name} / {s}")
    return found


def rec(lvl, cat, sex, locality, year, ref, value, table):
    level, pop = POP[lvl]
    rural = locality == "rural"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": cat, "population": pop,
        "sex": sex, "age_group": "Total",
        "breakdown": "residence" if rural else "total",
        "breakdown_label": "Milieu" if rural else "Total",
        "characteristic": "Milieu rural" if rural else "Total",
        "geography": "Total country", "locality": locality,
        "period": year, "reference_period": ref, "frequency": "annual",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse_edition(path, keep, edition):
    """Rows for the school years (period strings) in `keep`."""
    found = scan(path)
    out = []
    for lvl in ("primary", "lower_secondary", "upper_secondary"):
        if lvl not in found:
            continue
        years, rows, src = found[lvl]
        for block, loc in (("all", "all"), ("rural", "rural")):
            t, f = rows.get((block, "Elèves", "T")), rows.get((block, "Elèves", "F"))
            if t is None:
                raise ValueError(f"{edition} {lvl}: no 'Elèves' row in block {block}")
            for k, (_, yr, ref) in enumerate(years):
                if yr not in keep:
                    continue
                if t[k] is not None:
                    out.append(rec(lvl, "Total", "total", loc, yr, ref, t[k], f"{edition}: {src}"))
                if f is not None and f[k] is not None:
                    if f[k] > t[k]:
                        raise ValueError(f"{edition} {lvl} {yr}: girls {f[k]} > pupils {t[k]}")
                    out.append(rec(lvl, "Total", "female", loc, yr, ref, f[k], f"{edition}: {src}"))
    # new entrants to the 1st year of public primary ("Nouveaux inscrits en 1ère
    # Année"), total and girls, national and rural
    if "primary" in found:
        years, rows, src = found["primary"]
        for block, loc in (("all", "all"), ("rural", "rural")):
            lab = next((l for (b, l, k) in rows if b == block and k == "T" and l.startswith("Nouveaux inscrits")), None)
            if lab is None:
                continue
            t, f = rows[(block, lab, "T")], rows.get((block, lab, "F"))
            for k, (_, yr, ref) in enumerate(years):
                if yr not in keep or t[k] is None:
                    continue
                r = rec("primary", "Total", "total", loc, yr, ref, t[k], f"{edition}: {src}")
                r.update(topic="new_entrants_first_grade", population=NEW1)
                out.append(r)
                if f is not None and f[k] is not None:
                    if f[k] > t[k]:
                        raise ValueError(f"{edition} new entrants {yr}: girls > total")
                    r = rec("primary", "Total", "female", loc, yr, ref, f[k], f"{edition}: {src}")
                    r.update(topic="new_entrants_first_grade", population=NEW1)
                    out.append(r)
    out.extend(exam_rows(path, keep, edition))
    if "pre_primary" in found:
        years, rows, src = found["pre_primary"]
        types = [lab for (b, lab, kind) in rows if b == "all" and kind == "T"]
        if "Total" in types:
            parts = [t for t in types if t != "Total"]
            for k, (_, yr, ref) in enumerate(years):
                if yr not in keep:
                    continue
                tot = rows[("all", "Total", "T")][k]
                s = sum(rows[("all", p, "T")][k] or 0 for p in parts)
                if s != tot:
                    raise ValueError(f"{edition} pre-school {yr}: types {s} != Total {tot}")
                for lab in parts + ["Total"]:
                    v = rows[("all", lab, "T")][k]
                    out.append(rec("pre_primary", lab, "total", "all", yr, ref, v, f"{edition}: {src}"))
                    fv = rows.get(("all", lab, "F"))
                    if fv is not None and fv[k] is not None:
                        out.append(rec("pre_primary", lab, "female", "all", yr, ref, fv[k], f"{edition}: {src}"))
    if not out:
        raise ValueError(f"{edition}: no rows for years {sorted(keep)}")
    return pd.DataFrame(out)


def exam_rows(path, keep, edition):
    """'Effectif et taux des admis aux examens' sheets (2025 edition): the
    printed "% des admis" for the 6th-year primary and 3rd-year collégial exams,
    by sector (public / private), total and rural, both sexes and girls. A June
    exam closes the school year that began the previous autumn: "Juin 2024" ->
    period 2023. Admitted counts ("Effectif") are not emitted."""
    out = []
    for name, x in workbooks(path):
        for s in x.sheet_names:
            df = x.parse(s, header=None)
            top = " ".join(str(v) for v in df.head(6).fillna("").values.flatten())
            if not re.search(r"(?i)taux des admis", top):
                continue
            exam = next(((lvl, lab) for (rx1, rx2), lvl, lab in _EXAMS
                         if re.search(rx1, top, re.I) and re.search(rx2, top, re.I)), None)
            if exam is None:
                continue
            level, label = exam
            hdr = next(i for i in range(min(15, len(df)))
                       if sum(bool(re.match(r"(?i)^\s*juin\s*\d{4}\s*$", str(v))) for v in df.iloc[i]) >= 1)
            cols = [(c, int(re.search(r"\d{4}", str(v)).group()) - 1, str(v).strip())
                    for c, v in enumerate(df.iloc[hdr]) if re.match(r"(?i)^\s*juin\s*\d{4}\s*$", str(v))]
            prev = None
            for i in range(hdr + 1, len(df)):
                lab = str(df.iat[i, 0]).strip() if pd.notna(df.iat[i, 0]) else ""
                if re.match(r"(?i)^11\s*-\s*\d+", lab):
                    break          # the next table on the sheet
                if lab in _SECTOR:
                    prev, sex = lab, "total"
                elif lab.lower().startswith("féminin") and prev:
                    sex = "female"
                else:
                    continue
                br, ch, loc = _SECTOR[prev]
                for c, yr, ref in cols:
                    if str(yr) not in keep:
                        continue
                    v = df.iat[i, c]
                    if pd.isna(v):
                        continue
                    v = float(v)
                    if not 0 <= v <= 100:
                        raise ValueError(f"{edition} {label} {ref} {prev}: {v}")
                    r = rec(level, label, sex, loc, str(yr), ref, v, f"{edition}: {name} / {s}")
                    r.update(topic="exam_pass_rate", measure="rate", unit="percent",
                             population=f"Candidates sitting the {label}",
                             breakdown=br, characteristic=ch,
                             breakdown_label={"sector": "Secteur", "total": "Total",
                                              "residence": "Milieu"}[br])
                    out.append(r)
    return out

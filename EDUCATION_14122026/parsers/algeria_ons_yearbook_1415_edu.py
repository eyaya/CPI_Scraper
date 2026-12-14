"""Annuaire Statistique de l'Algérie, education chapter covering 2010/11-2014/15
(ONS article 2272, IMG/pdf/Education-2.pdf; its running head prints "n° 32",
as does the 2011/12-2015/16 chapter read by algeria_ons_yearbook32_edu) ->
education rows for the school year 2010/11 ONLY.

Every later year is read from the later chapter (yearbook32 module, identical
figures for 2011/12-2014/15); 2010/11 is printed identically by the
2008/09-2012/13 (n° 30) and 2009/10-2013/14 (n° 31) chapters too. Tableau 2
read with the same reader as the yearbook32 module; Tableau 1 (census rates,
identical) is not emitted again. See _dz_edu for the shared ONS rules.
"""
from __future__ import annotations

from indicators.education.parsers import _dz_edu as D
from indicators.education.parsers.algeria_ons_yearbook32_edu import parse as _parse32


def parse(local_path: str):
    df = _parse32(local_path)
    df = df[(df["topic"] == "enrolment") & (df["period"] == "2010")].copy()
    if len(df) != 4:
        raise ValueError(f"expected 4 enrolment rows for 2010/11, got {len(df)}")
    df["table_ref"] = "Annuaire Statistique (2010/11-2014/15 chapter), Chap. VII, Tableau 2"
    return df


PARSERS = {"algeria_ons_yearbook_1415_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Algeria/algeria_ons_annuaire_education_2010_2015.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["primary"], "total", "Total", "2010"): 3345885,
    ("enrolment", "tertiary", D.POP["tertiary"], "total", "Total", "2010"): 1077945,
}

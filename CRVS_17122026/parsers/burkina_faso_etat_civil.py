"""Burkina Faso: birth and death records established, 2019-2023 (INSD, Annuaire statistique 2024,
Tableau 2.1.26; ministry of territorial administration).

The PDF's text layer stores a figure's leading digit as a control character (0x14 = 1, 0x15 = 2, ...):
1 034 894 reads as "\\x14 034 894" and would silently lose its million. It is decoded here, and an
undecoded control character raises."""
import re

from ._admin import BIRTHS, DEATHS, Table

SOURCE_FILE = "indicators/education/source_data/Burkina_Faso/burkina_annuaire_statistique_2024.pdf"
CHECKS = {(BIRTHS, "2019"): 1034894, (BIRTHS, "2020"): 1194721, (BIRTHS, "2023"): 968714, (DEATHS, "2019"): 31836,
          (DEATHS, "2023"): 22043}


def parse(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        text = doc[42].get_text()
    text = text[text.index("Tableau 2.1.26"):text.index("Tableau 2.1.27")]
    text = re.sub(r"[\x14-\x1c](?=\u0bd7)", lambda m: str(ord(m[0]) - 0x13), text).replace("\u0bd7", "")
    if re.search(r"[\x00-\x08\x0e-\x1f]", text):
        raise ValueError("undecoded control character in the table")
    nums = [int(x) for x in re.findall(r"^(\d+)\s*$", text, re.M)]
    years, body = nums[:5], nums[5:]
    if years != [2019, 2020, 2021, 2022, 2023] or len(body) != 25:
        raise ValueError(f"{years}, {len(body)} figures")
    t = Table("Burkina Faso civil registration", "Tableau 2.1.26", "registration", data_owner="ministry")
    # rows as printed: main centres, secondary centres, birth records, marriage records, death records
    for topic, k, pop in ((BIRTHS, 2, "Birth records (actes de naissance) established"),
                          (DEATHS, 4, "Death records (actes de décès) established")):
        for y, v in zip(years, body[5 * k:5 * k + 5]):
            t.add(topic, y, v, population=pop)
    return t.frame()


PARSERS = {"burkina_faso_etat_civil": parse}

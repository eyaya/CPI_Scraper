"""Ghana DHS 2022, Table 2.10: birth registration of children under age 5."""
from ._common import Col, TableSpec, survey_frame

_POP = "De jure children under age 5"
SPECS = [TableSpec("2.10", "Birth registration of children under age 5", 4,
                   [Col(0, "birth_certificate_rate", base=3),
                    Col(1, "registered_no_certificate_rate", base=3),
                    Col(2, "birth_registration_rate", base=3)], population=_POP)]


def parse(path):
    return survey_frame(path, SPECS, "Ghana DHS 2022", "2022", "2022/23")


PARSERS = {"ghana_dhs_2022_birthreg": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_dhs_2022_final_report.pdf"
CHECKS = [
    (dict(topic="birth_registration_rate"), 74.5),
    (dict(topic="birth_certificate_rate"), 61.4),
    (dict(topic="registered_no_certificate_rate"), 13.1),
    (dict(topic="birth_registration_rate", breakdown="age", age_group="<1"), 61.1),
    (dict(topic="birth_registration_rate", breakdown="region", characteristic="Upper West"), 78.0),
]

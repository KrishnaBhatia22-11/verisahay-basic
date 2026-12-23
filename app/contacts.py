"""Official public helplines. Every number the app may show is listed here.

Copied from section 10 of docs/PART1_CONTEXT.md. Nobody has test-called these numbers.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

IncidentType = Literal[
    "road_accident",
    "medical_emergency",
    "violence",
    "domestic_violence",
    "cyber_fraud",
    "unknown",
]
Language = Literal["english", "hindi", "hinglish"]


class Contact(BaseModel):
    name: str
    number: str
    use_for: str
    source: str
    last_checked: date


LAST_CHECKED = date(2026, 12, 23)

INDIA_GOV = "https://india.gov.in/directory/helpline"
NCW = "https://www.ncw.gov.in/other-useful-helplines/"
PIB_HIGHWAY = "https://pib.gov.in/PressReleasePage.aspx?PRID=2310140"
PIB_TELE_MANAS = "https://pib.gov.in/PressReleasePage.aspx?PRID=2022057"
NALSA = "https://nalsa.gov.in/promoting-inclusive-legal-system/"


def _contact(number: str, name: str, use_for: str, source: str) -> Contact:
    return Contact(
        name=name, number=number, use_for=use_for, source=source, last_checked=LAST_CHECKED
    )


EMERGENCY = _contact("112", "Emergency", "Police, fire, medical", INDIA_GOV)
AMBULANCE = _contact("102", "National Ambulance Service", "Ambulance", INDIA_GOV)
WOMEN = _contact("181", "Women's helpline", "Help for women", NCW)
NCW_WOMEN = _contact("14490", "NCW women's helpline", "Help for women, 24x7", NCW)
CHILD = _contact("1098", "Child helpline", "Help for children", NCW)
CYBER_FRAUD = _contact("1930", "Cyber fraud helpline", "Cyber fraud", NCW)
HIGHWAY = _contact(
    "1033", "National highway helpline", "National highway emergencies", PIB_HIGHWAY
)
MENTAL_HEALTH = _contact("14416", "Tele-MANAS", "Mental health", PIB_TELE_MANAS)
LEGAL_AID = _contact("15100", "NALSA legal aid", "Free legal aid", NALSA)

ALL_CONTACTS: list[Contact] = [
    EMERGENCY,
    AMBULANCE,
    WOMEN,
    NCW_WOMEN,
    CHILD,
    CYBER_FRAUD,
    HIGHWAY,
    MENTAL_HEALTH,
    LEGAL_AID,
]

# The order is the order shown to the user.
BY_INCIDENT: dict[IncidentType, list[Contact]] = {
    "road_accident": [EMERGENCY, AMBULANCE, HIGHWAY],
    "medical_emergency": [EMERGENCY, AMBULANCE],
    "violence": [EMERGENCY, WOMEN, CHILD, LEGAL_AID],
    "domestic_violence": [EMERGENCY, WOMEN, NCW_WOMEN, CHILD, LEGAL_AID],
    "cyber_fraud": [CYBER_FRAUD, EMERGENCY],
    "unknown": [EMERGENCY],
}
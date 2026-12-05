from pydantic import BaseModel
from typing import Literal

class Disclaimer(BaseModel):
    type: Literal["general_information", "ai_generated_risk_indicator", "not_legal_advice"]
    text: str
    severity: Literal["info", "warning"]

class Citation(BaseModel):
    source_type: Literal["bns_section", "sc_judgment", "bsa_section", "bnss_section"]
    section_number: str | None = None
    case_name: str | None = None
    text_snippet: str
    verified: bool
    source_label: str | None = None
    source_url: str | None = None
    verification_status: str = "source_verification_required"

DEFAULT_DISCLAIMER = Disclaimer(
    type="not_legal_advice",
    text="This is not legal advice. The AI provides information for educational and preliminary analytical purposes only. Consult a qualified lawyer.",
    severity="warning"
)

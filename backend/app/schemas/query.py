from pydantic import BaseModel, Field
from typing import List, Optional
from app.schemas.common import Citation, Disclaimer

class QueryRequest(BaseModel):
    query: str
    include_next_steps: bool = True
    include_evidence_checklist: bool = True


class PrecedentSummaryRequest(BaseModel):
    case_name: str = Field(min_length=3, max_length=500)
    case_id: Optional[str] = Field(default=None, max_length=500)


class FinalDisposition(BaseModel):
    outcome: Optional[str] = None
    explanation: Optional[str] = None
    operative_excerpt: Optional[str] = None
    locator: Optional[str] = None
    verification_status: str = "unable_to_verify"
    limitation: Optional[str] = None


class JudicialHolding(BaseModel):
    legal_issue: Optional[str] = None
    conclusion: Optional[str] = None
    reasoning: Optional[str] = None
    supporting_excerpt: Optional[str] = None
    locator: Optional[str] = None
    verification_status: str = "unable_to_verify"


class PrecedentCase(BaseModel):
    case_name: str
    case_id: Optional[str] = None
    date: Optional[str] = None
    court: str = "Court not independently verified"
    why_retrieved: str
    text_snippet: str
    matter_summary: Optional[str] = None
    judgment_held: Optional[str] = None
    judicial_holdings: List[JudicialHolding] = Field(default_factory=list)
    key_evidence: Optional[str] = None
    key_takeaway: Optional[str] = None
    legal_issues: Optional[str] = None
    arguments: Optional[str] = None
    reasoning: Optional[str] = None
    final_order: Optional[str] = None
    final_disposition: FinalDisposition = Field(default_factory=FinalDisposition)
    holding_evidence: Optional[str] = None
    holding_locator: Optional[str] = None
    precedent_rule: Optional[str] = None
    precedent_rule_evidence: Optional[str] = None
    quotation: Optional[str] = None
    quote_locator: Optional[str] = None
    judgment_text: Optional[str] = None
    text_completeness: str = "unknown"
    source_label: Optional[str] = None
    source_url: Optional[str] = None
    citation: Optional[str] = None
    case_number: Optional[str] = None
    case_identity_status: str = "source_identity_unchecked"
    verification_status: str = "source_verification_required"

class QueryResponse(BaseModel):
    category: str
    # Raw classifier score used internally for routing; not calibrated legal certainty.
    confidence: float
    confidence_level: str = "preliminary"
    domain_name: str = "CRIMINAL"
    has_corpus: bool = True
    missing_corpus_reason: Optional[str] = None
    needs_clarification: bool = False
    clarifying_questions: List[str] = []
    known_facts: List[str] = []
    missing_facts: List[str] = []
    answer: str
    citations: List[Citation]
    precedent_cases: List[PrecedentCase] = []
    judgment_index_status: str = "not_started"
    next_steps: List[str]
    evidence_checklist: List[str]
    disclaimer: Disclaimer

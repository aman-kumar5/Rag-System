from pydantic import BaseModel
from typing import Literal, Any, List, Optional
from app.schemas.common import Citation, Disclaimer

class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    document_type: str
    legal_document: bool = True
    confidence: float = 0.95
    explanation: Optional[str] = None
    page_count: int
    status: str
    disclaimer: Disclaimer

class ClauseInfo(BaseModel):
    clause_id: str
    clause_type: str
    text: str
    risk_score: int
    risk_band: Literal["LOW", "MODERATE", "ELEVATED", "HIGH", "VERY_HIGH", "NOT_APPLICABLE"]
    why: str
    citations: List[Citation]
    page_number: Optional[int] = 1
    line_number: Optional[int] = 1
    section_number: Optional[str] = None
    display_title: Optional[str] = None

class RedFlagCard(BaseModel):
    finding_id: Optional[str] = None
    clause_id: str
    clause_title: str
    section_number: Optional[str] = None
    risk_taxonomy_id: Optional[str] = None
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
    why_flagged: str
    concern: str
    evidence: str
    legal_context: str
    what_to_check: str
    recommendation: Optional[str] = None
    confidence: Optional[float] = 0.95

class RiskDimensions(BaseModel):
    financial_exposure: int = 0
    termination: int = 0
    liability: int = 0
    ambiguity: int = 0
    missing_protections: int = 0
    temporal_consistency: int = 0

class DocumentRiskResponse(BaseModel):
    document_id: Optional[str] = None
    document_type: str = "General Legal Contract"
    legal_document: bool = True
    confidence: float = 0.95
    explanation: Optional[str] = None
    unknown_legal_status: bool = False
    overall_score: int
    risk_band: Literal["LOW", "MODERATE", "ELEVATED", "HIGH", "VERY_HIGH", "NOT_APPLICABLE"]
    dimensions: RiskDimensions
    clauses: List[ClauseInfo]
    red_flags: List[RedFlagCard] = []
    # Canonical clause and risk counts
    total_extracted_clauses: int = 0
    total_analyzed_clauses: int = 0
    risk_bearing_clauses_count: int = 0
    red_flags_count: int = 0
    low_risk_count: int = 0
    moderate_risk_count: int = 0
    elevated_risk_count: int = 0
    high_risk_count: int = 0
    critical_risk_count: int = 0
    coverage_details: Optional[dict[str, Any]] = None
    scoring_explanation: Optional[str] = None
    disclaimer: Disclaimer

class SimulationRequest(BaseModel):
    clause_id: str
    modified_text: str

class StandaloneSimulationRequest(BaseModel):
    clause_id: Optional[str] = "clause_sim"
    clause_type: Optional[str] = None
    original_text: str
    modified_text: str

class SimulationResponse(BaseModel):
    original_score: int
    new_score: int
    score_delta: int
    original_band: str
    new_band: str
    affected_clauses: List[dict[str, Any]]
    resolved_risks: Optional[List[str]] = []
    new_risks: Optional[List[str]] = []
    explanation: str
    disclaimer: Disclaimer

class EvidenceChecklistRequest(BaseModel):
    category: str
    context: Optional[str] = None

class EvidenceChecklistResponse(BaseModel):
    category: str
    checklist: List[str]
    general_steps: List[str]
    disclaimer: Disclaimer

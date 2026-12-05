import pytest
from pydantic import ValidationError
from app.schemas.common import Disclaimer, Citation
from app.schemas.query import QueryResponse
from app.schemas.documents import DocumentRiskResponse, RiskDimensions

def test_disclaimer_valid():
    d = Disclaimer(type="not_legal_advice", text="Test", severity="info")
    assert d.type == "not_legal_advice"

def test_disclaimer_invalid_type():
    with pytest.raises(ValidationError):
        Disclaimer(type="invalid_type", text="Test", severity="info")

def test_query_response_requires_fields():
    with pytest.raises(ValidationError):
        QueryResponse(category="general") # Missing other fields

def test_document_risk_response_risk_band():
    d = DocumentRiskResponse(
        overall_score=50,
        risk_band="MODERATE",
        dimensions=RiskDimensions(),
        clauses=[],
        disclaimer=Disclaimer(type="not_legal_advice", text="Test", severity="info")
    )
    assert d.risk_band == "MODERATE"
    
    with pytest.raises(ValidationError):
        DocumentRiskResponse(
            overall_score=50,
            risk_band="INVALID_BAND",
            dimensions=RiskDimensions(),
            clauses=[],
            disclaimer=Disclaimer(type="not_legal_advice", text="Test", severity="info")
        )

"""
Test suite for /api/query endpoint and Mode 1 pipeline.
"""

from fastapi.testclient import TestClient
import pytest
import pytest
from app.main import app
from app.api import routes_query
from app.schemas.query import PrecedentSummaryRequest, QueryRequest
from types import SimpleNamespace
from types import SimpleNamespace

client = TestClient(app)


def test_interactive_query_route_has_no_gemini_client_dependency():
    assert not hasattr(routes_query, "gemini_client")

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "components" in data

def test_legal_query_endpoint():
    payload = {
        "query": "What is the punishment for murder under Bharatiya Nyaya Sanhita?",
        "include_next_steps": True,
        "include_evidence_checklist": True
    }
    response = client.post("/api/query", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert "category" in data
    assert "confidence" in data
    assert "answer" in data
    assert "citations" in data
    assert "next_steps" in data
    assert "evidence_checklist" in data
    assert "disclaimer" in data
    
    # Assert disclaimer structure
    disclaimer = data["disclaimer"]
    assert disclaimer["type"] in ["general_information", "ai_generated_risk_indicator", "not_legal_advice"]
    assert len(disclaimer["text"]) > 0
    assert disclaimer["severity"] in ["info", "warning"]


def test_fatal_road_collision_returns_law_csv_context_without_gemini(monkeypatch):
    monkeypatch.setattr(routes_query.query_classifier, "predict_detail", lambda _query: {
        "category": "road_accident_negligence",
        "confidence": 0.72,
        "known_facts": ["User reports: a fatal car collision"],
        "missing_facts": ["whether victim was hospitalized or deceased", "road and lighting conditions"],
        "normalized_query": _query,
    })
    response = client.post("/api/query", json={
        "query": "Fatal car collision on highway caused by reckless and negligent driver"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["category"] == "road_accident_negligence"
    assert "Section 106, BNS 2023" in data["answer"]
    assert "Section 281, BNS 2023" in data["answer"]
    assert "Section 286" not in data["answer"]
    section_numbers = {citation["section_number"] for citation in data["citations"] if citation.get("section_number")}
    assert {"106", "281"}.issubset(section_numbers)
    assert not any("deceased" in fact.lower() for fact in data["missing_facts"])


def test_low_confidence_known_category_still_returns_retrieved_statute(monkeypatch):
    monkeypatch.setattr(routes_query.query_classifier, "predict_detail", lambda _query: {
        "category": "theft_robbery_property",
        "confidence": 0.4982,
        "known_facts": ["User reports: someone stole my jewellery"],
        "missing_facts": ["where the theft occurred", "whether force was used"],
        "normalized_query": _query,
    })
    section = {
        "id": "LAWCSV_BNS_2023_303",
        "text": "303. Theft.—Whoever, intending to take dishonestly any movable property out of the possession of any person without that person's consent, moves that property in order to such taking, is said to commit theft.",
        "source_type": "bns_section",
        "metadata": {
            "source_type": "bns_section",
            "section_number": "303",
            "section_title": "Theft",
            "act": "BNS 2023",
            "source": "Section 303, BNS 2023",
        },
    }
    monkeypatch.setattr(routes_query, "retriever", SimpleNamespace(
        retrieve=lambda *_args, **_kwargs: [section],
        format_citations=lambda _chunks: [],
    ))

    coroutine = routes_query.process_legal_query(QueryRequest(query="someone stole my jewellery"))
    try:
        coroutine.send(None)
    except StopIteration as completed:
        data = completed.value
    else:
        pytest.fail("The synchronous query handler unexpectedly suspended.")
    assert data.category == "theft_robbery_property"
    assert data.confidence == 0.4982
    assert "Section 303, BNS 2023" in data.answer
    assert "Insufficient Information Advisory" not in data.answer
    assert data.needs_clarification is True
    assert data.clarifying_questions

def test_invalid_short_query():
    response = client.post("/api/query", json={"query": "hi"})
    assert response.status_code == 400


def test_precedent_summary_is_local_and_populates_four_fields(monkeypatch):
    source_text = (
        "Example v State\nIN THE SUPREME COURT OF INDIA\n"
        "Brief facts of the case are that the appellant challenged the conviction after the incident. "
        "The prosecution relied on the testimony of PW 2 and the medical report. "
        "The Court held that the evidence did not establish the charge beyond reasonable doubt. "
        "Accordingly, the appeal is allowed and the conviction is set aside."
    )
    monkeypatch.setattr(routes_query, "retriever", SimpleNamespace(
        get_case_text=lambda *_args, **_kwargs: (source_text, 1, "indexed_chunks_source_completeness_unknown"),
        get_case_source_label=lambda *_args: "fixture.txt",
    ))
    monkeypatch.setattr(routes_query.gemini_case_summarizer, "summarize_case", lambda *_args: None)

    endpoint = routes_query.get_precedent_summary(
        PrecedentSummaryRequest(case_name="Example v State")
    )
    with pytest.raises(StopIteration) as completed:
        endpoint.send(None)
    response = completed.value.value
    summary = response["summary"]
    assert "Brief facts" in summary["matter_summary"]
    assert "PW 2" in summary["key_evidence"]
    assert "The Court held" in summary["judgment_held"]
    assert "appeal is allowed" in summary["precedent_rule"]
    assert summary["verification_status"] == "local_text_extractive_summary_source_unverified"
    assert summary["summary_method"] == "local_extractive"


def test_case_identity_conflict_withholds_candidate_summary(monkeypatch):
    case_chunk = {
        "id": "SC_fixture_0",
        "text": "Indexed judgment excerpt.",
        "source_type": "sc_judgment",
        "metadata": {"case_name": "Indexed Case v State", "court": "Supreme Court of India"},
    }
    fake_retriever = SimpleNamespace(
        retrieve=lambda *_args, **_kwargs: [case_chunk],
        get_case_text=lambda *_args, **_kwargs: (
            "Different Case v State\nIN THE SUPREME COURT OF INDIA\nJudgment body.",
            1,
            "indexed_chunks_source_completeness_unknown",
        ),
        get_case_source_label=lambda *_args, **_kwargs: None,
        format_citations=lambda _chunks: [],
    )
    monkeypatch.setattr(routes_query.query_classifier, "predict_detail", lambda _query: {
        "category": "road_accident_negligence",
        "confidence": 0.72,
        "known_facts": ["User reports a collision."],
        "missing_facts": [],
        "normalized_query": _query,
    })
    monkeypatch.setattr(routes_query.domain_router, "route_query", lambda *_args: {
        "domain_name": "CRIMINAL", "has_corpus": True, "missing_reason": None,
    })
    monkeypatch.setattr(routes_query, "retriever", fake_retriever)

    response = client.post("/api/query", json={"query": "A legal issue about a road collision"})
    assert response.status_code == 200
    case = response.json()["precedent_cases"][0]
    assert case["case_identity_status"] == "source_identity_unchecked"
    assert case["verification_status"] == "source_verification_required"
    assert case["final_disposition"]["verification_status"] == "unable_to_verify"


def test_case_identity_conflict_withholds_candidate_summary(monkeypatch):
    case_chunk = {
        "id": "SC_fixture_0",
        "text": "Indexed judgment excerpt.",
        "source_type": "sc_judgment",
        "metadata": {"case_name": "Indexed Case v State", "court": "Supreme Court of India"},
    }
    fake_retriever = SimpleNamespace(
        retrieve=lambda *_args, **_kwargs: [case_chunk],
        get_case_text=lambda *_args, **_kwargs: (
            "Different Case v State\nIN THE SUPREME COURT OF INDIA\nJudgment body.",
            1,
            "indexed_chunks_source_completeness_unknown",
        ),
        get_case_source_label=lambda *_args, **_kwargs: None,
        format_citations=lambda _chunks: [],
    )
    monkeypatch.setattr(routes_query.query_classifier, "predict_detail", lambda _query: {
        "category": "road_accident_negligence",
        "confidence": 0.72,
        "known_facts": ["User reports a collision."],
        "missing_facts": [],
        "normalized_query": _query,
    })
    monkeypatch.setattr(routes_query.domain_router, "route_query", lambda *_args: {
        "domain_name": "CRIMINAL", "has_corpus": True, "missing_reason": None,
    })
    monkeypatch.setattr(routes_query, "retriever", fake_retriever)

    response = client.post("/api/query", json={"query": "A legal issue about a road collision"})
    assert response.status_code == 200
    case = response.json()["precedent_cases"][0]
    assert case["case_identity_status"] == "source_identity_unchecked"
    assert case["verification_status"] == "source_verification_required"
    assert case["final_disposition"]["verification_status"] == "unable_to_verify"

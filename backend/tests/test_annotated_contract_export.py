import io
import os
import pytest
import fitz
import docx
from app.reports.annotated_contract_exporter import export_annotated_contract, _extract_risky_spans
from app.risk.rubric import RiskRubric, get_risk_band
from app.risk.counterfactual import CounterfactualSimulator
from app.documents.pipeline import DocumentPipeline
from app.schemas.documents import ClauseInfo, RiskDimensions

def create_sample_pdf(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page(width=595, height=842)
        page.insert_text(fitz.Point(50, 72), text, fontsize=11)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()

def create_sample_docx(paragraphs: list[str]) -> bytes:
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def test_extract_risky_spans():
    text = "The Company reserves the right to terminate immediately without notice and withhold payment indefinitely without explanation."
    spans = _extract_risky_spans(text)
    assert len(spans) >= 2
    # Check that high risk phrases are extracted
    assert any("withhold payment indefinitely" in s.lower() for s in spans)
    assert any("terminate immediately" in s.lower() for s in spans)

def test_annotated_pdf_preserves_pages_and_adds_underlines_and_appendix():
    page1 = "MASTER SERVICES AGREEMENT\n1. Payment Terms: Client shall pay invoices within 30 days.\n2. Unlimited Liability: Contractor agrees to unlimited liability for all damages."
    page2 = "3. Termination: Either party may terminate immediately without cause upon written notice.\n4. Confidentiality: Both parties agree to maintain strict confidentiality."
    pdf_bytes = create_sample_pdf([page1, page2])

    risk_data = {
        "overall_score": 68,
        "risk_band": "HIGH",
        "document_type": "Master Services Agreement",
        "dimensions": {
            "financial_exposure": 45,
            "termination": 60,
            "liability": 75,
            "ambiguity": 25,
            "missing_protections": 30,
            "temporal_consistency": 20
        },
        "clauses": [
            {
                "clause_id": "clause_1",
                "clause_type": "payment",
                "text": "1. Payment Terms: Client shall pay invoices within 30 days.",
                "risk_score": 15,
                "risk_band": "LOW",
                "page_number": 1
            },
            {
                "clause_id": "clause_2",
                "clause_type": "liability",
                "text": "2. Unlimited Liability: Contractor agrees to unlimited liability for all damages.",
                "risk_score": 75,
                "risk_band": "HIGH",
                "page_number": 1
            },
            {
                "clause_id": "clause_3",
                "clause_type": "termination",
                "text": "3. Termination: Either party may terminate immediately without cause upon written notice.",
                "risk_score": 50,
                "risk_band": "MODERATE",
                "page_number": 2
            },
            {
                "clause_id": "clause_4",
                "clause_type": "confidentiality",
                "text": "4. Confidentiality: Both parties agree to maintain strict confidentiality.",
                "risk_score": 10,
                "risk_band": "LOW",
                "page_number": 2
            }
        ],
        "red_flags": [
            {
                "clause_id": "clause_2",
                "clause_title": "Clause 2 — Liability",
                "severity": "CRITICAL",
                "why_flagged": "Unlimited liability specified",
                "concern": "Exposes party to unbounded loss.",
                "evidence": "Contractor agrees to unlimited liability",
                "legal_context": "Indian Contract Act",
                "what_to_check": "Introduce a 1x fee liability cap."
            }
        ]
    }

    annotated_pdf = export_annotated_contract(pdf_bytes, "agreement.pdf", risk_data)
    assert annotated_pdf is not None
    assert len(annotated_pdf) > len(pdf_bytes)

    out_doc = fitz.open(stream=annotated_pdf, filetype="pdf")
    # Original PDF had 2 pages; appendix adds 1 or 2 pages
    assert len(out_doc) >= 3

    # Check that page 1 has red underline on unlimited liability
    p1 = out_doc[0]
    annots_p1 = list(p1.annots())
    assert len(annots_p1) >= 1
    # Check red underline color
    p1_annot = annots_p1[0]
    colors = p1_annot.colors
    assert "stroke" in colors
    # Stroke should be red (around [0.86, 0.15, 0.15])
    assert colors["stroke"][0] > 0.8 and colors["stroke"][1] < 0.3

    # Check that page 2 has orange underline on termination clause
    p2 = out_doc[1]
    annots_p2 = list(p2.annots())
    assert len(annots_p2) >= 1
    p2_annot = annots_p2[0]
    assert "stroke" in p2_annot.colors
    # Stroke should be orange (around [0.96, 0.62, 0.04])
    assert p2_annot.colors["stroke"][0] > 0.8 and p2_annot.colors["stroke"][1] > 0.5

    # Check appendix text content
    appendix_text = "".join([out_doc[i].get_text() for i in range(2, len(out_doc))])
    assert "1. Executive Summary" in appendix_text
    assert "Annotation Legend" in appendix_text or "Contract Annotation Legend" in appendix_text
    assert "2. Risk Dimension Scores" in appendix_text
    assert "3. Recommendations" in appendix_text

    # Verify NO extraneous tables
    assert "Extraction Coverage" not in appendix_text
    assert "Cover Page" not in appendix_text

    out_doc.close()

def test_simulator_six_required_scenarios():
    sim = CounterfactualSimulator()

    # 1. No change
    res1 = sim.simulate_clause_change("c1", "Client will pay within 30 days.", "Client will pay within 30 days.")
    assert res1.score_delta == 0
    assert res1.original_score == res1.new_score
    assert res1.original_band == res1.new_band

    # 2. Removing unilateral amendment
    res2 = sim.simulate_clause_change(
        "c2",
        "The Company may unilaterally modify any terms of this Agreement.",
        "Any amendment to this Agreement requires the mutual written agreement of both parties."
    )
    assert res2.score_delta < 0
    assert res2.new_score < res2.original_score

    # 3. Adding liability cap
    res3 = sim.simulate_clause_change(
        "c3",
        "Each party is liable for all damages incurred.",
        "Each party's total liability under this Agreement is capped at the total fees paid."
    )
    assert res3.score_delta < 0
    assert res3.new_score < res3.original_score

    # 4. Adding mutual termination
    res4 = sim.simulate_clause_change(
        "c4",
        "Company may terminate immediately without cause and without notice.",
        "Either party may terminate upon 30 days prior written notice with opportunity to cure."
    )
    assert res4.score_delta < 0
    assert res4.new_score < res4.original_score

    # 5. Removing non-refundable term
    res5 = sim.simulate_clause_change(
        "c5",
        "All fees paid are strictly non-refundable under all circumstances.",
        "Fees paid shall be refundable pro-rata upon service termination or breach."
    )
    assert res5.score_delta < 0
    assert res5.new_score < res5.original_score

    # 6. Adding aggressive one-sided wording
    res6 = sim.simulate_clause_change(
        "c6",
        "The parties agree to delivery milestones.",
        "If Vendor fails to deliver, Client may withhold payment indefinitely without explanation and terminate immediately without notice."
    )
    assert res6.score_delta > 0
    assert res6.new_score > res6.original_score
    assert res6.new_score >= 80

def test_rubric_deduplication():
    rubric = RiskRubric()
    # Clause containing overlapping phrases: "withhold payment indefinitely without explanation"
    # Previously, this matched both "withhold payment indefinitely" and "withhold payment"
    clause_text = "The Client reserves the right to withhold payment indefinitely without explanation."
    info = rubric.evaluate_clause(clause_text, "payment", position=1)
    
    # "withhold payment indefinitely" has impact 45. Inherent payment risk is 10. Baseline is 10.
    # Total should be 10 + 45 + 10 = 65, NOT 65 + 25 = 90
    assert info.risk_score <= 70
    assert "indefinite" in info.why.lower()

    # Red flag deduplication: should only have 1 red flag for this clause, not 2
    cards = rubric.generate_red_flags([info], "Service Agreement")
    clause_1_cards = [c for c in cards if c.clause_id == "clause_1"]
    assert len(clause_1_cards) == 1
    assert clause_1_cards[0].severity == "CRITICAL"

def test_annotated_docx_export():
    docx_bytes = create_sample_docx([
        "NON-DISCLOSURE AND SERVICE AGREEMENT",
        "1. Compensation: Client agrees to pay Vendor within 30 days of receiving an invoice.",
        "2. Termination: Company may terminate immediately without notice or cause.",
        "3. Indemnification: Vendor agrees to indemnify and hold harmless Company from any and all claims."
    ])

    risk_data = {
        "overall_score": 62,
        "risk_band": "HIGH",
        "document_type": "Service Agreement",
        "dimensions": {
            "financial_exposure": 20,
            "termination": 70,
            "liability": 65,
            "ambiguity": 20,
            "missing_protections": 25,
            "temporal_consistency": 20
        },
        "clauses": [
            {
                "clause_id": "clause_1",
                "clause_type": "payment",
                "text": "1. Compensation: Client agrees to pay Vendor within 30 days of receiving an invoice.",
                "risk_score": 10,
                "risk_band": "LOW"
            },
            {
                "clause_id": "clause_2",
                "clause_type": "termination",
                "text": "2. Termination: Company may terminate immediately without notice or cause.",
                "risk_score": 70,
                "risk_band": "HIGH"
            },
            {
                "clause_id": "clause_3",
                "clause_type": "indemnity",
                "text": "3. Indemnification: Vendor agrees to indemnify and hold harmless Company from any and all claims.",
                "risk_score": 65,
                "risk_band": "HIGH"
            }
        ],
        "red_flags": [
            {
                "clause_id": "clause_2",
                "clause_title": "Clause 2 — Termination",
                "severity": "HIGH",
                "why_flagged": "Immediate termination without notice period",
                "concern": "Contract can be terminated instantly.",
                "evidence": "Company may terminate immediately",
                "legal_context": "Indian Contract Act",
                "what_to_check": "Introduce a 30-day notice and cure period."
            }
        ]
    }

    annotated_pdf = export_annotated_contract(docx_bytes, "service_agreement.docx", risk_data)
    assert annotated_pdf is not None
    assert len(annotated_pdf) > 1000

    doc = fitz.open(stream=annotated_pdf, filetype="pdf")
    # Should have original converted DOCX pages plus the appendix
    assert len(doc) >= 2
    full_text = "".join([page.get_text() for page in doc])
    assert "NON-DISCLOSURE AND SERVICE AGREEMENT" in full_text
    assert "1. Executive Summary" in full_text
    assert "2. Risk Dimension Scores" in full_text
    assert "3. Recommendations" in full_text
    doc.close()


def test_residential_rental_agreement_full_pipeline():
    rental_path = os.path.join(os.path.dirname(__file__), "..", "..", "RESIDENTIAL_RENTAL_AGREEMENT_test.docx")
    if not os.path.exists(rental_path):
        rental_path = "c:/lawlens/RESIDENTIAL_RENTAL_AGREEMENT_test.docx"
    if not os.path.exists(rental_path):
        pytest.skip("RESIDENTIAL_RENTAL_AGREEMENT_test.docx not found in test environment.")

    with open(rental_path, "rb") as f:
        docx_bytes = f.read()

    from app.documents.pipeline import DocumentPipeline
    pipe = DocumentPipeline()
    doc_id, resp, page_count, doc_type = pipe.process_file(docx_bytes, "RESIDENTIAL_RENTAL_AGREEMENT_test.docx")

    assert doc_type == "Residential Rental / Tenancy Agreement"
    assert resp.overall_score >= 80
    assert resp.risk_band == "VERY_HIGH"
    assert resp.total_extracted_clauses == 19
    assert resp.risk_bearing_clauses_count == 14
    assert resp.low_risk_count == 5

    # Verify section 1 to 14 coverage
    clauses_by_id = {c.clause_id: c for c in resp.clauses}
    assert clauses_by_id["clause_2"].risk_score == 100  # Section 1. Rent And Payment
    assert clauses_by_id["clause_3"].risk_score >= 50   # Section 2. Security Deposit
    assert clauses_by_id["clause_4"].risk_score >= 60   # Section 3. Term And Termination
    assert clauses_by_id["clause_5"].risk_score >= 60   # Section 4. Entry And Privacy
    assert clauses_by_id["clause_6"].risk_score >= 50   # Section 5. Repairs And Maintenance
    assert clauses_by_id["clause_7"].risk_score >= 60   # Section 6. Utilities And Services
    assert clauses_by_id["clause_8"].risk_score >= 70   # Section 7. Liability And Indemnity
    assert clauses_by_id["clause_9"].risk_score >= 50   # Section 8. Property Damage And Forfeiture
    assert clauses_by_id["clause_10"].risk_score >= 50  # Section 9. Restrictions On Tenant
    assert clauses_by_id["clause_11"].risk_score >= 50  # Section 10. Disputes And Legal Costs
    assert clauses_by_id["clause_12"].risk_score >= 50  # Section 11. Unilateral Amendments
    assert clauses_by_id["clause_13"].risk_score >= 70  # Section 12. Return Of Possession
    assert clauses_by_id["clause_14"].risk_score >= 60  # Section 13. No Refunds
    assert clauses_by_id["clause_15"].risk_score >= 40  # Section 14. Entire Agreement

    risk_data = resp.model_dump()
    annotated_pdf = export_annotated_contract(docx_bytes, "RESIDENTIAL_RENTAL_AGREEMENT_test.docx", risk_data)
    assert annotated_pdf is not None

    doc = fitz.open(stream=annotated_pdf, filetype="pdf")
    assert len(doc) == 6  # 4 contract pages + 2 appendix pages

    # Verify vector underlines exist on pages 1, 2, 3
    assert len(list(doc[0].annots())) > 0
    assert len(list(doc[1].annots())) > 0
    assert len(list(doc[2].annots())) > 0

    # Verify appendix text has zero cross-contamination
    appendix_text = doc[4].get_text() + "\n" + doc[5].get_text()
    assert "Service Provider" not in appendix_text
    assert "statement of work" not in appendix_text.lower()
    assert "sow" not in appendix_text.lower()
    assert "deliverables" not in appendix_text.lower()
    assert "Residential Rental / Tenancy Agreement" in appendix_text
    assert "Section 1 - Rent And Payment" in appendix_text or "Section 1" in appendix_text
    doc.close()


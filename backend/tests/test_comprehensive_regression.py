"""
Comprehensive Regression Test Suite (Tests A through L)
Validates LawLens Legal Risk Taxonomy, Clause Risk Engine, Red Flag Deduplication,
Scoring Calibration, Counterfactual Simulation, and Annotated PDF Exporter.
"""

import io
import pytest
import fitz
from app.risk.taxonomy import detect_clause_risks, detect_clause_mitigations, TAXONOMY_REGISTRY
from app.risk.rubric import RiskRubric, get_risk_band
from app.risk.counterfactual import CounterfactualSimulator
from app.reports.annotated_contract_exporter import export_annotated_contract, _extract_risky_spans
from app.schemas.documents import ClauseInfo, RiskDimensions, RedFlagCard


@pytest.fixture
def rubric():
    return RiskRubric()


@pytest.fixture
def simulator():
    return CounterfactualSimulator()


# ── Test A: Unilateral Modification vs Termination ──
def test_a_unilateral_modification_classification(rubric):
    """
    Ensures unilateral modification clauses are classified under ambiguity/unilateral_modification
    and NOT as termination_without_notice.
    """
    text = "The Service Provider reserves the right to unilaterally modify these terms and conditions at any time."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "unilateral_modification" in tax_ids
    assert "termination_without_notice" not in tax_ids
    assert "asymmetric_termination" not in tax_ids
    
    clause = rubric.evaluate_clause(text, "general", position=1)
    assert clause.risk_score >= 35
    assert "Unilateral Contract Modification Right" in clause.why


# ── Test B: Unilateral Termination Without Notice ──
def test_b_unilateral_termination_classification(rubric):
    """
    Ensures 'terminate at any time without providing a reason or prior notice' triggers
    termination_without_notice and NEVER unilateral_modification.
    """
    text = "The Service Provider may terminate this Agreement at any time without providing a reason or prior notice."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "termination_without_notice" in tax_ids
    assert "unilateral_modification" not in tax_ids
    
    clause = rubric.evaluate_clause(text, "termination", position=7)
    assert clause.risk_score >= 45
    assert "Immediate Termination Without Notice" in clause.why


# ── Test C: Price Escalation Single Finding & No Duplicates ──
def test_c_price_escalation_deduplication(rubric):
    """
    Ensures price increase clause triggers unilateral_price_escalation once,
    with no duplicate red flag cards for the same sentence.
    """
    text = "The Service Provider may increase the total contract value at any time without prior written notice."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "unilateral_price_escalation" in tax_ids
    assert len([t for t in tax_ids if t == "unilateral_price_escalation"]) == 1
    
    clause = rubric.evaluate_clause(text, "payment", position=5)
    cards = rubric.generate_red_flags([clause])
    
    # Exactly one red flag card for this clause and finding
    price_cards = [c for c in cards if c.risk_taxonomy_id == "unilateral_price_escalation"]
    assert len(price_cards) == 1
    assert price_cards[0].finding_id == "clause_5_unilateral_price_escalation"
    assert price_cards[0].severity == "HIGH"


# ── Test D: Accelerated 24/48 Hour Payment ──
def test_d_accelerated_payment_demand(rubric):
    """
    Ensures 'payable within 24 hours of invoice' triggers accelerated_payment_demand.
    """
    text = "All invoiced amounts shall be payable within 24 hours of invoice delivery or incur immediate default."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "accelerated_payment_demand" in tax_ids
    finding = next(f for f in findings if f["taxonomy_id"] == "accelerated_payment_demand")
    assert finding["dimension"] == "financial_exposure"
    assert finding["severity"] == "MEDIUM"


# ── Test E: Non-Refundable Despite Non-Delivery ──
def test_e_non_refundable_non_delivery(rubric):
    """
    Ensures 'non-refundable even if services are not delivered' triggers non_refundable_non_delivery.
    """
    text = "All fees paid are strictly non-refundable even if services are not delivered or terminated early."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "non_refundable_non_delivery" in tax_ids
    finding = next(f for f in findings if f["taxonomy_id"] == "non_refundable_non_delivery")
    assert finding["severity"] == "HIGH"
    assert "unjust enrichment" in finding["legal_context"].lower() or "section 65" in finding["legal_context"].lower()


# ── Test F: Zero / Direct Liability Exclusion (CRITICAL) ──
def test_f_zero_direct_liability_exclusion(rubric):
    """
    Ensures zero liability and exclusion of direct damages triggers excessive_liability_exclusion
    with CRITICAL severity (score >= 60).
    """
    text = "The Service Provider's liability is stated to be zero, and excludes liability for both direct and indirect losses even if caused by gross negligence."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "excessive_liability_exclusion" in tax_ids
    finding = next(f for f in findings if f["taxonomy_id"] == "excessive_liability_exclusion")
    assert finding["severity"] == "CRITICAL"
    assert finding["score_impact"] >= 50
    
    clause = rubric.evaluate_clause(text, "liability", position=8)
    assert clause.risk_score >= 65
    assert clause.risk_band in ("HIGH", "VERY_HIGH")


# ── Test G: Broad One-Sided Indemnification (HIGH) ──
def test_g_broad_one_sided_indemnification(rubric):
    """
    Ensures one-sided indemnity without fault triggers broad_indemnification with HIGH severity.
    """
    text = "Client agrees to indemnify and hold harmless Service Provider against any and all claims regardless of whether Client was responsible, with no reciprocal indemnification."
    findings = detect_clause_risks(text)
    tax_ids = [f["taxonomy_id"] for f in findings]
    
    assert "broad_indemnification" in tax_ids
    finding = next(f for f in findings if f["taxonomy_id"] == "broad_indemnification")
    assert finding["severity"] == "HIGH"
    assert "Section 124" in finding["legal_context"]


# ── Test H: Balanced Protective Contract (LOW Score) ──
def test_h_balanced_contract_scores_low(rubric):
    """
    Ensures a balanced, commercially standard contract receives a LOW score (< 30)
    with zero CRITICAL or HIGH red flags.
    """
    clauses = [
        ClauseInfo(
            clause_id="clause_1",
            clause_type="payment",
            text="Client shall pay all undisputed invoices within 30 days of receipt.",
            risk_score=10,
            risk_band="LOW",
            why="Standard prompt payment.",
            citations=[]
        ),
        ClauseInfo(
            clause_id="clause_2",
            clause_type="termination",
            text="Either party may terminate this Agreement upon 30 days prior written notice with opportunity to cure.",
            risk_score=10,
            risk_band="LOW",
            why="Mutual notice and cure period.",
            citations=[]
        ),
        ClauseInfo(
            clause_id="clause_3",
            clause_type="liability",
            text="Each party's total aggregate liability is capped at the total fees paid under this Agreement, excluding consequential damages.",
            risk_score=10,
            risk_band="LOW",
            why="Bilateral liability cap.",
            citations=[]
        ),
        ClauseInfo(
            clause_id="clause_4",
            clause_type="indemnity",
            text="Each party shall indemnify the other for third-party claims arising from gross negligence or willful misconduct.",
            risk_score=10,
            risk_band="LOW",
            why="Mutual indemnification.",
            citations=[]
        ),
        ClauseInfo(
            clause_id="clause_5",
            clause_type="general",
            text="This Agreement may only be amended by mutual written agreement signed by authorized representatives of both parties.",
            risk_score=5,
            risk_band="LOW",
            why="Mutual consent required.",
            citations=[]
        ),
        ClauseInfo(
            clause_id="clause_6",
            clause_type="dispute_resolution",
            text="Any dispute shall be referred to arbitration in accordance with the Arbitration and Conciliation Act, 1996.",
            risk_score=5,
            risk_band="LOW",
            why="Arbitration mechanism.",
            citations=[]
        ),
    ]
    
    overall_score, overall_band, dimensions, red_flags, counts, explanation = rubric.evaluate_document(clauses)
    
    assert overall_score < 30
    assert overall_band == "LOW"
    assert counts["high_risk_count"] == 0
    assert counts["critical_risk_count"] == 0
    assert len(red_flags) == 0


# ── Test I: Multi-Page Document Span Underlines ──
def test_i_multipage_pdf_underlines():
    """
    Ensures PDF annotator handles multi-page documents, applying red/orange underlines
    to the designated pages and appending the 3-section appendix.
    """
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text(fitz.Point(50, 72), "Page 1: The Service Provider liability is stated to be zero for direct damages.", fontsize=11)
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text(fitz.Point(50, 72), "Page 2: Client shall pay within 24 hours of invoice.", fontsize=11)
    
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    pdf_bytes = buf.getvalue()
    
    risk_data = {
        "overall_score": 75,
        "risk_band": "HIGH",
        "document_type": "Services Contract",
        "dimensions": {
            "financial_exposure": 50,
            "termination": 20,
            "liability": 85,
            "ambiguity": 15,
            "missing_protections": 40,
            "temporal_consistency": 45
        },
        "clauses": [
            {
                "clause_id": "clause_1",
                "clause_type": "liability",
                "text": "The Service Provider liability is stated to be zero for direct damages.",
                "risk_score": 85,
                "risk_band": "VERY_HIGH",
                "page_number": 1
            },
            {
                "clause_id": "clause_2",
                "clause_type": "payment",
                "text": "Client shall pay within 24 hours of invoice.",
                "risk_score": 40,
                "risk_band": "MODERATE",
                "page_number": 2
            }
        ],
        "red_flags": []
    }
    
    annotated = export_annotated_contract(pdf_bytes, "multipage.pdf", risk_data)
    out_doc = fitz.open(stream=annotated, filetype="pdf")
    
    # Has original 2 pages + appendix (>= 3 pages)
    assert len(out_doc) >= 3
    
    # Page 1 has red underline (zero liability)
    p1_annots = list(out_doc[0].annots())
    assert len(p1_annots) >= 1
    p1_stroke = p1_annots[0].colors["stroke"]
    assert p1_stroke[0] > 0.8 and p1_stroke[1] < 0.3  # RED
    
    # Page 2 has orange underline (24 hours)
    p2_annots = list(out_doc[1].annots())
    assert len(p2_annots) >= 1
    p2_stroke = p2_annots[0].colors["stroke"]
    assert p2_stroke[0] > 0.8 and p2_stroke[1] > 0.5  # ORANGE
    
    out_doc.close()


# ── Test J: Stable Finding IDs & Deduplication ──
def test_j_finding_id_stability_and_deduplication(rubric):
    """
    Ensures finding IDs follow the stable '{clause_id}_{taxonomy_id}' format
    and no duplicate cards are created even if multiple patterns match.
    """
    clause = ClauseInfo(
        clause_id="clause_3",
        clause_type="payment",
        text="The Company reserves the right to increase total contract value without prior notice and change prices without consent.",
        risk_score=70,
        risk_band="HIGH",
        why="Price escalation.",
        citations=[]
    )
    
    cards = rubric.generate_red_flags([clause])
    assert len(cards) == 1
    assert cards[0].finding_id == "clause_3_unilateral_price_escalation"
    assert cards[0].clause_id == "clause_3"
    assert cards[0].risk_taxonomy_id == "unilateral_price_escalation"


# ── Test K: Counterfactual Simulation Shifts & Resolved/New Risks ──
def test_k_counterfactual_simulation_shifts(simulator):
    """
    Ensures CounterfactualSimulator properly identifies resolved risks and new risks,
    along with accurate score delta and affected clauses.
    """
    orig_text = "The Company may terminate immediately without notice and withhold payment indefinitely without explanation."
    mod_text = "Either party may terminate upon 30 days prior written notice with opportunity to cure."
    
    res = simulator.simulate_clause_change("clause_sim", orig_text, mod_text)
    
    assert res.score_delta < 0
    assert res.new_score < res.original_score
    assert len(res.resolved_risks) >= 1
    assert any("Termination" in r or "Payment" in r for r in res.resolved_risks)
    assert len(res.new_risks) == 0
    assert "reduced clause risk" in res.explanation


# ── Test L: PDF Exporter 3-Section Appendix Fidelity ──
def test_l_pdf_exporter_appendix_fidelity():
    """
    Ensures the exported PDF contains exactly the 3 required appendix sections
    and NO removed legacy report sections (e.g., Cover Page, Extraction Coverage).
    """
    doc = fitz.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text(fitz.Point(50, 72), "Contract Text: Standard Agreement.", fontsize=11)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    
    risk_data = {
        "overall_score": 45,
        "risk_band": "ELEVATED",
        "document_type": "Standard Agreement",
        "dimensions": {
            "financial_exposure": 40,
            "termination": 35,
            "liability": 30,
            "ambiguity": 25,
            "missing_protections": 30,
            "temporal_consistency": 20
        },
        "clauses": [],
        "red_flags": []
    }
    
    pdf_bytes = export_annotated_contract(buf.getvalue(), "contract.pdf", risk_data)
    out_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    
    all_text = "".join([out_doc[i].get_text() for i in range(len(out_doc))])
    
    # 3 Required Sections Present
    assert "1. Executive Summary" in all_text
    assert "2. Risk Dimension Scores" in all_text
    assert "3. Recommendations" in all_text
    assert "Contract Annotation Legend" in all_text
    
    # Legacy sections absent
    assert "Cover Page" not in all_text
    assert "Extraction Coverage" not in all_text
    assert "DisclaimerBanner" not in all_text
    
    out_doc.close()

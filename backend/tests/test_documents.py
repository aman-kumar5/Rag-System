"""
Test suite for Mode 2 — Document Intelligence & Counterfactual Simulator endpoints.
Includes comprehensive document reading verification tests.
"""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_non_document_rejection():
    """Assert BUG 1 fix: non-documents or blank files return 400 error instead of fake demo clauses."""
    blank_bytes = b"Just a food photo or random binary text without legal structure."
    files = {"file": ("food_photo.jpg", blank_bytes, "image/jpeg")}
    response = client.post("/api/documents/upload", files=files)
    assert response.status_code == 400
    assert "Unable to analyze this document" in response.json()["detail"]

def test_academic_assignment_rejection():
    """Assert academic CS lab assignments (e.g. FaceNet/CNN assignments) are caught by Legal Document Gate with legal_document=False."""
    cs_bytes = (
        b"B.Tech CSE Semester-5 Lab Assignment No. 04\n"
        b"Problem Statement: Build a face recognition system to identify and verify individuals using FaceNet and CNN.\n"
        b"Objectives: Detect human faces, extract facial features, compare embeddings using Cosine Similarity.\n"
        b"Viva Questions: What is face recognition? What is FaceNet? What is MTCNN?"
    )
    resp = client.post("/api/documents/upload", files={"file": ("assignment_4.txt", cs_bytes, "text/plain")})
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["legal_document"] is False
    doc_id = res_data["document_id"]
    risk_resp = client.get(f"/api/documents/{doc_id}/risk").json()
    assert risk_resp["legal_document"] is False
    assert risk_resp["risk_band"] == "NOT_APPLICABLE"
    assert risk_resp["overall_score"] == 0

def test_image_contract_ocr_extraction():
    """Assert image contracts (e.g. JPG/PNG) undergo multi-tier OCR and segment clauses successfully."""
    import os
    user_img_path = r"C:\Users\itsam\.gemini\antigravity\brain\ed11e00a-cec3-471a-af5e-98be5ea53ed1\.user_uploaded\media_1790409999476.jpg"
    if os.path.exists(user_img_path):
        with open(user_img_path, "rb") as f:
            img_bytes = f.read()
        resp = client.post("/api/documents/upload", files={"file": ("contract_for_legal_services.jpg", img_bytes, "image/jpeg")})
        assert resp.status_code == 200
        doc_id = resp.json()["document_id"]
        risk = client.get(f"/api/documents/{doc_id}/risk").json()
        assert len(risk["clauses"]) >= 1
        all_text = " ".join(c["text"] for c in risk["clauses"])
        assert "CONTRACT FOR LEGAL SERVICES" in all_text or "Legal Services" in all_text

def test_two_distinct_contracts_produce_different_clauses():
    """Assert BUG 1 fix: different contracts produce different clause outputs and risk scores."""
    contract_a = (
        b"EQUITY EMPLOYMENT CONTRACT\n\n"
        b"1. Payment Terms: Salary shall be Rs 1,00,000 per month payable on 1st of every month.\n\n"
        b"2. Termination: Either party may terminate by providing 60 days written notice to the other."
    )
    contract_b = (
        b"VENDOR LIABILITY AGREEMENT\n\n"
        b"1. Unlimited Liability: Contractor agrees to indemnify and hold harmless the Company against all third party claims without limit.\n\n"
        b"2. Immediate Termination: Company may terminate immediately without notice or penalty for any breach."
    )

    resp_a = client.post("/api/documents/upload", files={"file": ("contract_a.txt", contract_a, "text/plain")})
    assert resp_a.status_code == 200
    id_a = resp_a.json()["document_id"]
    risk_a = client.get(f"/api/documents/{id_a}/risk").json()

    resp_b = client.post("/api/documents/upload", files={"file": ("contract_b.txt", contract_b, "text/plain")})
    assert resp_b.status_code == 200
    id_b = resp_b.json()["document_id"]
    risk_b = client.get(f"/api/documents/{id_b}/risk").json()

    assert risk_a["overall_score"] != risk_b["overall_score"]
    assert risk_a["clauses"][0]["text"] != risk_b["clauses"][0]["text"]

def test_counterfactual_simulation():
    doc_bytes = b"SAMPLE LEASE CONTRACT\n\n1. Termination: Landlord may terminate lease with 30 days notice."
    resp = client.post("/api/documents/upload", files={"file": ("lease.txt", doc_bytes, "text/plain")})
    doc_id = resp.json()["document_id"]

    sim_payload = {
        "clause_id": "clause_1",
        "modified_text": "Either party may terminate this agreement with 90 days written notice and payment of severance."
    }
    sim_resp = client.post(f"/api/documents/{doc_id}/simulate", json=sim_payload)
    assert sim_resp.status_code == 200
    sim_data = sim_resp.json()

    assert "original_score" in sim_data
    assert "new_score" in sim_data
    assert "score_delta" in sim_data
    assert "explanation" in sim_data


# ---------------------------------------------------------------------------
# Full Document Reading Verification Tests
# ---------------------------------------------------------------------------

FULL_CONTRACT = (
    b"MASTER SERVICES AGREEMENT\n\n"
    b"1. Payment Terms: The Client shall pay the Contractor a fixed fee of Rs 5,00,000 "
    b"per milestone within 30 days of invoice. Late payment attracts interest rate of 18% per annum.\n\n"
    b"2. Termination: Either party may terminate this Agreement by giving 90 days prior "
    b"written notice. The Company may terminate immediately without cause in the event of material breach.\n\n"
    b"3. Liability and Indemnity: The Contractor agrees to indemnify and hold harmless the Client "
    b"against all third party claims arising from negligence. Unlimited liability applies to wilful misconduct.\n\n"
    b"4. Confidentiality: All proprietary information, trade secrets, and confidential business data "
    b"disclosed during the engagement shall remain confidential for a period of 5 years after termination.\n\n"
    b"5. Dispute Resolution: Any dispute arising under this Agreement shall be settled by arbitration "
    b"under the Arbitration and Conciliation Act, 1996. The governing law shall be the laws of India "
    b"with jurisdiction in New Delhi courts.\n\n"
    b"6. Non-Compete: The Contractor shall not engage with any competing entity for 24 months "
    b"from time to time as determined by the Company in its sole discretion."
)


def test_pipeline_reads_complete_document_text():
    """
    CRITICAL: Verify that EVERY clause's actual text from the uploaded document
    appears verbatim in the API response -- proving the pipeline reads the full file,
    not stubs or hardcoded text.
    """
    resp = client.post("/api/documents/upload", files={
        "file": ("master_agreement.txt", FULL_CONTRACT, "text/plain")
    })
    assert resp.status_code == 200
    doc_id = resp.json()["document_id"]

    risk = client.get(f"/api/documents/{doc_id}/risk").json()
    clauses = risk["clauses"]

    # Must have segmented multiple clauses (at least 3 from 6 sections)
    assert len(clauses) >= 3, f"Expected >=3 clauses, got {len(clauses)}"

    # Collect ALL clause texts into one string for substring checks
    all_clause_text = " ".join(c["text"] for c in clauses)

    # Every key phrase from the ORIGINAL document must appear in returned clauses
    key_phrases = [
        "Rs 5,00,000",                    # from clause 1 (payment)
        "interest rate of 18%",            # from clause 1 (payment)
        "90 days prior written notice",    # from clause 2 (termination)
        "terminate immediately without cause",  # from clause 2 (termination)
        "indemnify and hold harmless",     # from clause 3 (liability)
        "Unlimited liability",             # from clause 3 (liability)
        "trade secrets",                   # from clause 4 (confidentiality)
        "5 years after termination",       # from clause 4 (confidentiality)
        "Arbitration and Conciliation Act", # from clause 5 (dispute)
        "sole discretion",                 # from clause 6 (non-compete)
    ]

    missing = [p for p in key_phrases if p not in all_clause_text]
    assert not missing, (
        f"Document pipeline DROPPED content! These phrases from the original file "
        f"are missing from the returned clauses: {missing}"
    )


def test_clause_types_match_actual_content():
    """
    Verify the clause classifier assigns types that match what the document
    actually says -- payment clauses contain payment text, termination clauses
    contain termination text, etc.
    """
    resp = client.post("/api/documents/upload", files={
        "file": ("typed_contract.txt", FULL_CONTRACT, "text/plain")
    })
    assert resp.status_code == 200
    doc_id = resp.json()["document_id"]

    clauses = client.get(f"/api/documents/{doc_id}/clauses").json()

    # Build a map: clause_type -> concatenated text
    type_texts = {}
    for c in clauses:
        ct = c["clause_type"]
        type_texts.setdefault(ct, "")
        type_texts[ct] += " " + c["text"]

    # Payment-typed clauses must actually mention money/invoice/fee
    if "payment" in type_texts:
        assert any(kw in type_texts["payment"].lower() for kw in ["payment", "fee", "invoice", "cost", "price"]), \
            "Clause classified as 'payment' does not mention any payment-related term"

    # Termination-typed clauses must mention terminate/notice
    if "termination" in type_texts:
        assert any(kw in type_texts["termination"].lower() for kw in ["terminat", "notice", "cancel"]), \
            "Clause classified as 'termination' does not mention any termination-related term"

    # Confidentiality-typed clauses must mention confidential/proprietary
    if "confidentiality" in type_texts:
        assert any(kw in type_texts["confidentiality"].lower() for kw in ["confidential", "proprietary", "trade secret"]), \
            "Clause classified as 'confidentiality' does not mention any confidentiality term"


def test_risk_score_responds_to_dangerous_clauses():
    """
    A contract full of high-risk language (unlimited liability, no notice termination,
    waive all rights) must produce a HIGHER risk score than a mild contract.
    """
    mild_contract = (
        b"SIMPLE FREELANCE AGREEMENT\n\n"
        b"1. Payment: Freelancer will be paid Rs 50,000 upon completion of work within 15 days of invoice.\n\n"
        b"2. Termination: Either party may end this arrangement with 30 days written notice.\n\n"
        b"3. Dispute: Any disputes shall be resolved through arbitration under governing law of India."
    )

    dangerous_contract = (
        b"HIGH RISK VENDOR AGREEMENT\n\n"
        b"1. Unlimited Liability: Vendor assumes unlimited liability and agrees to indemnify and hold harmless "
        b"the Company against all third party claims without any cap on liability. Vendor shall waive all rights "
        b"to contest damages.\n\n"
        b"2. Immediate Termination: Company may terminate immediately without cause, without notice, "
        b"and without liability. Vendor forfeits all unpaid fees upon termination.\n\n"
        b"3. Penalty: Vendor shall pay penalty of 50% of contract value for any breach. No refund of "
        b"advance payments under any circumstance."
    )

    resp_mild = client.post("/api/documents/upload", files={
        "file": ("mild.txt", mild_contract, "text/plain")
    })
    assert resp_mild.status_code == 200
    risk_mild = client.get(f"/api/documents/{resp_mild.json()['document_id']}/risk").json()

    resp_danger = client.post("/api/documents/upload", files={
        "file": ("dangerous.txt", dangerous_contract, "text/plain")
    })
    assert resp_danger.status_code == 200
    risk_danger = client.get(f"/api/documents/{resp_danger.json()['document_id']}/risk").json()

    assert risk_danger["overall_score"] > risk_mild["overall_score"], (
        f"Dangerous contract ({risk_danger['overall_score']}) should score higher "
        f"than mild contract ({risk_mild['overall_score']})"
    )
    # Dangerous should be at least MODERATE; mild should be LOW or MODERATE
    assert risk_danger["risk_band"] in ("MODERATE", "ELEVATED", "HIGH", "VERY_HIGH")


def test_cached_raw_text_matches_upload():
    """
    Verify the pipeline's internal cache stores the ACTUAL extracted text,
    not a stub. We check via the /risk endpoint that clause texts are substrings
    of the original uploaded content.
    """
    unique_phrase = "XYZZY_UNIQUE_SENTINEL_PHRASE_12345"
    doc = (
        f"SPECIAL TEST CONTRACT\n\n"
        f"1. Payment: Payment includes {unique_phrase} reference code for tracking.\n\n"
        f"2. Termination: Standard 60 days notice applies to both parties."
    ).encode("utf-8")

    resp = client.post("/api/documents/upload", files={
        "file": ("sentinel.txt", doc, "text/plain")
    })
    assert resp.status_code == 200
    doc_id = resp.json()["document_id"]

    risk = client.get(f"/api/documents/{doc_id}/risk").json()
    all_text = " ".join(c["text"] for c in risk["clauses"])

    assert unique_phrase in all_text, (
        f"Unique sentinel phrase '{unique_phrase}' was uploaded but NOT found "
        f"in returned clause texts -- the pipeline is not reading the actual document!"
    )


def test_clause_ordering_preserved():
    """
    Clauses must be returned in the same order they appear in the document,
    proving the segmenter processes the full text sequentially.
    """
    ordered_doc = (
        b"SEQUENTIAL CONTRACT\n\n"
        b"1. FIRST_CLAUSE: This is the very first obligation regarding payment of dues.\n\n"
        b"2. SECOND_CLAUSE: This clause covers termination with notice period of 30 days.\n\n"
        b"3. THIRD_CLAUSE: This clause establishes confidentiality obligations for all parties."
    )

    resp = client.post("/api/documents/upload", files={
        "file": ("ordered.txt", ordered_doc, "text/plain")
    })
    assert resp.status_code == 200
    doc_id = resp.json()["document_id"]

    clauses = client.get(f"/api/documents/{doc_id}/clauses").json()
    assert len(clauses) >= 3

    # Find positions of each marker in the clause list
    first_pos = next((i for i, c in enumerate(clauses) if "FIRST_CLAUSE" in c["text"]), None)
    second_pos = next((i for i, c in enumerate(clauses) if "SECOND_CLAUSE" in c["text"]), None)
    third_pos = next((i for i, c in enumerate(clauses) if "THIRD_CLAUSE" in c["text"]), None)

    assert first_pos is not None, "FIRST_CLAUSE not found in any returned clause"
    assert second_pos is not None, "SECOND_CLAUSE not found in any returned clause"
    assert third_pos is not None, "THIRD_CLAUSE not found in any returned clause"

    # They must appear in ascending order (preserving document sequence)
    assert first_pos < second_pos < third_pos, (
        f"Clause ordering broken: FIRST at index {first_pos}, "
        f"SECOND at {second_pos}, THIRD at {third_pos}"
    )

    # All clause_ids should be sequential
    for i, c in enumerate(clauses):
        assert c["clause_id"] == f"clause_{i+1}", f"Clause ID out of order: {c['clause_id']}"

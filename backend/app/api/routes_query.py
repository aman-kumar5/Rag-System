"""
API Route: routes_query.py

Implements Mode 1 — Legal Issue Assistant end-to-end endpoint /api/query.
Pipeline:
Query Cleaning -> Classification -> Domain Routing -> law.csv/SC Corpus Retrieval
-> Deterministic Grounded Formatting -> Citation Verification
-> Next-Step Engine -> Final Response
"""

import re
import logging
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from app.schemas.query import QueryRequest, QueryResponse, PrecedentCase, PrecedentSummaryRequest
from app.schemas.common import DEFAULT_DISCLAIMER
from app.ml.query_classifier import QueryClassifier, remove_already_stated_missing_facts
from app.retrieval.domain_router import LegalDomainRouter
from app.retrieval.hybrid_retriever import HybridRetriever, extract_case_identity
from app.generation.local_answer_formatter import format_grounded_answer
from app.generation.local_case_summary import summarize_judgment_locally
from app.generation.gemini_client import GeminiClient
from app.generation.citation_verifier import CitationVerifier

logger = logging.getLogger(__name__)

router = APIRouter()

query_classifier = QueryClassifier()
domain_router = LegalDomainRouter()
retriever = HybridRetriever()
citation_verifier = CitationVerifier()
gemini_case_summarizer = GeminiClient()


@router.post("/precedent-summary")
async def get_precedent_summary(req: PrecedentSummaryRequest):
    """Summarize a local case only when the user opens its candidate details."""
    case_name = citation_verifier.clean_case_name(req.case_name) or req.case_name
    full_text, chunk_count, text_completeness = retriever.get_case_text(case_name, req.case_id)
    if not full_text:
        raise HTTPException(status_code=404, detail="No judgment text was found for this local corpus candidate.")

    identity = extract_case_identity(case_name, full_text)
    # Summarize only on explicit candidate open. Gemini receives the local source
    # text and its claims are checked against exact source excerpts; a fast local
    # extractive summary remains available if the provider is unavailable.
    try:
        summary = await run_in_threadpool(gemini_case_summarizer.summarize_case, case_name, full_text)
    except Exception as exc:
        logger.warning("Gemini judgment summary failed (%s); using local extractive summary.", type(exc).__name__)
        summary = None
    if summary and not any(summary.get(key) for key in ("facts", "holding", "key_evidence", "precedent_rule")):
        summary = None
    summary_method = "gemini_source_grounded" if summary else "local_extractive"
    summary = summary or summarize_judgment_locally(full_text)
    summary = summary or {}
    disposition_supported = summary.get("final_order_status") == "source_excerpt_matched_local_text"
    structured_summary = {
        "matter_summary": summary.get("facts") or None,
        "judgment_held": summary.get("holding") or None,
        "judicial_holdings": summary.get("judicial_holdings") or [],
        "key_evidence": summary.get("key_evidence") or None,
        "key_takeaway": summary.get("precedent_rule") or None,
        "precedent_rule": summary.get("precedent_rule") or None,
        "precedent_rule_evidence": summary.get("precedent_rule_evidence") or None,
        "legal_issues": summary.get("legal_issues") or None,
        "arguments": summary.get("arguments") or None,
        "reasoning": summary.get("reasoning") or None,
        "final_order": summary.get("final_order") or None,
        "final_disposition": {
            "outcome": summary.get("final_order_outcome") if disposition_supported else None,
            "explanation": summary.get("final_order_explanation") if disposition_supported else None,
            "operative_excerpt": summary.get("final_order_evidence") if disposition_supported else None,
            "locator": summary.get("final_order_locator") if disposition_supported else None,
            "verification_status": "source_excerpt_matched_local_text" if disposition_supported else "unable_to_verify",
            "limitation": summary.get("final_order_limitation") or "No matching operative-order excerpt was verified in the concluding source text.",
        },
        "holding_evidence": summary.get("holding_evidence") or None,
        "holding_locator": summary.get("holding_locator") or None,
        "quotation": summary.get("quotation") or None,
        "quote_locator": summary.get("quote_locator") or None,
        "date": identity.get("decision_date"),
        "court": identity.get("court") or "Court not independently verified",
        "citation": identity.get("citation"),
        "case_number": identity.get("case_number"),
        "case_identity_status": identity["identity_status"],
        "verification_status": "case_identity_conflict" if identity["identity_status"] == "local_document_title_conflicts_with_index" else "local_text_summarized_source_unverified" if summary_method == "gemini_source_grounded" and any(summary.get(key) for key in ("facts", "holding", "key_evidence", "precedent_rule")) else "local_text_extractive_summary_source_unverified" if any(summary.get(key) for key in ("facts", "holding", "key_evidence", "precedent_rule")) else "local_summary_unavailable",
        "summary_method": summary_method,
    }
    has_summary = any(structured_summary.get(key) for key in (
        "matter_summary", "judgment_held", "key_evidence", "precedent_rule"
    ))
    return {
        "summary": structured_summary,
        "judgment_text": full_text,
        "text_completeness": text_completeness,
        "source_label": retriever.get_case_source_label(case_name),
        "case_identity": identity,
        "case_identity_status": identity["identity_status"],
        "summary_status": "available" if has_summary else (
            "case_identity_conflict" if identity["identity_status"] == "local_document_title_conflicts_with_index"
            else "formatter_unavailable"
        ),
    }

DEFAULT_CATEGORY_ACTIONS = {
    "kidnapping_abduction": (
        [
            "If a person may be in immediate danger, contact local police or emergency services now and provide the last known location and time.",
            "Share recent photographs, identifying details, phone numbers, travel information, and any messages or ransom demands with investigators.",
            "Preserve call logs, messages, voicemails, payment requests, and relevant CCTV without editing or forwarding them publicly.",
            "Do not confront suspected abductors or make payments based only on an unverified call; coordinate with police and a qualified lawyer.",
        ],
        [
            "Recent photograph and identifying details of the missing person.",
            "Last known location, time, clothing, travel route, and people last seen with them.",
            "Call logs, messages, voice notes, social media contacts, and ransom demands.",
            "Police complaint or FIR acknowledgement and relevant CCTV or witness details.",
        ],
    ),
    "self_defence_private_defence": (
        [
            "If anyone may still be in danger or needs medical help, contact emergency services.",
            "Contact a qualified criminal defence lawyer promptly, especially if police have contacted you or an FIR has been filed.",
            "Preserve original messages, photographs, recordings, and contact details for witnesses; do not edit or coordinate accounts.",
            "Write down the sequence, time, place, and actions while you remember them, and review it with your lawyer."
        ],
        [
            "FIR, notice, or other police paperwork, if any.",
            "Medical records or photographs of injuries, if any.",
            "Available CCTV, photographs, messages, and witness contact details.",
            "A dated chronology of the incident and any emergency calls."
        ]
    ),
    "theft_robbery_property": (
        [
            "Preserve purchase receipts, invoice, serial numbers, or hallmark certificates of stolen property.",
            "Check for nearby CCTV camera footage or eyewitnesses present at the time/location of the theft.",
            "Record exact time, location, and sequence of events when the property was discovered missing.",
            "File a formal First Information Report (FIR) or online property loss complaint with local police."
        ],
        [
            "Proof of ownership, purchase invoice, serial numbers, or hallmark certificate.",
            "Photos/videos of the location where property was kept prior to theft.",
            "CCTV footage, entry logs, or eyewitness contact details.",
            "Copy of FIR or property loss complaint acknowledgement receipt."
        ]
    ),
    "theft_servant_employee": (
        [
            "Preserve proof of ownership and make an itemized list with identifying details and approximate values.",
            "Record when and where the property was last seen and when the loss was discovered.",
            "Preserve available CCTV, entry records, and messages without editing them.",
            "Report the loss to local police and consult a lawyer if a specific person is suspected or police action is underway."
        ],
        [
            "Proof of ownership, purchase receipt, invoice, or hallmark certificate of stolen items.",
            "Identity documents of the driver/servant (Aadhaar card copy, driving license, or employment agreement).",
            "CCTV camera footage, entry logs, or message exchanges with the employee.",
            "Copy of FIR acknowledgment receipt and list of stolen items with estimated valuation."
        ]
    ),
    "road_accident_negligence": (
        [
            "If anyone is injured, arrange emergency medical help and report the collision to the appropriate authorities.",
            "Preserve available photographs, dashcam or CCTV footage, vehicle details, witness contacts, and relevant police and medical records without editing them.",
            "Record the incident date, location, sequence of events, and any communication with the other driver or authorities.",
            "Consult a qualified lawyer promptly about criminal procedure, insurance, and any compensation claim; the correct steps depend on the incident facts and date."
        ],
        [
            "Police report, FIR, accident spot report, or other official record, if one exists.",
            "Medical or post-mortem records relevant to any injury or death.",
            "Photos, dashcam or CCTV footage, vehicle inspection records, and witness contact details, if available.",
            "Vehicle registration, driving licence, and insurance documents for the vehicles involved."
        ]
    ),
    "traffic_offence_driving": (
        [
            "Produce valid Driving License (DL), Registration Certificate (RC), and active Insurance policy when requested by traffic police.",
            "If issued an electronic challan, verify on official Parivahan/e-Challan portal and pay within prescribed timeline.",
            "If detained for suspected drunk driving or driving without valid license, request formal police memo and contact a legal advocate.",
            "Insist on official e-challan or court summons."
        ],
        [
            "Original or Digilocker copy of Driving License (DL) and vehicle Registration Certificate (RC).",
            "Active Motor Vehicle Insurance policy document and Pollution Under Control (PUC) certificate.",
            "Official e-Challan receipt copy or court summons document.",
            "Breathalyzer test receipt or medical report copy if tested by police."
        ]
    ),
    "violent_criminal_assault": (
        [
            "If anyone is injured, seek medical assistance and keep any resulting records.",
            "If an FIR, notice, or police contact exists, consult a qualified criminal lawyer promptly and note any response deadlines.",
            "Preserve the original messages, recordings, photographs, and witness details that may show the sequence of events.",
            "Write down what happened in chronological order; avoid editing evidence or coordinating accounts."
        ],
        [
            "FIR, police notice, or seizure paperwork, if any.",
            "Medical records or post-mortem records, if any.",
            "Available CCTV, photographs, messages, and witness contact details.",
            "A dated chronology and records identifying the people involved."
        ]
    ),
    "cyber_financial_fraud": (
        [
            "Immediately dial National Cyber Crime Helpline (1930) or report on cybercrime.gov.in within the golden hour to freeze fraudulent transactions.",
            "Contact your bank or payment gateway customer support immediately to block the compromised debit/credit card, UPI ID, or net banking account.",
            "Obtain written transaction acknowledgement with reference numbers (UTR/RRN) and freeze confirmation from the bank nodal officer.",
            "File a formal complaint with the Cyber Crime Police Station having territorial jurisdiction."
        ],
        [
            "Bank account statement showing unauthorized debit with transaction IDs (UTR/RRN).",
            "Screenshots of phishing SMS, WhatsApp chat, fraudulent website link, or email header.",
            "Call detail records and phone numbers of the fraudulent caller/impersonator.",
            "Formal acknowledgement receipt from National Cyber Crime Reporting Portal (1930)."
        ]
    ),
    "domestic_women_rights": (
        [
            "Contact the Women Helpline (1091 or 112) or approach the nearest Protection Officer under the Protection of Women from Domestic Violence Act (PWDVA).",
            "Undergo medical examination at a government hospital (MLC) if physical cruelty or injury occurred.",
            "File a Domestic Incident Report (DIR) with the Protection Officer or Magistrate for interim protection, residence, and maintenance orders.",
            "Consult a legal practitioner or legal aid counsel (NALSA/DLSA) for proceedings under Section 85/86 BNS 2023 and Section 144 BNSS."
        ],
        [
            "Medical examination reports, MLC certificates, and injury photographs.",
            "Marriage certificate, wedding photographs, and correspondence establishing matrimonial relationship.",
            "Audio/video recordings, text messages, or email evidence of harassment or dowry demands.",
            "Proof of residence and bank account statements for maintenance assessment."
        ]
    ),
    "contract_civil_dispute": (
        [
            "Review the dispute resolution, termination, and governing law clauses in the executed agreement.",
            "Issue a formal legal notice through an advocate detailing breach of obligations and demanding cure within specified days.",
            "Preserve all formal emails, invoices, delivery challans, and meeting minutes confirming performance or non-performance.",
            "Explore pre-institution mediation or initiate civil recovery suit / commercial court proceedings under Specific Relief Act."
        ],
        [
            "Duly executed contract, agreement, addendum, or non-disclosure agreement (NDA).",
            "Invoices, bank payment receipts, account ledger statements, and delivery proofs.",
            "Written email correspondence, notices, and replies regarding the breach.",
            "Proof of financial damages or loss directly caused by the contractual breach."
        ]
    )
}


def _category_guidance(category: str, confidence: float) -> tuple[list[str], list[str]]:
    """Do not show issue-specific next steps when the classifier is uncertain."""
    if confidence < 0.60:
        return (
            ["Please clarify the issue and key facts before relying on category-specific guidance."],
            ["Preserve relevant messages, records, and documents in their original form."],
        )
    return DEFAULT_CATEGORY_ACTIONS.get(category, (
        [
            "Document dates, communications, and evidence related to the matter.",
            "Preserve physical and electronic evidence in original condition.",
            "Consult a qualified legal practitioner to evaluate available remedies.",
        ],
        [
            "Written agreements, receipts, official records, or transaction logs.",
            "Electronic records such as emails, messages, and call logs.",
            "Relevant identity and official correspondence copies.",
        ],
    ))

def generate_clarifying_questions(query: str, category: str) -> list[str]:
    """Generates targeted clarifying questions when query confidence is low or vague."""
    q_lower = query.casefold()
    if category == "self_defence_private_defence":
        return [
            "Was the reported danger to a person, property, or both, and what happened immediately before the response?",
            "Was the danger still happening at the time, or had it ended?",
            "What actions, injuries, weapons, or witnesses were involved, if any?",
            "Has police contact, an FIR, or a court notice occurred, and what does it say?",
        ]
    if category == "violent_criminal_assault":
        return [
            "What physical contact or threat is reported, and who was involved?",
            "Was anyone injured or treated by a medical professional?",
            "Were any objects, messages, recordings, or witnesses involved?",
            "Has an FIR or police notice been issued, and which sections does it mention?",
        ]
    if category == "contract_civil_dispute":
        return [
            "What kind of agreement is involved, and when was it made?",
            "Which obligation or payment is said to be overdue, and by what date?",
            "What do the written terms say about notice or resolving disputes?",
            "Has either side sent a written demand, response, or court notice?",
        ]
    if category == "unknown_insufficient_info":
        return ["What happened, where and when did it happen, and what help are you seeking?"]
    if "terror" in q_lower or "communication" in q_lower or "message" in q_lower:
        return [
            "What specific communication was involved (e.g. WhatsApp message, phone call, email, social media post)?",
            "Was the communication intentional, accidental, or sent by a third party using your device?",
            "Did any law enforcement authority, police officer, or cyber agency contact or send a notice to you?",
            "Do you have copies, screenshots, or logs of the communication in question?"
        ]
    elif re.search(r"\b(stole|stolen|theft|robbery|robbed|jewell?ery|ornaments?)\b", q_lower):
        return [
            "Do you know or suspect a specific person (e.g. employee, driver, stranger, neighbor)?",
            "Where did the theft occur (home, office, public place, vehicle)?",
            "Was any physical force, threat, or breaking of locks involved?",
            "What is the approximate financial valuation of the stolen property?"
        ]
    elif "accident" in q_lower or "car" in q_lower or "hit" in q_lower:
        return [
            "Were there any injuries or fatalities resulting from the collision?",
            "What type of vehicles were involved (car, motorcycle, pedestrian)?",
            "Did police arrive at the scene or issue a spot inspection report?",
            "Do you have active motor insurance and a valid driving license?"
        ]
    else:
        return [
            "Can you provide a chronological sequence of what happened?",
            "Are there any written agreements, police reports, or messages related to this event?",
            "Has any legal notice, FIR, or court summons been issued yet?",
            "What specific outcome or legal remedy are you seeking?"
        ]


@router.post("/query", response_model=QueryResponse)
async def process_legal_query(req: QueryRequest):
    if not req.query or len(req.query.strip()) < 3:
        raise HTTPException(status_code=400, detail="Query text must be at least 3 characters long.")

    query_text = req.query.strip()
    logger.info(f"Processing legal query: '{query_text[:60]}...'")

    try:
        # Step 1: Query Classification & Fact Extraction
        detail = query_classifier.predict_detail(query_text)
        category = detail["category"]
        confidence = detail["confidence"]
        known_facts = detail["known_facts"]
        missing_facts = remove_already_stated_missing_facts(
            query_text, category, detail["missing_facts"]
        )
        
        # Step 2: Legal Domain Routing & Corpus Check
        route = domain_router.route_query(category, confidence)
        domain_name = route["domain_name"]
        has_corpus = route["has_corpus"]
        missing_corpus_reason = route["missing_reason"]

        # Keep the supervised classifier's probability visible as classification
        # confidence. It is not a measure of legal merit or likely case outcome.
        confidence_level = "high" if confidence >= 0.85 else "medium" if confidence >= 0.60 else "low"
        guidance = _category_guidance(category, confidence)

        # Keep uncertainty visible below 0.60; the domain router separately
        # prevents retrieval only when confidence is too low to map a corpus.
        needs_clarification = confidence < 0.60 or not has_corpus
        clarifying_questions = (
            generate_clarifying_questions(query_text, category)
            if needs_clarification else []
        )

        # A low classifier score is not a reason to skip retrieval when the
        # category still maps to a local corpus. Return source candidates and
        # keep the uncertainty/missing facts visible instead of replacing the
        # result with an advisory that hides all retrieved context.
        if not has_corpus:
            if missing_corpus_reason:
                answer = f"### Legal Corpus Notice\n{missing_corpus_reason}\n\nLawLens does not currently have sufficient statutory evidence to answer this issue reliably. Please consult a qualified legal practitioner."
            else:
                answer = (
                    "### Insufficient Information Advisory\n"
                    "LawLens cannot reliably identify the specific applicable legal provision from the current query facts.\n\n"
                    "To help narrow this down accurately, please clarify:\n" +
                    "\n".join([f"{i+1}. {q}" for i, q in enumerate(clarifying_questions)])
                )

            return QueryResponse(
                category=category,
                confidence=confidence,
                confidence_level=confidence_level,
                domain_name=domain_name,
                has_corpus=has_corpus,
                missing_corpus_reason=missing_corpus_reason,
                needs_clarification=True,
                clarifying_questions=clarifying_questions,
                known_facts=known_facts,
                missing_facts=missing_facts,
                answer=answer,
                citations=[],
                precedent_cases=[],
                judgment_index_status=getattr(retriever, "judgment_index_status", "not_started"),
                next_steps=guidance[0] if req.include_next_steps else [],
                evidence_checklist=guidance[1] if req.include_evidence_checklist else [],
                disclaimer=DEFAULT_DISCLAIMER
            )

        # Step 4: Hybrid Evidence Retrieval
        normalized_q = detail.get("normalized_query", "")
        search_query = f"{query_text} {normalized_q}".strip() if normalized_q else query_text
        retrieved_chunks = retriever.retrieve(
            search_query,
            category=category,
            top_k=5,
            classification_confidence=confidence,
        )
        logger.info(f"Retrieved {len(retrieved_chunks)} evidence chunks.")

        if not retrieved_chunks:
            return QueryResponse(
                category=category,
                confidence=confidence,
                confidence_level=confidence_level,
                domain_name=domain_name,
                has_corpus=has_corpus,
                missing_corpus_reason="No sufficiently relevant legal evidence was retrieved for this query.",
                needs_clarification=True,
                clarifying_questions=generate_clarifying_questions(query_text, category),
                known_facts=known_facts,
                missing_facts=missing_facts,
                answer="No sufficiently relevant statutory evidence was retrieved for this issue. LawLens will not force an ungrounded legal section.",
                citations=[],
                precedent_cases=[],
                judgment_index_status=getattr(retriever, "judgment_index_status", "not_started"),
                next_steps=guidance[0] if req.include_next_steps else [],
                evidence_checklist=guidance[1] if req.include_evidence_checklist else [],
                disclaimer=DEFAULT_DISCLAIMER
            )

        # If the supervised taxonomy has no label for this query, derive a
        # display topic from the best local statutory match. This does not
        # change the classifier probability; it makes the corpus hit visible
        # instead of returning an "Unknown" answer or claiming model certainty.
        if category == "unknown_insufficient_info" or confidence < 0.60:
            top_statute = next((
                chunk for chunk in retrieved_chunks
                if chunk.get("source_type") != "sc_judgment"
                and chunk.get("metadata", {}).get("section_title")
            ), None)
            if top_statute:
                topic = str(top_statute["metadata"]["section_title"])
                topic_slug = re.sub(r"[^a-z0-9]+", "_", topic.casefold()).strip("_")
                if topic_slug:
                    category = f"corpus_topic_{topic_slug}"

        # Step 5: Fast deterministic formatting from classifier and corpus results.
        # Gemini is intentionally not on this interactive path; legal content is
        # already selected by classification and retrieval.
        raw_answer = format_grounded_answer(
            query_text, category, retrieved_chunks
        )

        # Step 6: Citation Verification against retrieved evidence
        verified_answer, citations = citation_verifier.verify(raw_answer, retrieved_chunks)

        # Step 7: Format Supreme Court Precedents with Structured Judicial Breakdown
        precedent_cases = []
        for chunk in retrieved_chunks:
            if chunk.get("source_type") == "sc_judgment":
                meta = chunk.get("metadata", {})
                raw_case_name = meta.get("case_name", "Unverified judgment record")
                case_name = citation_verifier.clean_case_name(raw_case_name) or raw_case_name
                why_ret = chunk.get("why_retrieved", "Retrieved as a textually similar candidate; relevance requires review.")
                source_identity = {
                    "identity_status": "source_identity_unchecked",
                    "decision_date": None,
                    "court": None,
                    "case_number": None,
                    "citation": None,
                }
                source_label = meta.get("source")
                # Keep the primary legal answer fast. A case is summarized only
                # after the user opens that individual candidate's details.
                summary = {}
                snippet = str(chunk.get("text") or "")[:1000].strip()
                case_year = source_identity.get("decision_date") if source_identity["identity_status"] == "local_document_title_matches_index" else None
                supported_disposition = summary.get("final_order_status") == "source_excerpt_matched_local_text"

                precedent_cases.append(PrecedentCase(
                    case_name=case_name,
                    case_id=chunk.get("id"),
                    date=str(case_year) if case_year else None,
                    court=(source_identity.get("court") if source_identity["identity_status"] == "local_document_title_matches_index" else "Court identity conflict" if source_identity["identity_status"] == "local_document_title_conflicts_with_index" else "Court not independently verified") or "Court not independently verified",
                    why_retrieved=why_ret,
                    text_snippet=snippet,
                    matter_summary=summary.get("facts") or None,
                    judgment_held=summary.get("holding") or None,
                    judicial_holdings=summary.get("judicial_holdings") or [],
                    holding_evidence=summary.get("holding_evidence") or None,
                    holding_locator=summary.get("holding_locator") or None,
                    key_evidence=summary.get("key_evidence") or None,
                    key_takeaway=summary.get("precedent_rule") or None,
                    precedent_rule=summary.get("precedent_rule") or None,
                    precedent_rule_evidence=summary.get("precedent_rule_evidence") or None,
                    legal_issues=summary.get("legal_issues") or None,
                    arguments=summary.get("arguments") or None,
                    reasoning=summary.get("reasoning") or None,
                    final_order=summary.get("final_order") or None,
                    final_disposition={
                        "outcome": summary.get("final_order_outcome") if supported_disposition else None,
                        "explanation": summary.get("final_order_explanation") if supported_disposition else None,
                        "operative_excerpt": summary.get("final_order_evidence") if supported_disposition else None,
                        "locator": summary.get("final_order_locator") if supported_disposition else None,
                        "verification_status": "source_excerpt_matched_local_text" if supported_disposition else "unable_to_verify",
                        "limitation": summary.get("final_order_limitation") or "No matching operative-order excerpt was verified in the concluding source text." if not supported_disposition else summary.get("final_order_limitation"),
                    },
                    quotation=summary.get("quotation") or None,
                    quote_locator=summary.get("quote_locator") or None,
                    judgment_text=None,
                    text_completeness="indexed_candidate_text_only_summary_on_demand",
                    source_label=source_label,
                    source_url=meta.get("source_url") or None,
                    citation=source_identity.get("citation"),
                    case_number=source_identity.get("case_number"),
                    case_identity_status=source_identity["identity_status"],
                    verification_status="source_verification_required"
                ))

        # Merge citations safely without mutating original list
        retrieved_citations = retriever.format_citations(retrieved_chunks)
        all_citations = list(retrieved_citations)
        for c in citations:
            already_exists = any(
                (rc.section_number and rc.section_number == c.section_number) or
                (rc.case_name and rc.case_name == c.case_name)
                for rc in all_citations
            )
            if not already_exists:
                all_citations.append(c)

        # Step 8: Actionable Next Steps & Evidence Checklist
        cat_defaults = guidance

        return QueryResponse(
            category=category,
            confidence=confidence,
            confidence_level=confidence_level,
            domain_name=domain_name,
            has_corpus=has_corpus,
            missing_corpus_reason=None,
            needs_clarification=needs_clarification,
            clarifying_questions=clarifying_questions,
            known_facts=known_facts,
            missing_facts=missing_facts,
            answer=verified_answer,
            citations=all_citations,
            precedent_cases=precedent_cases,
            judgment_index_status=getattr(retriever, "judgment_index_status", "not_started"),
            next_steps=cat_defaults[0] if req.include_next_steps else [],
            evidence_checklist=cat_defaults[1] if req.include_evidence_checklist else [],
            disclaimer=DEFAULT_DISCLAIMER
        )

    except Exception as e:
        logger.error(f"Error processing legal query: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to process query: {str(e)}")

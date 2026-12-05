"""
API Route: routes_documents.py

Implements Mode 2 — Legal Document Intelligence endpoints:
- POST /api/documents/upload
- GET /api/documents/{id}/clauses
- GET /api/documents/{id}/risk
- POST /api/documents/{id}/simulate
- POST /api/evidence-checklist
"""

import io
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from app.schemas.documents import (
    DocumentUploadResponse, DocumentRiskResponse, ClauseInfo,
    SimulationRequest, SimulationResponse, EvidenceChecklistRequest,
    EvidenceChecklistResponse, StandaloneSimulationRequest
)
from app.schemas.common import DEFAULT_DISCLAIMER
from app.documents.pipeline import DocumentPipeline, NoLegalContentException
from app.risk.counterfactual import CounterfactualSimulator
from app.reports.pdf_generator import generate_risk_report

logger = logging.getLogger(__name__)

router = APIRouter()

doc_pipeline = DocumentPipeline()
simulator = CounterfactualSimulator()

@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    # Validate file extension
    valid_exts = {".pdf", ".docx", ".doc", ".txt", ".png", ".jpg", ".jpeg", ".tiff"}
    ext = ("." + file.filename.rsplit(".", 1)[-1].lower()) if "." in file.filename else ""
    if ext not in valid_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. LawLens supports PDF, DOCX, DOC, and TXT files."
        )

    try:
        contents = await file.read()
        # Enforce 15MB file size limit
        if len(contents) > 15 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Uploaded file exceeds the maximum 15MB size limit.")

        doc_id, risk_resp, page_count, doc_type = doc_pipeline.process_file(contents, file.filename)

        return DocumentUploadResponse(
            document_id=doc_id,
            filename=file.filename,
            document_type=doc_type,
            legal_document=risk_resp.legal_document,
            confidence=risk_resp.confidence,
            explanation=risk_resp.explanation,
            page_count=page_count,
            status="analyzed",
            disclaimer=DEFAULT_DISCLAIMER
        )
    except NoLegalContentException as e:
        logger.warning(f"Upload rejected for {file.filename}: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing uploaded document: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

@router.get("/documents/{document_id}/clauses", response_model=list[ClauseInfo])
async def get_document_clauses(document_id: str):
    try:
        risk_resp = doc_pipeline.get_document_risk(document_id)
        return risk_resp.clauses
    except KeyError:
        raise HTTPException(status_code=404, detail="Document session expired or not found. Please upload the document again.")

@router.get("/documents/{document_id}/risk", response_model=DocumentRiskResponse)
async def get_document_risk(document_id: str):
    try:
        return doc_pipeline.get_document_risk(document_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Document session expired or not found. Please upload the document again.")

@router.post("/documents/{document_id}/simulate", response_model=SimulationResponse)
async def simulate_clause_change(document_id: str, req: SimulationRequest):
    if not req.modified_text or len(req.modified_text.strip()) < 3:
        raise HTTPException(status_code=400, detail="Modified text cannot be empty.")

    try:
        risk_resp = doc_pipeline.get_document_risk(document_id)
        target_clause = next((c for c in risk_resp.clauses if c.clause_id == req.clause_id), None)
        orig_text = target_clause.text if target_clause else req.modified_text
    except KeyError:
        orig_text = req.modified_text

    return simulator.simulate_clause_change(
        clause_id=req.clause_id,
        original_text=orig_text,
        modified_text=req.modified_text.strip()
    )

@router.post("/evidence-checklist", response_model=EvidenceChecklistResponse)
async def get_evidence_checklist(req: EvidenceChecklistRequest):
    category = req.category or "general_legal_issue"
    
    checklist_map = {
        "road_accident_negligence": [
            "Driving License (DL), Vehicle Registration Certificate (RC), and active Motor Insurance policy.",
            "Photos/videos of accident location, vehicle damage, road conditions, and skid marks.",
            "Contact information of eyewitnesses or nearby CCTV camera location details.",
            "Medical emergency report, police FIR copy, and insurance claim reference number."
        ],
        "traffic_offence_driving": [
            "Original or Digilocker copy of Driving License (DL) and vehicle Registration Certificate (RC).",
            "Active Motor Vehicle Insurance policy document and Pollution Under Control (PUC) certificate.",
            "Official e-Challan receipt copy or court summons document.",
            "Breathalyzer test receipt or medical report copy if tested by police."
        ],
        "theft_servant_employee": [
            "Proof of ownership, purchase receipt, invoice, or hallmark certificate of stolen gold chain/jewelry.",
            "Identity documents of the driver/servant (Aadhaar card copy, driving license, address proof, or employment agreement).",
            "CCTV camera footage, entry logs, or message exchanges with the driver.",
            "Copy of FIR acknowledgment receipt and list of stolen items with estimated valuation."
        ],
        "self_defence_private_defence": [
            "Medico-Legal Case (MLC) medical injury report detailing your defensive wounds.",
            "Photos/videos of crime scene, attacker's weapons, or physical injuries on your body.",
            "CCTV camera footage or eyewitness contact details proving who initiated the assault.",
            "Copy of FIR / police report and emergency call records (112 dial logs)."
        ]
    }

    general_steps = [
        "Document exact timelines and chronological sequence of events.",
        "Preserve all original evidence without altering digital files.",
        "Consult a qualified legal practitioner to evaluate legal remedies."
    ]

    return EvidenceChecklistResponse(
        category=category,
        checklist=checklist_map.get(category, [
            "Relevant agreements, contracts, or notices.",
            "Bank statements, payment receipts, or invoice records.",
            "Digital evidence: emails, chat logs, SMS, or call records."
        ]),
        general_steps=general_steps,
        disclaimer=DEFAULT_DISCLAIMER
    )


@router.get("/documents/{document_id}/report")
async def download_risk_report(document_id: str):
    """Download Annotated Contract (PDF) preserving original layout with red/orange underlines and 3 appendix sections."""
    try:
        risk_resp = doc_pipeline.get_document_risk(document_id)
        doc_entry = doc_pipeline.doc_cache.get(document_id, {})
        original_filename = doc_entry.get("filename", "document.docx")
        file_bytes = doc_entry.get("file_bytes")

        if not file_bytes:
            raise HTTPException(status_code=400, detail="Original document content unavailable for annotation.")

        risk_data = risk_resp.model_dump()
        from app.reports.annotated_contract_exporter import export_annotated_contract
        pdf_bytes = export_annotated_contract(file_bytes, original_filename, risk_data)

        safe_name = original_filename.rsplit(".", 1)[0].replace(" ", "_")
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}_annotated.pdf"'
            }
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Document session expired or not found. Please upload the document again.")
    except Exception as e:
        logger.error(f"Error generating annotated contract PDF: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to generate annotated PDF: {str(e)}")


@router.post("/simulate", response_model=SimulationResponse)
async def standalone_simulate(req: StandaloneSimulationRequest):
    """Standalone clause simulation without a document context."""
    if not req.modified_text or len(req.modified_text.strip()) < 3:
        raise HTTPException(status_code=400, detail="Modified text cannot be empty.")
    if not req.original_text or len(req.original_text.strip()) < 3:
        raise HTTPException(status_code=400, detail="Original text cannot be empty.")

    return simulator.simulate_clause_change(
        clause_id=req.clause_id or "clause_sim",
        original_text=req.original_text.strip(),
        modified_text=req.modified_text.strip()
    )

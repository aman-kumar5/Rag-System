"""
Document Pipeline Module

Orchestrates document extraction, Legal Document Gate verification,
clause segmentation, clause classification, and risk rubric evaluation.

Enforces Legal Document Gate:
If a document is NOT a legal document (e.g. University Fee Receipt, Marksheet, ID Card, Recipe, Code),
it halts legal risk scoring and returns a clear advisory explaining why legal risk analysis is not applicable.
"""

import uuid
import logging
from app.documents.extract import DocumentExtractor
from app.documents.segment import ClauseSegmenter
from app.ml.clause_classifier import ClauseClassifier
from app.ml.document_type_classifier import DocumentTypeClassifier
from app.risk.rubric import RiskRubric
from app.schemas.documents import DocumentRiskResponse, ClauseInfo, RiskDimensions
from app.schemas.common import DEFAULT_DISCLAIMER

logger = logging.getLogger(__name__)

class NoLegalContentException(Exception):
    """Raised when uploaded file contains insufficient extractable text or non-legal content."""
    pass

class DocumentPipeline:
    def __init__(self):
        self.extractor = DocumentExtractor()
        self.segmenter = ClauseSegmenter()
        self.clause_classifier = ClauseClassifier()
        self.doc_type_classifier = DocumentTypeClassifier()
        self.rubric = RiskRubric()
        self.doc_cache = {}

    def process_file(self, file_bytes: bytes, filename: str) -> tuple[str, DocumentRiskResponse, int, str]:
        """
        Processes document file end-to-end with Legal Document Gate checks.
        Returns (document_id, DocumentRiskResponse, page_count, document_type).
        """
        # 1. OCR & Text Extraction with Deduplication and Coverage tracking
        text, page_count, coverage = self.extractor.extract_from_bytes(file_bytes, filename)
        clean_text = text.strip() if text else ""
        
        if len(clean_text) < 30:
            logger.warning(f"File '{filename}' rejected: Insufficient text ({len(clean_text)} chars).")
            raise NoLegalContentException("Unable to analyze this document — no text content detected.")

        # 2. LEGAL DOCUMENT GATE
        gate_res = self.doc_type_classifier.classify_document(clean_text)
        doc_type = gate_res["document_type"]
        is_legal = gate_res["legal_document"]
        confidence = gate_res["confidence"]
        explanation = gate_res["explanation"]

        doc_id = str(uuid.uuid4())

        # NON-LEGAL DOCUMENT GATE HALT:
        if not is_legal:
            logger.info(f"Legal Document Gate HALTED for '{filename}' ({doc_type}): {explanation}")
            non_legal_response = DocumentRiskResponse(
                document_id=doc_id,
                document_type=doc_type,
                legal_document=False,
                confidence=confidence,
                explanation=explanation,
                unknown_legal_status=False,
                overall_score=0,
                risk_band="NOT_APPLICABLE",
                dimensions=RiskDimensions(),
                clauses=[],
                red_flags=[],
                total_extracted_clauses=0,
                total_analyzed_clauses=0,
                risk_bearing_clauses_count=0,
                red_flags_count=0,
                low_risk_count=0,
                moderate_risk_count=0,
                elevated_risk_count=0,
                high_risk_count=0,
                critical_risk_count=0,
                coverage_details=coverage,
                disclaimer=DEFAULT_DISCLAIMER
            )
            self.doc_cache[doc_id] = {
                "filename": filename,
                "document_type": doc_type,
                "page_count": page_count,
                "raw_text": clean_text,
                "clauses": [],
                "coverage": coverage,
                "risk_response": non_legal_response
            }
            return doc_id, non_legal_response, page_count, doc_type

        # 3. Clause Segmentation (Legal Contracts Only)
        raw_clauses = self.segmenter.segment(clean_text)
        if not raw_clauses:
            raise NoLegalContentException("Unable to analyze this document — no distinct legal clauses detected.")

        # 4. Clause Classification & Rubric Evaluation
        clause_infos = []
        for raw in raw_clauses:
            clause_text = raw["text"]
            pos = raw["position"]
            p_num = raw.get("page_number", 1)
            l_num = raw.get("line_number", 1)
            clause_type, conf = self.clause_classifier.predict(clause_text)
            clause_info = self.rubric.evaluate_clause(
                clause_text=clause_text,
                clause_type=clause_type,
                position=pos,
                page_number=p_num,
                line_number=l_num,
                section_number=raw.get("section_number"),
                display_title=raw.get("display_title")
            )
            clause_infos.append(clause_info)

        # 5. Overall Document Risk Evaluation, Canonical Counts & Red Flag Cards
        overall_score, overall_band, dimensions, red_flags, counts, scoring_explanation = self.rubric.evaluate_document(clause_infos, document_type=doc_type)

        response = DocumentRiskResponse(
            document_id=doc_id,
            document_type=doc_type,
            legal_document=True,
            confidence=confidence,
            explanation=explanation,
            unknown_legal_status=False,
            overall_score=overall_score,
            risk_band=overall_band,
            dimensions=dimensions,
            clauses=clause_infos,
            red_flags=red_flags,
            total_extracted_clauses=counts["total_extracted_clauses"],
            total_analyzed_clauses=counts["total_analyzed_clauses"],
            risk_bearing_clauses_count=counts["risk_bearing_clauses_count"],
            red_flags_count=counts["red_flags_count"],
            low_risk_count=counts["low_risk_count"],
            moderate_risk_count=counts["moderate_risk_count"],
            elevated_risk_count=counts["elevated_risk_count"],
            high_risk_count=counts["high_risk_count"],
            critical_risk_count=counts["critical_risk_count"],
            coverage_details=coverage,
            scoring_explanation=scoring_explanation,
            disclaimer=DEFAULT_DISCLAIMER
        )

        self.doc_cache[doc_id] = {
            "filename": filename,
            "document_type": doc_type,
            "page_count": page_count,
            "raw_text": clean_text,
            "clauses": clause_infos,
            "coverage": coverage,
            "file_bytes": file_bytes,
            "risk_response": response
        }

        logger.info(f"DocumentPipeline processed '{filename}' ({doc_type}, {page_count} pages, {len(clause_infos)} clauses, Risk: {overall_score}/100 {overall_band}).")
        return doc_id, response, page_count, doc_type

    def get_document_risk(self, doc_id: str) -> DocumentRiskResponse:
        doc = self.doc_cache.get(doc_id)
        if not doc:
            raise KeyError(f"Document with ID {doc_id} not found in active session.")
        return doc["risk_response"]

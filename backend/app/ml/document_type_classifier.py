"""
Document Type Classifier & Legal Document Gate Module

Classifies documents into specific legal or non-legal categories:
Legal Classes:
- LEGAL_CONTRACT, LEGAL_NOTICE, AFFIDAVIT, COURT_DOCUMENT, AGREEMENT, EMPLOYMENT_CONTRACT,
  RENTAL_AGREEMENT, NDA, SERVICE_AGREEMENT, VENDOR_CONTRACT, SALE_AGREEMENT, LOAN_AGREEMENT,
  INSURANCE_DOCUMENT, POWER_OF_ATTORNEY, LEGAL_SERVICES_CONTRACT, OTHER_LEGAL_DOCUMENT

Non-Legal Classes:
- FEE_RECEIPT, RECEIPT, INVOICE, MARKSHEET, ID_CARD, BANK_STATEMENT, ADVERTISEMENT,
  LETTER, CERTIFICATE, ACADEMIC_ASSIGNMENT, PERSONAL_NOTE, OTHER_NON_LEGAL, UNKNOWN

Enforces the Legal Document Gate to prevent non-legal receipts or academic papers
from being processed into legal clauses or assigned arbitrary legal risk scores.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Strong non-legal document patterns mapped to specific Non-Legal Classes
NON_LEGAL_CLASSES = [
    (r"\bfee receipt\b|\buniversity fee\b|\bcollege fee\b|\bfees receipt\b", "University Fee Receipt", False),
    (r"\breceipt no\.?\b|\bpayment receipt\b|\btransaction receipt\b|\btax invoice\b", "Receipt / Invoice", False),
    (r"\bmark ?sheet\b|\bgrade card\b|\btranscript of records\b|\bcgpa\b", "Academic Marksheet / Transcript", False),
    (r"\badhaar\b|\bidentity card\b|\bpassport no\b|\bdriving licence\b", "Identity Document / ID Card", False),
    (r"\bbank statement\b|\baccount statement\b|\bpassbook\b|\baccount balance\b", "Bank Account Statement", False),
    (r"\blab assignment\b|\bassignment no\.?\b|\bproblem statement\b|\bviva questions\b|\bprn no\.?\b", "Academic / Technical Assignment", False),
    (r"\brecipe\b|\bingredients:\b|\bteaspoon\b|\btablespoon\b", "Culinary Recipe", False),
    (r"\bdef \w+\(.*\):|\bpublic static void main\b|\bimport react\b", "Software Source Code", False)
]

# Strong legal document patterns mapped to specific Legal Classes
LEGAL_CLASSES = [
    (r"\bcontract for legal services\b|\blaw firm\b", "Contract for Legal Services", True),
    (r"\bnon-disclosure agreement\b|\bnda\b|\bconfidentiality agreement\b", "Non-Disclosure Agreement (NDA)", True),
    (r"\bemployment contract\b|\bemployment agreement\b|\bjob offer letter\b", "Employment Contract / Agreement", True),
    (r"\bresidential rental agreement\b|\brental agreement\b|\blease agreement\b|\btenancy agreement\b|\brent agreement\b", "Residential Rental / Tenancy Agreement", True),
    (r"\bvendor agreement\b|\bservice level agreement\b|\bsla\b|\bservice contract\b|\bservice agreement\b", "Vendor / Service Agreement", True),
    (r"\bmemorandum of understanding\b|\bmou\b", "Memorandum of Understanding (MOU)", True),
    (r"\bpower of attorney\b|\bpoa\b", "Power of Attorney", True),
    (r"\bindemnity bond\b|\bdeed of indemnity\b", "Indemnity Bond / Deed", True),
    (r"\baffidavit\b|\bsworn statement\b", "Affidavit / Sworn Statement", True),
    (r"\blegal notice\b|\badvocate notice\b", "Legal Notice", True),
    (r"\bpartnership deed\b|\bllp agreement\b", "Partnership Deed / LLP Agreement", True),
    (r"\bterms of service\b|\bterms of use\b|\bprivacy policy\b", "Terms of Service / Legal Policy", True)
]

LEGAL_CLAUSE_TERMS = [
    r"\bwhereas\b", r"\bnow therefore\b", r"\bhereinafter\b", r"\bin witness whereof\b",
    r"\bgoverning law\b", r"\bjurisdiction\b", r"\bindemnify\b", r"\bhold harmless\b",
    r"\bliability\b", r"\btermination\b", r"\bnotice period\b", r"\bnotice\b",
    r"\bseverability\b", r"\bentire agreement\b", r"\bforce majeure\b",
    r"\barbitration\b", r"\bconfidential\b", r"\bdispute\b", r"\bbreach\b",
    r"\brepresentations\b", r"\bwarranties\b", r"\bcovenants\b", r"\blandlord\b",
    r"\btenant\b", r"\bemployer\b", r"\bemployee\b", r"\bclient\b", r"\bcontractor\b",
    r"\bparty\b", r"\bparties\b", r"\bstatutory\b", r"\bbns 2023\b", r"\bsection\b"
]

class DocumentTypeClassifier:
    def __init__(self):
        pass

    def classify_document(self, text: str) -> dict:
        """
        Classifies document text and returns structured Legal Document Gate evaluation:
        {
            "document_type": str,
            "legal_document": bool,
            "confidence": float,
            "explanation": str
        }
        """
        if not text or len(text.strip()) < 30:
            return {
                "document_type": "Empty Text",
                "legal_document": False,
                "confidence": 1.0,
                "explanation": "Document contains fewer than 30 characters of text."
            }

        text_lower = text.lower()

        # 1. Check for specific non-legal document patterns (e.g. Fee Receipt, Marksheet, ID card, Recipe)
        for pattern, label, is_legal in NON_LEGAL_CLASSES:
            if re.search(pattern, text_lower):
                # Count legal terms to avoid false positives (e.g. if a contract mentions "tax invoice")
                legal_hits = sum(1 for pat in LEGAL_CLAUSE_TERMS if re.search(pat, text_lower))
                if legal_hits < 3:
                    explanation = (
                        f"Detected as '{label}'. This appears to be a non-legal document / transactional receipt "
                        "rather than a legal contract or legal instrument."
                    )
                    logger.info(f"Legal Document Gate STOP: {explanation}")
                    return {
                        "document_type": label,
                        "legal_document": False,
                        "confidence": 0.96,
                        "explanation": explanation
                    }

        # 2. Check for specific legal document categories
        for pattern, label, is_legal in LEGAL_CLASSES:
            if re.search(pattern, text_lower):
                return {
                    "document_type": label,
                    "legal_document": True,
                    "confidence": 0.94,
                    "explanation": f"Verified as a legal document ({label})."
                }

        # 3. Fallback legal term scoring
        legal_term_hits = sum(1 for pat in LEGAL_CLAUSE_TERMS if re.search(pat, text_lower))
        
        if legal_term_hits >= 2:
            return {
                "document_type": "General Legal Contract / Document",
                "legal_document": True,
                "confidence": min(0.95, round(0.70 + (legal_term_hits * 0.05), 2)),
                "explanation": f"Verified as a legal document containing {legal_term_hits} contractual clauses."
            }
        else:
            explanation = (
                "This document does not appear to be a legal contract or legal document suitable for LawLens Risk Analysis. "
                "No contractual preambles, legal terms (e.g., indemnification, termination, governing law), or statutory references were detected."
            )
            return {
                "document_type": "Other Non-Legal Document",
                "legal_document": False,
                "confidence": 0.88,
                "explanation": explanation
            }

    def is_legal_document(self, text: str) -> tuple[bool, str, float, str]:
        """Legacy tuple interface for backwards compatibility."""
        res = self.classify_document(text)
        return res["legal_document"], res["document_type"], res["confidence"], res["explanation"]

    def predict(self, text: str) -> tuple[str, float]:
        """Legacy predict interface."""
        res = self.classify_document(text)
        return res["document_type"], res["confidence"]

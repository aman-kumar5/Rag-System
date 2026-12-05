"""
Clause Classifier Module

Classifies contract clauses into standard functional types:
- payment
- termination
- liability
- confidentiality
- indemnity
- dispute_resolution
- general
"""

import re
import logging

logger = logging.getLogger(__name__)

CLAUSE_TYPE_PATTERNS = {
    "payment": [
        r"\bpayment\b", r"\binvoice\b", r"\bfee\b", r"\bcost\b", r"\breimbursement\b",
        r"\bprice\b", r"\bcharges\b", r"\bconsideration\b", r"\bdue date\b", r"\binterest rate\b"
    ],
    "termination": [
        r"\bterminate\b", r"\btermination\b", r"\bcancel\b", r"\bnotice period\b",
        r"\bexpiry\b", r"\bexpiration\b", r"\bbreach\b", r"\bsuspension\b", r"\bvacate\b"
    ],
    "liability": [
        r"\bliability\b", r"\bliable\b", r"\blimitation of liability\b", r"\bdamages\b",
        r"\bconsequential\b", r"\bcap on liability\b", r"\bmax amount\b", r"\bpunitive\b"
    ],
    "confidentiality": [
        r"\bconfidential\b", r"\bconfidentiality\b", r"\btrade secret\b", r"\bproprietary\b",
        r"\bnon-disclosure\b", r"\bnda\b", r"\bdisclose\b"
    ],
    "indemnity": [
        r"\bindemnify\b", r"\bindemnity\b", r"\bhold harmless\b", r"\bdefend\b",
        r"\bclaims\b", r"\blosses\b"
    ],
    "dispute_resolution": [
        r"\barbitration\b", r"\bjurisdiction\b", r"\bgoverning law\b", r"\bdispute\b",
        r"\bcourt\b", r"\bmediation\b", r"\btribunal\b"
    ]
}

class ClauseClassifier:
    def __init__(self):
        pass

    def predict(self, clause_text: str) -> tuple[str, float]:
        """
        Predicts clause type and confidence score.
        Returns (clause_type, confidence).
        """
        text_lower = clause_text.lower()
        scores = {}

        for c_type, patterns in CLAUSE_TYPE_PATTERNS.items():
            matches = 0
            for pat in patterns:
                if re.search(pat, text_lower):
                    matches += 1
            if matches > 0:
                scores[c_type] = matches

        if not scores:
            return "general", 0.60

        best_type = max(scores, key=scores.get)
        match_count = scores[best_type]
        confidence = min(0.95, round(0.65 + (match_count * 0.10), 2))

        return best_type, confidence

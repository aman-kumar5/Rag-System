"""
Legal Domain Router Module

Routes legal queries to appropriate statutory corpora (BNS 2023, BSA 2023, BNSS 2023, SC Judgments)
and detects when the query requires a statutory corpus not currently available in LawLens.
"""

import logging

logger = logging.getLogger(__name__)

DOMAIN_CORPUS_MAP = {
    "kidnapping_abduction": {
        "domain_name": "CRIMINAL",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023",
    },
    "self_defence_private_defence": {
        "domain_name": "CRIMINAL",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023"
    },
    "theft_robbery_property": {
        "domain_name": "CRIMINAL",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023"
    },
    "theft_servant_employee": {
        "domain_name": "CRIMINAL",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023"
    },
    "road_accident_negligence": {
        "domain_name": "CRIMINAL_TRAFFIC",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023 (Section 106 & 281)"
    },
    "cyber_financial_fraud": {
        "domain_name": "CRIMINAL_CYBER",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023 (Section 316 & 318)"
    },
    "violent_criminal_assault": {
        "domain_name": "CRIMINAL",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023"
    },
    "domestic_women_rights": {
        "domain_name": "CRIMINAL_FAMILY",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023 (Section 85 & 86)"
    },
    "traffic_offence_driving": {
        "domain_name": "TRAFFIC_REGULATION",
        "has_corpus": True,
        "collections": ["bns_sections", "sc_judgments"],
        "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023 (Section 281 & Section 106)"
    },
    "contract_civil_dispute": {
        "domain_name": "CONTRACT_CIVIL",
        "has_corpus": True,
        "collections": ["law.csv", "sc_judgments"],
        "primary_act": "Local Indian law corpus"
    },
    "unknown_insufficient_info": {
        "domain_name": "UNKNOWN",
        # Unknown classifier labels still get a corpus search. The local CSV
        # spans BNS, BSA, and BNSS, so a closed category map must not hide a
        # directly matching provision for a new or underrepresented topic.
        "has_corpus": True,
        "collections": ["law.csv", "sc_judgments"],
        "primary_act": "Local Indian law corpus"
    }
}

class LegalDomainRouter:
    def __init__(self):
        pass

    def route_query(self, category: str, confidence: float) -> dict:
        """
        Routes query to appropriate corpora and checks corpus availability.
        """
        info = DOMAIN_CORPUS_MAP.get(category, {
            "domain_name": "GENERAL",
            "has_corpus": True,
            "collections": ["bns_sections", "sc_judgments"],
            "primary_act": "Bharatiya Nyaya Sanhita (BNS) 2023"
        })

        if not info["has_corpus"]:
            missing_name = info.get("missing_corpus_name", "Required Statutory Act")
            return {
                "domain_name": info["domain_name"],
                "has_corpus": False,
                "missing_reason": f"LawLens does not currently have sufficient retrieved statutory evidence for {missing_name}.",
                "collections": info.get("collections", []),
                "primary_act": info.get("primary_act", "None")
            }

        return {
            "domain_name": info["domain_name"],
            "has_corpus": True,
            "missing_reason": None,
            "collections": info["collections"],
            "primary_act": info["primary_act"]
        }

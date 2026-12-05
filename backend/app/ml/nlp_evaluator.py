"""
Deterministic NLP Legal Intent Evaluator Module

Performs deterministic semantic scoring to provide a secondary classifier signal. Gemini is not
used for legal-query classification. The engine analyzes:
1. Actus Reus (the physical act: homicide, impact, unlawful taking, breach, deceit)
2. Harm Severity (fatal, grievous bodily harm, property deprivation, purely monetary, regulatory)
3. Relation / Setting (master-servant, domestic/matrimonial, stranger, commercial/contract)
4. Mens Rea / Context (grave provocation, self defence, negligence/rashness, fraudulent inducement)
"""

import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Valid legal categories recognized by LawLens
VALID_CATEGORIES = [
    "violent_criminal_assault",
    "self_defence_private_defence",
    "theft_robbery_property",
    "theft_servant_employee",
    "road_accident_negligence",
    "traffic_offence_driving",
    "cyber_financial_fraud",
    "domestic_women_rights",
    "contract_civil_dispute"
]


class LegalIntentEvaluator:
    def __init__(self):
        pass

    def evaluate(self, raw_query: str) -> Dict[str, Any]:
        """
        Evaluates the user's natural language prompt.
        Returns:
        {
            "category": str,
            "confidence": float,
            "normalized_query": str,
            "core_issue": str,
            "known_facts": list[str],
            "missing_facts": list[str],
            "method": "nlp_semantic"
        }
        """
        # Deterministic Multi-Dimensional NLP Semantic Engine
        return self._evaluate_with_nlp(raw_query)

    def _evaluate_with_nlp(self, query: str) -> Dict[str, Any]:
        """
        Generalized Multi-Dimensional Legal Semantic Gravamen Engine:
        Analyzes the inquiry across four legal dimensions:
        1. Actus Reus (physical action/conduct)
        2. Harm Severity (fatal, bodily injury, financial/property deprivation, regulatory)
        3. Parties & Fiduciary Relationship (master-servant, domestic/spousal, commercial, stranger)
        4. Mens Rea / Defenses / Mitigating Context (private defence, sudden provocation, rashness/negligence, deceit)
        """
        q = query.lower().strip()

        # ── 1. SEMANTIC DIMENSION EXTRACTION ──

        # Harm severity: Fatality / loss of life
        is_fatal = bool(re.search(
            r"\b(died|death|killed|dead|on\s+spot|died\s+on\s+spot|fatal|fatality|casualty|loss\s+of\s+life|passed\s+away|succumbed)\b",
            q
        ))

        # Harm severity: Physical bodily hurt (non-fatal)
        has_bodily_injury = bool(re.search(
            r"\b(slap|slapped|punch|punched|beat|beaten|hit|assault|assaulted|grievous\s+hurt|fracture|stabbed|wound|injured|hurt|bleeding|attacked|choked|head\s+injury|iron\s+rod|lathi)\b",
            q
        ))

        # Vehicle / Conveyance presence
        has_vehicle = bool(re.search(
            r"\b(car|truck|bike|vehicle|driving|drive|drove|motorcycle|scooter|pedestrian|road|highway|collision|crash|accident|ran\s+over|speeding|overtaking|traffic)\b",
            q
        ))

        # Flight / Escape from scene
        has_fled = bool(re.search(
            r"\b(flee|fled|flee\s+away|ran\s+away|run\s+away|escaped|escape|hit\s+and\s+run|left\s+the\s+scene|abscond|absconded|ran\s+off)\b",
            q
        ))

        # Intoxication / Alcohol
        has_intoxication = bool(re.search(
            r"\b(drink|drank|drunk|alcohol|liquor|intoxicated|booze|beer|breathalyzer)\b",
            q
        ))

        # Defense: Private defence / Self defence
        has_self_defence = bool(re.search(
            r"\b(self\s+defen[sc]e|private\s+defen[sc]e|defended\s+myself|to\s+save\s+my\s+life|in\s+my\s+defen[sc]e|protect\s+myself|attacked\s+me\s+first)\b",
            q
        ))

        # Context: Sudden provocation / heat of passion / caught in act
        has_provocation = bool(re.search(
            r"\b(anger|rage|provocation|provoked|caught\s+red-handed|caught\s+in\s+the\s+act|affair|cheating|lover|illicit|heat\s+of\s+passion|lost\s+self-control|lost\s+my\s+mind)\b",
            q
        ))

        # Relationship: Employee / Domestic help / Servant / Driver
        has_employee_relation = bool(re.search(
            r"\b(driver|servant|maid|cook|employee|clerk|domestic\s+help|housekeeper|staff|worker)\b",
            q
        ))

        # Relationship: Matrimonial / Domestic / In-laws / Female victim
        has_domestic_relation = bool(re.search(
            r"\b(husband|in-laws|mother-in-law|father-in-law|matrimonial|dowry|wife|daughter-in-law|domestic\s+violence|marital)\b",
            q
        ))

        # Property taking: Theft / Robbery / Snatching / Embezzlement / Trespass
        has_property_taking = bool(re.search(
            r"\b(stole|stolen|theft|robbery|robbed|looted|burglary|snatch|snatched|snatching|pickpocket|pickpocketed|picked.*pocket|pocket.*picked|took\s+away|ran\s+away\s+with|missing\s+gold|missing\s+cash|missing\s+jewelry|missing\s+money|break-in|trespass|trespassing|land\s+encroachment)\b",
            q
        ))

        # Deceit / Electronic / Cyber / Phishing / Banking loss
        has_cyber_fraud = bool(re.search(
            r"\b(phishing|scam|otp|bank\s+fraud|unauthorized\s+debit|cheated\s+money|investment\s+fraud|crypto\s+scam|fake\s+caller|credit\s+card\s+fraud|cyber\s+crime|forged\s+signature|online\s+fraud|fake\s+website|cloned)\b",
            q
        ))

        # Commercial / Contractual / Tenancy breach
        has_contract_dispute = bool(re.search(
            r"\b(contract|agreement|breach|tenant|landlord|eviction|security\s+deposit|unpaid\s+salary|unpaid\s+dues|non-compete|nda|lease|refund\s+refused|vendor|invoice|non-payment)\b",
            q
        ))

        # Regulatory traffic stop / Challan (without physical injury or crash)
        has_traffic_challan = bool(re.search(
            r"\b(challan|fine|traffic\s+police|no\s+helmet|red\s+light|driving\s+license|triple\s+riding|tripling|tinted\s+glass|puc|e-challan)\b",
            q
        ))

        # ── 2. LEGAL GRAVAMEN RESOLUTION (Hierarchy of Legal Offenses) ──

        # PRINCIPLE 1: Vehicular Collision + Fatality -> Road Accident Negligence & Hit-and-Run
        if has_vehicle and is_fatal:
            core = "Fatal Hit-and-Run & Causing Death by Negligence (Section 106(1) & 106(2) BNS 2023)" if has_fled else "Causing Death by Negligent / Rash Driving (Section 106 BNS 2023)"
            if has_intoxication:
                core += " with Drunk Driving (Section 185 MVA)"
            known = ["Motor vehicle collision on roadway resulting in fatality / on-spot death"]
            if has_intoxication:
                known.append("Driver operated vehicle under the influence of alcohol (Drunk Driving)")
            if has_fled:
                known.append("Driver fled the scene without reporting to police (Hit-and-Run under Section 106(2) BNS)")
            return {
                "category": "road_accident_negligence",
                "confidence": 0.98,
                "core_issue": core,
                "normalized_query": "causing death by rash and negligent driving hit and run Section 106 BNS Section 106(2) BNS Section 281 BNS Section 185 Motor Vehicles Act anticipatory bail Alister Pareira Sanjeev Nanda",
                "known_facts": known,
                "missing_facts": [
                    "Whether FIR has been registered under Section 106(2) BNS (punishable with up to 10 years imprisonment)",
                    "Status of Anticipatory Bail petition under Section 482 BNSS 2023 or formal court surrender",
                    "CCTV camera recordings or eyewitness statements identifying the vehicle and driver",
                    "Post-mortem report and police spot inspection panchnama"
                ],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 2: Intentional Homicide / Fatal Act with Defense vs Provocation
        if is_fatal:
            if has_self_defence:
                return {
                    "category": "self_defence_private_defence",
                    "confidence": 0.96,
                    "core_issue": "Right of Private Defence Extending to Causing Death (Section 38-44 BNS 2023)",
                    "normalized_query": "right of private defence causing death in self defence Section 38 BNS Section 40 BNS Section 44 BNS reasonable apprehension of death",
                    "known_facts": ["Defensive action resulting in death of aggressor", "Claim of apprehension of grievous hurt or death"],
                    "missing_facts": ["Weapon carried by aggressor", "Injuries sustained by the defender", "Immediacy and proportionality of threat"],
                    "method": "nlp_semantic"
                }
            elif has_provocation:
                return {
                    "category": "violent_criminal_assault",
                    "confidence": 0.96,
                    "core_issue": "Culpable Homicide under Sudden and Grave Provocation (Section 101/105 BNS)",
                    "normalized_query": "culpable homicide murder under sudden and grave provocation Section 101 BNS Section 103 BNS Section 105 BNS K.M. Nanavati Exception 1 loss of self-control",
                    "known_facts": [
                        "Death of an individual caused in a state of sudden anger",
                        "Incident triggered upon discovering provocative circumstances / intimate situation",
                        "Absence of premeditation / claim of sudden provocation"
                    ],
                    "missing_facts": [
                        "Time interval between discovery and fatal act (cooling-off period)",
                        "Nature of weapon or implement used to inflict fatal injury",
                        "Status of First Information Report (FIR) under Section 103 or Section 105 BNS",
                        "Surrender status and availability of legal representation"
                    ],
                    "method": "nlp_semantic"
                }
            else:
                return {
                    "category": "violent_criminal_assault",
                    "confidence": 0.95,
                    "core_issue": "Offences Affecting Life: Murder & Culpable Homicide (Section 101/103/105 BNS)",
                    "normalized_query": "murder culpable homicide causing death Section 101 BNS Section 103 BNS Section 105 BNS intentional bodily injury",
                    "known_facts": ["Fatality caused / loss of life", "Criminal liability under BNS Chapter VI"],
                    "missing_facts": ["Intent vs knowledge threshold", "Cause of death per autopsy report", "Weapon used"],
                    "method": "nlp_semantic"
                }

        # PRINCIPLE 3: Non-Fatal Self Defence
        if has_self_defence:
            return {
                "category": "self_defence_private_defence",
                "confidence": 0.94,
                "core_issue": "Right of Private Defence of Body and Property (Section 34-44 BNS)",
                "normalized_query": "right of private defence section 38 BNS section 39 BNS section 40 BNS reasonable apprehension proportional force",
                "known_facts": ["Defensive action claimed against physical aggression", "Repelling of assault"],
                "missing_facts": ["Who initiated physical contact", "Weapon used by assailant", "Quantum of force used"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 4: Domestic Cruelty / Matrimonial Abuse on Female
        if has_domestic_relation and (has_bodily_injury or "cruelty" in q or "harass" in q or "torture" in q or "dowry" in q):
            return {
                "category": "domestic_women_rights",
                "confidence": 0.94,
                "core_issue": "Domestic Violence, Matrimonial Cruelty & Dowry Offences (Section 85/86 BNS & PWDVA)",
                "normalized_query": "cruelty by husband matrimonial cruelty Section 85 BNS Section 86 BNS Protection of Women from Domestic Violence Act",
                "known_facts": ["Allegation of physical or emotional abuse within matrimonial home", "Victim is spouse/woman"],
                "missing_facts": ["Medical MLC report of injuries", "Duration of marital relationship", "Prior police or Protection Officer complaints"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 5: Physical Violence / Assault / Grievous Hurt
        if has_bodily_injury:
            return {
                "category": "violent_criminal_assault",
                "confidence": 0.93,
                "core_issue": "Voluntarily Causing Hurt / Grievous Hurt & Assault (Section 115-117 BNS)",
                "normalized_query": "voluntarily causing hurt grievous hurt Section 115 BNS Section 117 BNS assault Section 131 BNS criminal intimidation Section 351 BNS",
                "known_facts": ["Physical altercation or assault reported", "Bodily contact or injury involved"],
                "missing_facts": ["Medico-legal case (MLC) injury report", "Type of weapon or implement used", "Identity of aggressor"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 6: Vehicular Collision (Non-Fatal Rash Driving)
        if has_vehicle and (has_fled or "crash" in q or "accident" in q or "collision" in q or "hit" in q or "ran over" in q):
            return {
                "category": "road_accident_negligence",
                "confidence": 0.92,
                "core_issue": "Rash Driving and Negligence on Public Way (Section 281 & 106 BNS)",
                "normalized_query": "rash driving on public way endangering life Section 281 BNS Section 106 BNS Motor Vehicles Act spot panchnama",
                "known_facts": ["Motor vehicle collision on public roadway", "Allegation of rash or reckless operation"],
                "missing_facts": ["Third-party eyewitness statements", "Vehicle registration and insurance details", "Police spot panchnama"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 7: Employee / Servant Theft vs General Theft
        if has_property_taking:
            if has_employee_relation:
                return {
                    "category": "theft_servant_employee",
                    "confidence": 0.95,
                    "core_issue": "Theft by Clerk or Servant of Property in Possession of Master (Section 306 BNS)",
                    "normalized_query": "theft by clerk or servant in possession of master Section 306 BNS Section 303 BNS recovery of stolen articles",
                    "known_facts": ["Suspect employed as domestic help, driver, or staff", "Property/valuables missing from custody"],
                    "missing_facts": ["Employment contract or verification documents", "Last seen timeline", "Value and description of stolen goods"],
                    "method": "nlp_semantic"
                }
            else:
                return {
                    "category": "theft_robbery_property",
                    "confidence": 0.93,
                    "core_issue": "Offences Against Property: Theft, Robbery & Trespass (Section 303/305/309 BNS)",
                    "normalized_query": "theft movable property dishonest intention Section 303 BNS Section 305 BNS robbery Section 309 BNS criminal trespass",
                    "known_facts": ["Movable property taken dishonestly without consent", "Deprivation of lawful possession"],
                    "missing_facts": ["Proof of ownership (receipts, photos)", "Exact location (public transit, dwelling house)", "Whether force/weapons were used"],
                    "method": "nlp_semantic"
                }

        # PRINCIPLE 8: Cyber / Online Banking Fraud
        if has_cyber_fraud:
            return {
                "category": "cyber_financial_fraud",
                "confidence": 0.94,
                "core_issue": "Cheating, Financial Fraud & Cyber Offences (Section 316/318 BNS & IT Act)",
                "normalized_query": "cheating dishonest inducement Section 318 BNS criminal breach of trust Section 316 BNS Information Technology Act Section 66D cyber fraud",
                "known_facts": ["Unauthorized financial loss or deception reported", "Electronic communication or inducement used"],
                "missing_facts": ["Bank transaction acknowledgement numbers", "Time elapsed since transaction", "Complaint on National Cyber Crime Portal (1930)"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 9: Commercial / Tenancy / Contractual Breach
        if has_contract_dispute:
            return {
                "category": "contract_civil_dispute",
                "confidence": 0.92,
                "core_issue": "Breach of Contract, Commercial & Tenancy Disputes (Indian Contract Act)",
                "normalized_query": "breach of contract damages Indian Contract Act lease agreement eviction notice Section 73 Contract Act specific relief",
                "known_facts": ["Agreement or commercial transaction in dispute", "Financial loss or tenancy non-compliance"],
                "missing_facts": ["Written contract document with dispute resolution clause", "Formal legal notice sent/received", "Exact unpaid sum"],
                "method": "nlp_semantic"
            }

        # PRINCIPLE 10: Regulatory Traffic Violations (Without Accident)
        if has_traffic_challan:
            return {
                "category": "traffic_offence_driving",
                "confidence": 0.93,
                "core_issue": "Traffic Infractions & Driving Regulations (Motor Vehicles Act & Section 281 BNS)",
                "normalized_query": "traffic violation challan Section 281 BNS Motor Vehicles Act Section 185 drunk driving driving without license",
                "known_facts": ["Traffic enforcement stop or violation noticed", "Regulatory penalty / challan issued"],
                "missing_facts": ["Breathalyzer blood alcohol reading (if DUI)", "Specific violation codes on challan", "Court compounding option"],
                "method": "nlp_semantic"
            }

        # Default fallback
        return {
            "category": "unknown_insufficient_info",
            "confidence": 0.30,
            "core_issue": "Legal Inquiry Evaluation",
            "normalized_query": query,
            "known_facts": [f"User query: '{query[:80]}'"],
            "missing_facts": ["Specific statutory provisions and factual details"],
            "method": "nlp_semantic"
        }

# Global singleton instance
intent_evaluator = LegalIntentEvaluator()

"""
Query Classifier & Facts Normalizer Module

Loads trained TF-IDF + Calibrated LinearSVC model to classify legal queries.
Extracts known vs missing facts, prevents over-classification of unstated facts,
and returns calibrated confidence scores and alternatives.
"""

import os
import re
import logging
import joblib
import numpy as np

logger = logging.getLogger(__name__)

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "query_classifier.joblib")

EMPLOYEE_KEYWORDS = [
    r"\bdriver\b", r"\bservant\b", r"\bmaid\b", r"\bemployee\b", r"\bcook\b",
    r"\bclerk\b", r"\bhousekeeper\b", r"\bcaregiver\b", r"\bdomestic help\b", r"\bstaff\b"
]

CATEGORY_FACT_RULES = {
    "kidnapping_abduction": {
        "missing_facts": [
            "when and where the person was last seen",
            "who may have taken or contacted the person",
            "any ransom demand, threat, or communication details",
            "whether police and emergency services have been contacted",
        ]
    },
    "theft_robbery_property": {
        "missing_facts": [
            "who took the property",
            "where the theft occurred",
            "whether the suspect was an employee/servant",
            "approximate value of stolen property",
            "whether force, coercion, or weapons were used"
        ]
    },
    "theft_servant_employee": {
        "missing_facts": [
            "employment or driver agreement details",
            "date and time driver/servant was last seen",
            "identity documents (Aadhaar/DL) of employee",
            "exact items and cash value taken"
        ]
    },
    "self_defence_private_defence": {
        "missing_facts": [
            "who initiated the physical attack",
            "weapon type used by assailant",
            "extent of imminent danger to life/body",
            "nature of defensive action taken"
        ]
    },
    "road_accident_negligence": {
        "missing_facts": [
            "speed of vehicles involved",
            "road and lighting conditions",
            "whether victim was hospitalized or deceased",
            "FIR or police spot inspection status"
        ]
    },
    "traffic_offence_driving": {
        "missing_facts": [
            "type of traffic violation (license, DUI, helmet, tripling)",
            "whether e-challan or court summons was issued",
            "breathalyzer test results if stopped for alcohol"
        ]
    },
    "cyber_financial_fraud": {
        "missing_facts": [
            "bank account / transaction reference number",
            "whether OTP or phishing link was shared",
            "time elapsed since fraudulent debit"
        ]
    },
    "violent_criminal_assault": {
        "missing_facts": [
            "exact sequence of events and who initiated the physical contact",
            "nature of injuries sustained (minor bruises, fractures, head injury)",
            "whether any weapon or object was used during the altercation",
            "relationship between parties (strangers, classmates, neighbours)",
            "whether FIR has been filed and what sections are mentioned"
        ]
    },
    "domestic_women_rights": {
        "missing_facts": [
            "duration and frequency of alleged abuse or harassment",
            "whether any written complaint or DIR has been filed",
            "relationship status (married, separated, live-in)",
            "whether protection order under DV Act has been sought"
        ]
    },
    "contract_civil_dispute": {
        "missing_facts": [
            "nature of the contract (employment, lease, sale, service)",
            "whether the contract is in writing and its key terms",
            "amount of financial loss or unpaid dues",
            "whether any legal notice has been sent"
        ]
    }
}

def remove_already_stated_missing_facts(query: str, category: str, missing_facts: list[str]) -> list[str]:
    """Do not ask for accident details the user already supplied."""
    if category != "road_accident_negligence":
        return missing_facts
    q = query.lower()
    remaining = []
    for fact in missing_facts:
        f = fact.lower()
        if any(term in f for term in ("whether victim was hospitalized or deceased", "whether victim died", "fatality status")) and any(
            term in q for term in ("fatal", "died", "death", "dead", "deceased", "killed")
        ):
            continue
        if "type of vehicles involved" in f and any(term in q for term in ("car", "bike", "motorcycle", "truck", "bus", "vehicle")):
            continue
        remaining.append(fact)
    return remaining

class QueryClassifier:
    def __init__(self, model_path: str = MODEL_PATH):
        self.model_path = model_path
        self.pipeline = None
        # Defer the fitted sklearn pipeline load until the first classification.
        # This keeps API module import and server startup fast.

    def load_model(self):
        if os.path.exists(self.model_path):
            try:
                self.pipeline = joblib.load(self.model_path)
                logger.info(f"Loaded QueryClassifier model from {self.model_path}")
            except Exception as e:
                logger.error(f"Failed to load QueryClassifier model: {e}")
                self.pipeline = None
        else:
            logger.warning(f"QueryClassifier model file not found at {self.model_path}")

    @property
    def is_loaded(self) -> bool:
        return self.pipeline is not None

    def _extract_facts(self, query: str) -> list[str]:
        """Retain the user's statement as a report, without asserting its truth."""
        return [f"User reports: {query.strip()}"]

    def predict_detail(self, query: str) -> dict:
        """
        Classifies legal query returning detailed calibrated result:
        {
            "category": str,
            "confidence": float,
            "alternatives": list[dict],
            "needs_clarification": bool,
            "known_facts": list[str],
            "missing_facts": list[str]
        }
        """
        if not self.is_loaded:
            self.load_model()

        # The supervised query classifier is authoritative for retrieval routing.
        # Do not allow an LLM pre-classifier to override its category or score.
        if not self.is_loaded:
            return {
                "category": "unknown_insufficient_info",
                "confidence": 0.30,
                "alternatives": [],
                "needs_clarification": True,
                "known_facts": self._extract_facts(query),
                "missing_facts": ["Specific details of legal issue"]
            }

        try:
            probs = self.pipeline.predict_proba([query])[0]
            classes = self.pipeline.classes_
            
            # Sort categories by probability
            sorted_indices = np.argsort(probs)[::-1]
            top_category = str(classes[sorted_indices[0]])
            top_confidence = float(probs[sorted_indices[0]])

            alternatives = []
            for idx in sorted_indices[1:4]:
                if probs[idx] > 0.10:
                    alternatives.append({
                        "category": str(classes[idx]),
                        "confidence": round(float(probs[idx]), 4)
                    })

            # High-precision keyword guards handle a few clearly stated issue types.
            q_lower = query.lower()

            # An explicit kidnapping/abduction report is its own issue. The old
            # training corpus incorrectly labelled some kidnapping examples as
            # self-defence, so make this high-precision signal override that bias.
            if re.search(r"\b(?:kidnap(?:ped|ping)?|abduct(?:ed|ion)?|held hostage|ransom)\b", q_lower):
                top_category = "kidnapping_abduction"

            # Guard 1: Employee/Servant Theft vs General Theft
            if top_category == "theft_servant_employee":
                has_emp = any(re.search(pat, q_lower) for pat in EMPLOYEE_KEYWORDS)
                if not has_emp:
                    logger.info(f"Disambiguation: query '{query}' lacks employee keyword. Re-routing to theft_robbery_property.")
                    top_category = "theft_robbery_property"
            elif top_category == "theft_robbery_property":
                has_emp = any(re.search(pat, q_lower) for pat in EMPLOYEE_KEYWORDS)
                if has_emp:
                    logger.info(f"Disambiguation: query '{query}' contains employee keyword. Re-routing to theft_servant_employee.")
                    top_category = "theft_servant_employee"

            # Guard 2: Violent Criminal Assault / College fight / Slapping / Attempt to Murder
            if any(term in q_lower for term in ["slap", "punch", "raise hand", "raised hand", "verbal argument", "college fight", "attempt to murder", "threaten to kill", "grievous hurt", "iron rod", "stabbed", "beat up"]):
                if "self defence" not in q_lower and "self defense" not in q_lower:
                    if top_category not in ["violent_criminal_assault", "self_defence_private_defence"]:
                        logger.info(f"Disambiguation: physical altercation detected. Overriding {top_category} -> violent_criminal_assault.")
                        top_category = "violent_criminal_assault"

            # Guard 3: Fatal Road Accident / Death vs Simple Traffic Violation
            if any(term in q_lower for term in ["died", "passed away", "dead", "fatal", "killed in accident", "succumbed"]):
                # A bare "hit" is common in assaults ("hit me with a rod")
                # and must never imply a road crash. Require an explicit vehicle
                # plus crash context, or an unambiguous fatal road-incident phrase.
                has_vehicle = bool(re.search(
                    r"\b(?:car|bike|vehicle|truck|motorcycle|scooter|bus|van|pedestrian)\b",
                    q_lower,
                ))
                has_crash_context = bool(re.search(
                    r"\b(?:accident|collision|crash|ran\s+over|hit[- ]and[- ]run)\b",
                    q_lower,
                ))
                explicit_fatal_road_event = bool(re.search(
                    r"\b(?:road\s+accident|traffic\s+accident|killed\s+in\s+(?:a\s+)?(?:car|bike|vehicle|truck|motorcycle)?\s*accident)\b",
                    q_lower,
                ))
                if (has_vehicle and has_crash_context) or explicit_fatal_road_event:
                    if top_category != "road_accident_negligence":
                        logger.info(f"Disambiguation: fatal vehicle accident detected. Overriding {top_category} -> road_accident_negligence.")
                        top_category = "road_accident_negligence"

            # Guard 4: Pure Traffic Regulation / Challan / Drunk Driving (non-fatal)
            if any(term in q_lower for term in ["challan", "drink and drive", "drunk driving", "license", "helmet", "triple riding", "tripling", "red light", "tinted glass"]):
                if not any(f in q_lower for f in ["died", "dead", "fatal", "passed away"]):
                    if top_category != "traffic_offence_driving":
                        top_category = "traffic_offence_driving"

            # Guard 5: Self Defence / Private Defence
            if any(term in q_lower for term in ["self defence", "self defense", "private defence", "private defense", "defended myself"]):
                if top_category != "self_defence_private_defence":
                    top_category = "self_defence_private_defence"
                    # The keyword override changes the category only; it must not
                    # manufacture a higher classifier score.

            # Do not show a weak model guess as the issue when the user has not
            # stated any recognizable legal event or subject. Preserve explicit
            # topics (such as a theft report) for retrieval even when the model
            # asks for more facts. The score itself is never raised here.
            explicit_issue_signal = bool(re.search(
                r"\b(?:kidnap(?:ped|ping)?|abduct(?:ed|ion)?|hostage|ransom|stole|stolen|theft|robbery|robbed|jewell?ery|ornaments?|"
                r"slap(?:ped)?|punch(?:ed)?|stab(?:bed)?|assault|attacked|self[- ]defen[cs]e|private defen[cs]e|"
                r"accident|collision|vehicle|car|motorcycle|rash driving|drunk driving|challan|helmet|"
                r"phishing|cyber fraud|bank transfer|upi|contract|agreement|breach|unpaid|invoice|lease|rent|"
                r"domestic violence|dowry|maintenance|fir|arrest|bail|summons)\b",
                q_lower,
            ))
            if top_confidence < 0.60 and not explicit_issue_signal:
                top_category = "unknown_insufficient_info"

            known_facts = self._extract_facts(query)
            rule_info = CATEGORY_FACT_RULES.get(top_category, {
                "missing_facts": ["exact timeline of events", "location of incident", "parties involved"]
            })
            missing_facts = rule_info["missing_facts"]

            needs_clarification = top_confidence < 0.60

            return {
                "category": top_category,
                "confidence": round(top_confidence, 4),
                "alternatives": alternatives,
                "needs_clarification": needs_clarification,
                "known_facts": known_facts,
                "missing_facts": missing_facts
            }

        except Exception as e:
            logger.error(f"Error predicting detailed category for '{query}': {e}")
            return {
                "category": "unknown_insufficient_info",
                "confidence": 0.30,
                "alternatives": [],
                "needs_clarification": True,
                "known_facts": [query],
                "missing_facts": ["Full details of the incident"]
            }

    def predict(self, query: str) -> tuple[str, float]:
        """Backwards compatible predict interface."""
        res = self.predict_detail(query)
        return res["category"], res["confidence"]

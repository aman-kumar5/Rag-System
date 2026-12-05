"""
Dependency Rules Module

Comprehensive rule-based dependency table representing clause relationships in contract law.
Covers payment, termination, liability, indemnity, confidentiality, dispute_resolution, and general clauses.
Each dependency defines how a score change in one clause type ripples into dependent clause types.
"""

import logging

logger = logging.getLogger(__name__)

# Comprehensive clause dependency graph
DEPENDENCY_TABLE = [
    # Payment clause dependencies
    {
        "clause_type": "payment",
        "depends_on_type": "termination",
        "effect_weight": 0.50,
        "description": "Shortened notice or payment default directly triggers termination rights."
    },
    {
        "clause_type": "payment",
        "depends_on_type": "liability",
        "effect_weight": 0.40,
        "description": "Unpaid fees or cost escalation clauses increase overall financial liability."
    },
    {
        "clause_type": "payment",
        "depends_on_type": "indemnity",
        "effect_weight": 0.35,
        "description": "Payment obligations interact with indemnification triggers for third-party claims."
    },
    # Termination clause dependencies
    {
        "clause_type": "termination",
        "depends_on_type": "liability",
        "effect_weight": 0.60,
        "description": "Immediate termination without cause increases post-termination liability exposure."
    },
    {
        "clause_type": "termination",
        "depends_on_type": "payment",
        "effect_weight": 0.45,
        "description": "Termination clauses affect unpaid dues, refund obligations, and settlement payments."
    },
    {
        "clause_type": "termination",
        "depends_on_type": "confidentiality",
        "effect_weight": 0.30,
        "description": "Post-termination confidentiality obligations must survive contract end."
    },
    # Indemnity clause dependencies
    {
        "clause_type": "indemnity",
        "depends_on_type": "liability",
        "effect_weight": 0.70,
        "description": "Broad indemnity commitments amplify overall legal liability caps."
    },
    {
        "clause_type": "indemnity",
        "depends_on_type": "payment",
        "effect_weight": 0.40,
        "description": "Indemnification triggers may require immediate financial payments."
    },
    # Liability clause dependencies
    {
        "clause_type": "liability",
        "depends_on_type": "indemnity",
        "effect_weight": 0.55,
        "description": "Changes to liability caps directly affect indemnification ceiling amounts."
    },
    {
        "clause_type": "liability",
        "depends_on_type": "termination",
        "effect_weight": 0.40,
        "description": "Expanded liability exposure may trigger defensive termination rights."
    },
    {
        "clause_type": "liability",
        "depends_on_type": "payment",
        "effect_weight": 0.35,
        "description": "Liability modifications affect damages calculations and payment obligations."
    },
    # Confidentiality clause dependencies
    {
        "clause_type": "confidentiality",
        "depends_on_type": "liability",
        "effect_weight": 0.45,
        "description": "Confidentiality breach triggers liability for damages and injunctive relief."
    },
    {
        "clause_type": "confidentiality",
        "depends_on_type": "termination",
        "effect_weight": 0.35,
        "description": "Confidentiality violations may constitute grounds for immediate termination."
    },
    # Dispute resolution dependencies
    {
        "clause_type": "dispute_resolution",
        "depends_on_type": "liability",
        "effect_weight": 0.30,
        "description": "Choice of arbitration vs litigation affects enforceability and liability outcomes."
    },
    {
        "clause_type": "dispute_resolution",
        "depends_on_type": "termination",
        "effect_weight": 0.25,
        "description": "Dispute resolution mechanisms may delay or restrict termination rights."
    },
    # General clause dependencies (fallback for unclassified clauses)
    {
        "clause_type": "general",
        "depends_on_type": "liability",
        "effect_weight": 0.35,
        "description": "General contractual terms and amendments may alter overall liability framework."
    },
    {
        "clause_type": "general",
        "depends_on_type": "termination",
        "effect_weight": 0.30,
        "description": "General provisions (e.g. notice periods, force majeure) impact termination rights."
    },
    {
        "clause_type": "general",
        "depends_on_type": "payment",
        "effect_weight": 0.25,
        "description": "Amendments to general terms may affect payment schedules and obligations."
    },
]

class DependencyGraph:
    def __init__(self):
        self.rules = DEPENDENCY_TABLE

    def get_dependent_effects(self, clause_type: str, score_delta: int) -> list[dict]:
        """
        Calculates ripple-effect score deltas on dependent clause types.
        Returns a list of affected clause effects.
        If clause_type has no direct rules, falls back to 'general' rules.
        """
        effects = []
        matched = False
        for rule in self.rules:
            if rule["clause_type"] == clause_type:
                matched = True
                target_type = rule["depends_on_type"]
                weight = rule["effect_weight"]
                ripple_delta = int(round(score_delta * weight))
                if ripple_delta != 0:  # Only include non-zero effects
                    effects.append({
                        "affected_type": target_type,
                        "ripple_delta": ripple_delta,
                        "weight": weight,
                        "reason": rule["description"]
                    })

        # Fallback to 'general' dependencies if no specific rules matched
        if not matched and clause_type != "general":
            for rule in self.rules:
                if rule["clause_type"] == "general":
                    target_type = rule["depends_on_type"]
                    weight = rule["effect_weight"]
                    ripple_delta = int(round(score_delta * weight))
                    if ripple_delta != 0:
                        effects.append({
                            "affected_type": target_type,
                            "ripple_delta": ripple_delta,
                            "weight": weight,
                            "reason": rule["description"]
                        })

        return effects

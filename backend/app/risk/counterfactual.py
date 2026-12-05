"""
Counterfactual Simulator Module

Simulates "what if I change this clause" scenarios:
1. Re-scores modified clause text using RiskRubric
2. Propagates score deltas through dependent clauses using DependencyGraph
3. Returns before/after score delta, band changes, affected clauses, and explanation.
"""

import logging
from app.ml.clause_classifier import ClauseClassifier
from app.risk.rubric import RiskRubric, get_risk_band
from app.risk.dependency_rules import DependencyGraph
from app.schemas.documents import SimulationResponse, Disclaimer
from app.schemas.common import DEFAULT_DISCLAIMER

logger = logging.getLogger(__name__)

class CounterfactualSimulator:
    def __init__(self):
        self.clause_classifier = ClauseClassifier()
        self.rubric = RiskRubric()
        self.dep_graph = DependencyGraph()

    def simulate_clause_change(
        self,
        clause_id: str,
        original_text: str,
        modified_text: str,
        document_clauses: list[dict] = None
    ) -> SimulationResponse:
        """
        Re-scores modified clause text, propagates score deltas, and returns SimulationResponse.
        """
        # Step 1: Re-classify and evaluate original clause
        orig_type, _ = self.clause_classifier.predict(original_text)
        orig_info = self.rubric.evaluate_clause(original_text, orig_type, position=1)
        original_score = orig_info.risk_score

        # Step 2: Re-classify and evaluate modified clause
        new_type, _ = self.clause_classifier.predict(modified_text)
        if new_type == "general" and orig_type != "general":
            new_type = orig_type
        new_info = self.rubric.evaluate_clause(modified_text, new_type, position=1)
        new_score = new_info.risk_score

        # Step 3: Calculate score delta & band changes
        score_delta = new_score - original_score
        original_band = get_risk_band(original_score)
        new_band = get_risk_band(new_score)

        # Step 4: Ripple effect through dependent clauses
        ripple_effects = self.dep_graph.get_dependent_effects(new_type, score_delta)
        if not ripple_effects and orig_type != new_type:
            ripple_effects = self.dep_graph.get_dependent_effects(orig_type, score_delta)
            
        affected_clauses = []
        for eff in ripple_effects:
            abs_delta = abs(eff["ripple_delta"])
            impact_level = "High Impact" if abs_delta >= 15 else "Medium Impact" if abs_delta >= 6 else "Low Impact"
            affected_clauses.append({
                "affected_type": eff["affected_type"],
                "category_name": f"{eff['affected_type'].replace('_', ' ').title()} Clause",
                "score_change": eff["ripple_delta"],
                "impact_level": impact_level,
                "explanation": eff["reason"]
            })

        from app.risk.taxonomy import detect_clause_risks
        orig_findings = detect_clause_risks(original_text, orig_type)
        new_findings = detect_clause_risks(modified_text, new_type)

        orig_tax_ids = {f["taxonomy_id"] for f in orig_findings}
        new_tax_ids = {f["taxonomy_id"] for f in new_findings}

        resolved_risks = [f["title"] for f in orig_findings if f["taxonomy_id"] not in new_tax_ids]
        new_risks = [f["title"] for f in new_findings if f["taxonomy_id"] not in orig_tax_ids]

        # Step 5: Plain-language explanation text with qualitative diff
        diff_points = []
        if resolved_risks:
            diff_points.append(f"Resolved risks: {', '.join(resolved_risks)}.")
        if new_risks:
            diff_points.append(f"Newly introduced risks: {', '.join(new_risks)}.")

        if score_delta < 0:
            change_direction = f"reduced clause risk by {abs(score_delta)} points"
            impact_text = f"Modifying this clause lowered the risk band from {original_band} to {new_band}. {' '.join(diff_points)} {new_info.why}"
        elif score_delta > 0:
            change_direction = f"increased clause risk by {score_delta} points"
            impact_text = f"Modifying this clause escalated the risk band from {original_band} to {new_band}. {' '.join(diff_points)} {new_info.why}"
        else:
            if orig_info.why != new_info.why or diff_points:
                change_direction = "resulted in an identical net score, but the underlying risk factors shifted"
                impact_text = f"Both versions evaluated to {original_score}/100 ({original_band}). {' '.join(diff_points)} {new_info.why}"
            else:
                change_direction = "resulted in no net change to the risk score"
                impact_text = f"The risk band remains at {original_band}. The wording contains standard balanced terms."

        explanation = (
            f"Counterfactual Analysis Summary: The proposed edit {change_direction} (Original: {original_score} -> New: {new_score}). "
            f"{impact_text} "
            f"{f'Ripple effect impacted {len(affected_clauses)} dependent clause types.' if affected_clauses else ''}"
        )

        return SimulationResponse(
            original_score=original_score,
            new_score=new_score,
            score_delta=score_delta,
            original_band=original_band,
            new_band=new_band,
            affected_clauses=affected_clauses,
            resolved_risks=resolved_risks,
            new_risks=new_risks,
            explanation=explanation,
            disclaimer=DEFAULT_DISCLAIMER
        )

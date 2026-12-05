"""
Risk Rubric Module

Type-specific weighted risk rubric, dimension evaluator, and Red Flag generator.
Integrates with LawLens Centralized Legal Risk Taxonomy for evidence-grounded scoring,
precise legal issue classification, and targeted recommendations.
"""

import re
import logging
from typing import List, Tuple, Dict, Any, Optional

from app.schemas.documents import RiskDimensions, ClauseInfo, RedFlagCard
from app.risk.taxonomy import (
    detect_clause_risks,
    detect_clause_mitigations,
    TAXONOMY_MAP,
    TAXONOMY_REGISTRY
)

logger = logging.getLogger(__name__)


def get_risk_band(score: int) -> str:
    """Centralized score-to-band threshold mapping."""
    if score < 30:
        return "LOW"
    elif score < 45:
        return "MODERATE"
    elif score < 60:
        return "ELEVATED"
    elif score < 80:
        return "HIGH"
    else:
        return "VERY_HIGH"


class RiskRubric:
    def __init__(self):
        pass

    def evaluate_clause(
        self,
        clause_text: str,
        clause_type: str,
        position: int,
        page_number: int = 1,
        line_number: int = 1,
        section_number: Optional[str] = None,
        display_title: Optional[str] = None
    ) -> ClauseInfo:
        """
        Evaluates a single clause against the centralized legal risk taxonomy:
        - Detects distinct, non-overlapping risk findings
        - Identifies valid commercial mitigations
        - Calculates calibrated clause risk score
        """
        findings = detect_clause_risks(clause_text, clause_type)
        mitigations = detect_clause_mitigations(clause_text)

        # Base score
        base_score = 10

        # Inherent structural baseline risk based on clause type
        inherent_risk_map = {
            "liability": 15,
            "indemnity": 15,
            "termination": 10,
            "payment": 5,
            "confidentiality": 5,
            "dispute_resolution": 5,
            "general": 0
        }
        inherent_risk = inherent_risk_map.get(clause_type, 0)

        # Finding score contribution:
        # Dominant finding drives primary score, secondary distinct findings add meaningful compound risk
        finding_score = 0
        if findings:
            sorted_findings = sorted(findings, key=lambda f: f["score_impact"], reverse=True)
            dominant = sorted_findings[0]["score_impact"]
            secondary = sum(f["score_impact"] * 0.70 for f in sorted_findings[1:])
            finding_score = int(dominant + secondary)

        # Mitigations reduce risk (negative delta)
        mitigation_reduction = sum(m[1] for m in mitigations)

        # Net calculated score
        total_score = base_score + inherent_risk + finding_score + mitigation_reduction
        clamped_score = max(5, min(100, int(total_score)))
        band = get_risk_band(clamped_score)

        # Evidence-grounded rationale text
        reasons = []
        if findings:
            finding_titles = [f["title"] for f in findings]
            reasons.append("Identified Risks: " + "; ".join(finding_titles))
        if mitigations:
            mitigation_reasons = [m[2] for m in mitigations]
            reasons.append("Mitigations: " + "; ".join(mitigation_reasons))

        if reasons:
            why_str = " | ".join(reasons)
        else:
            why_str = f"Standard {clause_type} clause terms with balanced commercial obligations."

        return ClauseInfo(
            clause_id=f"clause_{position}",
            clause_type=clause_type,
            text=clause_text,
            risk_score=clamped_score,
            risk_band=band,
            why=f"Risk Score {clamped_score}/100 ({band}): {why_str}",
            citations=[],
            page_number=page_number,
            line_number=line_number,
            section_number=section_number,
            display_title=display_title
        )

    def generate_red_flags(self, clauses: List[ClauseInfo], document_type: str = "General Legal Contract") -> List[RedFlagCard]:
        """
        Generates unique, deduplicated RedFlagCards across all analyzed clauses.
        Uses stable finding IDs and taxonomy mapping to ensure distinct legal concepts
        are preserved without generating duplicate cards for the same sentence.
        """
        severity_weight = {"CRITICAL": 5, "HIGH": 4, "MEDIUM": 3, "LOW": 2, "INFO": 1}
        cards_by_key: Dict[str, RedFlagCard] = {}

        for c in clauses:
            findings = detect_clause_risks(c.text, c.clause_type)

            for idx, f in enumerate(findings, 1):
                finding_id = f"{c.clause_id}_{f['taxonomy_id']}"
                if c.display_title:
                    clean_title = f"{c.display_title}: {f['title']}"
                else:
                    clean_title = f"Clause {c.clause_id.replace('clause_', '')} — {f['title']}"

                evidence_snippet = f["evidence_text"]
                if not evidence_snippet:
                    evidence_snippet = c.text[:140]

                card = RedFlagCard(
                    finding_id=finding_id,
                    clause_id=c.clause_id,
                    clause_title=clean_title,
                    section_number=c.section_number,
                    risk_taxonomy_id=f["taxonomy_id"],
                    severity=f["severity"],
                    why_flagged=f["title"],
                    concern=f["concern"],
                    evidence=f'"{evidence_snippet}"',
                    legal_context=f["legal_context"],
                    what_to_check=f["what_to_check"],
                    recommendation=f["recommendation"],
                    confidence=0.95
                )

                # Deduplication key: (clause_id, taxonomy_id)
                key = f"{c.clause_id}_{f['taxonomy_id']}"
                if key not in cards_by_key:
                    cards_by_key[key] = card

        # Sort all cards across document by severity descending, then by clause position
        all_cards = list(cards_by_key.values())
        all_cards.sort(
            key=lambda card: (
                severity_weight.get(card.severity, 0),
                -int(re.search(r"\d+", card.clause_id).group(0)) if re.search(r"\d+", card.clause_id) else 0
            ),
            reverse=True
        )

        return all_cards[:10]  # Return top 10 unique prioritized red flags

    def evaluate_document(
        self,
        clauses: List[ClauseInfo],
        document_type: str = "General Contract"
    ) -> Tuple[int, str, RiskDimensions, List[RedFlagCard], Dict[str, Any], str]:
        """
        Evaluates document-level risk across the 6 dimensions:
        1. Financial Exposure
        2. Termination Risk
        3. Liability Risk
        4. Ambiguity Risk
        5. Missing Protections (Higher = more protections missing)
        6. Temporal Consistency (Higher = greater timeline conflict)

        Aggregates overall score with calibration against highest clause severity
        to ensure critical risks are not diluted by boilerplate clauses.
        """
        if not clauses:
            dim = RiskDimensions()
            return 0, "LOW", dim, [], {}, "No clauses detected for analysis."

        all_findings = []
        for c in clauses:
            all_findings.extend(detect_clause_risks(c.text, c.clause_type))

        all_text = " ".join([c.text.lower() for c in clauses])

        # ── 1. Financial Exposure Dimension ──
        fin_findings = [f for f in all_findings if f["dimension"] == "financial_exposure"]
        if fin_findings:
            max_fin = max(f["score_impact"] for f in fin_findings)
            # Map impact to dimension scale (e.g. 45 -> 80, 40 -> 75, 25 -> 50)
            fin_score = min(95, int(max_fin * 1.8))
        else:
            fin_clause_scores = [c.risk_score for c in clauses if c.clause_type in ["payment"]]
            fin_score = int(sum(fin_clause_scores) / len(fin_clause_scores)) if fin_clause_scores else 15

        # ── 2. Termination Risk Dimension ──
        term_findings = [f for f in all_findings if f["dimension"] == "termination"]
        if term_findings:
            max_term = max(f["score_impact"] for f in term_findings)
            term_score = min(95, int(max_term * 1.85))
        else:
            term_clause_scores = [c.risk_score for c in clauses if c.clause_type in ["termination"]]
            term_score = int(sum(term_clause_scores) / len(term_clause_scores)) if term_clause_scores else 15

        # ── 3. Liability Risk Dimension ──
        liab_findings = [f for f in all_findings if f["dimension"] == "liability"]
        if liab_findings:
            max_liab = max(f["score_impact"] for f in liab_findings)
            liab_score = min(95, int(max_liab * 1.8))
        else:
            liab_clause_scores = [c.risk_score for c in clauses if c.clause_type in ["liability", "indemnity"]]
            liab_score = int(sum(liab_clause_scores) / len(liab_clause_scores)) if liab_clause_scores else 15

        # ── 4. Ambiguity Risk Dimension ──
        amb_findings = [f for f in all_findings if f["dimension"] == "ambiguity"]
        if amb_findings:
            max_amb = max(f["score_impact"] for f in amb_findings)
            amb_score = min(90, int(max_amb * 1.7))
        else:
            # Check ambiguity keywords
            amb_keywords = ["from time to time", "sole discretion", "reasonable efforts", "at its option"]
            hits = sum(1 for kw in amb_keywords if kw in all_text)
            amb_score = min(75, 15 + hits * 12)

        # ── 5. Missing Protections Dimension ──
        # Higher score = MORE protections are missing (greater risk)
        present_types = {c.clause_type for c in clauses}
        missing_penalty = 10

        # Essential safeguard 1: Mutual amendment requirement
        if not re.search(r"\bmutual\s+(?:written\s+)?(?:consent|agreement)\b", all_text):
            missing_penalty += 20
        # Essential safeguard 2: Reasonable bilateral liability cap
        if not re.search(r"\bcap(?:ped)?\s+at\b|\bliability\s+(?:is\s+)?capped\b", all_text) or "zero" in all_text:
            missing_penalty += 25
        # Essential safeguard 3: Notice and opportunity to cure
        if not re.search(r"\bcure\s+period\b|\bopportunity\s+to\s+cure\b|\bremedy\s+the\s+breach\b", all_text):
            missing_penalty += 20
        # Essential safeguard 4: Formal dispute resolution / arbitration
        if "dispute_resolution" not in present_types and not re.search(r"\barbitration\b|\bjurisdiction\b|\bdispute\b", all_text):
            missing_penalty += 15

        mp_findings = [f for f in all_findings if f["dimension"] == "missing_protections"]
        if mp_findings:
            max_mp = max(f["score_impact"] for f in mp_findings)
            missing_protections = max(missing_penalty, min(95, int(max_mp * 1.8)))
        else:
            missing_protections = max(10, min(95, missing_penalty))

        # ── 6. Temporal Consistency Dimension ──
        # Higher score = conflicting or extreme accelerated timeframes
        temporal_score = 15
        temp_findings = [f for f in all_findings if f["dimension"] == "temporal_consistency"]
        if temp_findings:
            max_temp = max(f["score_impact"] for f in temp_findings)
            temporal_score = min(90, int(max_temp * 1.7))
        elif re.search(r"\bwithin\s+(?:24|48)\s+hours\b", all_text) and re.search(r"\b(?:30|60)\s+days\b", all_text):
            temporal_score = 55  # Direct operational timeline conflict
        elif re.search(r"\bwithin\s+(?:24|48)\s+hours\b", all_text):
            temporal_score = 45  # Accelerated payment window
        elif "immediate" in all_text and "notice" in all_text and not re.search(r"\b\d+\s+days\b", all_text):
            temporal_score = 40  # Immediate termination without notice windows
        else:
            temporal_score = 15  # Standard commercial timelines observed

        dimensions = RiskDimensions(
            financial_exposure=max(5, min(100, fin_score)),
            termination=max(5, min(100, term_score)),
            liability=max(5, min(100, liab_score)),
            ambiguity=max(5, min(100, amb_score)),
            missing_protections=max(5, min(100, missing_protections)),
            temporal_consistency=max(5, min(100, temporal_score))
        )

        # ── Document Score Aggregation ──
        # Weighted core dimension score
        weighted_dim_score = (
            dimensions.financial_exposure * 0.25 +
            dimensions.termination * 0.25 +
            dimensions.liability * 0.25 +
            dimensions.ambiguity * 0.10 +
            dimensions.missing_protections * 0.10 +
            dimensions.temporal_consistency * 0.05
        )

        # Calibration against maximum clause risk score:
        # Prevents critical 80-100 clauses from being diluted by neutral boilerplates
        clause_scores = [c.risk_score for c in clauses]
        max_clause_score = max(clause_scores) if clause_scores else 0

        if max_clause_score >= 80:
            # Calibrate with 45% weight on the highest critical risk clause
            overall_score = int(round(0.55 * weighted_dim_score + 0.45 * max_clause_score))
        elif max_clause_score >= 60:
            overall_score = int(round(0.70 * weighted_dim_score + 0.30 * max_clause_score))
        else:
            overall_score = int(round(weighted_dim_score))

        overall_score = max(5, min(100, overall_score))
        overall_band = get_risk_band(overall_score)

        red_flags = self.generate_red_flags(clauses, document_type)

        # Reconciled canonical clause counts:
        # risk_bearing_clauses_count includes ALL clauses above baseline LOW (Moderate, Elevated, High, Critical)
        mod_cnt = sum(1 for c in clauses if c.risk_band == "MODERATE")
        elev_cnt = sum(1 for c in clauses if c.risk_band == "ELEVATED")
        high_cnt = sum(1 for c in clauses if c.risk_band == "HIGH")
        crit_cnt = sum(1 for c in clauses if c.risk_band == "VERY_HIGH")
        low_cnt = sum(1 for c in clauses if c.risk_band == "LOW")

        risk_bearing_total = mod_cnt + elev_cnt + high_cnt + crit_cnt

        counts = {
            "total_extracted_clauses": len(clauses),
            "total_analyzed_clauses": len(clauses),
            "risk_bearing_clauses_count": risk_bearing_total,
            "red_flags_count": len(red_flags),
            "low_risk_count": low_cnt,
            "moderate_risk_count": mod_cnt,
            "elevated_risk_count": elev_cnt,
            "high_risk_count": high_cnt,
            "critical_risk_count": crit_cnt,
        }

        scoring_explanation = (
            f"Overall contractual risk score of {overall_score}/100 ({overall_band}) derived from core weighted risk dimensions: "
            f"Financial: {dimensions.financial_exposure}/100 (25%), Termination: {dimensions.termination}/100 (25%), Liability: {dimensions.liability}/100 (25%), "
            f"Ambiguity: {dimensions.ambiguity}/100 (10%), Missing Protections: {dimensions.missing_protections}/100 (10%), Temporal: {dimensions.temporal_consistency}/100 (5%) "
            f"[Dimension Composite: {int(weighted_dim_score)}/100]. Calibrated with 45% weighting against peak identified clause exposure "
            f"({max_clause_score}/100) to ensure critical legal risks are not diluted by standard contractual boilerplate."
        )

        return overall_score, overall_band, dimensions, red_flags, counts, scoring_explanation

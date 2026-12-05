"""
PDF Report Generator Module

Generates a professional Legal Risk Analysis PDF report using ReportLab.
Only shows ELEVATED (orange) and HIGH/VERY_HIGH (red) risk clauses.
"""

import io
import logging
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

logger = logging.getLogger(__name__)

# Color scheme
NAVY = colors.HexColor("#1E3A5F")
GOLD = colors.HexColor("#C9A84C")
ORANGE = colors.HexColor("#EA580C")
RED = colors.HexColor("#DC2626")
LIGHT_GRAY = colors.HexColor("#F3F4F6")
WHITE = colors.white
BLACK = colors.black
DARK_GRAY = colors.HexColor("#374151")


def _get_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        "CoverTitle", parent=styles["Title"],
        fontSize=28, textColor=NAVY, alignment=TA_CENTER,
        spaceAfter=12, fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "CoverSubtitle", parent=styles["Normal"],
        fontSize=14, textColor=GOLD, alignment=TA_CENTER,
        spaceAfter=6, fontName="Helvetica"
    ))
    styles.add(ParagraphStyle(
        "SectionHeading", parent=styles["Heading1"],
        fontSize=16, textColor=NAVY, spaceBefore=18, spaceAfter=10,
        fontName="Helvetica-Bold", borderWidth=1, borderColor=NAVY,
        borderPadding=4
    ))
    styles.add(ParagraphStyle(
        "SubHeading", parent=styles["Heading2"],
        fontSize=12, textColor=DARK_GRAY, spaceBefore=10, spaceAfter=6,
        fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "BodyText2", parent=styles["Normal"],
        fontSize=10, textColor=BLACK, alignment=TA_JUSTIFY,
        spaceAfter=6, leading=14
    ))
    styles.add(ParagraphStyle(
        "SmallText", parent=styles["Normal"],
        fontSize=8, textColor=DARK_GRAY, alignment=TA_LEFT,
        spaceAfter=4, leading=10
    ))
    styles.add(ParagraphStyle(
        "DisclaimerText", parent=styles["Normal"],
        fontSize=8, textColor=colors.HexColor("#6B7280"),
        alignment=TA_JUSTIFY, spaceAfter=4, leading=10
    ))
    return styles


def _band_color(band: str):
    band = (band or "").upper()
    if band in ("HIGH", "VERY_HIGH"):
        return RED
    elif band == "ELEVATED":
        return ORANGE
    elif band == "MODERATE":
        return GOLD
    return colors.HexColor("#16A34A")


def _safe(val, default="N/A"):
    if val is None:
        return default
    return str(val)


def generate_risk_report(risk_data: dict, filename: str) -> bytes:
    """Generates a risk analysis PDF report. Returns raw PDF bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title=f"LawLens Risk Report — {filename}"
    )
    styles = _get_styles()
    story = []

    overall_score = risk_data.get("overall_score", 0)
    risk_band = risk_data.get("risk_band", "LOW")
    doc_type = risk_data.get("document_type", "General Legal Contract")
    dims = risk_data.get("dimensions", {})
    clauses = risk_data.get("clauses", [])
    red_flags = risk_data.get("red_flags", [])
    coverage = risk_data.get("coverage_details", {}) or {}

    total_ext = risk_data.get("total_extracted_clauses", len(clauses))
    total_ana = risk_data.get("total_analyzed_clauses", len(clauses))
    risk_bearing = risk_data.get("risk_bearing_clauses_count", 0)
    rf_count = risk_data.get("red_flags_count", len(red_flags))

    now = datetime.now().strftime("%d %B %Y, %I:%M %p")

    # ── Section 1: Cover Page ──
    story.append(Spacer(1, 80))
    story.append(Paragraph("LawLens", styles["CoverTitle"]))
    story.append(Paragraph("AI Legal Intelligence — Risk Analysis Report", styles["CoverSubtitle"]))
    story.append(Spacer(1, 30))

    cover_data = [
        ["Document", _safe(filename)],
        ["Document Type", _safe(doc_type)],
        ["Generated On", now],
        ["Overall Risk Score", f"{overall_score}/100 ({risk_band})"],
    ]
    cover_table = Table(cover_data, colWidths=[150, 300])
    cover_table.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, LIGHT_GRAY),
        ("TEXTCOLOR", (1, 3), (1, 3), _band_color(risk_band)),
        ("FONTNAME", (1, 3), (1, 3), "Helvetica-Bold"),
    ]))
    story.append(cover_table)
    story.append(PageBreak())

    # ── Section 2: Executive Summary ──
    story.append(Paragraph("1. Executive Summary", styles["SectionHeading"]))
    summary = (
        f"This report presents an automated risk analysis of <b>{_safe(filename)}</b>, "
        f"classified as a <b>{_safe(doc_type)}</b>. "
        f"The analysis extracted <b>{total_ext}</b> clauses and evaluated all <b>{total_ana}</b> "
        f"of them against a comprehensive legal risk rubric. "
        f"The document received an overall risk score of <b>{overall_score}/100</b> "
        f"(Risk Band: <b>{risk_band}</b>). "
        f"<b>{risk_bearing}</b> clause(s) were identified as risk-bearing (Elevated, High, or Critical), "
        f"and <b>{rf_count}</b> red flag(s) were detected."
    )
    story.append(Paragraph(summary, styles["BodyText2"]))
    story.append(Spacer(1, 12))

    # Clause distribution mini-table
    dist_data = [
        ["Risk Level", "Count"],
        ["Low", str(risk_data.get("low_risk_count", 0))],
        ["Moderate", str(risk_data.get("moderate_risk_count", 0))],
        ["Elevated", str(risk_data.get("elevated_risk_count", 0))],
        ["High", str(risk_data.get("high_risk_count", 0))],
        ["Critical", str(risk_data.get("critical_risk_count", 0))],
    ]
    dist_table = Table(dist_data, colWidths=[200, 100])
    dist_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
    ]))
    story.append(dist_table)
    story.append(Spacer(1, 12))

    # ── Section 3: Risk Dimensions ──
    story.append(Paragraph("2. Risk Dimensions", styles["SectionHeading"]))
    dim_names = [
        ("Financial Exposure", "financial_exposure"),
        ("Termination Risk", "termination"),
        ("Liability Risk", "liability"),
        ("Ambiguity Risk", "ambiguity"),
        ("Missing Protections", "missing_protections"),
        ("Temporal Consistency", "temporal_consistency"),
    ]
    dim_data = [["Dimension", "Score", "Rating"]]
    for label, key in dim_names:
        score = dims.get(key, 0) if isinstance(dims, dict) else getattr(dims, key, 0)
        if score <= 20:
            rating = "Low"
        elif score <= 40:
            rating = "Moderate"
        elif score <= 60:
            rating = "Elevated"
        elif score <= 80:
            rating = "High"
        else:
            rating = "Critical"
        dim_data.append([label, f"{score}/100", rating])

    dim_table = Table(dim_data, colWidths=[200, 80, 100])
    dim_style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
    ]
    dim_table.setStyle(TableStyle(dim_style_cmds))
    story.append(dim_table)
    story.append(Spacer(1, 12))

    # ── Section 4: Red Flags ──
    if red_flags:
        story.append(Paragraph("3. Detected Red Flags", styles["SectionHeading"]))
        for i, rf in enumerate(red_flags, 1):
            severity = rf.get("severity", "INFO") if isinstance(rf, dict) else getattr(rf, "severity", "INFO")
            why = rf.get("why_flagged", "") if isinstance(rf, dict) else getattr(rf, "why_flagged", "")
            concern = rf.get("concern", "") if isinstance(rf, dict) else getattr(rf, "concern", "")
            check = rf.get("what_to_check", "") if isinstance(rf, dict) else getattr(rf, "what_to_check", "")
            sev_color = RED if severity in ("CRITICAL", "HIGH") else ORANGE
            flag_elements = [
                Paragraph(
                    f'<font color="#{sev_color.hexval()[2:]}">[{severity}]</font> '
                    f'<b>{_safe(why)}</b>',
                    styles["SubHeading"]
                ),
                Paragraph(f"<b>Concern:</b> {_safe(concern)}", styles["BodyText2"]),
                Paragraph(f"<b>Recommendation:</b> {_safe(check)}", styles["BodyText2"]),
                Spacer(1, 6),
            ]
            story.append(KeepTogether(flag_elements))
        story.append(Spacer(1, 12))

    # ── Section 5: Risk Clauses (ELEVATED, HIGH, VERY_HIGH only) ──
    risk_clauses = [
        c for c in clauses
        if (c.get("risk_band") if isinstance(c, dict) else getattr(c, "risk_band", "LOW"))
        in ("ELEVATED", "HIGH", "VERY_HIGH")
    ]

    if risk_clauses:
        story.append(Paragraph("4. Risk-Bearing Clauses", styles["SectionHeading"]))
        for c in risk_clauses:
            if isinstance(c, dict):
                c_type = c.get("clause_type", "general")
                c_score = c.get("risk_score", 0)
                c_band = c.get("risk_band", "LOW")
                c_page = c.get("page_number", 1)
                c_line = c.get("line_number", 1)
                c_text = c.get("text", "")
                c_why = c.get("why", "")
            else:
                c_type = getattr(c, "clause_type", "general")
                c_score = getattr(c, "risk_score", 0)
                c_band = getattr(c, "risk_band", "LOW")
                c_page = getattr(c, "page_number", 1)
                c_line = getattr(c, "line_number", 1)
                c_text = getattr(c, "text", "")
                c_why = getattr(c, "why", "")

            marker_color = RED if c_band in ("HIGH", "VERY_HIGH") else ORANGE
            hex_col = marker_color.hexval()[2:]

            clause_elements = [
                Paragraph(
                    f'<font color="#{hex_col}">●</font> '
                    f'<b>{c_type.replace("_", " ").title()}</b> — '
                    f'Score: <b>{c_score}/100</b> ({c_band}) — '
                    f'Page {c_page}, Line {c_line}',
                    styles["SubHeading"]
                ),
                Paragraph(f"{_safe(c_text[:400])}", styles["SmallText"]),
                Paragraph(f"<i>{_safe(c_why)}</i>", styles["SmallText"]),
                Spacer(1, 8),
            ]
            story.append(KeepTogether(clause_elements))
    else:
        story.append(Paragraph("4. Risk-Bearing Clauses", styles["SectionHeading"]))
        story.append(Paragraph("No elevated or high-risk clauses were detected.", styles["BodyText2"]))

    story.append(PageBreak())

    # ── Section 6: Recommendations ──
    story.append(Paragraph("5. Recommendations", styles["SectionHeading"]))
    recommendations = set()
    for rf in red_flags:
        check = rf.get("what_to_check", "") if isinstance(rf, dict) else getattr(rf, "what_to_check", "")
        if check:
            recommendations.add(check)
    for c in risk_clauses:
        c_why = c.get("why", "") if isinstance(c, dict) else getattr(c, "why", "")
        if "Mitigations:" not in c_why and c_why:
            recommendations.add(f"Review clause with score rationale: {c_why[:120]}")

    if recommendations:
        for idx, rec in enumerate(list(recommendations)[:10], 1):
            story.append(Paragraph(f"{idx}. {rec}", styles["BodyText2"]))
    else:
        story.append(Paragraph("No specific recommendations — the document appears well-structured.", styles["BodyText2"]))
    story.append(Spacer(1, 12))

    # ── Section 7: Coverage Details ──
    story.append(Paragraph("6. Extraction Coverage", styles["SectionHeading"]))
    if coverage:
        cov_data = [["Metric", "Value"]]
        cov_data.append(["Pages Detected", str(coverage.get("total_pages_detected", "N/A"))])
        cov_data.append(["Pages Processed", str(coverage.get("pages_processed", "N/A"))])
        cov_data.append(["Paragraphs Processed", str(coverage.get("total_paragraphs_processed", "N/A"))])
        cov_data.append(["Tables Processed", str(coverage.get("total_tables_processed", "N/A"))])
        cov_data.append(["Characters Extracted", str(coverage.get("total_characters_extracted", "N/A"))])
        cov_data.append(["OCR Applied", "Yes" if coverage.get("ocr_applied") else "No"])

        cov_table = Table(cov_data, colWidths=[200, 200])
        cov_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
        ]))
        story.append(cov_table)
    else:
        story.append(Paragraph("Coverage details unavailable.", styles["BodyText2"]))
    story.append(Spacer(1, 12))

    # ── Section 8: Disclaimer ──
    story.append(Paragraph("7. Disclaimer", styles["SectionHeading"]))
    story.append(Paragraph(
        "This report is generated by LawLens AI Legal Intelligence for informational purposes only. "
        "It does not constitute legal advice, a legal opinion, or a substitute for professional legal counsel. "
        "Risk scores are algorithmically computed and may not capture every legal nuance. "
        "Users are strongly advised to consult a qualified legal practitioner before making any decisions "
        "based on this analysis. LawLens and its creators accept no liability for actions taken based on "
        "this report.",
        styles["DisclaimerText"]
    ))
    story.append(Spacer(1, 20))
    story.append(Paragraph(
        f"<i>Report generated on {now} by LawLens AI Legal Intelligence v2.0</i>",
        styles["SmallText"]
    ))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    logger.info(f"Generated PDF report for '{filename}': {len(pdf_bytes)} bytes")
    return pdf_bytes

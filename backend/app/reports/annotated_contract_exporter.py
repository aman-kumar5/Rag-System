"""
Annotated Contract PDF Generator Module

Preserves the original uploaded contract (DOCX or PDF) in its exact layout and formatting,
applies subtle red and orange underlines to risk-bearing clauses, and appends exactly three
structured analysis sections:
1. Executive Summary
2. Risk Dimensions
3. Recommendations
"""

import io
import os
import re
import uuid
import shutil
import logging
import tempfile
from typing import List, Dict, Any, Optional, Tuple

import fitz  # PyMuPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

logger = logging.getLogger(__name__)

# Colors matching LawLens design specifications
NAVY = colors.HexColor("#1E3A5F")
GOLD = colors.HexColor("#C9A84C")
LIGHT_GRAY = colors.HexColor("#F3F4F6")
WHITE = colors.white
BLACK = colors.black
DARK_GRAY = colors.HexColor("#374151")

# Underline colors
# Red for High / Very High / Critical
RED_RGB = (0.863, 0.149, 0.149)  # #DC2626
RED_HEX = "DC2626"
# Orange for Moderate / Medium / Elevated
ORANGE_RGB = (0.961, 0.620, 0.043)  # #F59E0B
ORANGE_HEX = "F59E0B"

# Patterns used to extract smallest meaningful risky sub-phrase
RISKY_PATTERNS = [
    r"\bwithhold\s+payment\s+indefinitely\b|\bindefinitely\s+without\s+explanation\b",
    r"\bwithhold(?:ing)?\s+payment\b",
    r"\bno\s+interest\s+(?:shall\s+)?accrue\b",
    r"\bincreas(?:e|ing)\s+(?:the\s+)?(?:total\s+)?(?:contract\s+value|price|fees?|amount|rates?)[^.;,\n]*",
    r"\bchange\s+prices?[^.;,\n]*|\bmodify\s+fees?[^.;,\n]*|\balter\s+(?:the\s+)?rates?[^.;,\n]*",
    r"\bunlimited\s+liability\b",
    r"\bpay\s+back\b[^.;,\n]*|\bdouble\s+the\b[^.;,\n]*|\bpenal\s+interest\b|\bliquidated\s+damages\b|\bpenalty\s+of\b[^.;,\n]*",
    r"\bnon-?refund(?:able)?\b|\bno\s+refund\b|\bforfeited?\b",
    r"\bwithin\s+(?:24|48)\s+hours\b|\bimmediate\s+payment\b",
    r"\bsole\s+discretion\b",
    r"\bterminate\s+immediately\b",
    r"\bwithout\s+cause\b",
    r"\bwithout\s+providing\s+a\s+reason\s+or\s+prior\s+notice\b|\bwithout\s+prior\s+notice\b|\bno\s+notice\b",
    r"\bconvenience\s+of\b|\bfor\s+convenience\b",
    r"\bkill\b|\bhurt\b|\bviolence\b|\bthreaten\b|\bextort\b|\bdeadly\b",
    r"\bwaive\s+all\s+rights\b|\bwaives?\s+any\s+(?:and\s+all\s+)?claims?\b",
    r"\bfailed\s+to\s+deliver[^.;,\n]*|\bfail(?:ure)?\s+to\s+deliver[^.;,\n]*|\bdefault\s+in\s+delivery\b",
    r"\bany\s+and\s+all\s+claims\b|\ball\s+claims,?\s+damages\b",
    r"\bindemnify\s+and\s+hold\s+harmless[^.;,\n]*|\bindemnify,?\s+defend[^.;,\n]*",
    r"\bconsequential\s+damages\b|\bindirect\s+damages\b",
    r"\bwithout\s+(?:prior\s+)?(?:written\s+)?(?:notice|consent)\b",
    r"\bas\s+determined\s+by\b|\bat\s+its\s+option\b",
    r"\bfrom\s+time\s+to\s+time\b",
    r"\bunilateral(?:ly)?\b",
    r"\bincrease\s+the\s+rent\b|\brent\s+can\s+increase\b|\bat\s+any\s+time\s+without\s+(?:prior\s+)?notice\b",
    r"\bwithout\s+(?:prior\s+)?notice\s+or\s+(?:tenant\s+)?consent\b",
    r"\bwear\s+and\s+tear\b",
    r"\bwithout\s+cause,?\s+notice,?\s+or\s+cure\s+period\b",
    r"\bdisconnect\b|\bcut\s*off\b|\binterruption\s+of\s+essential\s+services\b",
    r"\bchange\s+locks\b|\bremove\s+belongings\b|\bpeaceable\s+entry\b",
    r"\bstructural\s+repairs\b|\broof,?\s+foundation\b",
    r"\bsole\s+discretion\s+without\s+(?:providing\s+)?(?:written\s+)?evidence\b",
    r"\blandlord\s+shall\s+bear\s+no\s+liability\b"
]


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _get_appendix_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        "AppendixDocTitle", parent=styles["Title"],
        fontSize=20, textColor=NAVY, alignment=TA_CENTER,
        spaceAfter=14, fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "AppendixHeading", parent=styles["Heading1"],
        fontSize=14, textColor=NAVY, spaceBefore=14, spaceAfter=8,
        fontName="Helvetica-Bold", borderPadding=3
    ))
    styles.add(ParagraphStyle(
        "AppendixSubHeading", parent=styles["Heading2"],
        fontSize=11, textColor=DARK_GRAY, spaceBefore=8, spaceAfter=4,
        fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "AppendixBody", parent=styles["Normal"],
        fontSize=9, textColor=BLACK, alignment=TA_JUSTIFY,
        spaceAfter=5, leading=13
    ))
    styles.add(ParagraphStyle(
        "AppendixBodyBullet", parent=styles["Normal"],
        fontSize=9, textColor=BLACK, alignment=TA_LEFT,
        spaceAfter=5, leading=13
    ))
    styles.add(ParagraphStyle(
        "AppendixLegend", parent=styles["Normal"],
        fontSize=8.5, textColor=DARK_GRAY, spaceBefore=4, spaceAfter=8, leading=12
    ))
    return styles


def _generate_appendix_pdf(risk_data: dict, filename: str) -> bytes:
    """
    Generates the concise 3-section appendix PDF:
    1. Executive Summary (with compact underline legend)
    2. Risk Dimension Scores
    3. Recommendations
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title=f"LawLens Analysis Appendix - {filename}"
    )
    styles = _get_appendix_styles()
    story = []

    overall_score = risk_data.get("overall_score", 0)
    risk_band = risk_data.get("risk_band", "LOW")
    doc_type = risk_data.get("document_type", "General Legal Contract")
    dims = risk_data.get("dimensions", {})
    clauses = risk_data.get("clauses", [])
    red_flags = risk_data.get("red_flags", [])

    total_ext = risk_data.get("total_extracted_clauses", len(clauses))
    total_ana = risk_data.get("total_analyzed_clauses", len(clauses))
    mod_cnt = risk_data.get("moderate_risk_count", sum(1 for c in clauses if _get_band(c) == "MODERATE"))
    elev_cnt = risk_data.get("elevated_risk_count", sum(1 for c in clauses if _get_band(c) == "ELEVATED"))
    high_cnt = risk_data.get("high_risk_count", sum(1 for c in clauses if _get_band(c) == "HIGH"))
    crit_cnt = risk_data.get("critical_risk_count", sum(1 for c in clauses if _get_band(c) in ("VERY_HIGH", "CRITICAL")))
    risk_bearing = risk_data.get("risk_bearing_clauses_count", crit_cnt + high_cnt + elev_cnt + mod_cnt)
    if risk_bearing != (crit_cnt + high_cnt + elev_cnt + mod_cnt):
        risk_bearing = crit_cnt + high_cnt + elev_cnt + mod_cnt
    low_cnt = risk_data.get("low_risk_count", max(0, total_ana - risk_bearing))

    # Header / Title
    story.append(Paragraph("Contract Risk Analysis Appendix", styles["AppendixDocTitle"]))
    story.append(Spacer(1, 8))

    # ── Section 1: Executive Summary ──
    story.append(Paragraph("1. Executive Summary", styles["AppendixHeading"]))
    
    legend_html = (
        '<b>Contract Annotation Legend:</b>&nbsp;&nbsp;'
        '<font color="#DC2626"><b>[===] Red Underline</b></font> = High / Critical Risk (60-100)&nbsp;&nbsp;|&nbsp;&nbsp;'
        '<font color="#F59E0B"><b>[===] Orange Underline</b></font> = Moderate / Elevated Risk (30-59)&nbsp;&nbsp;|&nbsp;&nbsp;'
        '<i>Unmarked Text = Standard / Low Risk (0-29)</i>'
    )
    story.append(Paragraph(legend_html, styles["AppendixLegend"]))

    numbered_sections = set()
    for c in clauses:
        sec = c.get("section_number") if isinstance(c, dict) else getattr(c, "section_number", None)
        if sec:
            numbered_sections.add(sec)

    sec_context = f" across {len(numbered_sections)} numbered sections" if numbered_sections else ""
    summary_text = (
        f"This legal risk appendix summarizes the automated evaluation of <b>{_clean_str(filename)}</b> "
        f"({_clean_str(doc_type)}). Out of <b>{total_ana}</b> evaluated contractual provisions{sec_context}, "
        f"the document received an overall calibrated risk score of <b>{overall_score}/100</b> ({risk_band}). "
        f"A total of <b>{risk_bearing}</b> provisions were identified as carrying moderate to elevated/critical risk, "
        f"comprising {crit_cnt + high_cnt} high/critical risk provisions, {elev_cnt + mod_cnt} moderate/elevated provisions, "
        f"and {low_cnt} baseline low-risk provisions."
    )
    story.append(Paragraph(summary_text, styles["AppendixBody"]))

    scoring_explanation = risk_data.get("scoring_explanation")
    if scoring_explanation:
        story.append(Paragraph(f"<i><b>Scoring Calibration:</b> {scoring_explanation}</i>", styles["AppendixLegend"]))

    # Principal exposure & contractual concerns
    concerns = []
    if red_flags:
        for rf in red_flags[:3]:
            concern = rf.get("concern") if isinstance(rf, dict) else getattr(rf, "concern", "")
            why = rf.get("why_flagged") if isinstance(rf, dict) else getattr(rf, "why_flagged", "")
            if concern or why:
                concerns.append(f"<b>{_clean_str(why)}:</b> {_clean_str(concern)}")

    if concerns:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Principal Contractual Concerns:</b>", styles["AppendixSubHeading"]))
        for c_text in concerns:
            story.append(Paragraph(f"- {c_text}", styles["AppendixBodyBullet"]))
    else:
        story.append(Paragraph(
            "<b>Principal Exposure:</b> Standard commercial terms observed without immediate unmitigated default triggers.",
            styles["AppendixBody"]
        ))

    story.append(Spacer(1, 10))

    # ── Section 2: Risk Dimension Scores ──
    story.append(Paragraph("2. Risk Dimension Scores", styles["AppendixHeading"]))
    
    dim_names = [
        ("Financial Exposure", "financial_exposure"),
        ("Termination Risk", "termination"),
        ("Liability Risk", "liability"),
        ("Ambiguity Risk", "ambiguity"),
        ("Missing Protections", "missing_protections"),
        ("Temporal Consistency", "temporal_consistency"),
    ]
    
    dim_data = [["Risk Dimension", "Score", "Normalized Rating", "Exposure Level"]]
    for label, key in dim_names:
        score = dims.get(key, 0) if isinstance(dims, dict) else getattr(dims, key, 0)
        if score <= 20:
            rating = "Low"
            status = "Minimal Exposure"
        elif score <= 40:
            rating = "Moderate"
            status = "Standard Commercial Terms"
        elif score <= 60:
            rating = "Elevated"
            status = "Heightened Exposure / Caution"
        elif score <= 80:
            rating = "High"
            status = "Substantial Risk Exposure"
        else:
            rating = "Critical"
            status = "Severe Risk / Immediate Review"
        dim_data.append([label, f"{score}/100", rating, status])

    dim_table = Table(dim_data, colWidths=[140, 65, 95, 140])
    dim_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (2, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
    ]))
    story.append(dim_table)
    story.append(Spacer(1, 12))

    # ── Section 3: Recommendations ──
    story.append(Paragraph("3. Recommendations", styles["AppendixHeading"]))
    
    recs = []
    seen_recs = set()

    # Priority 1: Extract targeted recommendations directly from validated red flags
    if red_flags:
        for rf in red_flags:
            c_title = (
                (rf.get("display_title") or rf.get("clause_title"))
                if isinstance(rf, dict)
                else (getattr(rf, "display_title", None) or getattr(rf, "clause_title", None) or "")
            )
            rec_text = rf.get("recommendation") if isinstance(rf, dict) else getattr(rf, "recommendation", "")
            if not rec_text:
                rec_text = rf.get("what_to_check") if isinstance(rf, dict) else getattr(rf, "what_to_check", "")
            if rec_text and rec_text not in seen_recs:
                seen_recs.add(rec_text)
                if c_title:
                    recs.append(f"<b>{_clean_str(c_title)}:</b> {_clean_str(rec_text)}")
                else:
                    recs.append(_clean_str(rec_text))

    # Priority 2: Extract from risk-bearing clauses via taxonomy
    from app.risk.taxonomy import detect_clause_risks
    for c in clauses:
        band = _get_band(c)
        if band in ("ELEVATED", "HIGH", "VERY_HIGH"):
            c_text = c.get("text", "") if isinstance(c, dict) else getattr(c, "text", "")
            c_type = c.get("clause_type", "general") if isinstance(c, dict) else getattr(c, "clause_type", "general")
            c_id = c.get("clause_id", "Clause") if isinstance(c, dict) else getattr(c, "clause_id", "Clause")
            display_title = (
                c.get("display_title") if isinstance(c, dict) else getattr(c, "display_title", None)
            )
            c_title = display_title or f"Clause {c_id.replace('clause_', '')} - {c_type.title()}"

            for f in detect_clause_risks(c_text, c_type):
                f_rec = f.get("recommendation", "")
                if f_rec and f_rec not in seen_recs:
                    seen_recs.add(f_rec)
                    recs.append(f"<b>{_clean_str(c_title)}:</b> {_clean_str(f_rec)}")

    if not recs:
        recs = [
            "Maintain signed counterparts and store executed agreements securely.",
            "Verify that milestones and payment dates align with operational capacity.",
            "Confirm governing law and dispute jurisdiction clauses are mutually acceptable."
        ]

    for i, r_text in enumerate(recs[:15], 1):
        story.append(Paragraph(f"<b>{i}.</b> {_clean_str(r_text)}", styles["AppendixBody"]))

    doc.build(story)
    return buffer.getvalue()


def _get_band(clause: Any) -> str:
    if isinstance(clause, dict):
        return (clause.get("risk_band") or "LOW").upper()
    return (getattr(clause, "risk_band", "LOW") or "LOW").upper()


def _extract_risky_spans(clause_text: str) -> List[str]:
    """
    Finds the exact smallest risky phrase(s) inside a clause using the centralized taxonomy.
    Falls back to regex patterns and sentence splitting if needed.
    """
    from app.risk.taxonomy import detect_clause_risks
    findings = detect_clause_risks(clause_text)
    spans = []

    for f in findings:
        for ph in f.get("all_matched_phrases", []):
            if ph and len(ph) >= 5 and ph not in spans:
                spans.append(ph)
        phrase = f.get("matched_phrase")
        if not phrase:
            s, e = f.get("span_start", 0), f.get("span_end", 0)
            if e > s:
                phrase = clause_text[s:e].strip()
        if phrase and len(phrase) >= 5 and phrase not in spans:
            spans.append(phrase)

    if spans:
        return spans

    matches = []
    for pat in RISKY_PATTERNS:
        for m in re.finditer(pat, clause_text, re.IGNORECASE):
            matched_span = m.group(0).strip()
            if len(matched_span) >= 5 and matched_span not in matches:
                matches.append(matched_span)
    
    if matches:
        return matches

    sentences = [s.strip() for s in re.split(r"[.\n]", clause_text) if len(s.strip()) > 10]
    if sentences:
        return [sentences[0]]
    return [clause_text.strip()]


# ─── PDF PROCESSING PIPELINE ───

def annotate_pdf_document(original_pdf_bytes: bytes, risk_data: dict, filename: str) -> bytes:
    """
    Annotates existing PDF pages with red / orange vector underline annotations
    beneath risky clause text and appends the 3-section appendix.
    """
    doc = fitz.open(stream=original_pdf_bytes, filetype="pdf")
    clauses = risk_data.get("clauses", [])

    for clause in clauses:
        band = _get_band(clause)
        score = clause.get("risk_score", 0) if isinstance(clause, dict) else getattr(clause, "risk_score", 0)
        
        # Unified severity thresholds:
        # High/Critical (60-100) -> Red
        # Moderate/Elevated (30-59) -> Orange
        # Low (0-29) -> No underline
        if band in ("HIGH", "VERY_HIGH", "CRITICAL") or score >= 60:
            stroke_rgb = RED_RGB
        elif band in ("MODERATE", "ELEVATED", "MEDIUM") or (30 <= score < 60):
            stroke_rgb = ORANGE_RGB
        else:
            continue

        clause_text = clause.get("text", "") if isinstance(clause, dict) else getattr(clause, "text", "")
        if not clause_text or len(clause_text.strip()) < 5:
            continue

        page_num = clause.get("page_number") if isinstance(clause, dict) else getattr(clause, "page_number", None)
        risky_spans = _extract_risky_spans(clause_text)

        for span in risky_spans:
            annotated = False
            # 1. Target designated page first if valid (1-indexed)
            if page_num is not None and isinstance(page_num, int) and 1 <= page_num <= len(doc):
                target_page = doc[page_num - 1]
                rects = target_page.search_for(span)
                if not rects:
                    norm_span = " ".join(span.split())
                    rects = target_page.search_for(norm_span)
                if rects:
                    for r in rects:
                        annot = target_page.add_underline_annot(r)
                        annot.set_colors(stroke=stroke_rgb)
                        annot.update()
                    annotated = True

            # 2. If not found on designated page, search across entire document
            if not annotated:
                for page in doc:
                    rects = page.search_for(span)
                    if not rects:
                        norm_span = " ".join(span.split())
                        rects = page.search_for(norm_span)
                    if rects:
                        for r in rects:
                            annot = page.add_underline_annot(r)
                            annot.set_colors(stroke=stroke_rgb)
                            annot.update()

    # Append the 3-section appendix PDF
    appendix_bytes = _generate_appendix_pdf(risk_data, filename)
    appendix_doc = fitz.open(stream=appendix_bytes, filetype="pdf")
    doc.insert_pdf(appendix_doc)

    out_buffer = io.BytesIO()
    doc.save(out_buffer)
    doc.close()
    appendix_doc.close()
    return out_buffer.getvalue()


# ─── DOCX PROCESSING PIPELINE ───

def _underline_docx_runs(paragraph: Any, target_phrase: str, color_hex: str) -> bool:
    """
    Splits paragraph runs to underline the target_phrase in color_hex without
    altering any paragraph formatting, fonts, spacing, or text.
    Handles multiple occurrences within the same paragraph and preserves existing underlines.
    """
    p_text = paragraph.text
    target_lower = target_phrase.lower()
    if target_lower not in p_text.lower():
        return False

    runs = list(paragraph.runs)
    if not runs:
        return False

    # Find all occurrences of target_phrase in paragraph.text
    matches = []
    start = 0
    while True:
        pos = p_text.lower().find(target_lower, start)
        if pos == -1:
            break
        matches.append((pos, pos + len(target_phrase)))
        start = pos + len(target_phrase)

    if not matches:
        return False

    offsets = []
    curr = 0
    for r in runs:
        offsets.append((curr, curr + len(r.text)))
        curr += len(r.text)

    def get_match_overlap(s, e):
        for m_s, m_e in matches:
            if not (e <= m_s or s >= m_e):
                return m_s, m_e
        return None

    new_runs_data = []
    for r, (r_start, r_end) in zip(runs, offsets):
        overlap = get_match_overlap(r_start, r_end)
        if not overlap:
            new_runs_data.append((r.text, r, False))
        else:
            m_s, m_e = overlap
            if r_start >= m_s and r_end <= m_e:
                new_runs_data.append((r.text, r, True))
            else:
                if r_start < m_s:
                    prefix = r.text[:m_s - r_start]
                    if prefix:
                        new_runs_data.append((prefix, r, False))
                mid_start = max(0, m_s - r_start)
                mid_end = min(len(r.text), end_idx - r_start if 'end_idx' in locals() else m_e - r_start)
                mid = r.text[mid_start:mid_end]
                if mid:
                    new_runs_data.append((mid, r, True))
                if r_end > m_e:
                    suffix = r.text[m_e - r_start:]
                    if suffix:
                        new_runs_data.append((suffix, r, False))

    from docx.oxml import parse_xml
    from copy import deepcopy
    p_elem = paragraph._p
    for r in runs:
        p_elem.remove(r._r)

    for text, proto_run, should_u in new_runs_data:
        new_r = paragraph.add_run(text)
        try:
            if proto_run.font.name:
                new_r.font.name = proto_run.font.name
            if proto_run.font.size:
                new_r.font.size = proto_run.font.size
            new_r.bold = proto_run.bold
            new_r.italic = proto_run.italic
        except Exception:
            pass

        existing_u = proto_run._r.xpath('./w:rPr/w:u')
        if should_u:
            rPr = new_r._r.get_or_add_rPr()
            u_elem = parse_xml(
                f'<w:u xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:val="single" w:color="{color_hex}"/>'
            )
            rPr.append(u_elem)
        elif existing_u:
            rPr = new_r._r.get_or_add_rPr()
            rPr.append(deepcopy(existing_u[0]))

    return True


def _convert_docx_to_pdf_win32(docx_path: str, pdf_path: str) -> bool:
    """Converts DOCX to PDF using native Microsoft Word automation."""
    word = None
    w_doc = None
    try:
        import win32com.client
        import pythoncom
        try:
            pythoncom.CoInitialize()
        except Exception:
            pass
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        abs_docx = os.path.abspath(docx_path)
        abs_pdf = os.path.abspath(pdf_path)
        w_doc = word.Documents.Open(abs_docx, ReadOnly=True)
        w_doc.SaveAs(abs_pdf, FileFormat=17)  # wdFormatPDF = 17
        w_doc.Close(SaveChanges=0)
        w_doc = None
        word.Quit(SaveChanges=0)
        word = None
        return True
    except Exception as e:
        logger.error(f"win32com Word conversion failed: {e}")
        return False
    finally:
        if w_doc is not None:
            try:
                w_doc.Close(SaveChanges=0)
            except Exception:
                pass
            del w_doc
        if word is not None:
            try:
                word.Quit(SaveChanges=0)
            except Exception:
                pass
            del word
        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except Exception:
            pass


def annotate_docx_document(original_docx_bytes: bytes, risk_data: dict, filename: str) -> bytes:
    """
    Annotates original DOCX document with colored underlines on risky clauses,
    converts to PDF via Word/LibreOffice, and appends the 3-section appendix.
    """
    import docx

    temp_dir = tempfile.mkdtemp(prefix="lawlens_export_")
    try:
        in_docx_path = os.path.join(temp_dir, "contract_input.docx")
        with open(in_docx_path, "wb") as f:
            f.write(original_docx_bytes)

        doc = docx.Document(in_docx_path)
        clauses = risk_data.get("clauses", [])

        # Iterate through clauses and apply underlines
        for clause in clauses:
            band = _get_band(clause)
            score = clause.get("risk_score", 0) if isinstance(clause, dict) else getattr(clause, "risk_score", 0)

            if band in ("HIGH", "VERY_HIGH", "CRITICAL") or score >= 60:
                color_hex = RED_HEX
            elif band in ("MODERATE", "ELEVATED", "MEDIUM") or (30 <= score < 60):
                color_hex = ORANGE_HEX
            else:
                continue
            clause_text = clause.get("text", "") if isinstance(clause, dict) else getattr(clause, "text", "")
            if not clause_text or len(clause_text.strip()) < 5:
                continue

            risky_spans = _extract_risky_spans(clause_text)

            for span in risky_spans:
                # Check all paragraphs in document body
                for p in doc.paragraphs:
                    if span.lower() in p.text.lower():
                        _underline_docx_runs(p, span, color_hex)

                # Check all table cells
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for p in cell.paragraphs:
                                if span.lower() in p.text.lower():
                                    _underline_docx_runs(p, span, color_hex)

        annotated_docx_path = os.path.join(temp_dir, "contract_annotated.docx")
        doc.save(annotated_docx_path)

        annotated_pdf_path = os.path.join(temp_dir, "contract_annotated.pdf")
        converted = _convert_docx_to_pdf_win32(annotated_docx_path, annotated_pdf_path)

        if not converted or not os.path.exists(annotated_pdf_path):
            raise RuntimeError("DOCX to PDF conversion failed. Microsoft Word or LibreOffice required.")

        with open(annotated_pdf_path, "rb") as f:
            pdf_bytes = f.read()

        # Two-layer defense: Apply PyMuPDF vector underline annotations directly to the PDF pages.
        # This guarantees 100% visible vector underlines across all pages even if Word styling differed.
        contract_pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
        for clause in clauses:
            band = _get_band(clause)
            score = clause.get("risk_score", 0) if isinstance(clause, dict) else getattr(clause, "risk_score", 0)
            if band in ("HIGH", "VERY_HIGH", "CRITICAL") or score >= 60:
                stroke_rgb = RED_RGB
            elif band in ("MODERATE", "ELEVATED", "MEDIUM") or (30 <= score < 60):
                stroke_rgb = ORANGE_RGB
            else:
                continue

            clause_text = clause.get("text", "") if isinstance(clause, dict) else getattr(clause, "text", "")
            if not clause_text or len(clause_text.strip()) < 5:
                continue

            risky_spans = _extract_risky_spans(clause_text)
            for span in risky_spans:
                for page in contract_pdf:
                    rects = page.search_for(span)
                    if not rects:
                        norm_span = " ".join(span.split())
                        rects = page.search_for(norm_span)
                    if rects:
                        for r in rects:
                            annot = page.add_underline_annot(r)
                            annot.set_colors(stroke=stroke_rgb)
                            annot.update()

        # Append the 3-section appendix PDF
        appendix_bytes = _generate_appendix_pdf(risk_data, filename)
        appendix_pdf = fitz.open(stream=appendix_bytes, filetype="pdf")
        contract_pdf.insert_pdf(appendix_pdf)

        out_buffer = io.BytesIO()
        contract_pdf.save(out_buffer)
        contract_pdf.close()
        appendix_pdf.close()
        return out_buffer.getvalue()

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def export_annotated_contract(file_bytes: bytes, filename: str, risk_data: dict) -> bytes:
    """
    Main export dispatcher:
    Preserves uploaded document layout, applies red/orange underlines,
    and appends exactly 3 appendix sections.
    """
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""

    if ext == ".pdf":
        return annotate_pdf_document(file_bytes, risk_data, filename)
    elif ext in (".docx", ".doc"):
        return annotate_docx_document(file_bytes, risk_data, filename)
    else:
        # Fallback for plain text: Convert text to clean PDF first, then annotate
        temp_pdf = fitz.open()
        page = temp_pdf.new_page(width=595, height=842)
        text_content = file_bytes.decode("utf-8", errors="replace")
        page.insert_text(fitz.Point(50, 50), text_content[:2000], fontsize=10)
        temp_bytes = temp_pdf.tobytes()
        temp_pdf.close()
        return annotate_pdf_document(temp_bytes, risk_data, filename)

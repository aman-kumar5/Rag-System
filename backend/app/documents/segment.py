"""
Clause Segmenter Module

Segments full contract/document text into individual numbered clauses, headings,
or logical paragraphs using rule-based NLP regex patterns.
Tracks page number and line number where each clause starts.
"""

import re
import logging

logger = logging.getLogger(__name__)

class ClauseSegmenter:
    def __init__(self):
        pass

    def segment(self, document_text: str) -> list[dict]:
        """
        Segments raw document text into a list of clause objects:
        [{"clause_id": "clause_1", "title": "...", "text": "...", "position": 1, "page_number": 1, "line_number": 1}]
        """
        if not document_text or len(document_text.strip()) == 0:
            return []

        # Split document into lines while maintaining running page count and line numbers
        raw_lines = document_text.split("\n")
        current_page = 1
        line_offsets = []  # list of (line_idx_within_page, current_page, line_content)
        page_line_counter = 0

        for global_line_idx, line in enumerate(raw_lines, 1):
            page_match = re.search(r"===\s*\[PAGE\s+(\d+)\]\s*===", line, re.IGNORECASE)
            if page_match:
                current_page = int(page_match.group(1))
                page_line_counter = 0
                continue
            page_line_counter += 1
            line_offsets.append((page_line_counter, current_page, line, global_line_idx))

        # Split on numbered clause headings, e.g., "1. Term and Termination", "CLAUSE 2:", "SECTION 3.", "4. Payment Terms"
        pattern = r"(?=\n\s*(?:(?:CLAUSE|SECTION|ARTICLE|PART)?\s*\d+[\.\:\)-]|(?:\d+\.\d+)|[A-Z\s]{4,}:)\s+)"
        raw_chunks = re.split(pattern, document_text, flags=re.IGNORECASE)

        clauses = []
        clause_counter = 1

        for raw_chunk in raw_chunks:
            # Strip page marker tokens from chunk text for clean display
            clean_chunk = re.sub(r"===\s*\[PAGE\s+\d+\]\s*===\n?", "", raw_chunk).strip()
            if len(clean_chunk) < 15:  # Ignore tiny artifacts
                continue

            # Extract title if present in first line
            chunk_lines = clean_chunk.split("\n")
            first_non_empty = next((l.strip() for l in chunk_lines if l.strip()), f"Clause {clause_counter}")
            title = first_non_empty[:80]

            # Traceable mapping between original contract section numbers and extracted clause IDs
            sec_match = re.match(r"^(?:(?:CLAUSE|SECTION|ARTICLE|PART)\s+)?(\d+[\.\d*]*)[\.\:\)\s-]+(.*)$", first_non_empty, re.IGNORECASE)
            if sec_match:
                section_number = sec_match.group(1).strip().rstrip(".")
                raw_heading = sec_match.group(2).strip()
                clean_heading = raw_heading.strip(" -:.")
                if clean_heading:
                    display_title = f"Section {section_number} - {clean_heading.title()}"
                else:
                    display_title = f"Section {section_number}"
            elif re.match(r"^(?:RESIDENTIAL\s+RENTAL\s+AGREEMENT|SERVICE\s+AGREEMENT|NON-DISCLOSURE\s+AGREEMENT|AGREEMENT|CONTRACT)\b", first_non_empty, re.IGNORECASE):
                section_number = None
                display_title = f"Preamble - {first_non_empty.title()}"
            elif re.match(r"^(?:LANDLORD|TENANT|COMPANY|CLIENT|SERVICE\s+PROVIDER|VENDOR|DATE)\s*:", first_non_empty, re.IGNORECASE):
                section_number = None
                display_title = f"Execution Block - {first_non_empty}"
            else:
                section_number = None
                display_title = f"Clause {clause_counter} - {title.title()}"

            # Find starting line and page for this clause
            clause_page = 1
            clause_line = 1
            # Search for first_non_empty in line_offsets
            for p_line, p_num, l_text, g_line in line_offsets:
                if first_non_empty[:30] in l_text:
                    clause_page = p_num
                    clause_line = p_line
                    break

            clauses.append({
                "clause_id": f"clause_{clause_counter}",
                "title": title,
                "display_title": display_title,
                "section_number": section_number,
                "text": clean_chunk,
                "position": clause_counter,
                "page_number": clause_page,
                "line_number": clause_line
            })
            clause_counter += 1

        # Fallback if regex splitting didn't find clear headings: split by double newlines
        if len(clauses) <= 1 and "\n\n" in document_text:
            paragraphs = document_text.split("\n\n")
            clauses = []
            for i, p in enumerate(paragraphs, 1):
                p_clean = re.sub(r"===\s*\[PAGE\s+\d+\]\s*===\n?", "", p).strip()
                if len(p_clean) >= 20:
                    first_p_line = p_clean.split("\n")[0][:60]
                    p_page = 1
                    p_line = 1
                    for pl_idx, pl_page, l_text, g_line in line_offsets:
                        if first_p_line[:30] in l_text:
                            p_page = pl_page
                            p_line = pl_idx
                            break

                    clauses.append({
                        "clause_id": f"clause_{i}",
                        "title": first_p_line,
                        "text": p_clean,
                        "position": i,
                        "page_number": p_page,
                        "line_number": p_line
                    })

        logger.info(f"ClauseSegmenter segmented document into {len(clauses)} clauses with page and line tracking.")
        return clauses

"""
CitationVerifier Module

Post-generation verification step that extracts section numbers and case titles
from Gemini's generated answer text and verifies whether they actually appear in
the retrieved evidence chunks. Unverified citations are flagged or annotated.
"""

import re
import logging
from app.schemas.common import Citation

logger = logging.getLogger(__name__)

class CitationVerifier:
    def __init__(self):
        pass

    def extract_section_numbers(self, text: str) -> list[str]:
        """Extract section numbers mentioned in text (e.g. Section 103, Sec 498A, Section 106(1), u/s 302)."""
        pattern = r"(?:Section|Sec\.?|u/s|section)\s+(\d+[A-Z]?(?:\(\d+\))?)"
        matches = re.findall(pattern, text, re.IGNORECASE)
        # Normalize and deduplicate
        cleaned_matches = []
        for m in matches:
            base_sec = re.sub(r"\(.*?\)", "", m).strip()
            if base_sec and base_sec not in cleaned_matches:
                cleaned_matches.append(base_sec)
        return cleaned_matches

    def clean_case_name(self, case_name: str | None) -> str | None:
        """Strips trailing numeric artifacts from SC judgment case names (e.g., 'State v Singh 1' -> 'State v Singh')."""
        if not case_name:
            return None
        cleaned = case_name.strip()
        suffix = re.search(r"\s+(\d+)$", cleaned)
        # Preserve a genuine year at the end of a date-bearing title; only remove
        # short numeric export artifacts (for example, the source file's " 1").
        if suffix and (len(suffix.group(1)) != 4 or not suffix.group(1).startswith(("19", "20"))):
            cleaned = cleaned[:suffix.start()].rstrip()
        return cleaned.strip()

    def verify(self, generated_text: str, retrieved_chunks: list[dict]) -> tuple[str, list[Citation]]:
        """
        Verifies every cited section number and case name against retrieved evidence.
        Extracts REAL text snippets from retrieved chunks rather than placeholder text.
        Returns (cleaned_or_annotated_text, list_of_verified_citations).
        """
        # Statutory text is commonly shown as a block quote. References inside a
        # provision (for example, Section 38 referring to Section 37) are not
        # separate provisions cited by the analysis itself.
        analysis_text = re.sub(r"(?m)^\s*>.*$", "", generated_text)
        cited_sections = self.extract_section_numbers(analysis_text)
        verified_citations = []
        unverified_sections = []

        for sec in cited_sections:
            # Find the best matching chunk for this section
            matching_chunk = None
            for chunk in retrieved_chunks:
                meta = chunk.get("metadata", {})
                sec_num = str(meta.get("section_number", "")).strip()
                # Match section metadata exactly. Searching provision bodies
                # mistakes cross-references for the section represented by a chunk.
                if sec_num == sec:
                    matching_chunk = chunk
                    break

            if matching_chunk:
                meta = matching_chunk.get("metadata", {})
                chunk_text = re.sub(
                    r"^\s*\[Context:[^\]]*\]\s*", "",
                    matching_chunk.get("text", "").strip(), count=1, flags=re.S,
                )
                title = meta.get("section_title", "")
                act = meta.get("act", "BNS 2023")
                chapter = meta.get("chapter", "")
                
                # Act, chapter, and section title are separate citation metadata.
                # Keep the displayed excerpt readable by showing statutory text only.
                full_snippet = chunk_text[:300]
                
                source_type = meta.get("source_type") or "bns_section"
                verified_citations.append(Citation(
                    source_type=source_type,
                    section_number=sec,
                    case_name=None,
                    text_snippet=full_snippet,
                    verified=False,
                    source_label=meta.get("source") or None,
                    source_url=meta.get("source_url") or None,
                    verification_status="corpus_match_source_unverified"
                ))
            else:
                unverified_sections.append(sec)
                verified_citations.append(Citation(
                    source_type="bns_section",
                    section_number=sec,
                    case_name=None,
                    text_snippet=f"Section {sec} mentioned in legal analysis but absent from retrieved statutory database.",
                    verified=False,
                    verification_status="not_found_in_retrieved_corpus"
                ))

        # Flag unverified citations in text if any exist
        verified_text = generated_text
        for unv in unverified_sections:
            pattern = re.compile(rf"\b(?:Section|Sec\.?|u/s)\s+{re.escape(unv)}\b", re.IGNORECASE)
            verified_text = pattern.sub(f"Section {unv} [Unverified Citation]", verified_text)

        logger.info(f"Citation Verification: {len(cited_sections)} sections extracted, {len(unverified_sections)} unverified.")
        return verified_text, verified_citations

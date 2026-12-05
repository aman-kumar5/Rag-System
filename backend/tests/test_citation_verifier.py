"""
Test suite for CitationVerifier — Bug 4 & Bug 6 regression tests.
"""

from app.generation.citation_verifier import CitationVerifier


verifier = CitationVerifier()


def test_corpus_match_citation_uses_real_snippet_without_claiming_source_verification():
    """A database text match is grounding evidence, not independent source verification."""
    generated = "Under Section 106, causing death by negligence is punishable."
    chunks = [
        {
            "text": "106. Causing death by negligence.—(1) Whoever causes death of any person by doing any rash or negligent act...",
            "metadata": {
                "section_number": "106",
                "section_title": "Causing death by negligence",
                "act": "BNS 2023",
                "chapter": "CHAPTER VI OF OFFENCES AFFECTING THE HUMAN BODY",
                "source_type": "bns_section"
            }
        }
    ]
    _, citations = verifier.verify(generated, chunks)
    assert len(citations) >= 1

    sec_106_cit = next((c for c in citations if c.section_number == "106"), None)
    assert sec_106_cit is not None
    assert sec_106_cit.verified is False
    assert sec_106_cit.verification_status == "corpus_match_source_unverified"
    # Must NOT contain the old placeholder text
    assert "verified from statutory evidence" not in sec_106_cit.text_snippet
    # Must contain actual chunk text
    assert "Causing death by negligence" in sec_106_cit.text_snippet
    assert "106" in sec_106_cit.text_snippet


def test_unverified_citation_has_descriptive_message():
    """Unverified citations should have a clear message, not the old placeholder."""
    generated = "Under Section 999, something unusual is mentioned."
    chunks = [
        {
            "text": "106. Causing death by negligence...",
            "metadata": {"section_number": "106", "act": "BNS 2023", "source_type": "bns_section"}
        }
    ]
    _, citations = verifier.verify(generated, chunks)
    sec_999_cit = next((c for c in citations if c.section_number == "999"), None)
    assert sec_999_cit is not None
    assert sec_999_cit.verified is False
    assert "mentioned by AI but unverified" not in sec_999_cit.text_snippet  # old msg removed
    assert "absent from retrieved" in sec_999_cit.text_snippet


def test_clean_case_name_strips_trailing_digits():
    """BUG 6 FIX: Case names like 'State of Punjab v Singh 1' should become 'State of Punjab v Singh'."""
    assert verifier.clean_case_name("State of Punjab v Singh 1") == "State of Punjab v Singh"
    assert verifier.clean_case_name("Raju vs State of MP 23") == "Raju vs State of MP"
    assert verifier.clean_case_name("Simple Case Name") == "Simple Case Name"
    assert verifier.clean_case_name(None) is None
    assert verifier.clean_case_name("") is None


def test_clean_case_name_preserves_trailing_decision_year():
    title = "The State Of Madhya Pradesh vs Shyamlal on 20 March, 2025"
    assert verifier.clean_case_name(title) == title


def test_citation_snippet_shows_statutory_text_without_context_wrapper():
    """Metadata belongs in citation labels; the excerpt should remain readable."""
    generated = "Section 281 deals with rash driving."
    chunks = [
        {
            "text": "281. Rash driving or riding on a public way.—Whoever drives any vehicle...",
            "metadata": {
                "section_number": "281",
                "section_title": "Rash driving or riding on a public way",
                "act": "BNS 2023",
                "chapter": "CHAPTER XV",
                "source_type": "bns_section"
            }
        }
    ]
    _, citations = verifier.verify(generated, chunks)
    sec_281_cit = next((c for c in citations if c.section_number == "281"), None)
    assert sec_281_cit is not None
    assert "[Context:" not in sec_281_cit.text_snippet
    assert sec_281_cit.text_snippet.startswith("281.")


def test_statutory_cross_reference_is_not_misread_as_a_retrieved_section():
    generated = (
        "**Section 38, BNS 2023 — Private defence**\n\n"
        "> Section 38 operates under the restrictions specified in Section 37."
    )
    chunks = [{
        "text": "[Context: This section is from BNS 2023. Covers Section 38.] "
                "38. Private defence under the restrictions specified in Section 37.",
        "metadata": {
            "section_number": "38", "section_title": "Private defence", "act": "BNS 2023",
            "source_type": "bns_section",
        },
    }]
    _, citations = verifier.verify(generated, chunks)
    assert [citation.section_number for citation in citations] == ["38"]
    assert "[Context:" not in citations[0].text_snippet
    assert citations[0].text_snippet.startswith("38.")

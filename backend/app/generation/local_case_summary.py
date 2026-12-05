"""Fast, extractive summaries for local judgment records (no external model call)."""

import re


_SECTION_CONTEXT = re.compile(r"^\s*\[Context:[^\]]*\]\s*", re.IGNORECASE)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=(?:[A-Z0-9\"'(]))")

_FACT_CUES = re.compile(
    r"\b(?:facts? (?:of|giving rise)|brief facts|background|prosecution case|"
    r"appellant (?:was|is|had|contends)|respondent (?:was|is|had)|"
    r"on \d{1,2} |incident|occurred|accused|deceased|victim|petition(?:er)?)\b",
    re.I,
)
_HOLDING_CUES = re.compile(
    r"\b(?:we (?:hold|find|conclude|are of the view)|the court (?:held|found|observed)|"
    r"we are unable to agree|held that|it is held|in our view|in view of (?:the |these )|accordingly|"
    r"therefore|we (?:allow|dismiss) (?:the )?(?:appeal|appeals)|we direct|"
    r"appeal is (?:allowed|dismissed)|appeals? (?:is |are )?(?:allowed|dismissed)|"
    r"petition is (?:allowed|dismissed)|impugned (?:judgment|order))\b",
    re.I,
)
_EVIDENCE_CUES = re.compile(
    r"\b(?:evidence|witness|\bP\.?W\.?\s*\d+|\bPW\s*\d+|exhibit|\bEx\.?\s*[A-Z0-9]|"
    r"FIR|medical|post.?mortem|forensic|report|record|testimony|statement|recovery|"
    r"income tax returns?|annex(?:ed|ure)|financial year|"
    r"proved|deposed|admitted|documentary|oral evidence)\b",
    re.I,
)
_PRECEDENT_CUES = re.compile(
    r"\b(?:we (?:hold|find|conclude)|we are unable to agree|held that|"
    r"the determination of .{0,100} must|the law is settled|it is well[- ]settled|"
    r"the principle .* is|(?:civil )?appeal is (?:allowed|dismissed)|"
    r"accordingly,? the appeal is (?:allowed|dismissed))\b",
    re.I,
)


def _sentences(source: str) -> list[str]:
    source = _SECTION_CONTEXT.sub("", source or "").replace("\ufffd", " ")
    # PDF text often prepends docket metadata to the first substantive paragraph.
    # Drop standalone court headings and case-administration lines before sentence
    # selection, so they cannot be mistaken for facts or the Court's reasoning.
    cleaned_lines = []
    for line in source.splitlines():
        normalized = re.sub(r"\s+", " ", line).strip()
        if not normalized:
            continue
        if re.match(
            r"^(?:IN THE SUPREME COURT|CIVIL APPEAL NO\.?|CRIMINAL APPEAL NO\.?|"
            r"SPECIAL LEAVE PETITION|WRIT PETITION|CORAM\b|PRESENT\b|AUTHOR\b|"
            r"REPORTABLE\b|NON[- ]REPORTABLE\b|J U D G M E N T\b|JUDGMENT\s*/\s*ORDER\b)",
            normalized,
            re.I,
        ):
            continue
        cleaned_lines.append(normalized)
    source = re.sub(r"\s+", " ", " ".join(cleaned_lines)).strip()
    candidates = _SENTENCE_SPLIT.split(source)
    return [sentence.strip(" \t\r\n;•") for sentence in candidates if len(sentence.strip()) >= 35]


def _select(
    sentences: list[str], cue: re.Pattern, *, reverse: bool = False, limit: int = 3,
    trim_to_cue: bool = False,
) -> str:
    indexes = range(len(sentences) - 1, -1, -1) if reverse else range(len(sentences))
    selected = []
    total = 0
    for index in indexes:
        sentence = sentences[index]
        cue_match = cue.search(sentence)
        if not cue_match:
            continue
        if trim_to_cue:
            sentence = sentence[cue_match.start():]
        # Court record snippets can contain unrelated case headnotes or website debris.
        if re.search(
            r"\b(?:click here|subscribe|copyright|indian kanoon|http[s]?://|"
            r"before we look into the facts of the separate cases|was a case in which|"
            r"reported in \d{4}|\(\d{4}\)\s+\d+\s+SCC|Ajay Babu|"
            r"branch manager|officer employee|employee of a bank|"
            r"calculation of compensation|compensation heads|time taken for disposal|"
            r"while determining the income .* therein had observed)\b",
            sentence,
            re.I,
        ):
            continue
        if len(sentence) > 700:
            sentence = sentence[:697].rsplit(" ", 1)[0] + "…"
        if total + len(sentence) > 1200:
            continue
        selected.append((index, sentence))
        total += len(sentence)
        if len(selected) >= limit:
            break
    selected.sort(key=lambda item: item[0])
    return " ".join(sentence for _, sentence in selected)


def summarize_judgment_locally(case_text: str) -> dict[str, str | list]:
    """Populate the four precedent cards with short verbatim source passages.

    This deliberately does not infer an outcome or synthesize a legal rule. When the
    source has no recognizable passage for a field, the empty value lets the UI say so.
    """
    sentences = _sentences(case_text)
    if not sentences:
        return {"facts": "", "holding": "", "key_evidence": "", "precedent_rule": "", "judicial_holdings": []}

    # Prefer the judgment's own facts paragraph; PDF table/header text before it
    # is frequently merged into the same extracted line by OCR/text extraction.
    facts_source = case_text or ""
    facts_anchor = re.search(r"\b(?:the\s+)?brief facts (?:of the case|giving rise)\b", facts_source, re.I)
    if facts_anchor:
        facts_source = facts_source[facts_anchor.start():]
        next_section = re.search(
            r"\n\s*(?:ISSUES?\s+FOR\s+CONSIDERATION|SUBMISSIONS?\s+OF|CONTENTIONS?\s+OF|JUDGMENT|REASONS?)\b",
            facts_source[150:], re.I,
        )
        if next_section:
            facts_source = facts_source[:150 + next_section.start()]
    facts_sentences = _sentences(facts_source)
    facts = _select(facts_sentences[: max(1, int(len(facts_sentences) * 0.65))], _FACT_CUES, limit=2)
    holding = _select(sentences, _HOLDING_CUES, reverse=True, limit=3, trim_to_cue=True)
    evidence = _select(sentences, _EVIDENCE_CUES, limit=3)
    # The takeaway is a short source excerpt from the court's own conclusion, not a
    # generated proposition about the case's precedential effect.
    takeaway = _select(sentences, _PRECEDENT_CUES, reverse=True, limit=2, trim_to_cue=True)

    return {
        "facts": facts,
        "holding": holding,
        "key_evidence": evidence,
        "precedent_rule": takeaway,
        "precedent_rule_evidence": takeaway,
        "holding_evidence": holding,
        "judicial_holdings": [],
    }

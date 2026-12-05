"""Deterministic, source-grounded formatting for the interactive legal query path."""

import re


def remove_answer_boilerplate(text: str) -> str:
    blocks = re.split(r"\n\s*\n", (text or "").strip())
    kept = []
    skip_next_paragraph = False
    targets = {"how to read this result", "supreme court judgment candidates"}
    for block in blocks:
        heading = re.sub(r"^#{1,6}\s*", "", block.strip()).strip().rstrip(":").lower()
        if heading in targets:
            skip_next_paragraph = True
            continue
        if skip_next_paragraph:
            skip_next_paragraph = False
            continue
        kept.append(block)
    return "\n\n".join(kept).strip()


def format_grounded_answer(query: str, category: str, retrieved_chunks: list[dict]) -> str:
    """Format the classifier/retriever output without network or language-model calls."""
    if not retrieved_chunks:
        return "### Preliminary status\nNo legal source text was retrieved, so LawLens cannot provide a grounded analysis for this query."

    statutes = []
    cases = []
    seen_sections = set()
    for chunk in retrieved_chunks:
        meta = chunk.get("metadata", {})
        if chunk.get("source_type") == "sc_judgment" or meta.get("source_type") == "sc_judgment":
            case = meta.get("case_name")
            if case and case not in cases:
                cases.append(str(case))
            continue
        number = str(meta.get("section_number", "")).strip()
        if category == "road_accident_negligence" and number not in {"106", "281"}:
            continue
        section_key = (str(meta.get("act") or "").casefold(), number)
        if number and section_key not in seen_sections:
            seen_sections.add(section_key)
            text = re.sub(
                r"^\s*\[Context:[^\]]*\]\s*", "", str(chunk.get("text") or ""),
                count=1, flags=re.I | re.S,
            )
            statutes.append({
                "number": number,
                "title": str(meta.get("section_title") or ""),
                "act": str(meta.get("act") or "statutory corpus"),
                "text": re.sub(r"\s+", " ", text).strip(),
            })

    category_label = (category or "unknown_insufficient_info").replace("_", " ").title()
    if (category or "").startswith("corpus_topic_"):
        topic = category.removeprefix("corpus_topic_").replace("_", " ").title()
        classification_text = (
            f"**Potential topic: {topic}.** This label comes from the closest matching local provision title. "
            "The trained classifier did not confidently identify this topic, so review the cited source and provide more facts."
        )
    else:
        classification_text = (
            f"**{category_label}.** This is the classifier's preliminary category for the issue you described. "
            "Your description is treated as a report, not as independently established fact."
        )
    parts = [
        "### Identified Legal Issue & Classification",
        classification_text,
    ]
    if statutes:
        parts.append("### Key Statutory Provisions")
        parts.append("These provisions were retrieved from the local statutory corpus using the query text. Retrieval alone does not determine which law applies:")
        for section in statutes[:4]:
            title = f" — {section['title']}" if section["title"] else ""
            parts.append(f"**Section {section['number']}, {section['act']}{title}**")
            if section["text"]:
                parts.append(f"> {section['text'][:1400]}")
    else:
        parts.append("### Key Statutory Provisions\nNo statutory provision was present in the retrieved records.")

    if statutes:
        parts.append("Open a provision below to see the full text loaded from the local statutory corpus.")
    return remove_answer_boilerplate("\n\n".join(parts))

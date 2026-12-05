"""
Hybrid Retriever Module

Combines cached local keyword search across Supreme Court text and law.csv with
metadata filtering and category-specific relevance checks.
Enforces strict relevance thresholds and generates explicit case-law relevance rationale.
"""

import re
import logging
import threading
from functools import lru_cache
from pathlib import Path

import pymupdf
from app.retrieval.chroma_store import ChromaStore
from app.retrieval.bm25_store import BM25Store
from app.schemas.common import Citation

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
JUDGMENT_DIR = PROJECT_ROOT / "supreme_court_judgments"


def _case_key(value: str) -> str:
    """Normalize corpus filenames and indexed case labels for exact local matching."""
    source = Path(str(value))
    is_pdf_filename = source.suffix.lower() == ".pdf"
    value = (source.stem if is_pdf_filename else str(value)).replace("_", " ")
    if is_pdf_filename:
        value = re.sub(r"\s+1$", "", value)
    return re.sub(r"[^a-z0-9]+", "", value.lower())


@lru_cache(maxsize=1)
def _local_judgment_files() -> dict[str, Path]:
    """Build a one-time exact-title index of local judgment PDFs."""
    files: dict[str, Path] = {}
    if JUDGMENT_DIR.exists():
        for path in JUDGMENT_DIR.rglob("*.pdf"):
            files.setdefault(_case_key(path.name), path)
        for path in JUDGMENT_DIR.rglob("*.PDF"):
            files.setdefault(_case_key(path.name), path)
    return files


def extract_case_identity(case_name: str, judgment_text: str) -> dict[str, str | None]:
    """Read visible identity fields from the judgment copy without authenticating it."""
    lines = [line.strip() for line in judgment_text.splitlines() if line.strip()]
    title = None
    for index, line in enumerate(lines[:8]):
        if not re.search(r"\b(?:v\.?|vs\.?)\b", line, re.I):
            continue
        title = line
        # PDF headers often wrap the decision date onto the next line, e.g.
        # "... on 17" followed by "February, 2025".
        if index + 1 < len(lines) and re.fullmatch(
            r"(?:January|February|March|April|May|June|July|August|September|October|November|December),?\s+\d{4}",
            lines[index + 1], re.I,
        ) and re.search(r"\bon\s+\d{1,2}$", line, re.I):
            title = f"{line} {lines[index + 1]}"
        break
    title_matches = bool(title and _case_key(title) == _case_key(case_name))
    court_match = re.search(r"IN THE SUPREME COURT OF INDIA", judgment_text[:5000], re.I)
    case_number_match = re.search(
        r"\b((?:CRIMINAL|CIVIL|SPECIAL LEAVE|WRIT|TRANSFER|REVIEW|CONTEMPT)[^\n]{0,100}?\b(?:NO\.?|NUMBER)\s*[A-Z0-9./-]+(?:\s+OF\s+\d{4})?)",
        judgment_text[:8000], re.I,
    )
    citation_match = re.search(r"\b(\d{4}\s+INSC\s+\d+)\b", judgment_text[:8000], re.I)
    date_match = re.search(r"\bon\s+(\d{1,2}\s+[A-Za-z]+,?\s+\d{4})\b", title or "", re.I)
    return {
        "case_title": title,
        "decision_date": date_match.group(1) if date_match else None,
        "court": "Supreme Court of India" if court_match else None,
        "case_number": case_number_match.group(1).strip() if case_number_match else None,
        "citation": citation_match.group(1) if citation_match else None,
        "identity_status": "local_document_title_matches_index" if title_matches else (
            "local_document_title_conflicts_with_index" if title else "source_identity_unchecked"
        ),
    }

CATEGORY_EXPANSION_TERMS = {
    "kidnapping_abduction": "kidnapping abduction child minor lawful guardian ransom hostage wrongful confinement Section 137 BNS 2023 Section 138 BNS",
    "self_defence_private_defence": "right of private defence self defence Bharatiya Nyaya Sanhita Sections 34 35 37 38 39 40 41 42 43 44",
    "theft_servant_employee": "theft by servant clerk employee driver stolen gold chain jewelry cash possession Section 306 BNS Section 303 BNS Section 305 BNS",
    "traffic_offence_driving": "police caught driving rash driving drunk driving without license section 281 BNS motor vehicles act traffic fine challan Section 185",
    "road_accident_negligence": "causing death by negligence rash driving car motorcycle accident section 106 BNS section 281 BNS motor vehicles act death by rash negligent act",
    "violent_criminal_assault": "assault criminal force voluntarily causing hurt grievous hurt Bharatiya Nyaya Sanhita Sections 115 117 130 131",
    "cyber_financial_fraud": "financial fraud cybercrime cheating criminal breach of trust OTP scam Section 318 BNS Section 316 BNS IT Act section 66D information technology act forgery",
    "theft_robbery_property": "theft stole stolen movable property dishonest intention without consent jewellery jewelry ornaments gold Section 303 BNS",
    "domestic_women_rights": "domestic violence dowry harassment cruelty divorce custody maintenance Section 85 BNS Section 86 BNS outraging modesty Section 74 BNS POSH act",
    "contract_civil_dispute": "breach of contract termination clause damages unpaid dues specific performance non compete NDA Indian contract act lease agreement",
    "procedural_evidence": "FIR bail anticipatory bail police investigation search warrant section 63 BSA electronic evidence BNSS 2023 cognizable offence zero FIR"
}

def _core_law_csv_sections(category: str | None, query_text: str) -> set[str]:
    """Return only core BNS sections supported by the described issue and law.csv."""
    if category == "kidnapping_abduction":
        sections = {"137"}
        if re.search(r"\b(abduct(?:ed|ion)?|abduction)\b", query_text, re.I):
            sections.add("138")
        if re.search(r"\b(ransom|hostage|murder|kill(?:ed)?|compel(?:ling)? marriage)\b", query_text, re.I):
            sections.add("140")
        return sections
    if category in {"theft_robbery_property", "theft_servant_employee"}:
        # A plain report of stolen property maps to the general theft provision.
        # Add special forms only when the query states facts that trigger them.
        sections = {"303"}
        if category == "theft_servant_employee" or re.search(
            r"\b(?:employee|servant|clerk|domestic help|maid|driver|housekeeper)\b", query_text, re.I
        ):
            sections.add("306")
        if re.search(
            r"\b(?:dwelling|house|home|residence|public transport|passenger vehicle|place of worship|temple|church|mosque)\b",
            query_text, re.I,
        ):
            sections.add("305")
        if re.search(r"\b(?:robbery|robbed|force|weapon|threatened|threat|assault|snatched|snatching)\b", query_text, re.I):
            sections.add("309")
        return sections
    q = query_text.casefold()
    if category == "self_defence_private_defence":
        property_defence = bool(re.search(r"\b(property|possessions?|robbery|robbed|burglary|housebreaking|stolen|theft)\b", q))
        body_defence = bool(re.search(r"\b(body|person|attacked|attack|assault|fight|self[- ]defen[cs]e|private defen[cs]e|defended myself|killed|kill|death|deadly|weapon|threat)\b", q))
        sections = {"34", "35", "37"}
        if property_defence:
            sections.add("43")
            sections.add("41" if re.search(r"\b(robbery|robbed|burglary|housebreaking|night|death|killed|deadly)\b", q) else "42")
        if body_defence:
            sections.add("40")
            sections.add("38" if re.search(r"\b(killed|kill|death|dead|deadly|grievous|weapon|life)\b", q) else "39")
        if re.search(r"\b(innocent|bystander|child|crowd)\b", q):
            sections.add("44")
        return sections
    if category == "violent_criminal_assault":
        sections: set[str] = set()
        if re.search(r"\b(slap(?:ped)?|punch(?:ed)?|hit|struck|shov(?:e|ed)|push(?:ed)?|assault|criminal force|raised hand|physical contact)\b", q):
            sections.update({"130", "131"})
        if re.search(r"\b(hurt|injur(?:y|ies|ed)?|pain|bruise|wound|fracture|bleed(?:ing)?)\b", q):
            sections.add("115")
        if re.search(r"\b(grievous|fracture|permanent disability|life[- ]threatening)\b", q):
            sections.add("117")
        if re.search(r"\b(threat(?:en(?:ed|ing)?)?|intimidat(?:e|ed|ion)|cause alarm)\b", q):
            sections.add("351")
        if re.search(r"\b(death|died|dead|killed|murder|attempt to murder|attempted murder)\b", q):
            sections.add("101")
            if re.search(r"\b(attempt to murder|attempted murder|tried to kill)\b", q):
                sections.add("109")
        return sections
    if category != "road_accident_negligence":
        return set()
    sections = {"281"}  # Rash/negligent driving on a public way.
    if re.search(r"\b(fatal|death|died|dead|killed|deceased)\b", query_text, re.I):
        sections.add("106")  # Death caused by negligence; exact applicability is fact-dependent.
    return sections


def _case_chunk_matches_category(category: str | None, text: str, query_text: str = "") -> bool:
    """Reject semantically nearby judgments that do not match the legal issue."""
    if not text:
        return False
    patterns = {
        "kidnapping_abduction": r"\b(?:kidnap(?:ped|ping)?|abduct(?:ed|ion)?|hostage|ransom|wrongfully confined|lawful guardian|minor|child|missing person|wrongful confinement)\b",
        # Indexed chunks often omit the doctrine name, so allow closely related
        # criminal-violence material as a retrieval lead. The UI labels it
        # unverified and does not present it as a controlling precedent.
        "self_defence_private_defence": r"\b(?:private defen[cs]e|self[- ]defen[cs]e|defended myself|attacked me|attack(?:ed)?|assailant|imminent danger|homicide|murder|kill(?:ed|ing)?|death|assault|weapon|grievous hurt)\b",
        "violent_criminal_assault": r"\b(?:assault|attack(?:ed)?|slap(?:ped)?|punch(?:ed)?|beat(?:en)?|stab(?:bed)?|hurt|injur(?:y|ies)|grievous hurt)\b",
        "theft_robbery_property": r"\b(?:theft|stol(?:e|en)|robbery|robbed|jewell?ery|ornaments?|dishonest(?:ly)? tak(?:e|ing)|movable property)\b",
        "theft_servant_employee": r"\b(?:theft|stol(?:e|en)|robbery|robbed|jewell?ery|servant|employee|driver|clerk|dishonest(?:ly)? tak(?:e|ing))\b",
        "contract_civil_dispute": r"\b(?:contract|agreement|breach|damages|specific performance|unpaid|invoice|lease|tenant|landlord)\b",
        "road_accident_negligence": r"\b(?:road|vehicle|driv(?:e|er|ing)|traffic|collision|accident|rash|neglig(?:ence|ent)|motor(?:cycle)?|pedestrian|car|truck|bus)\b",
        "traffic_offence_driving": r"\b(?:road|vehicle|driv(?:e|er|ing)|traffic|rash|neglig(?:ence|ent)|motor(?:cycle)?|license|licence|alcohol|drunk|car|truck|bus)\b",
    }
    pattern = patterns.get(category or "")
    if not pattern or not re.search(pattern, text, re.I):
        return False

    if category == "road_accident_negligence":
        # A mention of a road or vehicle alone is not evidence that a case concerns
        # a traffic collision. Require both an incident and a transport signal.
        incident = re.search(r"\b(?:accident|collision|crash|ran\s+over|rash(?:ly)?|negligent(?:ly)?|motor accident|MACT|claimant|compensation)\b", text, re.I)
        vehicle = re.search(r"\b(?:car|truck|bus|bike|motorcycle|scooter|vehicle|motorist|driver|pedestrian)\b", text, re.I)
        if not (incident and vehicle):
            return False

        # Criminal negligent-driving queries should not be matched to motor-accident
        # compensation decisions merely because both discuss a fatal collision.
        asks_criminal_liability = bool(re.search(
            r"\b(?:BNS|IPC|criminal|FIR|police|prosecut(?:ion|ed)|offen[cs]e|punish(?:ment|ed)?|rash\s+and\s+negligent\s+driving)\b",
            query_text, re.I,
        ))
        is_compensation_case = bool(re.search(
            r"\b(?:motor\s+accident\s+claims?\s+tribunal|MACT|compensation|claimant|insurer|insurance\s+company|multiplier\s+method)\b",
            text, re.I,
        ))
        is_criminal_road_case = bool(re.search(
            r"\b(?:IPC\s*§?\s*304\s*-?A|section\s+304\s*-?A|criminal\s+negligence|rash\s+and\s+negligent\s+driving|prosecution|conviction|accused\s+driver)\b",
            text, re.I,
        ))
        asks_for_compensation = bool(re.search(
            r"\b(?:insurance|compensation|claimant|claim|damages|insurer|motor accident claim)\b",
            query_text, re.I,
        ))
        if is_compensation_case and not asks_for_compensation and not is_criminal_road_case:
            return False
        # Exclude compensation-only judgments for explicit criminal queries too.
        if asks_criminal_liability and is_compensation_case and not is_criminal_road_case:
            return False
    return True

class HybridRetriever:
    def __init__(self):
        self.chroma = ChromaStore()
        self._bm25 = None
        self._bm25_lock = threading.Lock()

    @property
    def judgment_index_status(self) -> str:
        return getattr(self.chroma, "sc_lexical_status", "not_started")

    @property
    def bm25(self):
        # Parsing law.csv and building BM25 is useful for retrieval, but it does
        # not need to block API startup. Build the index on the first query.
        if getattr(self, "_bm25", None) is None:
            lock = getattr(self, "_bm25_lock", None)
            if lock is None:
                lock = self._bm25_lock = threading.Lock()
            with lock:
                if self._bm25 is None:
                    self._bm25 = BM25Store()
        return self._bm25

    @bm25.setter
    def bm25(self, value):
        self._bm25 = value

    def expand_query(self, query_text: str, category: str = None) -> str:
        """Appends legal statutory terms based on the identified legal category."""
        if not category or category not in CATEGORY_EXPANSION_TERMS:
            return query_text
        expansion = CATEGORY_EXPANSION_TERMS[category]
        expanded = f"{query_text} {expansion}"
        return expanded

    def get_case_text(self, case_name: str, case_id: str | None = None) -> tuple[str, int, str]:
        """Load the full matching local PDF when available, else stitch indexed chunks."""
        source_path = _local_judgment_files().get(_case_key(case_name))
        if source_path:
            try:
                with pymupdf.open(source_path) as document:
                    source_text = "\n\n".join(page.get_text() for page in document).strip()
                    if source_text:
                        return source_text, len(document), "full_local_pdf_text_extracted_source_completeness_unverified"
            except Exception as exc:
                logger.warning("Could not extract local judgment PDF (%s).", type(exc).__name__)

        if not getattr(self, "chroma", None):
            return "", 0, "unavailable"
        rows = self.chroma.get_case_chunks(case_name, case_id)
        if not rows:
            return "", 0, "unavailable"

        assembled = ""
        for row in rows:
            text = (row.get("text") or "").strip()
            if not text:
                continue
            if not assembled:
                assembled = text
                continue
            overlap = min(len(assembled), len(text), 1000)
            while overlap > 0 and assembled[-overlap:] != text[:overlap]:
                overlap -= 1
            assembled += text[overlap:] if overlap else f"\n{text}"

        completeness = "indexed_chunks_source_completeness_unknown"
        return assembled.strip(), len(rows), completeness

    def get_case_source_label(self, case_name: str) -> str | None:
        source_path = _local_judgment_files().get(_case_key(case_name))
        if not source_path:
            return None
        try:
            return str(source_path.relative_to(PROJECT_ROOT))
        except ValueError:
            return source_path.name

    def _generate_case_relevance_why(self, case_name: str, text_snippet: str, category: str) -> str:
        """Describe retrieval without claiming the case decided the requested issue."""
        return "Retrieved as a textually similar candidate. The judgment's identity and relevance have not been independently verified."

        c_lower = (category or "").lower()
        t_lower = text_snippet.lower()

        if "self_defence" in c_lower or "defence" in t_lower:
            return f"Examines the legal boundaries and burden of proof for claiming the Right of Private Defence under Indian jurisprudence."
        elif "road_accident" in c_lower or "negligence" in t_lower or "106" in t_lower:
            return f"Provides judicial interpretation on distinguishing rash and negligent driving from culpable homicide in fatal road accidents."
        elif "theft" in c_lower or "possession" in t_lower:
            return f"Analyzes the essential ingredients of theft, unlawful possession, and recovery of stolen property."
        elif "cyber" in c_lower or "fraud" in t_lower or "cheating" in t_lower:
            return f"Establishes legal standards for electronic evidence, criminal breach of trust, and financial fraud."
        else:
            return f"Provides Supreme Court precedent on procedural compliance and legal interpretation relevant to {category.replace('_', ' ')}."

    def retrieve(
        self,
        query_text: str,
        category: str = None,
        top_k: int = 5,
        semantic_weight: float = 0.60,
        bm25_weight: float = 0.30,
        metadata_weight: float = 0.10,
        min_statute_score: float = 0.20,
        min_case_score: float = 0.28,
        classification_confidence: float | None = None,
    ) -> list[dict]:
        """
        Combines the local Supreme Court keyword index and law.csv BM25 results.
        No embedding model or external generation service is needed in this path.
        Enforces relevance thresholds (0.28 for SC judgments, 0.20 for statutes).
        Guarantees at least 3 statute results + 1-2 SC judgment results when available.
        """
        # When the trained taxonomy is uncertain, search the user's actual
        # wording across the whole corpus. Category expansions/filters can
        # otherwise drown out a new topic that exists in law.csv.
        uncertain_classification = (
            category == "unknown_insufficient_info"
            or (classification_confidence is not None and classification_confidence < 0.60)
        )
        search_query = query_text if uncertain_classification else self.expand_query(query_text, category)

        # Use a cached keyword index over the local SC text corpus. Loading the
        # sentence-transformer model on first query added a large cold-start delay.
        # A case is split into several chunks; fetch a broad pool so a handful
        # of chunks from one judgment do not crowd out other candidate cases.
        sc_keyword_results = self.chroma.query_sc_lexical(search_query, top_k=max(top_k * 20, 40))
        bm25_results = self.bm25.query(search_query, top_k=top_k * 3)
        # Avoid a 10–40 second cold model load on the first legal query. If a
        # caller has already warmed the local embedding function, fuse its
        # results; otherwise use the corpus-wide BM25 + TF-IDF phrase index,
        # which is built from every law.csv row and is ready immediately.
        semantic_results = []
        if getattr(self.chroma, "embedding_func", None) is not None:
            try:
                semantic_results = self.chroma.query(
                    search_query, top_k=max(top_k * 4, 20), source_type="bns"
                )
            except Exception as exc:
                logger.info("Local semantic statute search unavailable; keeping lexical results (%s).", type(exc).__name__)
        exact_law_results = self.bm25.get_sections(
            _core_law_csv_sections(category, query_text), act="BNS 2023"
        )

        combined_scores = {}

        def get_key(res: dict) -> str:
            meta = res.get("metadata", {})
            sec = meta.get("section_number")
            act = meta.get("act")
            case = meta.get("case_name")
            if sec and act:
                return f"{act}_SEC_{sec}"
            if case:
                return f"CASE_{case}"
            return res.get("id", "doc_unknown")

        # The vector index is persisted locally and loaded only when available.
        # BM25/TF-IDF remains the deterministic fallback when it is not cached.
        for item in semantic_results:
            key = get_key(item)
            sem_score = float(item.get("score", 0.0) or 0.0)
            combined_scores[key] = {
                **item,
                "lexical_score": 0.0,
                "bm25_score": 0.0,
                "semantic_score": sem_score,
                "metadata_score": 0.5,
                "score": sem_score * semantic_weight + (0.5 * metadata_weight),
            }

        for item in sc_keyword_results:
            key = get_key(item)
            lexical_part = item.get("score", 0.0) * semantic_weight
            candidate_score = lexical_part + (0.5 * metadata_weight)
            # Multiple indexed chunks share one case key. Keep the strongest
            # chunk: overwriting it with a later, weaker chunk can make the
            # category filter reject an otherwise matching judgment.
            previous = combined_scores.get(key)
            if previous and previous.get("source_type") == "sc_judgment" and previous.get("score", 0.0) >= candidate_score:
                continue
            combined_scores[key] = {
                "id": item["id"],
                "text": item["text"],
                "metadata": item["metadata"],
                "source_type": item["source_type"],
                "lexical_score": item.get("score", 0.0),
                "bm25_score": 0.0,
                "metadata_score": 0.5,
                "score": candidate_score
            }

        for item in bm25_results:
            key = get_key(item)
            bm25_part = item.get("score", 0.0) * bm25_weight
            if key in combined_scores:
                combined_scores[key]["bm25_score"] = item.get("score", 0.0)
                combined_scores[key]["score"] += bm25_part
            else:
                combined_scores[key] = {
                    "id": item["id"],
                    "text": item["text"],
                    "metadata": item["metadata"],
                    "source_type": item["source_type"],
                    "lexical_score": 0.0,
                    "bm25_score": item.get("score", 0.0),
                    "metadata_score": 0.5,
                    "score": bm25_part + (0.5 * metadata_weight)
                }

        # Exact, issue-specific statutory records from law.csv complement the
        # approximate indexes and retain their complete text for the provision modal.
        for item in exact_law_results:
            key = get_key(item)
            if key not in combined_scores:
                combined_scores[key] = {
                    **item,
                    "lexical_score": 0.0,
                    "bm25_score": 1.0,
                    "metadata_score": 1.0,
                    "score": 1.0,
                }

        fused = list(combined_scores.values())

        # Exclude vessel / boat sections (Section 282) if not asking about boats
        if "boat" not in query_text.lower() and "vessel" not in query_text.lower():
            fused = [f for f in fused if f.get("metadata", {}).get("section_number") != "282"]

        # Boost score for items whose legal_category matches the query category
        if category and not uncertain_classification:
            for item in fused:
                item_cat = item.get("metadata", {}).get("legal_category", "")
                if item_cat and item_cat == category:
                    item["score"] += 0.15  # Category-match boost

        # Separate statutes from SC judgments for guaranteed mixed results
        statute_candidates = []
        sc_candidates = []
        for item in fused:
            source_type = item.get("source_type", "bns_section")
            score = item.get("score", 0.0)
            
            if source_type == "sc_judgment":
                case_context = " ".join((
                    str(item.get("text", "")),
                    str(item.get("metadata", {}).get("case_name", "")),
                ))
                # Pass the user's words to issue-specific exclusions. The
                # expanded retrieval query contains generic terms like BNS/IPC
                # and must not be mistaken for an explicit criminal-liability
                # request (which would wrongly suppress civil accident cases).
                if not _case_chunk_matches_category(category, case_context, query_text):
                    logger.info(
                        "SC Judgment '%s' discarded (no %s issue signal in retrieved text).",
                        item.get("metadata", {}).get("case_name"), category,
                    )
                    continue
                if score >= min_case_score:
                    case_name = item.get("metadata", {}).get("case_name", "Supreme Court Precedent")
                    cleaned_case_name = re.sub(r"\s+\d+$", "", str(case_name).strip()).strip()
                    item["why_retrieved"] = self._generate_case_relevance_why(cleaned_case_name, item.get("text", ""), category)
                    sc_candidates.append(item)
                else:
                    logger.info(f"SC Judgment '{item.get('metadata', {}).get('case_name')}' discarded (score {score:.3f} < {min_case_score}).")
            else:
                if score >= min_statute_score:
                    statute_candidates.append(item)

        core_sections = _core_law_csv_sections(category, query_text)
        if not uncertain_classification and (core_sections or category in {"self_defence_private_defence", "violent_criminal_assault", "theft_robbery_property", "theft_servant_employee", "road_accident_negligence"}):
            # For issue types with explicit legal-section rules, avoid surfacing
            # unrelated provisions merely because their wording overlaps.
            statute_candidates = [
                item for item in statute_candidates
                if str(item.get("metadata", {}).get("section_number", "")) in core_sections
                and str(item.get("metadata", {}).get("act", "")).strip().casefold() == "bns 2023"
            ]

        # Sort each pool by score
        statute_candidates.sort(key=lambda x: x["score"], reverse=True)
        sc_candidates.sort(key=lambda x: x["score"], reverse=True)

        # Deduplicate statutes by section_number (keep highest-scoring)
        seen_sections = set()
        deduped_statutes = []
        for item in statute_candidates:
            sec = item.get("metadata", {}).get("section_number", "")
            key = f"{item.get('metadata', {}).get('act', '')}_{sec}" if sec else item.get("id", "")
            if key not in seen_sections:
                seen_sections.add(key)
                deduped_statutes.append(item)

        # Deduplicate SC judgments by case_name (keep highest-scoring)
        seen_cases = set()
        deduped_sc = []
        for item in sc_candidates:
            cn = item.get("metadata", {}).get("case_name", "")
            if cn not in seen_cases:
                seen_cases.add(cn)
                deduped_sc.append(item)

        if uncertain_classification and deduped_statutes:
            # In fallback mode, prioritize semantic proximity to the best
            # vector match. A rare keyword such as "gang" can otherwise push
            # a lexical false positive (e.g. a robbery provision) above a
            # semantically relevant provision in another Act.
            semantic_scores = [
                float(item.get("semantic_score", 0.0) or 0.0)
                for item in deduped_statutes
            ]
            strongest_semantic = max(semantic_scores, default=0.0)
            if strongest_semantic > 0:
                deduped_statutes = [
                    item for item in deduped_statutes
                    if float(item.get("semantic_score", 0.0) or 0.0) >= strongest_semantic * 0.80
                ]
            else:
                strongest = deduped_statutes[0].get("score", 0.0)
                deduped_statutes = [
                    item for item in deduped_statutes
                    if item.get("score", 0.0) >= strongest * 0.70
                ]
            deduped_statutes = deduped_statutes[:5]

        # Guarantee: up to 3 statutes + up to 2 SC judgments
        max_statutes = min(5 if category == "unknown_insufficient_info" else 3, len(deduped_statutes))
        max_sc = min(2, len(deduped_sc))
        results = deduped_statutes[:max_statutes] + deduped_sc[:max_sc]

        # If we have fewer than top_k, fill from remaining
        remaining = [r for r in deduped_statutes[max_statutes:] + deduped_sc[max_sc:] if r not in results]
        remaining.sort(key=lambda x: x["score"], reverse=True)
        results.extend(remaining[:max(0, top_k - len(results))])

        logger.info(f"HybridRetriever retrieved {len(results)} results ({max_statutes} statutes, {max_sc} SC judgments) for query: '{query_text[:50]}...'")
        return results

    def format_citations(self, chunks: list[dict]) -> list[Citation]:
        """Convert retrieved evidence chunks to list of Citation schemas with cleaned case names."""
        citations = []
        for chunk in chunks:
            meta = chunk.get("metadata", {})
            source_type = meta.get("source_type", "bns_section")
            sec_num = meta.get("section_number") or None
            
            raw_case_name = meta.get("case_name") or None
            cleaned_case_name = None
            if raw_case_name:
                cleaned_case_name = re.sub(r"\s+\d+$", "", str(raw_case_name).strip()).strip()

            snippet = chunk.get("text", "").strip()
            
            citations.append(Citation(
                source_type=source_type,
                section_number=sec_num,
                case_name=cleaned_case_name,
                text_snippet=snippet,
                verified=False,
                source_label=meta.get("source") or None,
                source_url=meta.get("source_url") or None,
                verification_status="source_verification_required"
            ))
        return citations

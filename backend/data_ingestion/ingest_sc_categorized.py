"""
Data Ingestion Script: ingest_sc_categorized.py

Curates a diverse selection of Supreme Court judgments across years (1950-2025),
extracts text using PyMuPDF, chunks it, auto-classifies into legal categories,
and ingests into ChromaDB collection 'sc_judgments' with rich metadata.
"""

import os
import re
import glob
import logging
from collections import Counter
from typing import List, Dict, Tuple

import pymupdf as fitz  # PyMuPDF
import chromadb
from chromadb.utils import embedding_functions

# Logging Configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # c:\lawlens\backend
ROOT_DIR = os.path.dirname(BASE_DIR)                                  # c:\lawlens
SC_DIR = os.path.join(ROOT_DIR, "supreme_court_judgments")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_data")

COLLECTION_NAME = "sc_judgments"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
MAX_JUDGMENTS = 400
BATCH_SIZE = 100

# Chunking Parameters
CHUNK_MAX_CHARS = 1500
CHUNK_OVERLAP = 200
MAX_CHUNKS_PER_CASE = 5

# Categorization Keywords
# Categories and associated search phrases / section numbers
CATEGORY_RULES: Dict[str, List[str]] = {
    "violent_criminal_assault": [
        "murder", "culpable homicide", "section 302", "section 304",
        "attempt to murder", "section 307", "grievous hurt", "assault",
        "section 326", "section 323", "section 324"
    ],
    "theft_robbery_property": [
        "theft", "stolen property", "robbery", "dacoity",
        "section 379", "section 380", "section 392"
    ],
    "cyber_financial_fraud": [
        "cheating", "fraud", "section 420", "section 406",
        "criminal breach of trust", "forgery", "cyber"
    ],
    "road_accident_negligence": [
        "negligence", "rash driving", "section 304a", "motor accident",
        "death by negligence", "hit and run"
    ],
    "self_defence_private_defence": [
        "self defence", "private defence", "section 96", "section 97",
        "section 100", "section 101", "right of private defence"
    ],
    "domestic_women_rights": [
        "dowry", "cruelty", "section 498a", "domestic violence",
        "maintenance", "divorce", "custody", "sexual harassment"
    ],
    "traffic_offence_driving": [
        "drunk driving", "traffic", "challan", "motor vehicles act"
    ],
    "contract_civil_dispute": [
        "contract", "breach", "specific performance", "damages",
        "landlord", "tenant", "consumer"
    ],
}


def build_keyword_regex(keyword: str) -> re.Pattern:
    """Builds regex pattern for keywords supporting hyphenation, spacing, and word boundaries."""
    kw = keyword.strip().lower()
    if kw == "self defence":
        pattern = r"\bself[\s\-]+defence\b"
    elif kw == "private defence":
        pattern = r"\bprivate[\s\-]+defence\b"
    elif kw == "right of private defence":
        pattern = r"\bright\s+of\s+private[\s\-]+defence\b"
    elif kw == "section 304a":
        pattern = r"\b(?:section|sec\.?|u/s)\s*304[\s\-]?a\b"
    elif kw == "section 498a":
        pattern = r"\b(?:section|sec\.?|u/s)\s*498[\s\-]?a\b"
    elif kw.startswith("section "):
        sec_num = kw.replace("section ", "").strip()
        pattern = rf"\b(?:section|sec\.?|u/s)\s*{sec_num}\b"
    elif kw == "motor vehicles act":
        pattern = r"\bmotor\s+vehicles?\s+act\b"
    elif kw == "motor accident":
        pattern = r"\bmotor\s+accidents?\b"
    elif kw == "hit and run":
        pattern = r"\bhit\s+and\s+run\b"
    elif kw == "death by negligence":
        pattern = r"\bdeath\s+by\s+negligence\b"
    elif kw == "stolen property":
        pattern = r"\bstolen\s+property\b"
    elif kw == "culpable homicide":
        pattern = r"\bculpable\s+homicide\b"
    elif kw == "attempt to murder":
        pattern = r"\battempt\s+to\s+murder\b"
    elif kw == "criminal breach of trust":
        pattern = r"\bcriminal\s+breach\s+of\s+trust\b"
    elif kw == "domestic violence":
        pattern = r"\bdomestic\s+violence\b"
    elif kw == "sexual harassment":
        pattern = r"\bsexual\s+harassment\b"
    elif kw == "drunk driving":
        pattern = r"\bdrunk(?:en)?\s+driving\b"
    elif kw == "specific performance":
        pattern = r"\bspecific\s+performance\b"
    elif kw == "rash driving":
        pattern = r"\brash\s+(?:and\s+negligent\s+)?driving\b"
    elif kw == "traffic":
        pattern = r"\btraffic\b"  # Don't match 'trafficking'
    else:
        # Standard word boundary regex
        escaped = re.escape(kw)
        pattern = rf"\b{escaped}\b"
    return re.compile(pattern, re.IGNORECASE)


COMPILED_RULES: Dict[str, List[Tuple[str, re.Pattern, int]]] = {}
for cat, kw_list in CATEGORY_RULES.items():
    compiled_items = []
    for kw in kw_list:
        kw_pattern = build_keyword_regex(kw)
        # Weights:
        # High specificity (self-defence, specific section numbers, multi-word legal terms): weight 4
        # Medium specificity (murder, dowry, cyber, challan, dacoity, etc.): weight 2
        # Common terms (contract, damages, breach, negligence, traffic): weight 1
        if "section" in kw or kw in {"self defence", "private defence", "right of private defence",
                                    "culpable homicide", "criminal breach of trust", "domestic violence",
                                    "sexual harassment", "specific performance", "death by negligence"}:
            weight = 4
        elif kw in {"murder", "grievous hurt", "theft", "robbery", "dacoity", "cheating",
                    "forgery", "cyber", "rash driving", "dowry", "cruelty", "drunk driving", "challan"}:
            weight = 2
        else:
            weight = 1
        compiled_items.append((kw, kw_pattern, weight))
    COMPILED_RULES[cat] = compiled_items


def classify_text(text: str) -> str:
    """
    Classifies judgment text into one of the 8 legal categories or 'general_legal'.
    Uses weighted keyword occurrence scoring.
    """
    if not text:
        return "general_legal"

    category_scores: Dict[str, int] = {cat: 0 for cat in CATEGORY_RULES}

    for cat, items in COMPILED_RULES.items():
        score = 0
        for kw, pattern, weight in items:
            matches = len(pattern.findall(text))
            score += matches * weight
        category_scores[cat] = score

    # Find category with max score
    best_cat, best_score = max(category_scores.items(), key=lambda x: x[1])
    if best_score > 0:
        return best_cat
    return "general_legal"


def clean_case_name(filename: str) -> str:
    """
    Cleans case name from filename:
    1. Removes file extension
    2. Replaces underscores with spaces
    3. Strips trailing numbers
    4. Cleans up 'on DD Month YYYY' date pattern
    """
    base_name = os.path.splitext(filename)[0]
    name = base_name.replace("_", " ")

    # Strip trailing digits at the very end
    name = re.sub(r"\s+\d+$", "", name).strip()

    # Clean up 'on DD Month YYYY' date pattern (e.g. 'on 15 January 2020', 'on 1st May 1995', 'on 24 November')
    name = re.sub(
        r"\s+on\s+\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|[A-Za-z]+)\s*,?\s*\d{0,4}.*$",
        "",
        name,
        flags=re.IGNORECASE
    ).strip()

    # Clean up numeric date formats (e.g. 'on 12-03-2001', 'on 12.03.2001')
    name = re.sub(r"\s+on\s+\d{1,2}[-./]\d{1,2}[-./]\d{2,4}.*$", "", name, flags=re.IGNORECASE).strip()

    # Strip any trailing digits left after removing the date pattern
    name = re.sub(r"\s+\d+$", "", name).strip()

    # Clean up redundant spaces
    name = re.sub(r"\s+", " ", name).strip()

    # Fallback if empty
    if not name:
        name = base_name.replace("_", " ").strip()

    return name


def extract_pdf_text(filepath: str, max_pages: int = 30) -> str:
    """Extract text from PDF using PyMuPDF (reads up to max_pages for efficiency)."""
    try:
        doc = fitz.open(filepath)
        text_parts = []
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            page_text = page.get_text()
            if page_text:
                text_parts.append(page_text)
        doc.close()
        return "\n".join(text_parts).strip()
    except Exception as e:
        logger.warning(f"Error reading PDF {filepath}: {e}")
        return ""


def chunk_text(text: str, max_chars: int = CHUNK_MAX_CHARS, overlap: int = CHUNK_OVERLAP, max_chunks: int = MAX_CHUNKS_PER_CASE) -> List[str]:
    """Splits judgment text into overlapping chunks, capping at max_chunks per case."""
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    while start < len(text) and len(chunks) < max_chunks:
        end = min(start + max_chars, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start += (max_chars - overlap)
    return chunks[:max_chunks]


def curate_diverse_pdfs(sc_dir: str, max_target: int = MAX_JUDGMENTS) -> List[Tuple[str, int]]:
    """
    Curates a diverse selection of judgments across multiple years:
    - 2015-2025: 7-8 PDFs per year (~80 recent)
    - 2000-2014: 4-5 PDFs per year (~60 classic)
    - 1950-1999: 2-3 PDFs per year (~120 landmark)
    Evenly distributes samples across available files in each year.
    Returns list of (filepath, year) tuples.
    """
    if not os.path.exists(sc_dir):
        logger.error(f"Supreme Court directory not found at {sc_dir}")
        return []

    # Identify all available year directories
    year_dirs = []
    for entry in os.listdir(sc_dir):
        full_path = os.path.join(sc_dir, entry)
        if os.path.isdir(full_path) and entry.isdigit():
            year_dirs.append(int(entry))
    year_dirs.sort()

    logger.info(f"Discovered {len(year_dirs)} year folders in {sc_dir} ({min(year_dirs)} to {max(year_dirs)})")

    selected_files: List[Tuple[str, int]] = []
    remaining_pools: Dict[int, List[str]] = {}

    for year in year_dirs:
        year_path = os.path.join(sc_dir, str(year))
        raw_files = glob.glob(os.path.join(year_path, "*.pdf")) + glob.glob(os.path.join(year_path, "*.PDF"))
        if not raw_files:
            continue
        # Deduplicate paths (handles Windows case-insensitive filesystem)
        seen = set()
        files = []
        for f in raw_files:
            norm = os.path.normcase(os.path.abspath(f))
            if norm not in seen:
                seen.add(norm)
                files.append(f)
        files.sort()

        # Determine target count based on era
        if 2015 <= year <= 2025:
            target = 8
        elif 2000 <= year <= 2014:
            target = 5
        elif 1950 <= year <= 1999:
            target = 3
        else:
            target = 2

        if len(files) <= target:
            chosen = files
            remaining = []
        else:
            # Even sampling across the year
            step = len(files) / target
            indices = [int(i * step) for i in range(target)]
            chosen = [files[idx] for idx in indices]
            remaining = [f for idx, f in enumerate(files) if idx not in set(indices)]

        for f in chosen:
            selected_files.append((f, year))
        if remaining:
            remaining_pools[year] = remaining

    logger.info(f"Initial curated selection: {len(selected_files)} judgments across {len(year_dirs)} years.")

    # If we need more to reach max_target, sample from remaining pools (favoring recent & landmark years)
    if len(selected_files) < max_target and remaining_pools:
        needed = max_target - len(selected_files)
        logger.info(f"Supplementing {needed} judgments from abundant year pools to reach target of {max_target}...")
        
        # Sort candidate years with plenty of files (prioritize 2015-2025, then 2000-2014)
        pool_years = sorted(remaining_pools.keys(), key=lambda y: (-(y >= 2015), -(y >= 2000), -y))
        
        while len(selected_files) < max_target and pool_years:
            added_this_round = False
            for y in pool_years:
                if remaining_pools[y]:
                    selected_files.append((remaining_pools[y].pop(0), y))
                    added_this_round = True
                    if len(selected_files) >= max_target:
                        break
            if not added_this_round:
                break

    # Cap strictly at max_target
    selected_files = selected_files[:max_target]
    logger.info(f"Final curated total: {len(selected_files)} judgments selected.")
    return selected_files


def main():
    logger.info("=" * 70)
    logger.info("STARTING DIVERSE CATEGORIZED SUPREME COURT JUDGMENTS INGESTION")
    logger.info("=" * 70)

    curated_judgments = curate_diverse_pdfs(SC_DIR, max_target=MAX_JUDGMENTS)
    if not curated_judgments:
        logger.error("No PDF files selected. Exiting ingestion.")
        return

    logger.info(f"Initializing ChromaDB Persistent Client at {CHROMA_DIR}...")
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    # Initialize SentenceTransformer embedding function
    embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL_NAME
    )

    # CLEAR existing sc_judgments collection to avoid stale data
    logger.info(f"Clearing existing collection '{COLLECTION_NAME}'...")
    try:
        client.delete_collection(name=COLLECTION_NAME)
        logger.info(f"Successfully deleted existing collection '{COLLECTION_NAME}'.")
    except Exception as e:
        logger.info(f"Note: Collection '{COLLECTION_NAME}' did not exist or could not be deleted: {e}")

    logger.info(f"Creating fresh collection '{COLLECTION_NAME}'...")
    try:
        collection = client.create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_func,
            metadata={"description": "Diverse Supreme Court Case Precedents (1950-2025) with Legal Categories"}
        )
    except Exception:
        collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_func,
            metadata={"description": "Diverse Supreme Court Case Precedents (1950-2025) with Legal Categories"}
        )

    ids: List[str] = []
    documents: List[str] = []
    metadatas: List[Dict] = []
    case_categories: List[str] = []

    processed_cases = 0

    logger.info(f"Processing {len(curated_judgments)} judgments (extracting text, chunking, classifying)...")

    for idx, (filepath, year) in enumerate(curated_judgments, start=1):
        filename = os.path.basename(filepath)
        case_name = clean_case_name(filename)
        citation = f"{case_name} ({year})"

        text = extract_pdf_text(filepath)
        if not text:
            continue

        legal_category = classify_text(text)
        case_categories.append(legal_category)

        chunks = chunk_text(text, max_chars=CHUNK_MAX_CHARS, overlap=CHUNK_OVERLAP, max_chunks=MAX_CHUNKS_PER_CASE)
        for c_idx, chunk in enumerate(chunks):
            chunk_id = f"SC_{year}_{idx}_{c_idx}"
            metadata = {
                "source_type": "sc_judgment",
                "section_number": "",
                "section_title": "",
                "chapter": "",
                "act": "",
                "source": str(citation),
                "case_name": str(case_name),
                "court": "Supreme Court of India",
                "year": year,
                "citation": str(citation),
                "legal_category": str(legal_category)
            }
            ids.append(chunk_id)
            documents.append(chunk)
            metadatas.append(metadata)

        processed_cases += 1

        if processed_cases % 50 == 0 or processed_cases == len(curated_judgments):
            logger.info(
                f"Progress: [{processed_cases}/{len(curated_judgments)}] cases processed "
                f"({len(documents)} total chunks generated so far)..."
            )

    logger.info(f"Generated {len(documents)} chunks from {processed_cases} unique judgments.")
    logger.info(f"Upserting chunks into ChromaDB in batches of {BATCH_SIZE}...")

    total_batches = (len(documents) + BATCH_SIZE - 1) // BATCH_SIZE
    for b_idx in range(0, len(documents), BATCH_SIZE):
        end_idx = min(b_idx + BATCH_SIZE, len(documents))
        collection.upsert(
            ids=ids[b_idx:end_idx],
            documents=documents[b_idx:end_idx],
            metadatas=metadatas[b_idx:end_idx]
        )
        batch_num = (b_idx // BATCH_SIZE) + 1
        if batch_num % 5 == 0 or batch_num == total_batches:
            logger.info(f"Ingested batch {batch_num}/{total_batches} ({end_idx}/{len(documents)} chunks upserted)...")

    # Final Statistics
    chunk_category_counts = Counter(m["legal_category"] for m in metadatas)
    case_category_counts = Counter(case_categories)

    logger.info("=" * 70)
    logger.info("FINAL INGESTION SUMMARY & CATEGORY DISTRIBUTION")
    logger.info("=" * 70)
    logger.info(f"Total Unique Judgments Processed : {processed_cases}")
    logger.info(f"Total Chunks Ingested into Chroma: {collection.count()}")
    logger.info("-" * 70)
    logger.info("Distribution by Unique Cases:")
    for cat, count in case_category_counts.most_common():
        pct = (count / processed_cases) * 100 if processed_cases else 0
        logger.info(f"  * {cat:<32s}: {count:4d} cases ({pct:5.1f}%)")
    logger.info("-" * 70)
    logger.info("Distribution by Chroma Chunks:")
    for cat, count in chunk_category_counts.most_common():
        pct = (count / len(documents)) * 100 if documents else 0
        logger.info(f"  * {cat:<32s}: {count:5d} chunks ({pct:5.1f}%)")
    logger.info("=" * 70)
    logger.info("Ingestion completed successfully!")


if __name__ == "__main__":
    main()

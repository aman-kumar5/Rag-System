"""
Data Ingestion Script: ingest_bns_categorized.py

Ingests BNS 2023, BSA 2023, and BNSS 2023 statutory provisions from law.csv
into ChromaDB collection 'bns_sections' with accurate legal_category tagging.
"""

import os
import csv
import ast
import re
import logging
from collections import Counter
import chromadb
from chromadb.utils import embedding_functions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BASE_DIR)
LAW_CSV = os.path.join(ROOT_DIR, "law.csv")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_data")

COLLECTION_NAME = "bns_sections"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

def classify_section(section_number: str, act: str, chapter: str, title: str, text: str) -> str:
    """
    Classifies a statutory provision into one of the core LawLens legal domains:
    - violent_criminal_assault
    - self_defence_private_defence
    - road_accident_negligence
    - traffic_offence_driving
    - theft_servant_employee
    - theft_robbery_property
    - cyber_financial_fraud
    - domestic_women_rights
    - contract_civil_dispute
    - procedural_evidence
    - general_criminal
    """
    act_upper = act.upper()
    title_lower = title.lower()
    text_lower = text.lower()
    chap_lower = chapter.lower()

    # Extract integer section number if possible
    sec_num = None
    num_match = re.search(r"\d+", str(section_number))
    if num_match:
        sec_num = int(num_match.group(0))

    # Evidence and Procedure Acts
    if "BSA" in act_upper or "EVIDENCE" in act_upper:
        return "procedural_evidence"
    if "BNSS" in act_upper or "PROCEDURE" in act_upper:
        return "procedural_evidence"

    # Bharatiya Nyaya Sanhita (BNS) Specific Mapping
    if "BNS" in act_upper:
        # Private Defence (Sections 34 - 44 BNS)
        if sec_num is not None and 34 <= sec_num <= 44:
            return "self_defence_private_defence"
        if "private defence" in title_lower or "private defence" in text_lower[:200]:
            return "self_defence_private_defence"

        # Road Accident & Negligent Death (Section 106 BNS)
        if sec_num == 106:
            return "road_accident_negligence"

        # Rash Driving (Section 281 BNS)
        if sec_num == 281 or "rash driving" in title_lower:
            return "traffic_offence_driving"

        # Theft by clerk or servant (Section 306 BNS)
        if sec_num == 306 or "clerk or servant" in title_lower:
            return "theft_servant_employee"

        # General Theft, Robbery, Burglary, Snatching, Extortion (Sections 303-315, 329-334 BNS)
        if sec_num is not None and (303 <= sec_num <= 315 or 329 <= sec_num <= 334):
            return "theft_robbery_property"

        # Cheating, Forgery, Financial Fraud, Criminal Breach of Trust (Sections 316-328 BNS)
        if sec_num is not None and (316 <= sec_num <= 328):
            return "cyber_financial_fraud"

        # Offences against Women & Children (Sections 63-99 BNS)
        # Dowry death (80), Cruelty (85-86), Sexual harassment / modesty (74-79)
        if sec_num is not None and (63 <= sec_num <= 99):
            return "domestic_women_rights"
        if any(k in title_lower for k in ["cruelty", "dowry", "woman", "modesty", "rape", "marriage"]):
            return "domestic_women_rights"

        # Violent Offences affecting the human body (Sections 100-146 BNS except 106)
        # Murder (101-105), Attempt to murder (109), Hurt/Grievous hurt (114-125), Assault (130-136)
        if sec_num is not None and (100 <= sec_num <= 146):
            return "violent_criminal_assault"

        # Criminal Intimidation & Extortionate threats (Sections 351-353 BNS)
        if sec_num is not None and (351 <= sec_num <= 353):
            return "violent_criminal_assault"

        # Offences against Public Tranquillity / Rioting / Affray (Sections 189-197 BNS)
        if sec_num is not None and (189 <= sec_num <= 197):
            return "violent_criminal_assault"

        # Defamation (Sections 356 BNS)
        if sec_num == 356 or "defamation" in title_lower:
            return "contract_civil_dispute"

    # Keyword Fallbacks
    if "negligent driving" in text_lower or "rash or negligent" in text_lower:
        return "road_accident_negligence"
    if "hurt" in title_lower or "assault" in title_lower or "murder" in title_lower:
        return "violent_criminal_assault"
    if "theft" in title_lower or "stolen" in title_lower:
        return "theft_robbery_property"
    if "cheating" in title_lower or "forgery" in title_lower:
        return "cyber_financial_fraud"

    return "procedural_evidence" if ("bsa" in act_upper or "bnss" in act_upper) else "general_criminal"

def main():
    if not os.path.exists(LAW_CSV):
        logger.error(f"law.csv not found at {LAW_CSV}")
        return

    logger.info(f"Initializing ChromaDB persistent client at {CHROMA_DIR}")
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL_NAME
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_func,
        metadata={"description": "BNS, BSA, and BNSS 2023 Categorized Statutory Sections"}
    )

    ids = []
    documents = []
    metadatas = []
    category_counts = Counter()

    logger.info(f"Reading and categorizing law sections from {LAW_CSV}...")
    with open(LAW_CSV, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)

        for idx, row in enumerate(reader):
            if not row or len(row) < 2:
                continue
            dict_str = row[1]
            try:
                data = ast.literal_eval(dict_str)
                chunk_id = data.get("chunk_id", f"SEC_{idx}")
                text = data.get("text", "")
                section_number = str(data.get("section_number", "")).strip()
                section_title = str(data.get("section_title", "")).strip()
                chapter = str(data.get("chapter", "")).strip()
                act = str(data.get("act", "BNS 2023")).strip()
                source_label = str(data.get("source_label", f"Section {section_number}, {act}")).strip()

                if not text:
                    continue

                category = classify_section(section_number, act, chapter, section_title, text)
                category_counts[category] += 1

                metadata = {
                    "source_type": "bns_section",
                    "section_number": section_number,
                    "section_title": section_title,
                    "chapter": chapter,
                    "act": act,
                    "source": source_label,
                    "legal_category": category,
                    "case_name": "",
                    "court": "",
                    "year": 0,
                    "citation": source_label
                }

                ids.append(chunk_id)
                documents.append(text)
                metadatas.append(metadata)
            except Exception as e:
                logger.warning(f"Error parsing row {idx}: {e}")

    logger.info(f"Categorization Distribution for {len(documents)} sections:")
    for cat, count in category_counts.most_common():
        logger.info(f"  - {cat}: {count} sections")

    logger.info(f"Ingesting categorized sections into ChromaDB '{COLLECTION_NAME}'...")
    batch_size = 100
    for i in range(0, len(documents), batch_size):
        end_idx = min(i + batch_size, len(documents))
        collection.upsert(
            ids=ids[i:end_idx],
            documents=documents[i:end_idx],
            metadatas=metadatas[i:end_idx]
        )

    logger.info(f"Successfully updated {collection.count()} sections in '{COLLECTION_NAME}'!")

if __name__ == "__main__":
    main()

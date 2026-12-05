"""
Data Ingestion Script: ingest_bns.py

Ingests BNS 2023, BSA 2023, and BNSS 2023 statutory provisions from law.csv
into ChromaDB collection 'bns_sections'.
"""

import os
import csv
import ast
import logging
import chromadb
from chromadb.utils import embedding_functions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAW_CSV = os.path.join(os.path.dirname(BASE_DIR), "law.csv")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_data")

COLLECTION_NAME = "bns_sections"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

def main():
    if not os.path.exists(LAW_CSV):
        logger.error(f"law.csv not found at {LAW_CSV}")
        return

    logger.info(f"Initializing ChromaDB persistent client at {CHROMA_DIR}")
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    
    # Sentence Transformer embedding function
    embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL_NAME
    )
    
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_func,
        metadata={"description": "BNS, BSA, and BNSS 2023 Statutory Sections"}
    )
    
    ids = []
    documents = []
    metadatas = []
    
    logger.info(f"Reading law sections from {LAW_CSV}...")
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
                section_number = data.get("section_number", "")
                section_title = data.get("section_title", "")
                chapter = data.get("chapter", "")
                act = data.get("act", "BNS 2023")
                source_label = data.get("source_label", f"Section {section_number}, {act}")
                
                if not text:
                    continue
                
                metadata = {
                    "source_type": "bns_section",
                    "section_number": str(section_number),
                    "section_title": str(section_title),
                    "chapter": str(chapter),
                    "act": str(act),
                    "source": str(source_label),
                    "case_name": "",
                    "court": "",
                    "year": 0,
                    "citation": str(source_label)
                }
                
                ids.append(chunk_id)
                documents.append(text)
                metadatas.append(metadata)
            except Exception as e:
                logger.warning(f"Error parsing row {idx}: {e}")

    logger.info(f"Loaded {len(documents)} sections. Ingesting into ChromaDB...")
    
    # Upsert in batches of 100
    batch_size = 100
    for i in range(0, len(documents), batch_size):
        end_idx = min(i + batch_size, len(documents))
        collection.upsert(
            ids=ids[i:end_idx],
            documents=documents[i:end_idx],
            metadatas=metadatas[i:end_idx]
        )
        logger.info(f"Ingested batch {i // batch_size + 1}/{(len(documents) + batch_size - 1) // batch_size}")
        
    logger.info(f"Successfully ingested {collection.count()} sections into '{COLLECTION_NAME}'!")

if __name__ == "__main__":
    main()

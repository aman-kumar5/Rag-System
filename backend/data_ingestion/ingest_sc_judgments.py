"""
Data Ingestion Script: ingest_sc_judgments.py

Ingests Supreme Court Judgment PDFs from supreme_court_judgments/
into ChromaDB collection 'sc_judgments'.
"""

import os
import glob
import logging
import pymupdf as fitz  # PyMuPDF
import chromadb
from chromadb.utils import embedding_functions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BASE_DIR)
SC_DIR = os.path.join(ROOT_DIR, "supreme_court_judgments")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_data")

COLLECTION_NAME = "sc_judgments"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
MAX_JUDGMENTS_TO_INGEST = 100  # Index 100 representative judgments for fast development

def extract_pdf_text(filepath: str) -> str:
    """Extract text from PDF using PyMuPDF."""
    try:
        doc = fitz.open(filepath)
        text = ""
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return text.strip()
    except Exception as e:
        logger.warning(f"Error reading PDF {filepath}: {e}")
        return ""

def chunk_text(text: str, max_chars: int = 1500, overlap: int = 200) -> list[str]:
    """Split long judgment text into overlapping chunks."""
    if len(text) <= max_chars:
        return [text]
    
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunk = text[start:end]
        chunks.append(chunk)
        if end == len(text):
            break
        start += (max_chars - overlap)
    return chunks

def main():
    if not os.path.exists(SC_DIR):
        logger.error(f"Supreme Court directory not found at {SC_DIR}")
        return

    logger.info(f"Initializing ChromaDB persistent client at {CHROMA_DIR}")
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    
    embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL_NAME
    )
    
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_func,
        metadata={"description": "Supreme Court Case Law Precedents 1950-2025"}
    )
    
    pdf_files = glob.glob(os.path.join(SC_DIR, "**", "*.PDF"), recursive=True)
    pdf_files += glob.glob(os.path.join(SC_DIR, "**", "*.pdf"), recursive=True)
    
    # Sort to pick recent/diverse judgments
    pdf_files.sort(reverse=True)
    pdf_files = pdf_files[:MAX_JUDGMENTS_TO_INGEST]
    
    logger.info(f"Found {len(pdf_files)} target PDF judgments to ingest...")
    
    ids = []
    documents = []
    metadatas = []
    
    for idx, filepath in enumerate(pdf_files):
        filename = os.path.basename(filepath)
        raw_case_name = os.path.splitext(filename)[0].replace("_", " ")
        import re
        case_name = re.sub(r"\s+\d+$", "", raw_case_name).strip()
        year_dir = os.path.basename(os.path.dirname(filepath))
        year = int(year_dir) if year_dir.isdigit() else 2024
        
        full_text = extract_pdf_text(filepath)
        if not full_text:
            continue
            
        chunks = chunk_text(full_text)
        for c_idx, chunk in enumerate(chunks[:5]):  # limit to first 5 key chunks per case
            chunk_id = f"SC_{idx}_{c_idx}"
            citation = f"{case_name} ({year})"
            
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
                "citation": str(citation)
            }
            
            ids.append(chunk_id)
            documents.append(chunk)
            metadatas.append(metadata)

    logger.info(f"Generated {len(documents)} judgment chunks. Ingesting into ChromaDB...")
    
    batch_size = 100
    for i in range(0, len(documents), batch_size):
        end_idx = min(i + batch_size, len(documents))
        collection.upsert(
            ids=ids[i:end_idx],
            documents=documents[i:end_idx],
            metadatas=metadatas[i:end_idx]
        )
        logger.info(f"Ingested batch {i // batch_size + 1}/{(len(documents) + batch_size - 1) // batch_size}")
        
    logger.info(f"Successfully ingested {collection.count()} SC judgment chunks into '{COLLECTION_NAME}'!")

if __name__ == "__main__":
    main()

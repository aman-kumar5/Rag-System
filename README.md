# LawLens
cd frontend
npm run dev

cd backend
uvicorn app.main:app --reload --port 8000

**Explainable AI Legal Intelligence Platform for Indian Law**

LawLens is an explainable AI-powered legal intelligence platform that combines supervised machine learning, hybrid retrieval-augmented generation, Indian statutory law (BNS 2023, BSA 2023, BNSS 2023), and Supreme Court case law with document intelligence, dependency-aware risk analysis, and counterfactual clause simulation.

> [!IMPORTANT]
> LawLens provides **general legal information** and **AI-generated risk indicators** — **not legal advice**. Always consult a qualified lawyer for legal decisions.

**Startup behavior:** The backend opens ChromaDB and loads the SentenceTransformer embedding model, BM25 `law.csv` index, and query-classifier model on first use rather than during server import. API startup and health checks return sooner; the first legal query can take longer while retrieval resources initialize.

## Architecture

```
                    ┌────────────────────┐
                    │   REACT FRONTEND   │
                    │ Chat | Upload | Risk│
                    └─────────┬──────────┘
                              │ REST (FastAPI)
              ┌───────────────┼────────────────┐
              ▼                                ▼
     LEGAL ISSUE ENGINE                DOCUMENT ENGINE
     (TF-IDF+SVM query clf)        (OCR → clause segmentation
              │                     → TF-IDF+SVM clause clf)
              └───────────────┬────────────────┘
                              ▼
                   HYBRID RETRIEVAL LAYER
              (BM25 + MiniLM embeddings + ChromaDB)
                              │
                              ▼
                     EVIDENCE FUSION
                              │
           ┌──────────────────┼───────────────────┐
           ▼                  ▼                    ▼
     RISK ENGINE      DEPENDENCY GRAPH        GEMINI (grounded
   (weighted rubric)  (SQLite adjacency       generation only)
           │            table)                     │
           ▼                                       ▼
   COUNTERFACTUAL                          CITATION VERIFIER
   SIMULATOR                                       │
           │                                       ▼
           └───────────────────────────────────────┘
                              │
                    EXPLAINABLE OUTPUT
```

## Two Modes

1. **Legal Issue Assistant** — Describe a legal problem → get classification, relevant law/case citations, plain-language explanation, and next steps with an evidence checklist.

2. **Legal Document Intelligence** — Upload a contract/document → get clause segmentation, risk scoring per clause, and a "what if I change this clause" counterfactual simulator.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React + TypeScript, Tailwind CSS, Recharts |
| Backend | Python 3.11+, FastAPI, Pydantic v2 |
| Classical ML | scikit-learn (TF-IDF + SVM) |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| Vector DB | ChromaDB |
| Keyword Retrieval | BM25 (rank_bm25) |
| Database | SQLite (dev) / PostgreSQL (prod) |
| LLM | Google Gemini API (grounded generation only) |
| OCR | Tesseract |
| Document Parsing | PyMuPDF, python-docx |

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Tesseract OCR (system dependency)

### Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Set GEMINI_API_KEY and optionally GEMINI_API_KEY_2 in .env; the backend rotates between them.
# GEMINI_MODEL defaults to gemini-3.8-flash.
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

The frontend proxies API calls to `http://localhost:8000`.

### Run Tests
```bash
cd backend
pytest tests/ -v
```

### Judgment source coverage and verdict extraction

The judgment detail modal retrieves the matching local PDF when its filename matches
the indexed case label. It extracts the full PDF text for the summary request and
keeps the operative-order excerpt separate from the holding. A disposition is shown
only when its quoted passage matches the extracted source text and appears in the
concluding portion. This confirms a match to the local copy, not the document's
authenticity; users should verify case identity and legal sources against an
authoritative publication.

The ingestion script retains a 100-judgment development limit by default, but now
indexes every chunk for each selected judgment. To request full local-corpus ingestion,
set `LAW_LENS_MAX_JUDGMENTS_TO_INGEST=0` before running
`python backend/data_ingestion/ingest_sc_judgments.py`. The repository contains over
26,000 judgment PDFs, so a complete reindex may take substantial time and disk space.
The detail flow can read a selected matching PDF directly without reindexing the corpus.

## Datasets

| Dataset | Description | Location |
|---------|-------------|----------|
| BNS/BSA/BNSS 2023 | Indian statutory law (1,059 sections) | `data/law.csv` |
| SC Judgments | Supreme Court judgments 1950–2025 (26,688 PDFs) | `data/supreme_court_judgments/` |
| Legal Query Classification | Synthetic labelled queries (353 samples across 10 classes) | Generated by `build_query_dataset.py` |
| KanoonGPT Indian Legal Docs | Optional external source dataset; cache removed from this working copy | Download separately if needed |

## Project Structure

```
lawlens/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app entrypoint
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── api/                     # API route handlers
│   │   ├── ml/                      # ML classifiers + training scripts
│   │   ├── retrieval/               # Hybrid retrieval (BM25 + vector)
│   │   ├── documents/               # Document processing pipeline
│   │   ├── risk/                    # Risk scoring + counterfactual engine
│   │   ├── generation/              # Gemini client + citation verifier
│   │   ├── db/                      # Database models + session
│   │   └── schemas/                 # Pydantic request/response models
│   ├── data_ingestion/              # Dataset ingestion scripts
│   ├── tests/                       # pytest tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/                   # Chat, Upload, RiskDashboard, Simulator
│   │   ├── components/              # Reusable UI components
│   │   └── api/                     # Typed API client
│   └── package.json
├── data/                            # Datasets (gitignored except samples)
└── docs/                            # Project documentation
```

## Disclaimers

- This system is an academic/portfolio project and is not intended for use as actual legal counsel.
- All AI-generated outputs are grounded in retrieved evidence but may still contain inaccuracies.
- Uploaded documents are processed in-memory and are not retained beyond the session.
- The risk scoring model is a simplified, rule-based approximation — not a formally verified legal-logic system.

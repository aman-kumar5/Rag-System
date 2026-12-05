# LawLens — Project Analysis & Complete Documentation

> Explainable ML-RAG System for Legal Issue Resolution, Document Risk Analysis, and Evidence-Grounded Action Guidance

## Part 1 — Critical Analysis

### 1.1 What's genuinely strong

- **Grounding discipline.** The "retrieved evidence → Gemini → grounded answer" pattern (never "Gemini → guess") is the single most important design decision. It directly addresses the documented problem of LLMs hallucinating case law.
- **Layered intelligence story.** ML classification → RAG retrieval → graph reasoning → counterfactual simulation → action guidance is a coherent narrative that maps cleanly onto gradable ML-course components.
- **Explainability-first framing.** Showing *why* a risk score changed (not just the new number) is a strong, demoable differentiator.
- **Dataset separation is correct.** Splitting "what the law says" (BNS/BSA/BNSS), "how courts apply it" (SC judgments), and "how to classify a user's query" (labelled query dataset) is the right factoring.

### 1.2 Scope Management

The project is explicitly split into phases:
- **Phase 1 (MVP):** Data ingestion, query classifier, hybrid retrieval, Gemini grounded answers, citation verifier, Mode 1 chat UI
- **Phase 2:** Document upload, clause segmentation, clause classifier, risk scoring, risk dashboard UI
- **Phase 3:** Counterfactual simulator, dependency graph, simulator UI
- **Phase 4:** Polish, evaluation, stretch features (BGE embeddings, reranker, Neo4j, temporal consistency)

### 1.3 Legal & Ethical Safeguards

- Every API response carries a structured `Disclaimer` object (not just prose)
- System never phrases output as "you should sue" — only "courts have generally held that..."
- Uploaded documents are not persisted beyond session
- Citation verification step strips/flags any LLM-generated citation not found in retrieved evidence

### 1.4 Evaluation Plan

| Component | Metric | Target |
|-----------|--------|--------|
| Query Classifier | Precision/Recall/F1 per class | >0.75 macro F1 |
| Retrieval | Recall@5 / MRR on gold set | >0.6 Recall@5 |
| Risk Rubric | Agreement with human ratings (50 clauses) | >70% band match |
| Counterfactual | Qualitative case studies (5 examples) | Direction correct |

## Part 2 — Datasets Available

| Dataset | Records | Format | Location |
|---------|---------|--------|----------|
| BNS 2023 | 358 sections | CSV (Python dict strings) | `law.csv` |
| BSA 2023 | 170 sections | CSV (Python dict strings) | `law.csv` |
| BNSS 2023 | 531 sections | CSV (Python dict strings) | `law.csv` |
| SC Judgments | 26,688 PDFs | PDF (organized by year 1950-2025) | `supreme_court_judgments/` |
| Indian Legal Docs (HuggingFace) | Optional external source dataset; cache removed from this working copy | Arrow/Parquet | Download separately if needed |
| Legal Query Classification | ~250 synthetic | Generated JSON | `data_ingestion/build_query_dataset.py` |

## Part 3 — Risk Rubric v1

Score each dimension 0–100:
- **Keyword/rule hits** (weight 40%): Count of high-severity keyword matches
- **ML clause-classifier confidence** (weight 30%): Probability of risky pattern
- **Missing protective language** (weight 30%, inverse): Absence of notice periods, liability caps, etc.

Overall score = weighted average across dimensions present in the document.

| Band | Score Range |
|------|------------|
| LOW | 0–20 |
| MODERATE | 21–40 |
| ELEVATED | 41–60 |
| HIGH | 61–80 |
| VERY HIGH | 81–100 |

## Part 4 — API Design

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | GET | Health check |
| `/api/query` | POST | Legal issue query → classification + grounded answer |
| `/api/documents/upload` | POST | Upload document for analysis |
| `/api/documents/{id}/clauses` | GET | Get segmented, classified clauses |
| `/api/documents/{id}/risk` | GET | Get full risk breakdown |
| `/api/documents/{id}/simulate` | POST | Counterfactual clause simulation |
| `/api/evidence-checklist` | POST | Get evidence checklist for issue category |

Every response includes a `disclaimer` object and a `citations` array with chunk-level provenance.

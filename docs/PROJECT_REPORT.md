# LawLens Project Report

## 1. Executive overview

LawLens is a local web application with two main workflows:

1. **Legal Issue Assistant:** accepts a free-text account of a legal problem, assigns a preliminary issue category, searches local statutory and Supreme Court corpora, and returns retrieved provisions, candidate cases, reported facts, missing facts, and practical next steps.
2. **Document Analysis:** accepts a legal document, extracts and segments its text, identifies clauses, detects risk patterns, scores risk with a rule-based rubric, and supports clause-change simulation and PDF reporting.

The system is a **hybrid information-retrieval and rules application**, not an end-to-end legal answer-generating LLM. The query classification model is a supervised scikit-learn text classifier. Statutory retrieval combines BM25 and sparse TF-IDF; Supreme Court retrieval uses a locally indexed lexical search, with an optional persisted Chroma/SentenceTransformer path where its model is already available. The normal `/api/query` answer is assembled locally from retrieved evidence. Gemini is called when the user opens a judgment candidate to request a structured case summary; it is not required to retrieve the provisions or produce the primary legal-query response. 

The corpus contains `law.csv` and a local Supreme Court judgment collection. Their presence makes broad corpus search possible, but does not guarantee that every topic is indexed correctly, that a candidate is relevant, or that a source is authoritative. Classifier categories and confidence scores are research aids, not calibrated probabilities of legal correctness.

## 2. Problem, goal, and boundaries

**Problem addressed:** people describe legal incidents in ordinary language, while statutes and judgments are organized by formal legal terminology, acts, sections, and case text. LawLens attempts to connect the user’s description to relevant local records and make those records easier to inspect.

**Project goal:** demonstrate legal-topic classification, local corpus retrieval, source-oriented presentation, document risk analysis, and an interactive application.

**Boundaries:**

- It does not decide liability, guilt, the applicable provision, or the likely outcome of a case.
- A matched title or text excerpt is not independent verification of court identity, source completeness, current law, or relevance.
- The query classifier has a finite set of trained categories. Corpus-wide fallback search helps with topics outside that set, but it cannot invent missing coverage or replace legal research.
- Judgment summaries can fall back to local extractive summaries. Those excerpts may be awkward or incomplete, particularly when a PDF’s text extraction is poor.
- Document-risk findings are deterministic pattern/rubric outputs, not a lawyer’s review or a learned estimate of enforceability.

## 3. Application features

### Legal Issue Assistant

- Free-text issue input and a preliminary issue category with model score.
- “Known facts” retained as what the user reports, rather than asserted as established facts.
- Issue-specific missing-fact prompts, next-step guidance, and evidence checklist.
- Statutory provision candidates drawn from `law.csv`, with source text and act/section metadata.
- Supreme Court judgment candidates retrieved from the local judgment index.
- A candidate detail view that loads full local PDF text if available, otherwise joins indexed chunks; Gemini may create the structured summary on demand, with a local extractive fallback.
- Response formatting and citation/evidence checks on the primary query path are deterministic/local.
- General legal-information disclaimer and source-verification language.

### Document Analysis

- PDF, DOC/DOCX, TXT, and image upload handling (with OCR support where configured); API enforces a 15 MB upload limit.
- Legal-document gate and document-type classification using rules and patterns.
- Clause segmentation and clause-type assignment (payment, termination, liability, confidentiality, indemnity, dispute resolution, or general).
- Risk findings, mitigations, evidence snippets, recommendations, and an overall risk band.
- Interactive evidence checklist, clause simulator, and PDF risk/annotated-document exports.

### Supporting features

- FastAPI JSON endpoints and SQLite-backed document/session persistence.
- React/TypeScript single-page interface with legal assistant, document upload, risk dashboard, simulator, and About views.
- Health and legal-version-check endpoints.

## 4. End-to-end workflows

### 4.1 Legal query path

1. **Browser input:** `ChatPage.tsx` sends the issue through `frontend/src/api/client.ts` using the shared TypeScript request/response types.
2. **API validation:** FastAPI receives a `QueryRequest` and returns a `QueryResponse` defined in `backend/app/schemas/query.py`.
3. **Classification:** the lazy-loaded `QueryClassifier` loads `query_classifier.joblib`, uses its fitted TF-IDF/classifier pipeline to rank issue categories, and extracts alternative labels and a model score. Additional explicit pattern guards correct a few known high-impact confusions (for example, an iron-rod assault should not be treated as a road collision just because the wording contains “hit”). Low-confidence or unrecognized cases can remain unknown rather than being forced into a confident category.
4. **Fact handling:** the user’s account is labeled as user-reported. Category-specific missing facts are generated and already supplied facts are filtered from the prompt list.
5. **Domain routing:** `LegalDomainRouter` selects a primary act/corpus label. Unknown and lower-confidence topics are still allowed to search the local corpus rather than being rejected solely because the label is outside the trained taxonomy.
6. **Statute retrieval:** `BM25Store` reads `law.csv`; it parses the metadata embedded in the CSV row, indexes section title/number/act/body text with BM25 and word/phrase TF-IDF, normalizes query terms, stems words, and fuses the two sparse scores. Confident categories may add legal terms and exact-section candidates. Uncertain categories search the user’s original wording across the corpus to reduce category-overfit effects.
7. **Judgment retrieval:** the retriever queries the local Supreme Court lexical index, pools text chunks, ranks/deduplicates by case, applies minimum score and issue-specific exclusions, and returns only candidates available in the local index. If the lexical index is still warming or relevant records do not score well, the candidate list may be empty. The result is not a guarantee that a relevant judgment exists.
8. **Optional vector signal:** a persisted Chroma collection can supply SentenceTransformer vector similarity where its embedding function is already available. The primary fast query path avoids loading a cold neural embedding model because doing so caused long first-query delays. BM25/TF-IDF is the deterministic fallback.
9. **Grounded formatting:** `local_answer_formatter.py` creates the response from retrieved statutory chunks and metadata. It does not ask Gemini to write the ordinary query response. A citation verifier checks support against local retrieved text; that is a text-support check, not external source authentication.
10. **Response:** the API returns the classification, evidence/provisions, case candidates, reported facts, missing facts, action guidance/checklist, and disclaimer. The frontend renders the sections and lets the user open source text and candidate details.
11. **On-demand precedent summary:** opening a judgment calls `/api/precedent-summary`. The server loads the local PDF/indexed text, tries Gemini for structured facts, issues, holding, evidence, reasoning, rule, and order, and falls back to local extractive summarization on failure. The final order is only presented as verified when the expected concluding excerpt can be matched in the local text. A text match still does not authenticate the judgment against an official court source.

### 4.2 Document analysis path

1. The user uploads a document from `UploadPage.tsx`; the API checks the file type/size.
2. `DocumentPipeline` extracts text (`extract.py`), optionally uses OCR for image/scanned content, and segments the text into clauses (`segment.py`).
3. A rule-based document-type/legal-content check rejects unsupported or non-legal uploads where applicable.
4. `ClauseClassifier` counts regular-expression matches for each clause type and chooses the highest-scoring type; it is not a trained neural classifier.
5. `taxonomy.py` detects risk and mitigation patterns and attaches evidence/rationale/recommendations.
6. `RiskRubric` combines a base score, clause-type baseline, findings, secondary risks, and mitigation deductions, clamps the result, and maps it into LOW through VERY_HIGH bands.
7. `CounterfactualSimulator` reevaluates modified clause text and uses hand-authored dependency rules to propagate score/finding changes to related clause types. This is a deterministic rule graph, not a graph neural network.
8. The API persists the document/session data in SQLite/in-memory cache as implemented, returns clause/risk details, and can generate annotated/report PDFs.

## 5. Data and preprocessing

### Data sources in this checkout

- **`law.csv`** — local statutory corpus. Retrieval code expects each data row to contain a metadata string parsed with Python literal parsing; metadata includes text, section number/title, chapter, act, and source label. This file is central to provision retrieval. The corpus is local project data, not a live legislation service.
- **`data/legal_query_dataset.json`** and **`data/legal_query_dataset.csv`** — supervised examples with a query and category label used by the query-classifier training script. These are the classifier’s labeled training/evaluation source, distinct from `law.csv`.
- **`supreme_court_judgments/`** — year-organized local judgment PDFs plus an ingestion script. Local extracted/indexed text supports candidate search and on-demand summaries. File title, index label, OCR/text quality, completeness, and legal authority must still be checked.
- **SQLite and Chroma data directories** — generated application state/indexes, not source training data. Do not delete these casually if they contain uploaded-document state or built retrieval indexes.

### Preprocessing and feature representation

- Query and corpus words are lowercased/tokenized; BM25 uses an English Snowball stemmer. Common conversational filler and some relationship words are removed from the lexical query so they do not dominate the legal topic.
- The classifier uses scikit-learn `TfidfVectorizer` with word n-grams 1–3, up to 8,000 features, sublinear term frequency, English stop words, `min_df=1`, and `max_df=0.95`.
- Statutory sparse retrieval builds a second TF-IDF representation over stemmed unigram/bigram tokens and combines it with BM25.
- Judgment PDF text is extracted with PyMuPDF for a full local file, or retrieved from indexed chunks. Document extraction uses PDF/DOCX/TXT/image handling and optional Tesseract OCR.
- There is no image-recognition/classification pipeline for legal images. OCR is text extraction, not computer vision classification.

## 6. Classifiers, algorithms, models, and techniques (in sequence)

### Query classification model development

`backend/app/ml/train/train_query_classifier.py` defines these candidate pipelines, all using the same TF-IDF features:

1. **Calibrated Linear SVM:** `LinearSVC(C=1.0, max_iter=5000)` wrapped in `CalibratedClassifierCV(cv=3)` so the app can obtain class scores.
2. **Random Forest:** 200 trees, balanced class weights, unlimited configured depth, and parallel tree fitting.
3. **Multinomial Naive Bayes:** `alpha=0.5`, suitable for nonnegative TF-IDF features.
4. **Logistic Regression:** balanced class weights, max 3,000 iterations.

The script compares candidates using **Stratified 5-Fold Cross Validation**, scoring accuracy and macro-F1. It selects by the tuple (mean accuracy, mean macro-F1), evaluates the selected candidate on a stratified 80/20 holdout split, prints a classification report and confusion matrix, retrains on all labeled examples, and saves the resulting pipeline as `backend/app/ml/query_classifier.joblib`.

**Important interpretation:** these are training-script candidates, not four models voting together at runtime. The running classifier loads one saved sklearn pipeline, then applies a small set of deterministic issue-specific guards. The model score is not a legally calibrated confidence or a measured end-to-end correctness rate. This report does not claim a winning algorithm or accuracy figure without a recorded training output/model audit.

### Retrieval ranking

- **BM25Okapi** ranks statutes and judgment text by term relevance.
- **Sparse TF-IDF cosine similarity** adds word/phrase relevance. In the statutory store, BM25 and normalized sparse similarity are fused at 70/30.
- **Stemming and query cleanup** normalize word forms and reduce conversational noise.
- **Exact section lookup** complements approximate rankers for known high-confidence issue categories.
- **Optional vector similarity:** Chroma + `all-MiniLM-L6-v2` embeddings provide a local semantic signal when initialized/cached; cold loading is intentionally avoided in the ordinary fast query path.
- **Hybrid result processing:** combines available lexical/vector evidence and metadata, filters/deduplicates, sorts, and limits results. It is retrieval ranking, not a supervised relevance classifier trained on human relevance judgments.

### Case summary

- **Gemini API:** on-demand summarization of local judgment source text into structured fields. The source text is included as context; outputs are checked against local text and have a local fallback. Gemini is an optional formatting/summarization layer for this detail workflow, not the source of statutory law and not the primary query classifier.
- **Local extractive fallback:** heuristic selection of relevant passages when Gemini is unavailable or produces no usable fields. Extractive text may contain headings, OCR artifacts, repetitive matter, or incomplete context.

### Document and risk logic

- Document-type and legal-document detection: regex/rule heuristics.
- Clause classification: regex keyword match counts, no training dataset/model.
- Risk findings and mitigations: taxonomy-based patterns and hand-authored rules.
- Overall risk score: weighted deterministic rubric and fixed thresholds.
- Clause simulation: re-run the rules on changed text and propagate through explicit dependencies.

## 7. Mapping to the supplied academic/course techniques

| Technique or lifecycle item in images | LawLens status | What it means here |
|---|---|---|
| Problem identification | Implemented as project scope | Connect plain-language Indian legal queries and document clauses to local evidence and risk flags. |
| Dataset collection | Present | `law.csv`, labeled query JSON/CSV, and the local Supreme Court PDF/index corpus are separate datasets with different roles. Source provenance/coverage still needs documentation. |
| EDA | Limited in code | Training script prints total examples and class counts. No dedicated EDA notebook/plot suite is part of the current app source inventory. |
| Data cleaning/preprocessing | Implemented | TF-IDF, stop-word removal, n-grams, tokenization, stemming, CSV metadata parsing, PDF/DOCX extraction, OCR, and clause segmentation. |
| K-Nearest Neighbours (KNN) | Not used | Neither a query-classifier candidate nor the active retrieval ranker is KNN. |
| Naive Bayes | Candidate, not necessarily deployed | MultinomialNB is compared by the training script; runtime uses the single saved winner. |
| Tree-based classifiers | Random Forest candidate | RF is an ensemble of decision trees. A standalone DecisionTree classifier is not among the current listed candidates. |
| SVM | Candidate | Calibrated LinearSVC is explicitly compared by the training script. It is only the deployed model if it won the saved-model selection. |
| Ensemble / Random Forest | Candidate | RF is compared as a candidate; the training procedure chooses one pipeline rather than ensembling all candidate outputs. |
| K-fold cross validation | Implemented in training | Stratified 5-fold CV compares candidate accuracy and macro-F1. Calibration itself uses 3-fold CV inside the SVM pipeline. |
| Spectral clustering | Not used | There is no spectral clustering pipeline. |
| DBSCAN | Not used | There is no density-based clustering step. |
| Regression | Not used for query output | Query issue prediction is classification. Contract risk uses a deterministic rubric score, not a learned regression model. |
| Accuracy, precision, recall, F1, confusion matrix | Partially implemented | Training code computes accuracy, macro-F1, a holdout classification report (which includes precision/recall/F1), and confusion matrix. No ROC-AUC evaluation is configured. Actual scores should be taken from a fresh training run and recorded, not inferred from classifier confidence. |
| NLP | Implemented in a classical/lightweight form | TF-IDF, n-grams, stemming, stop-word handling, lexical retrieval, classifier, and source-text summarization. No spaCy/Transformer language-understanding pipeline is active in ordinary query classification. |
| Deep learning / computer vision | Not used for legal issue classification | SentenceTransformer is a pretrained embedding model for optional vector retrieval; OCR extracts words from images/scanned pages. No TensorFlow/PyTorch legal classifier or OpenCV visual model was found in the app dependencies. |
| Generative AI | Limited, optional use | Gemini structures on-demand judgment summaries. It does not replace local retrieval or generate the normal legal-query response. |
| Web application | Implemented | React/Vite frontend and FastAPI backend, rather than Streamlit/Flask/Gradio. |
| Version control | Repository metadata present | Git is used for project history; a hosted GitHub repository is not established by this report. |

**Coursework gap:** the lab sheet asks for KNN, Naive Bayes, tree classifiers, SVM, ensembles, clustering (Spectral/DBSCAN), and regression. LawLens currently implements only some of these as query-classifier candidates and does not implement KNN, clustering, or regression. Do not claim those missing algorithms were tested. If the submission rubric requires every lab exercise, they need separate experiments (not necessarily production features), with reproducible metrics and dataset splits.

## 8. File-by-file guide

The list below covers the maintained source, configuration, data, and sample files that define the project. It intentionally does not enumerate generated caches, every judgment PDF, or installed packages under `node_modules`.

### Root files and datasets

| File/folder | Purpose |
|---|---|
| `README.md` | Setup and project overview. Verify its architecture statements against this report; older descriptions may not reflect the current local-first query flow. |
| `.gitignore` | Excludes local secrets, environments, generated data/build outputs, and caches from Git as configured. |
| `law.csv` | Primary statutory retrieval corpus; parsed by `BM25Store`. |
| `lawlens.db` | Local SQLite database file; application data/index state should be treated as persistent local state. |
| `data/legal_query_dataset.json` | Labeled query examples consumed by the classifier training script. |
| `data/legal_query_dataset.csv` | Tabular counterpart/reference for the labeled query data. |
| `RESIDENTIAL_RENTAL_AGREEMENT_test.docx` | Sample/test rental agreement input. |
| `sample_contract.docx` | Sample contract input for document analysis. |
| `sample_contract_underlined.docx` | Contract sample with markup/underlining for export/annotation checks. |
| `sample_contract_underlined.pdf` | PDF sample corresponding to the annotated contract workflow. |
| `SERVICE_AGREEMENT.docx` | Sample service agreement input. |
| `supreme_court_judgments/` | Local judgment PDF corpus and ingestion script; PDFs are records, not source code. |

### Backend API and schemas

| File | Purpose |
|---|---|
| `backend/app/main.py` | Creates FastAPI app, lifespan/database initialization, CORS, and route registration. |
| `backend/app/config.py` | Environment-backed settings: database, corpus/index paths, Gemini configuration, CORS, and related runtime options. |
| `backend/app/api/routes_query.py` | `/api/query` legal issue pipeline and on-demand `/api/precedent-summary`. |
| `backend/app/api/routes_documents.py` | Upload, clauses/risk retrieval, simulation, evidence checklist, reports, and document operations. |
| `backend/app/api/routes_health.py` | Health/status endpoint. |
| `backend/app/api/routes_version.py` | Legal-version checking endpoint. |
| `backend/app/schemas/query.py` | Pydantic request/response contracts for legal queries and precedent details. |
| `backend/app/schemas/documents.py` | Pydantic schemas for upload, clauses, risk, evidence checklists, and simulations. |
| `backend/app/schemas/common.py` | Shared citation structures and standard disclaimer. |
| `backend/app/db/models.py` | SQLAlchemy database models. |
| `backend/app/db/session.py` | Database engine/session setup and initialization. |

### Backend classification, retrieval, and response logic

| File | Purpose |
|---|---|
| `backend/app/ml/query_classifier.py` | Loads the saved query model lazily, ranks categories, applies targeted disambiguation guards, extracts reported/missing facts. |
| `backend/app/ml/query_classifier.joblib` | Serialized trained scikit-learn query-classifier pipeline. Rebuild from labeled data using the training script. |
| `backend/app/ml/train/train_query_classifier.py` | Defines candidate classifiers, cross-validation and holdout evaluation, full-data retraining, artifact save. |
| `backend/app/ml/clause_classifier.py` | Pattern-count clause type classifier. |
| `backend/app/ml/document_type_classifier.py` | Rule/regex document type and legal-document classifier. |
| `backend/app/ml/ipc_bns_mapper.py` | Legacy/compatibility mapping between IPC and BNS section identifiers. |
| `backend/app/ml/nlp_evaluator.py` | Rule-based evaluator of legal-query dimensions. It is not the primary query classifier pipeline described above. |
| `backend/app/retrieval/domain_router.py` | Maps categories to available local legal corpora/primary acts and handles unknown topics. |
| `backend/app/retrieval/bm25_store.py` | Parses `law.csv`; builds BM25 and sparse TF-IDF statutory indexes, exact section lookup. |
| `backend/app/retrieval/hybrid_retriever.py` | Fuses statute and Supreme Court retrieval, applies confidence-aware query choice, filters/deduplicates records, loads judgment text. |
| `backend/app/retrieval/chroma_store.py` | Chroma persistence/collections, local semantic vector retrieval and Supreme Court lexical-index support. |
| `backend/app/retrieval/embeddings.py` | SentenceTransformer embedding helper/model configuration for vector indexing and search. |
| `backend/app/generation/local_answer_formatter.py` | Builds deterministic, locally grounded issue response from retrieved provisions/candidates. |
| `backend/app/generation/local_case_summary.py` | Extractive local fallback for judgment summary fields. |
| `backend/app/generation/gemini_client.py` | Gemini API client, model/key configuration and structured on-demand judgment summary call. |
| `backend/app/generation/gemini_provider.py` | Provider abstraction/helper for Gemini text generation; inspect callers before assuming it participates in the primary `/api/query` path. |
| `backend/app/generation/prompts.py` | Prompt templates and structured generation instructions. |
| `backend/app/generation/citation_verifier.py` | Local citation/case-name/text-support checks; cannot authenticate an external court source. |

### Backend document intelligence, risk, reports, ingestion, and tests

| File/folder | Purpose |
|---|---|
| `backend/app/documents/extract.py` | Text extraction from supported document formats and OCR integration. |
| `backend/app/documents/segment.py` | Splits extracted legal text into clauses/sections. |
| `backend/app/documents/pipeline.py` | Coordinates document extraction, type checks, clause analysis, risk output, and document cache/persistence. |
| `backend/app/risk/taxonomy.py` | Risk/mitigation pattern registry, evidence, explanations, and recommendations. |
| `backend/app/risk/rubric.py` | Deterministic clause/document scoring and risk-band logic. |
| `backend/app/risk/dependency_rules.py` | Hand-authored links between risk/clauses for change propagation. |
| `backend/app/risk/counterfactual.py` | Evaluates original versus modified clauses and generates simulation deltas. |
| `backend/app/reports/pdf_generator.py` | Creates downloadable risk-report PDFs. |
| `backend/app/reports/annotated_contract_exporter.py` | Exports an annotated contract PDF with source layout and risk markings. |
| `backend/data_ingestion/build_query_dataset.py` | Builds/prepares classifier query dataset from project examples. |
| `backend/data_ingestion/ingest_bns.py` | Ingests BNS statutory text into local vector/storage structures. |
| `backend/data_ingestion/ingest_bns_categorized.py` | BNS ingestion variant that attaches issue-category metadata. |
| `backend/data_ingestion/ingest_sc_judgments.py` | Ingests Supreme Court judgment material into local index. |
| `backend/data_ingestion/ingest_sc_categorized.py` | Judgment ingestion variant that attaches category metadata. |
| `backend/requirements.txt` | Python runtime and test dependencies. |
| `backend/.env.example` | Template for environment variables; real `backend/.env` is local secret configuration and must not be shared. |
| `backend/tests/test_annotated_contract_export.py` | Tests annotated contract PDF output. |
| `backend/tests/test_case_summary.py` | Tests precedent summary extraction/verification/fallback behavior. |
| `backend/tests/test_chroma_store.py` | Tests Chroma and retrieval store behaviors. |
| `backend/tests/test_citation_verifier.py` | Tests local citation verification/normalization. |
| `backend/tests/test_comprehensive_regression.py` | Broad regression checks across project behavior. |
| `backend/tests/test_config.py` | Tests runtime settings. |
| `backend/tests/test_documents.py` | Tests document upload/extraction/risk operations. |
| `backend/tests/test_health.py` | Tests health endpoint. |
| `backend/tests/test_query.py` | Tests legal query endpoint/flow. |
| `backend/tests/test_schemas.py` | Tests API schema validation and output structures. |
| `backend/tests/test_version.py` | Tests legal-version checking. |

### Frontend files

| File | Purpose |
|---|---|
| `frontend/src/main.tsx` | React application entry point. |
| `frontend/src/App.tsx` | Route definitions and page composition. |
| `frontend/src/index.css` | Global styles, Tailwind directives, and shared visual rules. |
| `frontend/src/api/client.ts` | HTTP client for backend endpoints. |
| `frontend/src/api/types.ts` | TypeScript API request/response types. |
| `frontend/src/components/Layout.tsx` | Shared page shell, navigation, and layout. |
| `frontend/src/components/DisclaimerBanner.tsx` | Displays legal-information disclaimer. |
| `frontend/src/components/LoadingSpinner.tsx` | Shared loading state. |
| `frontend/src/pages/ChatPage.tsx` | Legal assistant query input, results, statutory candidates, and precedent detail UI. |
| `frontend/src/pages/UploadPage.tsx` | Document upload and clause/risk review. |
| `frontend/src/pages/RiskDashboardPage.tsx` | Document risk dashboard and visual summaries. |
| `frontend/src/pages/SimulatorPage.tsx` | Clause-change simulation interface. |
| `frontend/src/pages/AboutPage.tsx` | Project information page. |
| `frontend/index.html` | Vite HTML entry shell. |
| `frontend/vite.config.ts` | Vite/React/Tailwind development and build configuration. |
| `frontend/tsconfig.json` | TypeScript project references/configuration. |
| `frontend/tsconfig.app.json` | TypeScript options for browser application code. |
| `frontend/tsconfig.node.json` | TypeScript options for Node/Vite configuration. |
| `frontend/package.json` | JavaScript dependencies and dev/build/lint/preview scripts. |
| `frontend/package-lock.json` | Locked frontend dependency tree for repeatable installs. |

## 9. Evaluation, testing, and current limitations

### Model evaluation implemented

The classifier training code has a reproducible evaluation design: stratified five-fold candidate comparison using accuracy and macro-F1, then an 80/20 stratified holdout report and confusion matrix for the selected candidate. Because the training output is not stored as a project evaluation artifact, this report does not claim numeric model performance. A proper submission should save the run output and add per-class precision/recall/F1, support counts, split method/seed, dataset version, and a short error analysis. Cross-validation over a small or synthetic query dataset can overstate generalization to new wording and new legal topics.

Retrieval quality is not measured by the classifier metrics. To assess it, create a human-labeled query-to-section/case relevance set and report Recall@k, Precision@k, MRR or nDCG@k, along with a false-positive review. For the summarizer, compare each field with the judgment’s actual text/operative order; exact phrase matching is only a partial grounding check.

### Testing evidence from recent work

The most recent retrieval/classifier hardening run recorded in this task history passed `backend/tests/test_case_summary.py` (40 passed, one warning, about 11 seconds), including a regression case ensuring an uncertain query can search across statutory acts rather than relying only on a narrow category. A separate focused API query test did not finish promptly during startup/setup and was stopped; therefore, this is not a complete end-to-end performance or deployment certification. No current benchmark under 20 seconds is asserted here.

### Main known limitations

- The label set and training examples constrain the classifier; a new domain can be missed or receive a weak category. Corpus-wide retrieval fallback reduces but does not eliminate this problem.
- Confidence is an internal class score, not a calibrated probability of correctness or legal applicability.
- A search hit can be lexically similar but legally irrelevant. Current case-candidate notes appropriately describe identity and relevance as unverified.
- The large judgment corpus depends on indexing completeness, PDF text extraction, and lexical signal. A query may show no candidates while relevant material exists in an unindexed PDF.
- The vector search path may be cold/unavailable; the quick primary path uses lexical retrieval and therefore has weaker paraphrase understanding than a warmed semantic model.
- Some per-category guards/section mappings are hand-written. New topics need corpus-first retrieval and evaluation rather than another isolated keyword patch.
- Gemini rate limits, network/API availability, selected model support, and latency affect only the on-demand summary path; local fallback remains necessary.
- Risk rules may miss unusual drafting and can flag benign wording. Scores are prioritization aids, not enforceability findings.
- The codebase includes legacy/helper modules and documentation may lag the runtime path; confirm call sites before describing a helper as active.

## 10. Recommended project workflow for academic submission

1. **Problem identification and literature review:** define the user population, Indian-law scope, intended help, safety boundary, and how the application will be evaluated.
2. **Dataset documentation:** document provenance, license/source, coverage and dates for `law.csv` and judgments; describe how query labels were authored; redact sensitive data and separate train/test examples by source or topic where possible.
3. **EDA:** report row counts, missing/duplicate records, act/category/section coverage, class balance, query length, and PDF extraction quality. Plot the main distributions.
4. **Preprocessing:** document cleaning, malformed CSV handling, deduplication, stemming, TF-IDF settings, chunking, OCR and quality checks. Avoid leakage between related queries/cases across train/test splits.
5. **Model experiments:** compare the required KNN, Naive Bayes, tree, SVM and ensemble algorithms on the same train/test protocol if the course requires them. Keep Spectral/DBSCAN as a separate unsupervised experiment only if there is a defensible clustering objective; these are not substitutes for labeled classification. Regression needs a genuinely continuous target; the current rubric score is rules-based and does not create a regression dataset.
6. **Evaluation:** publish accuracy, per-class precision/recall/F1, macro-F1, confusion matrix and cross-validation details; for retrieval, add manually judged relevance and ranking metrics. Include failure cases such as iron-rod assault, unfamiliar statutory topics, and mislabeled/unavailable judgment records.
7. **Application integration:** preserve separate classification, evidence retrieval, summary formatting, and verification layers; show uncertainty and local source status in the UI.
8. **Documentation and presentation:** explain the architecture and data lineage, include example inputs/outputs and limitations, provide reproducible run steps, and never describe an unrun algorithm as implemented or a search result as verified precedent.

## 11. Runtime and environment notes

- Backend entrypoint is `backend/app/main.py`; dependencies are in `backend/requirements.txt`.
- Frontend is a Vite React/TypeScript app under `frontend/`; its scripts are `dev`, `build`, `lint`, and `preview`.
- Runtime secrets belong in local environment configuration. **Never paste or commit Gemini API keys**; share key names/configuration only. This report does not include `.env` contents.
- Chroma data, SQLite state, model artifacts, installed packages, Vite build output, and Python caches are generated/local artifacts; distinguish them from source code and from the original legal corpus before cleanup.

## 12. Glossary

- **TF-IDF:** sparse weighting that emphasizes terms distinctive to a document/query relative to the corpus.
- **BM25:** probabilistic lexical ranking based on term frequency, document length, and corpus frequency.
- **N-gram:** a sequence of adjacent words; 1–3 word n-grams let the classifier use phrases as well as individual words.
- **SVM / LinearSVC:** a margin-based classifier; calibration adds score estimates usable for ranking categories.
- **Random Forest:** many decision trees trained with sampling/random feature choices whose outputs are aggregated.
- **Multinomial Naive Bayes:** probabilistic text classifier that estimates class likelihoods from nonnegative word features.
- **Stratified K-fold:** repeats evaluation across folds while approximately preserving class proportions.
- **Macro-F1:** average F1 across classes, giving rare categories equal weight to common ones.
- **Chroma / embeddings:** local vector database and numerical semantic representations that can retrieve paraphrases by vector similarity.
- **Extractive summary:** selected source passages arranged into fields; it does not necessarily restate the legal reasoning in polished prose.


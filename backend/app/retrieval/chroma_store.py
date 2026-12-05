"""
ChromaStore Module

Provides vector search interfaces for BNS statutory provisions and Supreme Court judgments.
"""

import os
import re
import logging
import threading

logger = logging.getLogger(__name__)

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(os.path.dirname(THIS_DIR))
CHROMA_DIR = os.path.join(BACKEND_DIR, "chroma_data")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

class ChromaStore:
    def __init__(self, chroma_dir: str = CHROMA_DIR):
        self.chroma_dir = chroma_dir
        self.client = None
        self.embedding_func = None
        self.bns_collection = None
        self.sc_collection = None
        self._embedding_lock = threading.Lock()
        self._semantic_failed = False
        self._initialize_lock = threading.Lock()
        self._sc_lexical_lock = threading.Lock()
        self._sc_lexical_rows = None
        self._sc_lexical_index = None
        self._sc_lexical_building = False
        self._sc_lexical_failed = False
        self._initialized = False

    @property
    def sc_lexical_status(self) -> str:
        if getattr(self, "_sc_lexical_rows", None) is not None:
            return "ready"
        if getattr(self, "_sc_lexical_building", False):
            return "loading"
        return "unavailable" if getattr(self, "_sc_lexical_failed", False) else "not_started"

    def initialize(self):
        if self._initialized:
            return
        with self._initialize_lock:
            if self._initialized:
                return
            try:
                # Import Chroma only when retrieval is actually requested. Its
                # import, SQLite setup, and persisted collection scan are costly.
                import chromadb

                self.client = chromadb.PersistentClient(path=self.chroma_dir)
                self.bns_collection = self.client.get_or_create_collection(name="bns_sections")
                self.sc_collection = self.client.get_or_create_collection(name="sc_judgments")
                self._initialized = True
                logger.info("ChromaStore connected to %s; embedding model will load on first semantic query.", self.chroma_dir)
            except Exception as e:
                self._sc_lexical_failed = True
                logger.error("Failed to initialize ChromaStore: %s", e)

    def _semantic_collections(self):
        """Return collections bound to the embedding function, loading it once on demand."""
        if not self.client:
            self.initialize()
        if not self.client:
            return []
        if self._semantic_failed:
            return []
        if self.embedding_func is None and not self._semantic_failed:
            with self._embedding_lock:
                if self.embedding_func is None and not self._semantic_failed:
                    try:
                        # The interactive path must never wait for Hub retries.
                        # Use only the local model snapshot; a cold/unavailable
                        # model falls back to the CSV lexical index immediately.
                        os.environ.setdefault("HF_HUB_OFFLINE", "1")
                        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                        from chromadb.utils import embedding_functions
                        from huggingface_hub import snapshot_download

                        # Query only from an already cached model. A missing
                        # model falls back to the local BM25/TF-IDF index rather
                        # than blocking startup on network retries.
                        model_path = snapshot_download(
                            repo_id=EMBEDDING_MODEL_NAME,
                            local_files_only=True,
                        )
                        self.embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
                            model_name=model_path,
                            local_files_only=True,
                        )
                        self.bns_collection = self.client.get_collection(
                            name="bns_sections", embedding_function=self.embedding_func
                        )
                        self.sc_collection = self.client.get_collection(
                            name="sc_judgments", embedding_function=self.embedding_func
                        )
                    except Exception as exc:
                        self._semantic_failed = True
                        logger.info("Local semantic model unavailable; using BM25/TF-IDF retrieval (%s).", type(exc).__name__)
        return [self.bns_collection, self.sc_collection]

    def query(self, query_text: str, top_k: int = 5, source_type: str = None) -> list[dict]:
        """
        Query ChromaDB collections for vector search results.
        Returns a list of result dicts containing id, text, metadata, distance, score.
        """
        results = []
        if not self.client:
            self.initialize()
            if not self.client:
                logger.warning("ChromaStore client not initialized.")
                return results

        try:
            collections_to_search = []
            semantic_collections = self._semantic_collections()
            if source_type == "bns":
                collections_to_search = semantic_collections[:1]
            elif source_type == "sc":
                collections_to_search = semantic_collections[1:2]
            else:
                collections_to_search = semantic_collections

            for col in collections_to_search:
                if not col or col.count() == 0:
                    continue
                
                res = col.query(
                    query_texts=[query_text],
                    n_results=top_k
                )
                
                if res and res.get("documents") and len(res["documents"]) > 0:
                    docs = res["documents"][0]
                    metas = res["metadatas"][0] if res.get("metadatas") else [{}] * len(docs)
                    ids = res["ids"][0] if res.get("ids") else [f"doc_{i}" for i in range(len(docs))]
                    distances = res["distances"][0] if res.get("distances") else [0.5] * len(docs)
                    
                    for doc, meta, doc_id, dist in zip(docs, metas, ids, distances):
                        score = max(0.0, float(1.0 - dist))
                        results.append({
                            "id": doc_id,
                            "text": doc,
                            "metadata": meta,
                            "score": round(score, 4),
                            "source_type": meta.get("source_type", "bns_section")
                        })
        except Exception as e:
            logger.error(f"Error querying ChromaStore: {e}")

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def query_sc_lexical(self, query_text: str, top_k: int = 10) -> list[dict]:
        """Search the local Supreme Court text index without loading embeddings."""
        if self._sc_lexical_index is None:
            with self._sc_lexical_lock:
                if self._sc_lexical_index is None and not self._sc_lexical_building:
                    self._sc_lexical_building = True
                    self._sc_lexical_failed = False
                    threading.Thread(
                        target=self._build_sc_lexical_index,
                        name="lawlens-sc-lexical-index",
                        daemon=True,
                    ).start()
            # Corpus-wide materialization and BM25 setup can take a long time.
            # Do not hold the user query open; statute retrieval can complete
            # from law.csv while this local index warms for a later request.
            return []

        rows = self._sc_lexical_rows or []
        index = self._sc_lexical_index
        terms = re.findall(r"[a-z0-9]+", (query_text or "").casefold())
        if not index or not terms:
            return []
        scores = index.get_scores(terms)
        max_score = max(scores) if len(scores) and max(scores) > 0 else 1.0
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        results = []
        for row_index in ranked:
            if scores[row_index] <= 0:
                continue
            row = self._sc_lexical_rows[row_index]
            metadata = dict(row["metadata"])
            metadata.setdefault("source_type", "sc_judgment")
            results.append({
                "id": row["id"],
                "text": row["text"],
                "metadata": metadata,
                "score": round(float(scores[row_index] / max_score), 4),
                "source_type": "sc_judgment",
            })
        return results

    def _build_sc_lexical_index(self) -> None:
        """Load the persisted judgment corpus off the request thread once."""
        try:
            if not self.client:
                self.initialize()
            if not self.sc_collection:
                self._sc_lexical_failed = True
                return

            from rank_bm25 import BM25Okapi

            data = self.sc_collection.get(include=["documents", "metadatas"])
            docs = data.get("documents") or []
            metas = data.get("metadatas") or [{} for _ in docs]
            ids = data.get("ids") or [f"sc_{i}" for i in range(len(docs))]
            rows = [
                {"id": doc_id, "text": document or "", "metadata": metadata or {}}
                for doc_id, document, metadata in zip(ids, docs, metas)
                if document and document.strip()
            ]
            tokenize = lambda text: re.findall(r"[a-z0-9]+", text.casefold())
            index = BM25Okapi([tokenize(row["text"]) for row in rows]) if rows else None
            self._sc_lexical_rows = rows
            self._sc_lexical_index = index
            logger.info("Prepared local Supreme Court lexical index over %s text chunks.", len(rows))
        except Exception as exc:
            self._sc_lexical_failed = True
            logger.warning("Could not prepare local judgment keyword search (%s).", type(exc).__name__)
        finally:
            self._sc_lexical_building = False

    def get_case_chunks(self, case_name: str, case_id: str | None = None) -> list[dict]:
        """Return chunks for one indexed judgment file, ordered by chunk id."""
        if not self.client:
            self.initialize()
        if not self.sc_collection or not case_name:
            return []
        try:
            result = self.sc_collection.get(
                where={"case_name": case_name},
                include=["documents", "metadatas"],
            )
            rows = []
            for doc_id, document, metadata in zip(
                result.get("ids", []),
                result.get("documents", []),
                result.get("metadatas", []),
            ):
                rows.append({"id": doc_id, "text": document or "", "metadata": metadata or {}})

            def group_key(row_id: str) -> str:
                pieces = row_id.split("_")
                return "_".join(pieces[:-1]) if len(pieces) >= 3 else row_id

            if case_id:
                selected_group = group_key(case_id)
                rows = [row for row in rows if group_key(row["id"]) == selected_group]
            else:
                groups: dict[str, list[dict]] = {}
                for row in rows:
                    groups.setdefault(group_key(row["id"]), []).append(row)
                rows = max(groups.values(), key=len, default=[])

            def chunk_order(row: dict) -> tuple[int, str]:
                match = re.search(r"_(\d+)$", row["id"])
                return (int(match.group(1)), row["id"]) if match else (0, row["id"])

            return sorted(rows, key=chunk_order)
        except Exception as exc:
            logger.warning("Could not load all chunks for judgment %r: %s", case_name, exc)
            return []

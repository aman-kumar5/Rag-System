"""
BM25Store Module

Keyword-based retrieval using BM25Okapi for exact statutory section numbers,
legal terminology, and case citations.
"""

import os
import csv
import ast
import logging
import re
from rank_bm25 import BM25Okapi
from nltk.stem.snowball import SnowballStemmer
from sklearn.feature_extraction.text import TfidfVectorizer

logger = logging.getLogger(__name__)
_STEMMER = SnowballStemmer("english")
_QUERY_FILLER = {
    "a", "about", "am", "an", "and", "are", "as", "at", "be", "been", "but", "can",
    "do", "does", "for", "from", "got", "has", "have", "help", "how", "i", "in", "is",
    "it", "me", "my", "of", "on", "or", "please", "should", "someone", "the", "their",
    "them", "there", "this", "to", "was", "we", "what", "when", "where", "who", "why",
    "with", "would", "you", "your",
}
_RELATION_CONTEXT = {"friend", "son", "daughter", "brother", "sister", "wife", "husband", "mother", "father"}

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(os.path.dirname(THIS_DIR))
ROOT_DIR = os.path.dirname(BACKEND_DIR)
LAW_CSV = os.path.join(ROOT_DIR, "law.csv")

class BM25Store:
    def __init__(self, law_csv_path: str = LAW_CSV):
        self.law_csv_path = law_csv_path
        self.corpus_docs = []
        self.corpus_metadatas = []
        self.bm25 = None
        self.vectorizer = None
        self.tfidf_matrix = None
        self.build_index()

    def tokenize(self, text: str) -> list[str]:
        """Normalize words and inflections consistently for corpus and query search."""
        return [_STEMMER.stem(word) for word in re.findall(r"[a-z0-9]+", (text or "").lower())]

    def tokenize_query(self, text: str) -> list[str]:
        """Discard conversational framing so relationship/filler words do not swamp the legal topic."""
        words = re.findall(r"[a-z0-9]+", (text or "").lower())
        if re.search(r"\bmy\s+(?:friend|son|daughter|brother|sister|wife|husband|mother|father)\b", text or "", re.I):
            words = [word for word in words if word not in _RELATION_CONTEXT]
        filtered = [word for word in words if word not in _QUERY_FILLER]
        meaningful = filtered or words
        return [_STEMMER.stem(word) for word in meaningful]

    def build_index(self):
        if not os.path.exists(self.law_csv_path):
            logger.warning(f"law.csv not found at {self.law_csv_path}")
            return

        try:
            tokenized_corpus = []
            normalized_documents = []
            with open(self.law_csv_path, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader, None)  # Skip header
                for idx, row in enumerate(reader):
                    if not row or len(row) < 2:
                        continue
                    try:
                        data = ast.literal_eval(row[1])
                        text = data.get("text", "")
                        sec_num = data.get("section_number", "")
                        sec_title = data.get("section_title", "")
                        act = data.get("act", "BNS 2023")
                        source_label = data.get("source_label", f"Section {sec_num}, {act}")
                        
                        if not text:
                            continue
                            
                        metadata = {
                            "source_type": {
                                "BNS 2023": "bns_section",
                                "BSA 2023": "bsa_section",
                                "BNSS 2023": "bnss_section",
                            }.get(str(act).strip(), "bns_section"),
                            "section_number": str(sec_num),
                            "section_title": str(sec_title),
                            "act": str(act),
                            "source": str(source_label),
                            "citation": str(source_label)
                        }
                        
                        self.corpus_docs.append(text)
                        self.corpus_metadatas.append(metadata)
                        tokenized = self.tokenize(f"Section {sec_num} {sec_title} {act} {text}")
                        tokenized_corpus.append(tokenized)
                        normalized_documents.append(" ".join(tokenized))
                    except Exception:
                        continue

            if tokenized_corpus:
                self.bm25 = BM25Okapi(tokenized_corpus)
                # Local sparse word and phrase vectors provide a second ranking
                # signal without downloading or loading a neural model.
                self.vectorizer = TfidfVectorizer(
                    ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b",
                    lowercase=False, sublinear_tf=True,
                )
                self.tfidf_matrix = self.vectorizer.fit_transform(normalized_documents)
                logger.info(f"Built BM25 and TF-IDF indexes over {len(tokenized_corpus)} statutory documents from {self.law_csv_path}.")
        except Exception as e:
            logger.error(f"Error building BM25 index: {e}")

    def query(self, query_text: str, top_k: int = 5) -> list[dict]:
        """
        Query the BM25 index. Returns top_k documents with normalized scores.
        """
        if not self.bm25 or not self.corpus_docs:
            return []

        try:
            tokenized_query = self.tokenize_query(query_text)
            scores = self.bm25.get_scores(tokenized_query)
            max_score = max(scores) if len(scores) > 0 and max(scores) > 0 else 1.0
            vector_scores = [0.0] * len(scores)
            if self.vectorizer is not None and self.tfidf_matrix is not None and tokenized_query:
                query_vector = self.vectorizer.transform([" ".join(tokenized_query)])
                vector_scores = (self.tfidf_matrix @ query_vector.T).toarray().ravel().tolist()
            max_vector_score = max(vector_scores) if vector_scores and max(vector_scores) > 0 else 1.0
            fused_scores = [
                0.70 * float(score / max_score) + 0.30 * float(vector_scores[idx] / max_vector_score)
                for idx, score in enumerate(scores)
            ]
            top_indices = sorted(range(len(scores)), key=lambda i: fused_scores[i], reverse=True)[:top_k]

            results = []
            for idx in top_indices:
                if scores[idx] <= 0:
                    continue
                score = round(float(fused_scores[idx]), 4)
                results.append({
                    "id": f"BM25_{idx}",
                    "text": self.corpus_docs[idx],
                    "metadata": self.corpus_metadatas[idx],
                    "score": score,
                    "bm25_score": round(float(scores[idx] / max_score), 4),
                    "tfidf_score": round(float(vector_scores[idx]), 4),
                    "source_type": self.corpus_metadatas[idx].get("source_type", "bns_section")
                })
            return results
        except Exception as e:
            logger.error(f"Error querying BM25Store: {e}")
            return []

    def get_sections(self, section_numbers: set[str], act: str | None = None) -> list[dict]:
        """Load exact statutory records from law.csv when a classified issue has core sections.

        Exact lookup complements semantic search: it prevents a relevant section from
        disappearing just because unrelated provisions scored higher for a short query.
        """
        wanted = {str(number).strip() for number in section_numbers}
        wanted_act = str(act).strip().casefold() if act else None
        if not wanted:
            return []
        results = []
        seen = set()
        for index, metadata in enumerate(self.corpus_metadatas):
            section_number = str(metadata.get("section_number", "")).strip()
            act = str(metadata.get("act", ""))
            key = (act, section_number)
            if (
                section_number not in wanted
                or (wanted_act and act.casefold() != wanted_act)
                or key in seen
                or index >= len(self.corpus_docs)
            ):
                continue
            seen.add(key)
            results.append({
                "id": f"LAWCSV_{act}_{section_number}",
                "text": self.corpus_docs[index],
                "metadata": dict(metadata),
                "score": 1.0,
                "source_type": metadata.get("source_type", "bns_section"),
            })
        return results

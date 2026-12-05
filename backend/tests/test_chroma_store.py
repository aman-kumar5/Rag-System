import threading
import time

from app.retrieval.chroma_store import ChromaStore


def test_supreme_court_keyword_query_is_cached_and_avoids_embeddings():
    class FakeCollection:
        calls = 0

        def get(self, include):
            self.calls += 1
            assert include == ["documents", "metadatas"]
            return {
                "ids": ["case_a_0", "case_b_0", "case_c_0"],
                "documents": [
                    "The Court considered the rash driving and fatal road collision.",
                    "The dispute concerned a bank employee and gratuity forfeiture.",
                    "The court considered a land boundary and title dispute.",
                ],
                "metadatas": [
                    {"case_name": "Accident case", "source_type": "sc_judgment"},
                    {"case_name": "Employment case", "source_type": "sc_judgment"},
                    {"case_name": "Property case", "source_type": "sc_judgment"},
                ],
            }

    store = ChromaStore.__new__(ChromaStore)
    store.client = object()
    store.sc_collection = FakeCollection()
    store._sc_lexical_lock = threading.Lock()
    store._sc_lexical_rows = None
    store._sc_lexical_index = None
    store._sc_lexical_building = False

    # Prepare the fake corpus directly; production requests schedule this
    # corpus-wide preparation in a background thread.
    store._build_sc_lexical_index()
    results = store.query_sc_lexical("rash driving fatal collision", top_k=2)
    store.query_sc_lexical("bank gratuity", top_k=2)

    assert results[0]["metadata"]["case_name"] == "Accident case"
    assert results[0]["source_type"] == "sc_judgment"
    assert store.sc_collection.calls == 1


def test_first_judgment_query_schedules_corpus_load_without_waiting():
    started = threading.Event()
    release = threading.Event()

    class SlowCollection:
        def get(self, include):
            started.set()
            release.wait(timeout=2)
            return {"ids": [], "documents": [], "metadatas": []}

    store = ChromaStore.__new__(ChromaStore)
    store.client = object()
    store.sc_collection = SlowCollection()
    store._sc_lexical_lock = threading.Lock()
    store._sc_lexical_rows = None
    store._sc_lexical_index = None
    store._sc_lexical_building = False

    start = time.perf_counter()
    assert store.query_sc_lexical("rash driving", top_k=2) == []
    assert time.perf_counter() - start < 0.25
    assert started.wait(timeout=1)
    release.set()

# rag_pipeline/retriever.py
from typing import List, Dict, Any
import numpy as np

class RAGRetriever:
    def __init__(self, vector_store, embedding_manager, top_k=5):
        self.vector_store = vector_store
        self.embedding_manager = embedding_manager
        self.top_k = top_k

    def retrieve(self, query: str, top_k: int = 5, score_threshold: float = 0.0) -> List[Dict[str, Any]]:
        print(f"Retrieving top {top_k} documents for query: '{query}'")

        # 1️⃣ Get query embedding
        query_embedding = self.embedding_manager.get_embedding([query])[0]

        # 2️⃣ Query vector store
        results = self.vector_store.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k,
            include=['documents', 'metadatas', 'distances']
        )

        retrieved_docs = []

        if results['documents'] and results['documents'][0]:
            documents = results['documents'][0]
            metadatas = results['metadatas'][0]
            distances = results['distances'][0]

            for i, (doc, metadata, distance) in enumerate(zip(documents, metadatas, distances)):
                # 3️⃣ Normalize distance → similarity_score [0,1]
                # Chroma uses cosine distance by default: closer to 0 = more similar
                similarity_score = max(0.0, 1 - distance)

                if similarity_score >= score_threshold:
                    retrieved_docs.append({
                        'content': doc,
                        'metadata': metadata,
                        'similarity_score': similarity_score,
                        'distance': distance,
                        'rank': i + 1
                    })

                print(f"Rank {i+1}: Distance={distance:.4f}, Similarity Score={similarity_score:.4f}")

        if not retrieved_docs:
            print("No documents passed the score threshold. Returning top documents anyway for debugging.")
            # Optional: return top documents ignoring threshold to avoid empty results
            for i, (doc, metadata, distance) in enumerate(zip(documents, metadatas, distances)):
                similarity_score = max(0.0, 1 - distance)
                retrieved_docs.append({
                    'content': doc,
                    'metadata': metadata,
                    'similarity_score': similarity_score,
                    'distance': distance,
                    'rank': i + 1
                })

        return retrieved_docs

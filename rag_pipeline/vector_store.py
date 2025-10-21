# rag_pipeline/vector_store.py
import os, uuid
import chromadb
from typing import List, Any

class VectorStore:
    def __init__(self, collection_name='pdf_document', persist_directory='../data/vector_store/'):
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.client = None
        self.collection = None
        self._initialize_store()

    def _initialize_store(self):
        os.makedirs(self.persist_directory, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_directory)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "PDF Document Collection"}
        )
        print(f"Vector store initialized: {self.collection_name}, documents={self.collection.count()}")

    def add_documents(self, documents: List[Any], embeddings: list):
        ids, metadatas, docs, embeds = [], [], [], []

        for i, (doc, embed) in enumerate(zip(documents, embeddings)):
            doc_id = f"doc_{uuid.uuid4().hex[:8]}_{i}"
            ids.append(doc_id)
            meta = dict(doc.metadata)
            meta['doc_index'] = i
            meta['content_length'] = len(doc.page_content)
            metadatas.append(meta)
            docs.append(doc.page_content)
            embeds.append(embed.tolist())

        self.collection.add(
            ids=ids,
            embeddings=embeds,
            metadatas=metadatas,
            documents=docs
        )
        print(f"Added {len(documents)} documents to vector store")

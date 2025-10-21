# rag_service.py
import os
from dotenv import load_dotenv
from rag_pipeline.ingestion import (
    load_text_directory,
    load_csv,
    load_excel,
    load_pdf,
    split_documents
)
from rag_pipeline.embeddings import EmbeddingManager
from rag_pipeline.vector_store import VectorStore
from rag_pipeline.retriever import RAGRetriever
from rag_pipeline.rag_qa import rag_qa
from langchain_google_genai import ChatGoogleGenerativeAI

# -----------------------------
# 1️⃣ Load environment variables
# -----------------------------
load_dotenv()
gemini_api_key = os.getenv("GOOGLE_API_KEY")

# -----------------------------
# 2️⃣ Initialize LLM
# -----------------------------
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-pro",
    google_api_key=gemini_api_key,
)

# -----------------------------
# 3️⃣ Load documents
# -----------------------------
text_docs = load_text_directory("data/text_files")
csv_docs = load_csv("data/csv/FIR_DATASET.csv")
excel_docs = load_excel("data/excel/Book1.xlsx")
pdf_docs = load_pdf("data/pdf/ipc_act.pdf")

# Combine all docs
all_docs = text_docs + csv_docs + excel_docs + pdf_docs

# -----------------------------
# 4️⃣ Split documents into chunks
# -----------------------------
chunks = split_documents(all_docs)
print(f"Total chunks loaded: {len(chunks)}")

# -----------------------------
# 5️⃣ Initialize embeddings & vector store
# -----------------------------
embedding_manager = EmbeddingManager()
vector_store = VectorStore()

# Generate embeddings for all chunks
texts = [doc.page_content for doc in chunks]
embeddings = embedding_manager.model.encode(texts, show_progress_bar=True)

# Store chunks in vector DB
vector_store.add_documents(chunks, embeddings)

# -----------------------------
# 6️⃣ Initialize retriever
# -----------------------------
retriever = RAGRetriever(vector_store, embedding_manager, top_k=5)

# -----------------------------
# 7️⃣ Function to answer queries
# -----------------------------
def get_answer(query: str) -> str:
    """
    Returns the RAG-based answer for a given query using Gemini LLM.
    """
    return rag_qa(query, retriever, llm)
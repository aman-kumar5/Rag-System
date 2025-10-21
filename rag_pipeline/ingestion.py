# rag_pipeline/ingestion.py
import os
from langchain_core.documents import Document
from langchain.document_loaders import TextLoader, UnstructuredCSVLoader
from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader, PyMuPDFLoader
from langchain_community.document_loaders.excel import UnstructuredExcelLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter

# Create sample text files
os.makedirs("../data/text_files", exist_ok=True)
sample_text = {
    "../data/text_files/python_intro.txt": """...""",  # Keep your full content here
    "../data/text_files/machine_learning.txt": """..."""
}

for filepath, content in sample_text.items():
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

# Text Loader
def load_text_file(path):
    loader = TextLoader(path, encoding="utf-8")
    return loader.load()

# Directory Loader
def load_text_directory(path="../data/text_files"):
    dir_loader = DirectoryLoader(
        path,
        glob="**/*.txt",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
        show_progress=False
    )
    return dir_loader.load()

# PDF Loader
def load_pdf(path):
    loader = PyPDFLoader(path)
    return loader.load()

# Excel Loader
def load_excel(path):
    loader = UnstructuredExcelLoader(path)
    return loader.load()

# CSV Loader
def load_csv(path):
    loader = UnstructuredCSVLoader(path)
    return loader.load()

# Split documents into chunks
def split_documents(documents, chunk_size=500, chunk_overlap=300):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", " ", ""]
    )
    return splitter.split_documents(documents)
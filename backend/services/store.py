from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import Chroma

from backend.config import CHROMA_DIR
from backend.services.embeddings import get_embeddings


def build_vector_store(chunks):
    return Chroma.from_documents(
        documents=chunks,
        embedding=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )


def build_bm25(chunks, k=20):
    return BM25Retriever.from_documents(chunks, k=k)


def build_retriever(vector_store, bm25):
    return EnsembleRetriever(
        retrievers=[bm25, vector_store.as_retriever()],
        weights=[0.5, 0.5],
    )

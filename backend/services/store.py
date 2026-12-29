import re

from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import Chroma

from backend.config import CHROMA_DIR, RETRIEVE_CANDIDATES
from backend.services.embeddings import get_embeddings

STOPWORDS = set(
    "a an the is are was were be been what which who whom how when where why "
    "does do did of to in on for at by with from and or as it its this that "
    "these those s".split()
)


def bm25_tokenize(text):
    """Lowercase words without punctuation or common filler words.

    The default BM25 tokenizer splits on whitespace only, so a query for
    "pager" did not match the document word "pager.". Cleaning tokens makes
    keyword search work as expected on normal prose.
    """
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [word for word in words if word not in STOPWORDS]


def build_vector_store(chunks, persist_directory=None):
    return Chroma.from_documents(
        documents=chunks,
        embedding=get_embeddings(),
        persist_directory=persist_directory or CHROMA_DIR,
    )


def build_bm25(chunks, k=RETRIEVE_CANDIDATES):
    return BM25Retriever.from_documents(
        chunks,
        k=k,
        preprocess_func=bm25_tokenize,
    )


def build_retriever(vector_store, bm25, k=RETRIEVE_CANDIDATES):
    """Blend keyword search (BM25) with semantic vector search.

    Both sides now fetch the same number of candidates (k=20 by default).
    Before, BM25 fetched 20 and vectors only 4, so the 50/50 blend leaned
    heavily toward keyword matches.
    """
    vector_retriever = vector_store.as_retriever(search_kwargs={"k": k})
    return EnsembleRetriever(
        retrievers=[bm25, vector_retriever],
        weights=[0.5, 0.5],
    )

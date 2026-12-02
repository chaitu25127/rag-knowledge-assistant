from backend.services.chunking import chunk_documents
from backend.services.generate import generate_answer
from backend.services.loaders import load_document
from backend.services.rerank import rerank
from backend.services.store import build_bm25, build_retriever, build_vector_store


def ingest(file_path):
    chunks = chunk_documents(load_document(file_path))
    vector_store = build_vector_store(chunks)
    return build_retriever(vector_store, build_bm25(chunks))


def ask(query, retriever):
    results = retriever.invoke(query)
    return generate_answer(query, rerank(results, query))

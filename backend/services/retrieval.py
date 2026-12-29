from backend.config import RERANK_TOP_N, RETRIEVE_CANDIDATES
from backend.services.rerank import rerank_scored
from backend.services.store import build_bm25, build_retriever


class RetrieverBundle:
    """Holds the indexes for one document collection and runs searches.

    Four modes are supported so the benchmark can compare them on the exact
    same chunks and questions:

    - vector:        Chroma similarity search only
    - bm25:          keyword search only
    - hybrid:        BM25 + vector search fused 50/50, no reranking
    - hybrid_rerank: hybrid candidates reordered by a cross encoder
    """

    def __init__(self, vector_store, chunks, candidates=RETRIEVE_CANDIDATES):
        self.vector_store = vector_store
        self.chunks = chunks
        self.candidates = candidates
        self.bm25 = build_bm25(chunks, k=candidates)
        self.hybrid = build_retriever(vector_store, self.bm25, k=candidates)

    def search(self, query, mode="hybrid_rerank", top_k=RERANK_TOP_N):
        if not self.chunks:
            return []

        top_k = min(top_k, len(self.chunks))

        if mode == "vector":
            docs = self.vector_store.similarity_search(query, k=top_k)
            return [(doc, None) for doc in docs]

        if mode == "bm25":
            docs = self.bm25.invoke(query)[:top_k]
            return [(doc, None) for doc in docs]

        if mode == "hybrid":
            docs = self.hybrid.invoke(query)[:top_k]
            return [(doc, None) for doc in docs]

        if mode == "hybrid_rerank":
            candidates = self.hybrid.invoke(query)
            return rerank_scored(candidates, query, top_n=top_k)

        raise ValueError(f"unknown retrieval mode: {mode}")

    def search_documents(self, query, mode="hybrid_rerank", top_k=RERANK_TOP_N):
        return [doc for doc, _ in self.search(query, mode=mode, top_k=top_k)]

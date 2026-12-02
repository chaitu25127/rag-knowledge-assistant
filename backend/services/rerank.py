from functools import lru_cache

from sentence_transformers import CrossEncoder


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


def rerank_scored(results, query, top_n=5):
    if not results:
        return []

    scores = get_reranker().predict([(query, doc.page_content) for doc in results])
    ranked = sorted(zip(results, scores), key=lambda pair: pair[1], reverse=True)
    return [(doc, float(score)) for doc, score in ranked[:top_n]]


def rerank(results, query, top_n=5):
    return [doc for doc, _ in rerank_scored(results, query, top_n)]

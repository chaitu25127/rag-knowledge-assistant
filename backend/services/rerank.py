from functools import lru_cache

from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder

from backend.services.store import bm25_tokenize

RRF_K = 10
CROSS_ENCODER_WEIGHT = 0.35


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


def rerank_scored(results, query, top_n=5):
    """Order candidates with the cross encoder plus a keyword rank blend.

    The cross encoder alone is good at judging meaning, but on very short
    passages it can overrate a chunk that merely repeats the entity name.
    Blending its ranking with a cleaned BM25 keyword ranking using reciprocal
    rank fusion keeps exact keyword matches near the top.
    """
    if not results:
        return []

    cross_scores = [
        float(score)
        for score in get_reranker().predict(
            [(query, doc.page_content) for doc in results]
        )
    ]

    query_tokens = bm25_tokenize(query)
    if query_tokens and len(results) > 1:
        lexical_index = BM25Okapi([bm25_tokenize(doc.page_content) for doc in results])
        lexical_scores = [float(score) for score in lexical_index.get_scores(query_tokens)]
    else:
        lexical_scores = [0.0] * len(results)

    cross_order = sorted(
        range(len(results)), key=lambda index: cross_scores[index], reverse=True
    )
    lexical_order = sorted(
        range(len(results)),
        key=lambda index: (lexical_scores[index], cross_scores[index]),
        reverse=True,
    )
    cross_rank = {index: position + 1 for position, index in enumerate(cross_order)}
    lexical_rank = {index: position + 1 for position, index in enumerate(lexical_order)}

    fused = {}
    for index in range(len(results)):
        fused[index] = CROSS_ENCODER_WEIGHT / (RRF_K + cross_rank[index]) + (
            1.0 - CROSS_ENCODER_WEIGHT
        ) / (RRF_K + lexical_rank[index])

    ranked = sorted(range(len(results)), key=lambda index: fused[index], reverse=True)
    return [(results[index], cross_scores[index]) for index in ranked[:top_n]]


def rerank(results, query, top_n=5):
    return [doc for doc, _ in rerank_scored(results, query, top_n)]

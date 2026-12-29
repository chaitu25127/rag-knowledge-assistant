import math
import re


def confidence(score):
    # cross-encoder output is a logit, squash it into 0..100
    return round(100 / (1 + math.exp(-score)))


def excerpt(text, question):
    text = " ".join(text.split())
    words = {word.lower().strip(".,:;!?()") for word in question.split()}
    words = {word for word in words if len(word) > 3}
    sentences = [
        part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()
    ]
    best = text
    if sentences and words:
        best = max(sentences, key=lambda line: sum(w in line.lower() for w in words))
    return best[:240] + ("..." if len(best) > 240 else "")


def scored_to_sources(scored, question):
    """Turn (document, rerank score) pairs into plain source dictionaries."""
    sources = []
    for doc, score in scored:
        page = doc.metadata.get("page")
        sources.append(
            {
                "filename": doc.metadata.get("filename"),
                "page": page + 1 if isinstance(page, int) else None,
                "snippet": excerpt(doc.page_content, question),
                "score": confidence(score) if score is not None else None,
            }
        )
    return sources

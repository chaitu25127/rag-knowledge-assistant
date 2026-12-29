from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.config import CHUNK_OVERLAP, CHUNK_SIZE


def chunk_documents(documents):
    """Split documents at paragraph and sentence boundaries.

    The old 1000 character chunks mixed several facts into one chunk. Smaller
    chunks keep each fact separate, which makes retrieval and reranking more
    precise. The size is configurable through CHUNK_SIZE and CHUNK_OVERLAP.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " "],
    )
    return splitter.split_documents(documents)

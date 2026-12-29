import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.config import RERANK_TOP_N
from backend.services.sources import confidence, excerpt
from backend.state import kb
from backend.tools.safe import ToolFailure, run_with_retries


class DocumentSearchInput(BaseModel):
    query: str = Field(min_length=2, max_length=500, description="What to look for in the uploaded documents")
    top_k: int = Field(default=RERANK_TOP_N, ge=1, le=10, description="How many chunks to return")


@tool("search_documents", args_schema=DocumentSearchInput)
def search_documents(query: str, top_k: int = RERANK_TOP_N) -> str:
    """Search the uploaded documents. Use this first for any question about the user's documents."""
    try:
        scored = run_with_retries(
            lambda: kb.retrieve(query, top_k=top_k, mode="hybrid_rerank"),
            retries=2,
            timeout=20,
        )
    except ToolFailure as error:
        return f"Document search failed: {error}. Tell the user the document lookup failed."

    if not scored:
        return "No documents are indexed yet, so document search returned nothing."

    blocks = []
    for index, (doc, score) in enumerate(scored, 1):
        meta = doc.metadata or {}
        filename = meta.get("filename") or "document"
        page = meta.get("page")
        page_line = f", page {page + 1}" if isinstance(page, int) else ""
        score_label = f"{confidence(score)}%" if score is not None else "n/a"
        blocks.append(
            "SOURCE "
            f"{index}\n"
            f"filename: {filename}{page_line}\n"
            f"score: {score_label}\n"
            f"content: {doc.page_content.strip()}"
        )
    return "\n\n".join(blocks)


def sources_from_tool_text(text, question):
    """Read back sources from search_documents output.

    This lets the API show source cards and also lets saved conversations
    show the same sources after a restart.
    """
    sources = []
    blocks = re.split(r"\n*SOURCE \d+\n", text)
    for block in blocks:
        if "filename:" not in block or "content:" not in block:
            continue
        lines = block.strip().split("\n")
        filename_line = ""
        score_line = ""
        content_lines = []
        in_content = False
        for line in lines:
            if line.startswith("filename:"):
                filename_line = line[len("filename:"):].strip()
            elif line.startswith("score:"):
                score_line = line[len("score:"):].strip()
            elif line.startswith("content:"):
                in_content = True
                content_lines.append(line[len("content:"):].strip())
            elif in_content:
                content_lines.append(line)

        page = None
        filename = filename_line
        if ", page " in filename_line:
            filename, page_text = filename_line.rsplit(", page ", 1)
            if page_text.strip().isdigit():
                page = int(page_text.strip())

        score = None
        if score_line.endswith("%") and score_line[:-1].isdigit():
            score = int(score_line[:-1])

        content = "\n".join(content_lines).strip()
        sources.append(
            {
                "filename": filename or None,
                "page": page,
                "snippet": excerpt(content, question),
                "score": score,
            }
        )
    return sources

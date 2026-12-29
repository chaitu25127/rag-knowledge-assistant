import requests
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.config import TAVILY_API_KEY
from backend.tools.safe import ToolFailure, run_with_retries

TAVILY_URL = "https://api.tavily.com/search"


class WebSearchInput(BaseModel):
    query: str = Field(min_length=2, max_length=300, description="Search query")
    max_results: int = Field(default=3, ge=1, le=5, description="Number of results")


@tool("web_search", args_schema=WebSearchInput)
def web_search(query: str, max_results: int = 3) -> str:
    """Search the web for current information, news, or facts not in the documents."""
    if not TAVILY_API_KEY:
        return "Web search is not configured because TAVILY_API_KEY is missing."

    def do_search():
        response = requests.post(
            TAVILY_URL,
            json={
                "api_key": TAVILY_API_KEY,
                "query": query,
                "max_results": max_results,
                "search_depth": "basic",
            },
            timeout=8,
        )
        response.raise_for_status()
        return response.json()

    try:
        data = run_with_retries(do_search, retries=2, timeout=10)
    except ToolFailure as error:
        return f"Web search failed: {error}. Answer without web results and say the search failed."

    results = data.get("results") or []
    if not results:
        return f"No web results found for: {query}"

    lines = []
    for index, item in enumerate(results[:max_results], 1):
        title = item.get("title") or "Untitled"
        url = item.get("url") or ""
        content = " ".join((item.get("content") or "").split())[:500]
        lines.append(f"[{index}] {title}\n{url}\n{content}")
    return "\n\n".join(lines)

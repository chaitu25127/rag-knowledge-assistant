from urllib.parse import quote

import requests
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.tools.safe import ToolFailure, run_with_retries

SEARCH_URL = "https://en.wikipedia.org/w/api.php"
SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"


class WikipediaInput(BaseModel):
    query: str = Field(min_length=2, max_length=200, description="Topic or person to look up on Wikipedia")


@tool("wikipedia_search", args_schema=WikipediaInput)
def wikipedia_search(query: str) -> str:
    """Look up a topic on Wikipedia and return a short summary."""
    def do_lookup():
        search = requests.get(
            SEARCH_URL,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": 1,
            },
            headers={"User-Agent": "rag-knowledge-assistant/1.0"},
            timeout=8,
        )
        search.raise_for_status()
        matches = search.json().get("query", {}).get("search", [])
        if not matches:
            return None

        title = matches[0]["title"]
        summary = requests.get(
            SUMMARY_URL + quote(title.replace(" ", "_")),
            headers={"User-Agent": "rag-knowledge-assistant/1.0"},
            timeout=8,
        )
        summary.raise_for_status()
        data = summary.json()
        extract = (data.get("extract") or "").strip()
        if not extract:
            extract = " ".join(matches[0].get("snippet", "").split())
        link = (data.get("content_urls") or {}).get("desktop", {}).get("page", "")
        return {
            "title": data.get("title") or title,
            "extract": extract[:1200],
            "url": link,
        }

    try:
        result = run_with_retries(do_lookup, retries=2, timeout=10)
    except ToolFailure as error:
        return f"Wikipedia lookup failed: {error}. Answer without Wikipedia and mention the lookup failed."

    if not result:
        return f"No Wikipedia article found for: {query}"

    return f"{result['title']}\n{result['extract']}\n{result['url']}"

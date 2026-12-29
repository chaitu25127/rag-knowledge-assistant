from backend.tools.calculator import calculator
from backend.tools.documents import search_documents
from backend.tools.stocks import stock_price
from backend.tools.web_search import web_search
from backend.tools.wikipedia import wikipedia_search


def get_tools():
    """All tools the agent is allowed to pick from."""
    return [
        search_documents,
        web_search,
        wikipedia_search,
        stock_price,
        calculator,
    ]

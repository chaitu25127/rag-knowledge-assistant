import re

import yfinance as yf
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.tools.safe import ToolFailure, run_with_retries


class StockPriceInput(BaseModel):
    symbol: str = Field(
        min_length=1,
        max_length=12,
        description="Stock ticker symbol, for example AAPL, MSFT or TSLA",
    )


@tool("stock_price", args_schema=StockPriceInput)
def stock_price(symbol: str) -> str:
    """Get the latest stock price and daily change for a company ticker symbol."""
    symbol = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9.\-^=]{1,12}", symbol):
        return f"Invalid ticker symbol: {symbol}"

    def do_lookup():
        ticker = yf.Ticker(symbol)
        history = ticker.history(period="5d", interval="1d")
        closes = history["Close"].dropna()
        if closes.empty:
            raise ValueError(f"no price data for {symbol}")
        latest = float(closes.iloc[-1])
        previous = float(closes.iloc[-2]) if len(closes) > 1 else latest
        change = latest - previous
        percent = (change / previous * 100) if previous else 0.0
        return latest, change, percent

    try:
        latest, change, percent = run_with_retries(do_lookup, retries=2, timeout=12)
    except ToolFailure as error:
        return f"Stock lookup failed for {symbol}: {error}. Tell the user the lookup failed."

    direction = "up" if change >= 0 else "down"
    return (
        f"{symbol}: latest close ${latest:.2f}, "
        f"{direction} ${abs(change):.2f} ({abs(percent):.2f}%) from the previous close."
    )

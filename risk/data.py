"""Loads the saved price file and defines the portfolios and scenarios."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PRICE_FILE = Path(__file__).resolve().parent.parent / "data" / "prices.csv"
INDEX = "SP500"

STOCKS = {
    "AAPL": "Apple",
    "GE": "GE",
    "JNJ": "J&J",
    "JPM": "JPMorgan",
    "KO": "Coca-Cola",
    "MSFT": "Microsoft",
    "PG": "P&G",
    "UNH": "UnitedHealth",
    "WMT": "Walmart",
    "XOM": "Exxon",
}

# Starting weights in %. Every one can be changed in the app.
PRESETS = {
    "Equal weight": {ticker: 10 for ticker in STOCKS},
    "Defensive": {"JNJ": 25, "PG": 25, "KO": 20, "WMT": 20, "XOM": 10},
    "Growth and cyclicals": {"AAPL": 30, "MSFT": 25, "JPM": 20, "GE": 15, "UNH": 10},
}

# S&P 500 closing peak to closing trough
SCENARIOS = {
    "2008 financial crisis": ("2007-10-09", "2009-03-09"),
    "Covid crash, 2020": ("2020-02-19", "2020-03-23"),
    "Dot-com crash, 2000-2002": ("2000-03-24", "2002-10-09"),
    "Rate shock, 2022": ("2022-01-03", "2022-10-12"),
}


def load_prices(path: Path = PRICE_FILE) -> pd.DataFrame:
    """Read daily prices and stop on anything that would corrupt the results."""
    prices = pd.read_csv(path, index_col="Date", parse_dates=True)
    missing = {*STOCKS, INDEX} - set(prices.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    if prices.isna().any().any() or (prices <= 0).any().any():
        raise ValueError("Prices must be above zero, with no gaps")
    if not (prices.index.is_monotonic_increasing and prices.index.is_unique):
        raise ValueError("Dates must be in order, with no duplicates")
    return prices

import yfinance as yf
import pandas as pd
from functools import lru_cache


@lru_cache(maxsize=256)
def history(ticker: str, period: str = "5y") -> pd.DataFrame:
    h = yf.Ticker(ticker).history(period=period, auto_adjust=True)
    h.index = h.index.tz_localize(None)
    return h


def info(ticker: str) -> dict:
    try:
        i = yf.Ticker(ticker).info
    except Exception:
        i = {}
    return {"name": i.get("shortName") or ticker, "sector": i.get("sector"),
            "market_cap": i.get("marketCap"), "beta": i.get("beta"),
            "pe": i.get("trailingPE")}
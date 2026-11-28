"""Analyst + insider signals via yfinance (free, unofficial -- columns can change)."""
import datetime as dt
import pandas as pd
import yfinance as yf


def snapshot(ticker):
    tk, out = yf.Ticker(ticker), {}

    # Consensus: strongBuy/buy/hold/sell/strongSell counts -> score in [-1, 1]
    try:
        row = tk.recommendations.iloc[0]
        tot = sum(row[c] for c in ["strongBuy", "buy", "hold", "sell", "strongSell"])
        if tot:
            out["an_score"] = float((2 * row["strongBuy"] + row["buy"] - row["sell"] - 2 * row["strongSell"]) / (2 * tot))
            out["an_n"] = int(tot)
    except Exception:
        pass

    # Rating changes in the last 30 days
    try:
        ud = tk.upgrades_downgrades
        cutoff = pd.Timestamp(dt.date.today() - dt.timedelta(days=30))
        recent = ud[ud.index >= cutoff]
        out["an_upgrades_30d"] = int((recent["Action"] == "up").sum())
        out["an_downgrades_30d"] = int((recent["Action"] == "down").sum())
        out["an_net_changes_30d"] = out["an_upgrades_30d"] - out["an_downgrades_30d"]
        out["an_recent"] = [
            "%s %s: %s -> %s (%s)" % (idx.date(), r.get("Firm"), r.get("FromGrade"), r.get("ToGrade"), r.get("Action"))
            for idx, r in ud.head(5).iterrows()
        ]
    except Exception:
        pass

    # Price target vs current price
    try:
        pt = tk.analyst_price_targets
        out["an_target_mean"] = float(pt["mean"])
        out["an_target_upside"] = float(pt["mean"] / pt["current"] - 1)
        out["an_target_dispersion"] = float((pt["high"] - pt["low"]) / pt["current"])  # disagreement between analysts
    except Exception:
        pass

    # Insider trades. Purchases are a stronger signal than sales (sales are often scheduled/10b5-1)
    try:
        tx = tk.insider_transactions
        txt = tx["Text"].fillna("").str.lower()
        out["insider_buys"] = int(txt.str.contains("purchase").sum())
        out["insider_sells"] = int(txt.str.contains("sale").sum())
    except Exception:
        pass
    return out
"""Builds one feature snapshot per ticker. Later stages add more sources here."""
import datetime as dt
import numpy as np
import pandas as pd
from . import db
from .sources import prices, news
from .nlp import sentiment, events

EVENT_TYPES = ["deal_ma", "contract_partnership", "guidance", "regulatory_legal",
               "management_change", "dilution", "layoffs"]


def news_features(ticker, name):
    arts = news.fetch(ticker, name)
    for a in arts:
        a["events"] = events.classify(a["title"])
    clean = [a for a in arts if "noise" not in a["events"]]
    scores = sentiment.score_texts([a["title"] for a in clean])
    for a, s in zip(clean, scores):
        a["score"] = s
    db.save_articles(ticker, arts)  # keep everything, noise included, for later review
    f = {"news_n_7d": len(clean), "news_noise_filtered": len(arts) - len(clean)}
    if not clean:
        return f, arts

    df = pd.DataFrame(clean)
    age_d = (dt.datetime.utcnow() - df["published"]).dt.total_seconds() / 86400
    w = np.exp(-age_d / 3)  # recent headlines count more
    f["news_sent_7d"] = float((df["score"] * w).sum() / w.sum())
    f["news_sent_1d"] = float(df.loc[age_d <= 1, "score"].mean()) if (age_d <= 1).any() else None
    f["news_dispersion"] = float(df["score"].std()) if len(df) > 1 else 0.0
    f["news_trend"] = (f["news_sent_1d"] - f["news_sent_7d"]) if f["news_sent_1d"] is not None else None

    ev = df.explode("events")
    for et in EVENT_TYPES:
        sub = ev[ev["events"] == et]
        f["ev_%s_n" % et] = len(sub)
        f["ev_%s_sent" % et] = float(sub["score"].mean()) if len(sub) else None
    # "new deal that could lift the price": deal/contract headlines with clearly positive tone
    f["pos_deal_flag"] = int(((ev["events"].isin(["deal_ma", "contract_partnership"])) & (ev["score"] > 0.3)).sum())
    return f, arts


def build_snapshot(ticker, save=True):
    info = prices.info(ticker)
    f = {"sector": info["sector"], "market_cap": info["market_cap"],
         "beta": info["beta"], "pe": info["pe"]}
    nf, arts = news_features(ticker, info["name"])
    f.update(nf)
    if save:
        db.save_snapshot(ticker, f)
    return f, arts
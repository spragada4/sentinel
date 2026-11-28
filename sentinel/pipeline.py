"""Builds one feature snapshot per ticker. Later stages add more sources here."""
import datetime as dt
import numpy as np
import pandas as pd
from . import db
from .sources import prices, news, sec, analysts, transcripts
from .nlp import sentiment, events, transcript
import re
import os

EVENT_TYPES = ["deal_ma", "contract_partnership", "guidance", "regulatory_legal",
               "management_change", "dilution", "layoffs"]

ALIASES = {"GOOGL": ["google"], "GOOG": ["google"], "META": ["facebook", "instagram"],
           "AMZN": ["amazon"], "BRK-B": ["berkshire"]}


def relevant(title, ticker, name):
    """Keep only headlines that actually mention the company or ticker."""
    t = title.lower()
    key = re.split(r"[.,]", name.split()[0])[0].lower()  # 'Amazon.com, Inc.' -> 'amazon'
    keys = [key] + ALIASES.get(ticker.upper(), [])
    if any(k in t for k in keys):
        return True
    return re.search(r"\b%s\b" % re.escape(ticker.lower()), t) is not None


def news_features(ticker, name):
    arts = news.fetch(ticker, name)
    for a in arts:
        a["events"] = events.classify(a["title"])
        if not relevant(a["title"], ticker, name):
            a["events"].append("noise")  # off-topic headlines are dropped with the other noise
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

def sec_features(ticker):
    try:
        filings = sec.recent_8k(ticker, 90)
    except Exception as e:
        print("SEC lookup failed for %s: %s" % (ticker, e))
        return {}, []
    types = [t for f in filings for t in f["types"]]
    f = {
        "sec_8k_n": len(filings),
        "board_changes_90d": types.count("board_mgmt_change"),
        "material_agreements_90d": types.count("material_agreement"),
        "acquisitions_completed_90d": types.count("acquisition_completed"),
        "restructuring_90d": types.count("restructuring"),
        "cyber_90d": types.count("cyber_incident"),
    }
    # Board sentiment: FinBERT + red-flag keywords on the text of recent 5.02 filings
    scores, red = [], 0
    for fi in [x for x in filings if "5.02" in x["items"]][:5]:
        try:
            txt = sec.filing_text(fi["url"], "5.02")
            scores.append(sentiment.score_long(txt))
            red += int(bool(events.BOARD_RED_FLAGS.search(txt)))
            fi["snippet"] = txt[:200]
        except Exception:
            pass
    f["board_sent"] = float(np.mean(scores)) if scores else None
    f["board_red_flags"] = red
    return f, filings

def transcript_features(ticker):
    path = transcripts.latest_file(ticker)
    if not path:
        return {}
    f = transcript.analyze(transcripts.load(path))
    f["tc_source"] = os.path.basename(path)
    return f

def build_snapshot(ticker, save=True):
    info = prices.info(ticker)
    f = {"sector": info["sector"], "market_cap": info["market_cap"],
         "beta": info["beta"], "pe": info["pe"]}
    nf, arts = news_features(ticker, info["name"])
    sf, filings = sec_features(ticker)
    f.update(nf)
    f.update(sf)
    f.update(analysts.snapshot(ticker))
    f.update(transcript_features(ticker))
    if save:
        db.save_snapshot(ticker, f)
    return f, arts, filings
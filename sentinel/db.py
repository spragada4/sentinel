"""SQLite store. Daily snapshots become the training data for the custom model,
so run the snapshot job every day -- the history you collect is your edge."""
import json
import sqlite3
import datetime as dt
import pandas as pd

DB_PATH = "sentinel.db"


def conn():
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS snapshots(
        date TEXT, ticker TEXT, features TEXT, PRIMARY KEY(date, ticker))""")
    c.execute("""CREATE TABLE IF NOT EXISTS articles(
        url TEXT PRIMARY KEY, ticker TEXT, published TEXT, source TEXT,
        title TEXT, score REAL, events TEXT)""")
    return c


def save_snapshot(ticker, feats, date=None):
    date = date or dt.date.today().isoformat()
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)",
                  (date, ticker, json.dumps(feats, default=str)))


def load_snapshots() -> pd.DataFrame:
    with conn() as c:
        rows = c.execute("SELECT date, ticker, features FROM snapshots").fetchall()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{"date": d, "ticker": t, **json.loads(f)} for d, t, f in rows])


def save_articles(ticker, arts):
    with conn() as c:
        for a in arts:
            c.execute("INSERT OR REPLACE INTO articles VALUES (?,?,?,?,?,?,?)",
                      (a["url"], ticker, str(a["published"]), a["source"], a["title"],
                       a.get("score"), ",".join(a.get("events", []))))
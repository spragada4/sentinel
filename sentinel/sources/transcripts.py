"""Earnings call transcripts from local text files: transcripts/TSLA_2026Q3.txt
Name files TICKER_YYYYQn.txt so the newest sorts last."""
import glob
import os

DIR = "transcripts"


def latest_file(ticker):
    files = sorted(glob.glob(os.path.join(DIR, "%s_*.txt" % ticker.upper())))
    return files[-1] if files else None


def load(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()
"""SEC EDGAR (free). 8-K items drive the 'new deal' and 'board' signals."""
import datetime as dt
import re
import time
from functools import lru_cache
import requests
from bs4 import BeautifulSoup
from ..config import SEC_USER_AGENT

H = {"User-Agent": SEC_USER_AGENT}
ITEM_NAMES = {
    "1.01": "material_agreement", "1.02": "agreement_terminated",
    "2.01": "acquisition_completed", "2.02": "results",
    "2.05": "restructuring", "5.02": "board_mgmt_change",
    "5.07": "shareholder_vote", "1.05": "cyber_incident",
}


@lru_cache(maxsize=1)
def _tickers():
    r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=H, timeout=20)
    r.raise_for_status()
    return r.json()


def cik(ticker):
    for v in _tickers().values():
        if v["ticker"] == ticker.upper():
            return str(v["cik_str"]).zfill(10)
    return None


def recent_8k(ticker, days=90):
    c = cik(ticker)
    if not c:
        return []
    r = requests.get("https://data.sec.gov/submissions/CIK%s.json" % c, headers=H, timeout=20)
    r.raise_for_status()
    rec = r.json()["filings"]["recent"]
    cutoff = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    out = []
    for form, date, items, acc, doc in zip(rec["form"], rec["filingDate"], rec["items"],
                                           rec["accessionNumber"], rec["primaryDocument"]):
        if date < cutoff:
            break  # filings are sorted newest first
        if form != "8-K":
            continue
        its = [i for i in items.split(",") if i]
        out.append({
            "date": date,
            "items": its,
            "types": [ITEM_NAMES[i] for i in its if i in ITEM_NAMES],
            "url": "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (int(c), acc.replace("-", ""), doc),
        })
    return out


def filing_text(url, item=None, n=1500):
    """Plain text of a filing, starting at the given item (e.g. '5.02') if found."""
    time.sleep(0.2)  # SEC asks for max ~10 requests/second
    html = requests.get(url, headers=H, timeout=20).text
    text = " ".join(BeautifulSoup(html, "html.parser").get_text(" ").split())
    if item:
        m = re.search(r"Item\s*" + re.escape(item), text, re.I)
        if m:
            text = text[m.start():]
    return text[:n]
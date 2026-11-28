"""Free news via RSS. Swap in Finnhub / NewsAPI later for better coverage."""
import datetime as dt
from urllib.parse import quote
import feedparser


def _parse(feed_url, default_source):
    out = []
    for e in feedparser.parse(feed_url).entries:
        pub = dt.datetime(*e.published_parsed[:6]) if getattr(e, "published_parsed", None) else dt.datetime.utcnow()
        out.append({"url": e.link, "title": e.title, "published": pub, "source": default_source})
    return out


def fetch(ticker: str, company: str = "") -> list[dict]:
    q = quote(f'"{company or ticker}" stock when:7d')
    arts = _parse(f"https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en", "Google News")
    arts += _parse(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US", "Yahoo Finance")
    seen, uniq = set(), []
    for a in arts:
        k = a["title"].lower()[:80]
        if k not in seen:
            seen.add(k)
            uniq.append(a)
    return sorted(uniq, key=lambda a: a["published"], reverse=True)
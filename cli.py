import argparse
from sentinel import pipeline


def fmt(x):
    return "n/a" if x is None or x != x else "%+.2f" % x


def report(ticker):
    f, arts = pipeline.build_snapshot(ticker)
    print("\n===== %s (%s) =====" % (ticker, f.get("sector")))
    print("Headlines used: %s (noise filtered: %s)" % (f.get("news_n_7d"), f.get("news_noise_filtered")))
    print("Sentiment 7d (recency-weighted): %s | last 24h: %s | trend: %s"
          % (fmt(f.get("news_sent_7d")), fmt(f.get("news_sent_1d")), fmt(f.get("news_trend"))))
    print("Positive deal/contract headlines: %s" % f.get("pos_deal_flag"))
    print("\nEvent counts:")
    for k, v in f.items():
        if k.startswith("ev_") and k.endswith("_n") and v:
            print("  %-24s %s (avg sentiment %s)" % (k[3:-2], v, fmt(f.get(k[:-2] + "_sent"))))
    scored = [a for a in arts if a.get("score") is not None]
    print("\nMost extreme headlines:")
    for a in sorted(scored, key=lambda a: abs(a["score"]), reverse=True)[:6]:
        print("  %+.2f %s %s" % (a["score"], a["events"], a["title"][:85]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("ticker")
    s = sub.add_parser("snapshot")
    s.add_argument("tickers", nargs="+")
    a = p.parse_args()

    if a.cmd == "report":
        report(a.ticker.upper())
    elif a.cmd == "snapshot":
        for t in a.tickers:
            try:
                pipeline.build_snapshot(t.upper())
                print("saved", t.upper())
            except Exception as e:
                print("failed", t, e)
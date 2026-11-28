import argparse
from sentinel import pipeline


def fmt(x):
    return "n/a" if x is None or x != x else "%+.2f" % x


def report(ticker):
    f, arts, filings = pipeline.build_snapshot(ticker)
    print("\n===== %s (%s) =====" % (ticker, f.get("sector")))
    print("Headlines used: %s (noise filtered: %s)" % (f.get("news_n_7d"), f.get("news_noise_filtered")))
    print("Sentiment 7d (recency-weighted): %s | last 24h: %s | trend: %s"
          % (fmt(f.get("news_sent_7d")), fmt(f.get("news_sent_1d")), fmt(f.get("news_trend"))))
    print("Positive deal/contract headlines: %s" % f.get("pos_deal_flag"))

    print("\n-- SEC filings (last 90 days) --")
    print("8-Ks: %s | material agreements: %s | acquisitions closed: %s | restructuring: %s | cyber: %s"
          % (f.get("sec_8k_n"), f.get("material_agreements_90d"), f.get("acquisitions_completed_90d"),
             f.get("restructuring_90d"), f.get("cyber_90d")))
    print("Board/management changes: %s | board text sentiment: %s | red-flag filings: %s"
          % (f.get("board_changes_90d"), fmt(f.get("board_sent")), f.get("board_red_flags")))
    for fi in filings[:8]:
        print("  %s  %-45s %s" % (fi["date"], ", ".join(fi["types"]) or "other", fi.get("snippet", "")[:70]))
    print("\n-- Analysts & insiders --")
    print("Consensus score: %s (%s analysts) | 30d upgrades: %s, downgrades: %s"
          % (fmt(f.get("an_score")), f.get("an_n"), f.get("an_upgrades_30d"), f.get("an_downgrades_30d")))
    print("Price target upside: %s | analyst disagreement: %s | insider buys/sells: %s/%s"
          % (fmt(f.get("an_target_upside")), fmt(f.get("an_target_dispersion")),
             f.get("insider_buys"), f.get("insider_sells")))
    for line in f.get("an_recent") or []:
        print("  " + line)
    if f.get("tc_source"):
        print("\n-- Earnings call (%s) --" % f["tc_source"])
        print("Prepared remarks: %s | Mgmt in Q&A: %s | Analyst questions: %s | Tone gap (Q&A - prepared): %s"
              % (fmt(f.get("tc_prepared")), fmt(f.get("tc_qa_mgmt")), fmt(f.get("tc_qa_analysts")), fmt(f.get("tc_gap"))))
        print("Hedging per 1k words: %.1f | Confidence per 1k words: %.1f | Guidance sentences tone: %s"
              % (f.get("tc_hedge") or 0, f.get("tc_conf") or 0, fmt(f.get("tc_guidance"))))
        print("By speaker: %s" % f.get("tc_speakers"))  
        print("Turns detected: %s | Q&A found: %s" % (f.get("tc_n_turns"), bool(f.get("tc_has_qa"))))  
    print("\nEvent counts in headlines:")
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
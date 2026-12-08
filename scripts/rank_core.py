"""Re-rank Off Book's top 20 AI companies.

Usage: python3 rank_core.py live.json

Score = yesterday's dollar volume (close x shares traded in the latest
completed session) x the stock's correlation with an AI benchmark (AIQ,
the Global X Artificial Intelligence & Technology ETF), using daily returns
over the last 90 trading days (fewer for recent IPOs, minimum 10 days).
Negative correlations count as zero.

Candidates: the companies built into the page plus every company in
live.json "extra" (only companies Off Book has analysed can be in the top 20).
Writes "core" (top 20, highest score first), "coreRank" (every candidate
with its numbers) and "coreAsof" into live.json.
"""
import json
import sys

import yfinance as yf

BUILTIN = ["NVDA", "MSFT", "AAPL", "GOOGL", "AMZN", "META", "AVGO", "TSLA",
           "ORCL", "LLY", "WMT", "NFLX", "XOM", "COST", "AMD", "INTC", "IBM",
           "DELL", "CRWV", "NBIS"]
BENCH = "AIQ"
WINDOW = 90
MIN_DAYS = 10
TOP = 20


def main(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    cands = list(dict.fromkeys(BUILTIN + list((d.get("extra") or {}).keys())))
    data = yf.download(cands + [BENCH], period="9mo", interval="1d",
                       auto_adjust=False, progress=False, group_by="column",
                       threads=True)
    close, vol = data["Close"], data["Volume"]
    rets = close.pct_change()
    bench = rets[BENCH].dropna().tail(WINDOW)
    rows, missing = [], []
    for t in cands:
        if t not in close.columns or close[t].dropna().empty:
            missing.append(t)
            continue
        c, v = close[t].dropna(), vol[t].dropna()
        last = c.index[-1]
        dv = float(c.iloc[-1] * v.loc[last]) / 1e9 if last in v.index else 0.0
        r = rets[t].dropna().tail(WINDOW)
        both = r.index.intersection(bench.index)
        corr = float(r.loc[both].corr(bench.loc[both])) if len(both) >= MIN_DAYS else None
        if corr != corr:  # NaN
            corr = None
        score = dv * max(corr or 0.0, 0.0)
        rows.append({"t": t, "dv": round(dv, 3), "corr": None if corr is None else round(corr, 3),
                     "days": int(len(both)), "score": round(score, 4),
                     "d": last.strftime("%b %-d, %Y")})
    rows.sort(key=lambda x: x["score"], reverse=True)
    if len(rows) < TOP:
        sys.exit(f"Only {len(rows)} candidates had data; core left unchanged")
    old = d.get("core") or []
    d["core"] = [x["t"] for x in rows[:TOP]]
    d["coreRank"] = rows
    d["coreAsof"] = rows[0]["d"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    print("TOP 20:", " ".join(d["core"]))
    print("IN:", " ".join(t for t in d["core"] if t not in old) or "none")
    print("OUT:", " ".join(t for t in old if t not in d["core"]) or "none")
    if missing:
        print("NO DATA:", " ".join(missing))


if __name__ == "__main__":
    main(sys.argv[1])

"""
Backtest data builder - run once from GitHub Actions ("Backtest history" workflow).

Downloads ~N+1 years of daily prices from Yahoo for every stock in Fred's ticker cache,
recomputes, for EVERY trading day of the last N years, what Fred's program would have
published that day:
  - each stock's RS (same formula: 0.4*Q1 + 0.2*Q2 + 0.2*Q3 + 0.2*Q4 vs SPY) and its
    percentile (pd.qcut into 100 bins, 0-99, same eligibility rules),
  - each industry's RS (average of its stocks' RS) and percentile,
and also saves the daily closes of a list of theme ETFs (for checking returns).

Outputs (backtest/output/):
  stock_pct.csv.gz      date x ticker, RS percentile 0-99
  industry_pct.csv.gz   date x industry, RS percentile 0-99
  industry_rs.csv.gz    date x industry, average RS
  etf_close.csv.gz      date x ETF, adjusted close
  meta.json             what was built

Usage: python backtest/build_history.py [years]      (default 5)
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
OUT = os.path.join(ROOT, "backtest", "output")
TICKER_INFO = os.path.join(ROOT, "data_persist", "ticker_info.json")
REF = "SPY"
BATCH = 100

ETFS = sorted(set("""
SPY QQQ IWM RSP DIA
XLK XLF XLV XLE XLI XLB XLY XLP XLU XLRE XLC
CIBR HACK BUG IHAK SMH SOXX XSD PSI ITA XAR PPA SHLD IYZ XTL FIVG SOCL SKYY WCLD CLOU IGV
BOTZ ROBO AIQ IRBO ARKQ QTUM URA URNM NLR TAN ICLN QCLN PBW FAN LIT BATT DRIV KARS
GDX GDXJ SIL SILJ SLV GLD COPX XME PICK REMX XOP OIH AMLP XBI IBB ARKG IHI XHE XHS
IYT JETS BOAT SEA PAVE IFRA ITB XHB VNQ SRVR INDS BLOK BITQ FINX IPAY ARKF ESPO HERO NERD
BETZ UFO ARKX MOO VEGI PHO CGW XRT IBUY ONLN EBIZ KWEB MJ EDOC AGNG HAIL IDRV ARKK ARKW
""".split()))


def log(*a):
    print(*a, flush=True)


def universe():
    info = json.load(open(TICKER_INFO))
    meta = {}
    for t, v in info.items():
        i = (v or {}).get("info") or {}
        ind, sec = i.get("industry"), i.get("sector")
        bad = (None, "", "unknown", "Unknown", "n/a", "N/A")
        if ind in bad and sec in bad:
            continue                      # same filter as Fred: skip ETFs / no data
        if not t.isalpha() or not t.isupper():
            continue
        meta[t] = (ind or "unknown", sec or "unknown")
    return meta


def download(tickers, start, end):
    """Adjusted daily closes, in batches, with retries. Returns DataFrame date x ticker."""
    frames, failed = [], []
    for k in range(0, len(tickers), BATCH):
        batch = tickers[k:k + BATCH]
        for attempt in range(4):
            try:
                df = yf.download(batch, start=start, end=end, auto_adjust=True, progress=False,
                                 threads=True, group_by="column")
                close = df["Close"] if isinstance(df.columns, pd.MultiIndex) else df[["Close"]].rename(
                    columns={"Close": batch[0]})
                frames.append(close)
                break
            except Exception as e:
                log(f"  batch {k // BATCH + 1}: attempt {attempt + 1} failed ({e})")
                time.sleep(10 * (attempt + 1))
        else:
            failed += batch
        if (k // BATCH) % 10 == 0:
            log(f"  downloaded {min(k + BATCH, len(tickers))}/{len(tickers)}")
        time.sleep(1.5)
    px = pd.concat(frames, axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    px.index = pd.to_datetime(px.index).tz_localize(None).normalize()
    return px.sort_index(), failed


def strength(px):
    """Fred's strength(): 0.4*Q1 + 0.2*Q2 + 0.2*Q3 + 0.2*Q4, where Qn is the return over the
    last n*63 candles (or since the first candle, if the history is shorter)."""
    first = px.apply(lambda s: s.loc[s.first_valid_index()] if s.first_valid_index() is not None
                     else np.nan)
    s = 0
    for n, w in ((1, .4), (2, .2), (3, .2), (4, .2)):
        lag = px.shift(n * 63 - 1)
        lag = lag.fillna(pd.DataFrame(np.broadcast_to(first.values, px.shape),
                                      index=px.index, columns=px.columns))
        s = s + w * (px / lag - 1)
    return s


def qcut_rows(df):
    """pd.qcut(row, 100, labels=False, duplicates='drop') for every date (Fred's percentile)."""
    out = {}
    for d, row in df.iterrows():
        r = row.dropna()
        if len(r) >= 100:
            out[d] = pd.qcut(r, 100, labels=False, duplicates="drop")
    return pd.DataFrame(out).T.reindex(columns=df.columns)


def main():
    years = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    os.makedirs(OUT, exist_ok=True)
    today = dt.date.today()
    start = today - dt.timedelta(days=int((years + 1) * 365.25) + 30)
    meta = universe()
    tickers = sorted(meta)
    log(f"{len(tickers)} stocks + {len(ETFS)} ETFs, prices {start} -> {today} (end excluded)")

    t0 = time.time()
    px, failed = download(sorted(set(tickers + [REF])), start, today)
    log(f"stocks downloaded in {time.time() - t0:.0f}s, {px.shape[1]} with data, {len(failed)} failed")
    etf, _ = download(ETFS, start, today)
    etf.to_csv(os.path.join(OUT, "etf_close.csv.gz"), float_format="%.4f")
    log(f"ETFs saved: {etf.shape[1]} with data")

    # keep only US trading days (rows where SPY traded) and stocks with any data
    px = px.loc[px[REF].notna()].dropna(axis=1, how="all")
    ref = px[REF]
    stocks = px.drop(columns=[REF], errors="ignore")
    stocks = stocks.where(stocks > 0)

    log("computing RS ...")
    s_stock = strength(stocks)
    s_ref = strength(ref.to_frame())[REF]
    rs = (1 + s_stock).div(1 + s_ref, axis=0) * 100
    rs = np.floor(rs * 100) / 100                       # Fred truncates to 2 decimals
    ncand = stocks.notna().cumsum()
    rs = rs.where((ncand >= 120) & stocks.notna() & (rs < 590))

    rs_start = pd.Timestamp(today - dt.timedelta(days=int(years * 365.25)))
    rs = rs.loc[rs.index >= rs_start]
    log(f"RS computed: {rs.shape[0]} days x {rs.shape[1]} stocks")

    log("percentiles ...")
    pct = qcut_rows(rs)
    pct.index.name = "date"
    pct.to_csv(os.path.join(OUT, "stock_pct.csv.gz"), float_format="%.0f")

    log("industries ...")
    ind_of = pd.Series({t: meta[t][0] for t in rs.columns if t in meta})
    ind_rs = rs.T.groupby(ind_of).agg(lambda x: x.mean() if x.notna().sum() > 1 else np.nan).T
    ind_rs = np.floor(ind_rs * 100) / 100
    ind_pct = qcut_rows(ind_rs)
    ind_rs.index.name = ind_pct.index.name = "date"
    ind_rs.to_csv(os.path.join(OUT, "industry_rs.csv.gz"), float_format="%.2f")
    ind_pct.to_csv(os.path.join(OUT, "industry_pct.csv.gz"), float_format="%.0f")

    sectors = {meta[t][0]: meta[t][1] for t in meta}
    json.dump({"built": dt.datetime.utcnow().isoformat() + "Z", "years": years,
               "first_day": str(pct.index[0].date()), "last_day": str(pct.index[-1].date()),
               "days": int(pct.shape[0]), "stocks": int(pct.shape[1]),
               "industries": int(ind_pct.shape[1]), "etfs": list(etf.columns),
               "failed_downloads": failed, "industry_sector": sectors},
              open(os.path.join(OUT, "meta.json"), "w"), indent=1)
    log(f"done: {pct.shape[0]} days ({pct.index[0].date()} -> {pct.index[-1].date()}), "
        f"{pct.shape[1]} stocks, {ind_pct.shape[1]} industries")


if __name__ == "__main__":
    main()

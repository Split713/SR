"""
Backfill: recompute the RS files for past trading days.

The RS of a given day only depends on closing prices up to that day. So we download
18 months of prices once, then for each requested date we cut off every candle after
that date and run Fred's normal ranking code. Results go to backfill/YYYY-MM-DD/.

Usage:  python backfill.py 2026-12-10,2026-12-11,2026-12-14
"""
import datetime as dt
import json
import os
import shutil
import sys

import rs_data
import rs_ranking

DIR = os.path.dirname(os.path.realpath(__file__))
PRICE_FILE = rs_ranking.PRICE_DATA          # data/price_history.json
FULL_COPY = PRICE_FILE + ".full"
OUT_DIR = os.path.join(DIR, "output")
BACKFILL_DIR = os.path.join(DIR, "backfill")
FILES = ["rs_stocks.csv", "rs_industries.csv"]


def day_end_ts(d):
    """Candles are stamped at midnight UTC of their trading day: keep those < next midnight."""
    nxt = dt.datetime.combine(d + dt.timedelta(days=1), dt.time(), tzinfo=dt.timezone.utc)
    return int(nxt.timestamp())


def main():
    dates = sorted({dt.date.fromisoformat(x.strip()) for x in sys.argv[1].split(",") if x.strip()})
    if not dates:
        sys.exit("No dates given.")
    print(f"Backfilling {len(dates)} day(s): {', '.join(map(str, dates))}")

    # 1. download prices once (same code as the daily run)
    rs_data.main()
    shutil.copyfile(PRICE_FILE, FULL_COPY)
    with open(FULL_COPY) as f:
        full = json.load(f)
    ref = rs_ranking.REFERENCE_TICKER

    done = []
    try:
        for d in dates:
            cut = day_end_ts(d)
            ref_c = [c for c in full[ref]["candles"] if c["datetime"] < cut]
            last_ref = dt.datetime.fromtimestamp(ref_c[-1]["datetime"], dt.timezone.utc).date() if ref_c else None
            if last_ref != d:
                print(f"  {d}: skipped - no {ref} close that day (market closed?), last close {last_ref}")
                continue
            trunc = {}
            for t, v in full.items():
                c = [x for x in v.get("candles", []) if x["datetime"] < cut]
                if c:
                    trunc[t] = {**v, "candles": c}
            with open(PRICE_FILE, "w") as f:
                json.dump(trunc, f)
            rs_ranking.rankings()                      # writes output/*.csv
            dest = os.path.join(BACKFILL_DIR, d.isoformat())
            os.makedirs(dest, exist_ok=True)
            for name in FILES:
                shutil.copyfile(os.path.join(OUT_DIR, name), os.path.join(dest, name))
            n = sum(1 for _ in open(os.path.join(dest, FILES[0]))) - 1
            print(f"  {d}: done ({n} stocks)")
            done.append(d)
    finally:
        shutil.copyfile(FULL_COPY, PRICE_FILE)          # restore the full price file
        os.remove(FULL_COPY)
    print(f"Finished: {len(done)} of {len(dates)} day(s) written to backfill/")


if __name__ == "__main__":
    main()

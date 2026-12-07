"""
Download SEC Financial Statement Data Sets and keep only 10-K and 10-Q
filings for 7 large U.S. banks. Writes two CSVs ready for Snowflake.
"""
import csv
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

CIKS = {19617, 70858, 831001, 72971, 886982, 895421, 927628}
FORMS = {"10-K", "10-Q"}
QUARTERS = [f"{y}q{q}" for y in range(2021, 2027) for q in range(1, 5)]
QUARTERS = [x for x in QUARTERS if "2021q3" <= x <= "2026q3"]
URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{}.zip"
# The SEC blocks requests without a contact in the User-Agent
HEADERS = {"User-Agent": "Ibrahima Ball ball.ibrah@gmail.com"}

ZIPS = Path.cwd() / "zips"
ZIPS.mkdir(exist_ok=True)


def read_member(zf, name, chunks=False):
    return pd.read_csv(
        zf.open(name), sep="\t", dtype=str, on_bad_lines="warn",
        encoding="utf-8", encoding_errors="replace",
        chunksize=500_000 if chunks else None,
    )


subs, nums = [], []
for qtr in QUARTERS:
    zpath = ZIPS / f"{qtr}.zip"
    if not zpath.exists():
        r = requests.get(URL.format(qtr), headers=HEADERS, timeout=300)
        if r.status_code == 404:
            print(f"{qtr}: not published yet, skipping")
            continue
        r.raise_for_status()
        zpath.write_bytes(r.content)
        time.sleep(1)  # be polite to the SEC servers

    with zipfile.ZipFile(zpath) as zf:
        sub = read_member(zf, "sub.txt")
        sub = sub[sub["cik"].astype(int).isin(CIKS) & sub["form"].isin(FORMS)].copy()
        sub["source_quarter"] = qtr
        keep = set(sub["adsh"])
        # num.txt is ~900 MB, so read it in chunks and keep only our filings
        num = pd.concat(c[c["adsh"].isin(keep)] for c in read_member(zf, "num.txt", chunks=True))
        num["source_quarter"] = qtr

    subs.append(sub)
    nums.append(num)
    print(f"{qtr}: {len(sub)} filings, {len(num):,} numbers")

pd.concat(subs).to_csv("sub_banks_all.csv", index=False)
pd.concat(nums).to_csv("num_banks_all.csv", index=False)
print(f"Done: {sum(len(s) for s in subs)} filings, {sum(len(n) for n in nums):,} numbers")

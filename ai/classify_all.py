"""Classify every risk-factor paragraph with the evaluated prompt. Resumable."""
import concurrent.futures as cf
from pathlib import Path

import anthropic
import pandas as pd

from classify import classify

MODEL = "claude-sonnet-5-5"
OUT = Path("preds_all.csv")
NAMES = {1: "Credit", 2: "Market & interest rate", 3: "Liquidity & funding", 4: "Capital & regulatory",
         5: "Legal & compliance", 6: "Operational & technology", 7: "Strategic & competitive",
         8: "Macro & geopolitical", 9: "No specific risk"}

df = pd.read_csv("paragraphs.csv")
df["id"] = df["bank"].str.replace(" ", "_") + "_" + df["fiscal_year"].astype(str) + "_" + df["para_num"].astype(str)

done = set()
if OUT.exists():
    prev = pd.read_csv(OUT)
    done = set(prev.loc[prev["pred"].notna(), "id"])
todo = df[~df["id"].isin(done)]
print(f"{len(done):,} already done, {len(todo):,} to go")

client = anthropic.Anthropic(max_retries=8)
rows = [r for _, r in todo.iterrows()]
for i in range(0, len(rows), 200):
    chunk = rows[i:i + 200]
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        res = pd.DataFrame(pool.map(lambda r: classify(client, MODEL, r), chunk))
    cols = ["id", "pred", "raw_label", "pred_secondary", "confidence", "reason", "in_tokens", "out_tokens", "error"]
    res = res.reindex(columns=cols)
    res.to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
    if res["pred"].isna().all():
        print("  Whole chunk failed, stopping:", str(res["error"].iloc[0])[:150]); break
    print(f"  {min(i + 200, len(rows)):,}/{len(rows):,}  errors in chunk: {res['pred'].isna().sum()}")

preds = pd.read_csv(OUT).dropna(subset=["pred"]).drop_duplicates("id", keep="last")
final = df.merge(preds[["id", "pred", "pred_secondary", "confidence", "reason"]], on="id", how="left")
final = final.rename(columns={"pred": "risk_category_id", "pred_secondary": "secondary_category_id"})
final["risk_category"] = final["risk_category_id"].map(NAMES)
final["model"] = MODEL
final.to_csv("risk_factors_classified.csv", index=False)
missing = final["risk_category_id"].isna().sum()
print(f"\nSaved risk_factors_classified.csv: {len(final):,} rows, {missing} unclassified")
print(final.groupby("risk_category").size().sort_values(ascending=False).to_string())

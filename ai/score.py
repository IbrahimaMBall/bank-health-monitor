"""Score a predictions file against the hand-checked answer key."""
import sys
import pandas as pd

NAMES = {1: "Credit", 2: "Market/rates", 3: "Liquidity", 4: "Capital/reg", 5: "Legal/compl",
         6: "Operational", 7: "Strategic", 8: "Macro", 9: "No risk"}
model = sys.argv[1] if len(sys.argv) > 1 else "claude-haiku-5-5"
truth = pd.read_csv("label_final.csv")
preds = pd.read_csv(f"preds_{model}.csv")
m = truth.merge(preds, on="id").dropna(subset=["pred"])
m["pred"] = m["pred"].astype(int)

def accuracy(d):
    return f"{(d['label'] == d['pred']).mean():.0%} (n={len(d)})"

print(f"Model: {model}")
print(f"  All labels:            {accuracy(m)}")
print(f"  Human labels only:     {accuracy(m[m['source'] != 'ai_draft'])}")
print(f"  AI-drafted labels:     {accuracy(m[m['source'] == 'ai_draft'])}")

rows = []
for k, name in NAMES.items():
    tp = ((m["pred"] == k) & (m["label"] == k)).sum()
    p = tp / max((m["pred"] == k).sum(), 1)
    r = tp / max((m["label"] == k).sum(), 1)
    rows.append({"category": name, "n": (m["label"] == k).sum(), "precision": round(p, 2),
                 "recall": round(r, 2), "f1": round(2 * p * r / max(p + r, 1e-9), 2)})
print("\nPer category:")
print(pd.DataFrame(rows).to_string(index=False))

print("\nConfusion (rows = your label, columns = model):")
print(pd.crosstab(m["label"], m["pred"]).to_string())
m[m["label"] != m["pred"]][["id", "heading", "text", "label", "pred", "confidence", "reason"]] \
    .to_csv(f"errors_{model}.csv", index=False)
print(f"\nMisses saved to errors_{model}.csv")

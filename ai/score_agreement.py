import pandas as pd
draft = pd.read_csv("label_set.csv")[["id", "label"]]
mine = pd.read_csv("review_blind.csv").dropna(subset=["my_label"])
m = mine.merge(draft, on="id")
a, b = m["my_label"].astype(int), m["label"].astype(int)
po = (a == b).mean()
pe = sum((a == k).mean() * (b == k).mean() for k in range(1, 10))
print(f"Agreement: {po:.0%}   Cohen's kappa: {(po - pe) / (1 - pe):.2f}   (n={len(m)})")
print("\nDisagreements (you vs draft):")
print(pd.crosstab(a, b, rownames=["you"], colnames=["draft"]).to_string())
m[a != b][["id", "heading", "text", "my_label", "label"]].to_csv("disagreements.csv", index=False)
print(f"\n{(a != b).sum()} disagreements saved to disagreements.csv for adjudication")

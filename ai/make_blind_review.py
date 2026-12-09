import pandas as pd
df = pd.concat([pd.read_csv("label_kept.csv"), pd.read_csv("label_topup.csv")])
assert df["label"].notna().all(), "label the top-up rows first"
df["source"] = ["ai_draft"] * len(pd.read_csv("label_kept.csv")) + ["human"] * len(pd.read_csv("label_topup.csv"))
df.to_csv("label_set.csv", index=False)
blind = (df[df["source"] == "ai_draft"].groupby("bank", group_keys=False)
           .apply(lambda g: g.sample(9, random_state=11)).sample(frac=1, random_state=11))
blind[["id", "bank", "fiscal_year", "heading", "text"]].assign(my_label="").to_csv("review_blind.csv", index=False)
print(f"label_set.csv: {len(df)} rows | review_blind.csv: {len(blind)} rows to label blind")

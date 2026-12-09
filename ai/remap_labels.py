import pandas as pd
old = pd.read_csv("label_sample_completed.csv")
new = pd.read_csv("paragraphs.csv")
v1 = pd.read_csv("paragraphs_v1.csv")
new["id"] = new["bank"].str.replace(" ", "_") + "_" + new["fiscal_year"].astype(str) + "_" + new["para_num"].astype(str)

# before vs after, by bank and year
cmp = pd.concat([v1.groupby(["bank", "fiscal_year"]).size().rename("before"),
                 new.groupby(["bank", "fiscal_year"]).size().rename("after")], axis=1).fillna(0).astype(int)
cmp["change"] = cmp["after"] - cmp["before"]
print(cmp[cmp["change"] != 0].to_string() if (cmp["change"] != 0).any() else "No count changes")

keys = ["bank", "fiscal_year", "text"]
lookup = new[keys + ["id"]].drop_duplicates(keys)
kept = old.drop(columns="id").merge(lookup, on=keys, how="inner")
dropped = old[~old.set_index(keys).index.isin(lookup.set_index(keys).index)]
print(f"\nKept {len(kept)} labels, dropped {len(dropped)}")
print(dropped.groupby("bank").size().to_string())
print("\nDropped Bank of America headings:")
for _, r in dropped[dropped["bank"] == "Bank of America"].iterrows():
    print(f"  FY{r.fiscal_year} label {r.label} | {str(r.heading)[:60]} | {r.text[:70]}")

need = 36 - kept.groupby("bank").size().reindex(new["bank"].unique(), fill_value=0)
pool = new[~new.set_index(keys).index.isin(kept.set_index(keys).index)]
topup = pd.concat([pool[pool["bank"] == b].sample(n, random_state=7) for b, n in need.items() if n > 0])
topup["label"], topup["notes"] = "", ""
cols = ["id", "bank", "fiscal_year", "heading", "text", "label", "notes"]
kept[cols].to_csv("label_kept.csv", index=False)
topup[cols].to_csv("label_topup.csv", index=False)
print(f"\n{len(topup)} new paragraphs to label in label_topup.csv")

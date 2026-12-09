import pandas as pd
df = pd.read_csv("paragraphs.csv")
df["id"] = df["bank"].str.replace(" ", "_") + "_" + df["fiscal_year"].astype(str) + "_" + df["para_num"].astype(str)
sample = (df.groupby("bank", group_keys=False)
            .apply(lambda g: g.sample(36, random_state=42))
            .sample(frac=1, random_state=42))          # shuffle so banks are mixed
sample["label"] = ""
sample["notes"] = ""
sample[["id", "bank", "fiscal_year", "heading", "text", "label", "notes"]].to_csv("label_sample.csv", index=False)
print(f"{len(sample)} paragraphs written to label_sample.csv")
print(sample.groupby("bank").size().to_string())

import anthropic, pandas as pd
from pathlib import Path
from classify import SYSTEM, TOOL
MODEL = "claude-sonnet-5-5"
df = pd.read_csv("paragraphs.csv")
df["id"] = df["bank"].str.replace(" ", "_") + "_" + df["fiscal_year"].astype(str) + "_" + df["para_num"].astype(str)
done = set(pd.read_csv("preds_all.csv")["id"])
todo = df[~df["id"].isin(done)]
reqs = [{"custom_id": r["id"], "params": {
    "model": MODEL, "max_tokens": 2000,
    "system": SYSTEM + "\n\nAlways answer by calling the record_label tool.",
    "tools": [TOOL], "tool_choice": {"type": "auto"},
    "messages": [{"role": "user", "content": f"Heading: {r['heading'] if isinstance(r['heading'], str) else ''}\n\nParagraph:\n{r['text']}"}]}}
    for _, r in todo.iterrows()]
batch = anthropic.Anthropic().messages.batches.create(requests=reqs)
Path("batch_id.txt").write_text(batch.id)
print(f"Submitted {len(reqs):,} requests. Batch {batch.id}, status: {batch.processing_status}")

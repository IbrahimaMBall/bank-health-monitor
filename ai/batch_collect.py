import anthropic, pandas as pd
from pathlib import Path
client = anthropic.Anthropic()
bid = Path("batch_id.txt").read_text().strip()
b = client.messages.batches.retrieve(bid)
print(f"Status: {b.processing_status} | {b.request_counts}")
if b.processing_status != "ended":
    raise SystemExit("Not finished yet. Run again in a few minutes.")
rows = []
for res in client.messages.batches.results(bid):
    if res.result.type != "succeeded":
        continue
    msg = res.result.message
    tool = next((c for c in msg.content if c.type == "tool_use"), None)
    if tool is None:
        continue
    out = tool.input
    rows.append({"id": res.custom_id,
                 "pred": out["label"] if out.get("loss_mechanism_stated", True) else 9,
                 "raw_label": out["label"], "pred_secondary": out.get("secondary"),
                 "confidence": out.get("confidence"), "reason": out.get("reason"),
                 "in_tokens": msg.usage.input_tokens, "out_tokens": msg.usage.output_tokens, "error": ""})
new = pd.DataFrame(rows)
new.to_csv("preds_all.csv", mode="a", header=False, index=False)
print(f"Added {len(new):,} predictions. Missing: {b.request_counts.processing + b.request_counts.errored + b.request_counts.expired}")

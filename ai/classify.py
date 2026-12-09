"""Classify risk-factor paragraphs into 9 categories with the Claude API (structured output via tool use)."""
import argparse
import concurrent.futures as cf

import anthropic
import pandas as pd

SYSTEM = """You classify paragraphs from the Risk Factors section of U.S. bank 10-K filings.

Categories:
1 Credit: borrowers or counterparties failing to pay.
2 Market & interest rate: rate moves hurting income or asset values, trading losses, FX.
3 Liquidity & funding: deposit outflows, funding costs, credit ratings affecting funding.
4 Capital & regulatory: capital rules, stress tests, new regulation, resolution planning.
5 Legal & compliance: lawsuits, investigations, consent orders, AML/sanctions, privacy law.
6 Operational & technology: cyber, outages, vendors, fraud, model errors, data.
7 Strategic & competitive: competition, fintech, M&A integration, talent, reputation, climate transition strategy.
8 Macro & geopolitical: recession, inflation, pandemic, war, physical climate events.
9 No specific risk: describes a rule, program, structure or initiative but never states how it could cause a loss.

Rules:
- Pick the single main risk: the mechanism that would actually cause the loss.
- The heading is a hint; the paragraph text decides.
- A regulatory paragraph is 4 only if it states a cost, restriction or other adverse consequence. If it only describes the requirement, it is 9.
- Use 9 only when there is no loss mechanism at all. A real risk that is hard to place still gets the best of 1 to 8.
- First decide whether the paragraph itself states how the bank could lose money or be harmed ("could adversely affect", "may result in losses", "increase our costs", "limit our ability", fines, restrictions). Judge only what this paragraph says, not what the heading or the Risk Factors section implies.
- Cross-references ("For additional information, see ...") and descriptions of programs, plans, targets, structures or how something works are 9 unless they state a consequence.
- Losses from repurchasing loans or indemnifying buyers after breached representations and warranties are 5 (contractual/legal), not credit.
- If a second category is also clearly present, give it as secondary."""

TOOL = {
    "name": "record_label",
    "description": "Record the risk category for the paragraph.",
    "input_schema": {
        "type": "object",
        "properties": {
            "loss_mechanism_stated": {"type": "boolean", "description": "True only if this paragraph itself states how the bank could lose money or be harmed."},
            "label": {"type": "integer", "enum": list(range(1, 10))},
            "secondary": {"type": "integer", "enum": list(range(1, 10))},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            "reason": {"type": "string", "description": "One sentence naming the loss mechanism, or why there is none."},
        },
        "required": ["loss_mechanism_stated", "label", "confidence", "reason"],
    },
}


def classify(client, model, row):
    heading = row["heading"] if isinstance(row["heading"], str) else ""
    try:
        r = client.messages.create(
            model=model, max_tokens=300 if "haiku" in model else 2000,
            system=SYSTEM + ("" if "haiku" in model else "\n\nAlways answer by calling the record_label tool."),
            tools=[TOOL],
            tool_choice={"type": "tool", "name": "record_label"} if "haiku" in model else {"type": "auto"},
            messages=[{"role": "user", "content": f"Heading: {heading}\n\nParagraph:\n{row['text']}"}],
        )
        out = next(b.input for b in r.content if b.type == "tool_use")
        return {"id": row["id"], "pred": out["label"] if out.get("loss_mechanism_stated", True) else 9, "raw_label": out["label"], "pred_secondary": out.get("secondary"),
                "confidence": out["confidence"], "reason": out["reason"],
                "in_tokens": r.usage.input_tokens, "out_tokens": r.usage.output_tokens, "error": ""}
    except Exception as e:
        return {"id": row["id"], "pred": None, "error": str(e)[:200]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--input", default="label_final.csv")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    df = pd.read_csv(args.input)
    if args.limit:
        df = df.head(args.limit)
    client = anthropic.Anthropic(max_retries=6)
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda r: classify(client, args.model, r), [r for _, r in df.iterrows()]))

    out = pd.DataFrame(results)
    path = f"preds_{args.model}{args.tag}.csv"
    out.to_csv(path, index=False)
    errors = (out["error"] != "").sum()
    print(f"{len(out)} classified with {args.model} -> {path} | errors: {errors}")
    if errors:
        print(out.loc[out["error"] != "", "error"].iloc[0])
    print(f"Tokens: {out['in_tokens'].sum():,.0f} in, {out['out_tokens'].sum():,.0f} out")

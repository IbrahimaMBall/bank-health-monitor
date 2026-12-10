# Bank Health Monitor
![dbt CI](https://github.com/IbrahimaMBall/bank-health-monitor/actions/workflows/dbt_ci.yml/badge.svg)

**Live dashboards on Tableau Public:** [Financials](https://public.tableau.com/app/profile/ibrahima.ball/viz/BankHealthMonitor/BankHealthMonitor) · [Risk Disclosures](https://public.tableau.com/app/profile/ibrahima.ball/viz/BankHealthMonitor/RiskDisclosures)

A dbt project on Snowflake that turns raw SEC filings into clean, tested data on the 7 largest U.S. banks. It has two layers:

1. **Financials:** quarterly results and ratios built from XBRL data.
2. **AI layer:** every paragraph of each bank's 10-K Risk Factors section, classified into 9 risk categories by the Claude API and measured against a hand-checked answer key.

**Banks covered:** JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, Morgan Stanley, Capital One
**Financials:** Q2 2021 to Q2 2026 (21 quarters, 147 filings, 196,162 reported values)
**Risk factors:** FY2021 to FY2025 (35 10-Ks, 4,387 paragraphs)

## What it answers

- Which banks are the most profitable (ROA, ROE)?
- Which run most efficiently (efficiency ratio)?
- How are net interest income and fee income changing over time?
- Is each balance sheet getting stronger or weaker?
- What does each bank warn investors about, and how has that changed?

## Architecture
<img width="1124" alt="dbt lineage: SEC sources and tag mapping seed flow through staging and intermediate models into fct_bank_quarterly" src="https://github.com/user-attachments/assets/7e81b2ab-0e9c-43aa-afd4-077076c31648" />

```
SEC Financial Statement Data Sets           SEC EDGAR 10-K filings
(quarterly zips)                             (HTML)
        │                                            │
        ▼                                            ▼
scripts/load_sec_quarters.py                 ai/fetch_risk_factors.py
download, filter to 7 banks                  extract Risk Factors, split into paragraphs
        │                                            │
        │                                            ▼
        │                                    ai/classify.py + Batch API
        │                                    Claude Sonnet, structured JSON output
        │                                            │
        ▼                                            ▼
Snowflake RAW.SEC.SUB, RAW.SEC.NUM           Snowflake RAW.SEC.RISK_FACTORS
        │                                            │
        ▼                                            ▼
dbt staging                                  dbt staging
stg_sec__submissions, stg_sec__numbers       stg_sec__risk_factors
        │                                            │
        ▼                                            │
dbt intermediate                                     │
int_sec__bank_line_items                             │
int_sec__bank_quarterly_line_items                   │
        │                                            │
        ▼                                            ▼
dbt marts                                    dbt marts
fct_bank_quarterly                           fct_bank_risk_mix
one row per bank per quarter, with ratios    each category's share by bank and year
```

## Sample output: Q2 2026

| Bank | Total revenue ($B) | Efficiency ratio |
|---|---|---|
| JPMorgan Chase | 57.3 | 47.6% |
| Capital One | 15.9 | 57.1% |
| Goldman Sachs | 20.3 | 57.4% |
| Citigroup | 24.8 | 57.4% |
| Bank of America | 31.6 | 59.0% |
| Wells Fargo | 22.6 | 60.4% |
| Morgan Stanley | 21.3 | 65.1% |

Efficiency ratio is noninterest expense divided by total revenue. Lower is better.

## Data decisions

**Consolidated totals only.** SEC data includes breakdowns by business segment and legal entity. A single bank can have 30 rows tagged `Assets`. Staging keeps every row and flags the consolidated total (no segment, no co-registrant). The intermediate layer filters to that total.

**Tag mapping through a seed.** Banks report the same concept under different XBRL tags. `seeds/tag_mapping.csv` maps each tag to a standard line item, with a priority column for fallbacks.

**Total equity includes noncontrolling interests.** `StockholdersEquity` excludes the share of subsidiaries owned by outside investors. For Citigroup, Wells Fargo and Morgan Stanley, that made assets differ from liabilities plus equity by $1.1B to $2.4B. The mapping uses `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` first and falls back to `StockholdersEquity`. All 7 banks now balance to the dollar.

**Revenue is calculated, not reported.** For banks, total revenue equals net interest income plus noninterest income. Capital One does not report a total revenue tag, so the mart calculates revenue the same way for every bank. Where a bank does report revenue, a test checks that it matches.

**Q4 income is derived.** Banks do not file a 10-Q for the fourth quarter. The 10-K reports full-year figures only. Q4 is calculated as full year minus the nine-month year-to-date figure from the Q3 10-Q. This was validated against Citigroup's FY2021 10-K, the only filing in the dataset that also reports Q4 separately. Net income matched exactly. Revenue and noninterest expense differed by an identical $912M, a classification difference between Citi's quarterly table and its annual statements. Derived values are used for consistency across all banks and periods. The `value_source` column marks every derived value.

**ROA and ROE use average balances.** Both are annualized and divide by the average of the current and prior quarter's balance, which is standard analyst practice. The first quarter for each bank has no prior quarter and is left empty.

## AI layer: classifying 10-K risk factors

The financials show how each bank performed. The risk factors show what each bank says could go wrong. This layer turns 35 Risk Factors sections into structured data that sits next to the financials.

![Risk Disclosures dashboard](risk_disclosures.png)

### Pipeline

1. **Extract** (`ai/fetch_risk_factors.py`): downloads each 10-K from EDGAR, isolates the Risk Factors section and splits it into paragraphs. Citigroup, Wells Fargo and Morgan Stanley use an annual-report layout with no usable "Item 1A" heading, so they get a fallback rule. Page headers, paragraphs broken by page breaks and stray bullets are cleaned before classification.
2. **Label** a 252-paragraph evaluation set (36 per bank) against 9 categories: Credit, Market & interest rate, Liquidity & funding, Capital & regulatory, Legal & compliance, Operational & technology, Strategic & competitive, Macro & geopolitical, and No specific risk.
3. **Classify** (`ai/classify.py`) with the Claude API. The model returns structured JSON through a tool call. It must first answer whether the paragraph states a loss mechanism. If it doesn't, the label is set to "No specific risk" in code.
4. **Run at scale** with the Message Batches API, which costs half as much as standard calls.
5. **Model** in dbt: `RAW.SEC.RISK_FACTORS` → `stg_sec__risk_factors` → `fct_bank_risk_mix`.

### Evaluation

| Model / prompt | Human-labeled holdout (n=88) | All labels (n=252) |
| --- | --- | --- |
| Haiku, v1 prompt | 92% | 87% |
| Haiku, v2 prompt | 91% | 91% |
| **Sonnet, v2 prompt** | **94%** | **94%** |

- v2 fixed the main failure in v1: the model found a risk in paragraphs that state none. Recall on "No specific risk" rose from 0.55 to 1.00.
- Sonnet fixed the next one: Haiku pushed credit paragraphs into Macro. Credit F1 rose from 0.78 to 1.00.
- Sonnet was used for the full run because the errors it removes are the ones that would distort the dashboard.

### How the labels were built

164 labels were drafted with an LLM and 88 were labeled by hand. To check the drafts, I relabeled 63 of them blind, without seeing the draft labels. Agreement was 94% (Cohen's kappa 0.93), and I adjudicated every disagreement myself. The human-labeled rows are the headline metric because they have no AI in the loop.

### Findings

- **Operational & technology is the largest category** for most banks, at 19% of all paragraphs. Cyber, vendors and systems dominate what banks warn about.
- **Credit is the smallest** at 7%, even though lending is the core business. Banks quantify credit risk elsewhere in the 10-K.
- **Capital One's strategic risk jumped** from 28% of stated risks in FY2021 to 37% in FY2023 and stayed near 35%, in line with the Discover acquisition.
- **Wells Fargo** writes about market and interest-rate risk at about twice the rate of its peers.

## Tests

- Source: filing IDs unique and not null; every reported value links to a filing
- Staging and intermediate: unique keys on every model
- Mart: unique bank-quarter key; total assets and net income not null
- `assert_balance_sheet_balances`: assets equal liabilities plus total equity, within $1M, for every bank and quarter
- `assert_revenue_reconciles`: calculated revenue matches reported revenue wherever a bank reports it
- Risk factors: paragraph IDs unique and not null; every category ID is between 1 and 9
- `assert_risk_mix_shares_sum_to_one`: category shares add up to 100% for every bank and year

Every pull request to `main` runs `dbt build` against Snowflake through GitHub Actions.

## How to run

**Financials**

1. Download and filter the SEC data:
   ```bash
   python3 scripts/load_sec_quarters.py
   ```
   This writes `sub_banks_all.csv` and `num_banks_all.csv`. Filtering cuts each quarter's 900 MB file to about 2 MB.
2. Upload both files to a Snowflake stage and load them into `RAW.SEC.SUB` and `RAW.SEC.NUM` with `COPY INTO`.
3. Build and test:
   ```bash
   dbt seed
   dbt build
   ```

**AI layer** (needs an Anthropic API key in `ANTHROPIC_API_KEY`)

1. Install the Python packages and extract the risk factors:
   ```bash
   pip3 install anthropic pandas requests beautifulsoup4 lxml
   cd ai
   python3 fetch_risk_factors.py
   ```
2. Score a model against the answer key:
   ```bash
   python3 classify.py --model claude-sonnet-5-5 --tag _v2
   python3 score.py claude-sonnet-5-5_v2
   ```
3. Classify every paragraph through the Batch API, then build the final file:
   ```bash
   python3 batch_submit.py
   python3 batch_collect.py   # repeat until the batch has ended
   python3 classify_all.py    # writes risk_factors_classified.csv
   ```
4. Load `risk_factors_classified.csv` into `RAW.SEC.RISK_FACTORS` and run `dbt build`.

## Known limitations

- ROE uses total shareholders' equity. The stricter version uses common equity and subtracts preferred dividends.
- Coverage is limited to 7 banks. Adding more requires checking each new bank's tags against the mapping, and each new bank's 10-K layout against the extraction rules.
- The human holdout is small. On 88 paragraphs, a 3-point gap is about 3 paragraphs, so the Sonnet vs Haiku difference is directional.
- About 6 of the model's misses are genuinely debatable. I kept my original labels instead of changing them after seeing the model's answers.
- The v2 prompt rules came from reviewing errors across all 252 labels, including the holdout. The rules are general, but a cleaner design would split the data before any error analysis.
- Citigroup and Wells Fargo needed the fallback extraction and show more "No specific risk" paragraphs (Citigroup up to 35%). The dashboard uses share of stated risks so banks still compare fairly.

The evaluation follows the spirit of SR 11-7 model validation: an independent benchmark, documented limitations and a human check on the labels.

## Stack

Python (pandas, requests, BeautifulSoup) · Snowflake · dbt (v2) · Claude API (Sonnet, Haiku, Message Batches) · Tableau Public · GitHub Actions

## Author

Ibrahima Ball · [LinkedIn](https://www.linkedin.com/in/ibrahimaball)

# Bank Health Monitor
![dbt CI](https://github.com/IbrahimaMBall/bank-health-monitor/actions/workflows/dbt_ci.yml/badge.svg)

**[View the live dashboard on Tableau Public](https://public.tableau.com/app/profile/ibrahima.ball/viz/BankHealthMonitor/BankHealthMonitor)**

A dbt project on Snowflake that turns raw SEC filings into clean, tested quarterly financials for the 7 largest U.S. banks.

**Banks covered:** JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, Morgan Stanley, Capital One
**Period:** Q2 2021 to Q2 2026 (21 quarters, 147 filings, 196,162 reported values)

## What it answers

- Which banks are the most profitable (ROA, ROE)?
- Which run most efficiently (efficiency ratio)?
- How are net interest income and fee income changing over time?
- Is each balance sheet getting stronger or weaker?

## Architecture
<img width="1124" alt="dbt lineage: SEC sources and tag mapping seed flow through staging and intermediate models into fct_bank_quarterly" src="https://github.com/user-attachments/assets/7e81b2ab-0e9c-43aa-afd4-077076c31648" />

```
SEC Financial Statement Data Sets (quarterly zips)
        │
        ▼
scripts/load_sec_quarters.py   download, filter to 7 banks, 10-K and 10-Q only
        │
        ▼
Snowflake RAW.SEC              loaded through an internal stage with COPY INTO, all columns as text
        │
        ▼
dbt staging                    stg_sec__submissions, stg_sec__numbers
        │                      types cast, duplicates removed, consolidated totals flagged
        ▼
dbt intermediate               int_sec__bank_line_items
        │                      XBRL tags mapped to standard line items through a seed
        │                      int_sec__bank_quarterly_line_items
        │                      Q4 income derived from annual filings
        ▼
dbt marts                      fct_bank_quarterly
                               one row per bank per quarter, with ratios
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

## Tests

- Source: filing IDs unique and not null; every reported value links to a filing
- Staging and intermediate: unique keys on every model
- Mart: unique bank-quarter key; total assets and net income not null
- `assert_balance_sheet_balances`: assets equal liabilities plus total equity, within $1M, for every bank and quarter
- `assert_revenue_reconciles`: calculated revenue matches reported revenue wherever a bank reports it

## How to run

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

## Known limitations

- ROE uses total shareholders' equity. The stricter version uses common equity and subtracts preferred dividends.
- Coverage is limited to 7 banks. Adding more requires checking each new bank's tags against the mapping.

## Stack

Python (pandas, requests) · Snowflake · dbt (v2) · Git and GitHub

## Author

Ibrahima Ball · [LinkedIn](https://www.linkedin.com/in/ibrahimaball)

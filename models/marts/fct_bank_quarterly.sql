with line_items as (
    select * from {{ ref('int_sec__bank_line_items') }}
),

pivoted as (
    select
        cik,
        company_name,
        fiscal_year,
        fiscal_period,
        period_end_date,
        max(case when line_item = 'total_assets'        then value end) as total_assets,
        max(case when line_item = 'total_liabilities'   then value end) as total_liabilities,
        max(case when line_item = 'total_equity'        then value end) as total_equity,
        max(case when line_item = 'shareholders_equity' then value end) as shareholders_equity,
        max(case when line_item = 'net_income'          then value end) as net_income,
        max(case when line_item = 'net_interest_income' then value end) as net_interest_income,
        max(case when line_item = 'noninterest_income'  then value end) as noninterest_income,
        max(case when line_item = 'noninterest_expense' then value end) as noninterest_expense,
        max(case when line_item = 'total_revenue'       then value end) as reported_total_revenue
    from line_items
    group by 1, 2, 3, 4, 5
)

select
    cik || '-' || period_end_date                                    as bank_quarter_key,
    *,
    net_interest_income + noninterest_income                         as total_revenue,
    noninterest_expense / nullif(net_interest_income + noninterest_income, 0) as efficiency_ratio,
    net_income * 4 / nullif(total_assets, 0)                         as roa_annualized,
    net_income * 4 / nullif(shareholders_equity, 0)                  as roe_annualized
from pivoted
with items as (
    select * from {{ ref('int_sec__bank_line_items') }}
),

balance_sheet as (
    select cik, company_name, period_end_date, line_item, value
    from items
    where statement = 'balance_sheet'
),

quarterly_income as (
    select cik, company_name, period_end_date, line_item, value
    from items
    where statement = 'income' and quarters_covered = 1
),

annual_income as (
    select cik, company_name, period_end_date, line_item, value as annual_value
    from items
    where statement = 'income' and quarters_covered = 4
),

nine_month_income as (
    select cik, year(period_end_date) as calendar_year, line_item, value as nine_month_value
    from items
    where statement = 'income' and quarters_covered = 3 and month(period_end_date) = 9
),

q4_income as (
    select
        a.cik,
        a.company_name,
        a.period_end_date,
        a.line_item,
        a.annual_value - n.nine_month_value as value
    from annual_income a
    join nine_month_income n
      on a.cik = n.cik
     and year(a.period_end_date) = n.calendar_year
     and a.line_item = n.line_item
),

unioned as (
    select *, 1 as source_rank, 'reported' as value_source from balance_sheet
    union all
    select *, 2 as source_rank, 'reported' as value_source from quarterly_income
    union all
    select *, 1 as source_rank, 'derived'  as value_source from q4_income
)

select
    cik || '-' || period_end_date || '-' || line_item as quarterly_line_item_key,
    cik,
    company_name,
    period_end_date,
    year(period_end_date)    as calendar_year,
    quarter(period_end_date) as calendar_quarter,
    line_item,
    value,
    value_source
from unioned
qualify row_number() over (
    partition by cik, period_end_date, line_item
    order by source_rank
) = 1
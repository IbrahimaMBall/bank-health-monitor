with numbers as (
    select * from {{ ref('stg_sec__numbers') }}
    where is_consolidated
      and unit = 'USD'
),

submissions as (
    select * from {{ ref('stg_sec__submissions') }}
),

mapping as (
    select * from {{ ref('tag_mapping') }}
),

joined as (
    select
        s.cik,
        s.company_name,
        s.form_type,
        s.fiscal_year,
        s.fiscal_period,
        s.period_end_date,
        m.line_item,
        m.statement,
        m.priority,
        n.tag,
        n.quarters_covered,
        n.value
    from numbers n
    join submissions s on n.accession_number = s.accession_number
    join mapping m on n.tag = m.tag
    where n.value_date = s.period_end_date
      and (
            (m.statement = 'balance_sheet' and n.quarters_covered = 0)
                  or (m.statement = 'income' and n.quarters_covered in (1, 3, 4))
      )
)

select
    cik || '-' || period_end_date || '-' || line_item || '-' || quarters_covered as line_item_key,
    *
from joined
qualify row_number() over (
    partition by cik, period_end_date, line_item, quarters_covered
    order by priority
) = 1
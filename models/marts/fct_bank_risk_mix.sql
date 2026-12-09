with paragraphs as (
    select * from {{ ref('stg_sec__risk_factors') }}
),

counts as (
    select
        cik,
        bank_name,
        fiscal_year,
        risk_category_id,
        risk_category,
        count(*) as paragraph_count
    from paragraphs
    group by 1, 2, 3, 4, 5
)

select
       cik || '-' || fiscal_year || '-' || risk_category_id as risk_mix_key,
    *,
    paragraph_count / sum(paragraph_count) over (partition by cik, fiscal_year)        as share_of_all_paragraphs,
    case when risk_category_id != 9 then
        paragraph_count / sum(case when risk_category_id != 9 then paragraph_count end)
                          over (partition by cik, fiscal_year)
    end                                                                                  as share_of_stated_risks
from counts
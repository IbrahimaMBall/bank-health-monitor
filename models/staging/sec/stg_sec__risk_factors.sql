with source as (
    select * from {{ source('sec', 'risk_factors') }}
)

select
    id                                            as paragraph_id,
    try_to_number(cik)                            as cik,
    bank                                          as bank_name,
    try_to_number(fiscal_year)                    as fiscal_year,
    adsh,
    try_to_number(para_num)                       as paragraph_number,
    heading,
    text                                          as paragraph_text,
    try_to_number(n_words)                        as word_count,
    try_to_double(risk_category_id)::int          as risk_category_id,
    risk_category,
    try_to_double(secondary_category_id)::int     as secondary_category_id,
    confidence,
    reason                                        as model_reason,
    model                                         as model_name
from source
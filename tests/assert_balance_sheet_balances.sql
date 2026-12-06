-- Assets must equal liabilities plus total equity (within $1M for rounding)
select *
from {{ ref('fct_bank_quarterly') }}
where abs(total_assets - (total_liabilities + total_equity)) > 1000000
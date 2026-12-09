select cik, fiscal_year, sum(share_of_all_paragraphs) as total
from {{ ref('fct_bank_risk_mix') }}
group by 1, 2
having abs(total - 1) > 0.0001
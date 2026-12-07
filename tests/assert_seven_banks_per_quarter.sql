-- Every quarter should have all 7 banks
select period_end_date, count(*) as banks
from {{ ref('fct_bank_quarterly') }}
group by 1
having count(*) != 7
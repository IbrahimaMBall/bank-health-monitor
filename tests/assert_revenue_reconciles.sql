-- Calculated revenue must match reported revenue when a bank reports it
select *
from {{ ref('fct_bank_quarterly') }}
where reported_total_revenue is not null
  and abs(reported_total_revenue - total_revenue) > 1000000
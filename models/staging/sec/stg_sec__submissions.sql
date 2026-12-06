with source as (
    select * from {{ source('sec', 'sub') }}
)

select
    adsh                                   as accession_number,
    cast(cik as integer)                   as cik,
    name                                   as company_name,
    form                                   as form_type,
    to_date(period, 'YYYYMMDD')            as period_end_date,
    cast(fy as integer)                    as fiscal_year,
    fp                                     as fiscal_period,
    to_date(filed, 'YYYYMMDD')             as filed_date
from source
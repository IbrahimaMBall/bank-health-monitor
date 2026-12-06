with source as (
    select distinct * from {{ source('sec', 'num') }}
)

select
    adsh                                   as accession_number,
    tag,
    version                                as taxonomy_version,
    to_date(ddate, 'YYYYMMDD')             as value_date,
    cast(qtrs as integer)                  as quarters_covered,
    uom                                    as unit,
    segments,
    coreg,
    try_to_decimal(value, 38, 4)           as value,
    (segments is null and coreg is null)   as is_consolidated
from source
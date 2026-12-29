select * from {{ ref('stg_indicators') }}
order by area_level, indicator_code, year

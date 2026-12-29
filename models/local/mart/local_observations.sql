select * from {{ ref('stg_observations') }}
order by area_level, indicator_code, year, area_code

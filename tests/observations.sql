with definitions as (
    select area_level, indicator_code, year, count(*) as definitions
    from {{ ref('local_indicators') }} group by all
), observations as (
    select area_level, indicator_code, year, count(*) as rows_found, count(distinct area_code) as areas,
           countif(status is null or (status = 'published') <> (value is not null)
                   or value < 0 or not isfinite(value) or area_name is null) as invalid
    from {{ ref('local_observations') }} group by all
)
select area_level, indicator_code, year
from definitions full join observations using (area_level, indicator_code, year)
where coalesce(definitions, 0) <> 1 or invalid > 0 or rows_found <> areas
   or coalesce(areas, 0) <> case area_level
       when 'municipality' then {{ 1266 if var('idf') else 34875 }}
       when 'department' then {{ 8 if var('idf') else 101 }} else -1 end

select s.area_code, s.source_level, s.year, s.pop as population,
       s.under15 as population_under_15, s.a15+s.a25+s.a40+s.a55 as population_15_64,
       s.over65 as population_65_over, s.hh as households, s.homes as dwellings,
       a.area_code is not null as has_boundary
from {{ ref('stg_iris') }} s
left join {{ ref('geography_areas') }} a
  on a.area_code = s.area_code and (a.area_type='Z') = (s.source_level='COM')
order by s.year, s.area_code

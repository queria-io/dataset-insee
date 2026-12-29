select area_code from {{ ref('geography_areas') }}
where area_code is null or length(area_code) <> 9 or municipality_code is null or region_name is null
   or geometry is null or not st_isvalid(geometry) or not (area_m2 > 0) or area_m2 is null
union all
select null from {{ ref('geography_areas') }}
having count(*) != {{ 5265 if var('idf') else 49386 }} or count(distinct area_code) != count(*)

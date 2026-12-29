{{ config(pre_hook="set geometry_always_xy = true") }}
select a.area_code, a.area_name, a.area_type, a.local_code, a.local_name,
       c.municipality_code, m.local_name as municipality_name, r.region_name,
       o.area_code is not null as code_present_in_2022,
       st_area_spheroid(a.geometry) as area_m2, a.geometry,
       'https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS/CONTOURS-IRIS_3-0__GEOPARQUET_WGS84G_FRA_2025-01-01' as source_url
from {{ ref('stg_areas') }} a
left join {{ ref('stg_old') }} o using (area_code)
left join {{ ref('stg_communes') }} c using (local_code)
left join {{ ref('stg_communes') }} m on m.local_code = c.municipality_code
left join {{ ref('stg_regions') }} r on r.region_code = c.region_code
order by a.area_code

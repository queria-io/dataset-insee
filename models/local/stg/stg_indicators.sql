select case kind when 'COM' then 'municipality' when 'DEP' then 'department' end as area_level,
       metric as indicator_code, yr as year, title as indicator_name, name_fr as indicator_name_fr,
       unit, dataset as dataset_code, source_url, modified as source_modified, geo_year as geography_year
from {{ ref('raw_indicators') }}

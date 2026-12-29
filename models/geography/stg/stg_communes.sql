select code as local_code, nom as local_name, region as region_code, population,
       case when "type" = 'arrondissement-municipal' then commune else code end as municipality_code
from {{ ref('raw_communes') }}
where "type" in ('commune-actuelle', 'arrondissement-municipal')

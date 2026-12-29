select code as region_code, nom as region_name from {{ ref('raw_regions') }}

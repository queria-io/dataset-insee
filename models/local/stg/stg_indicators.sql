select area_level, indic as indicator_code, time_period::integer as year,
       title as indicator_name, c_lib_indicateur as indicator_name_fr, unit,
       dataset as dataset_code, source_url
from {{ ref('raw_indicators') }}

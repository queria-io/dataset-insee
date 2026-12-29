select identifier as dataset_code, title_fr, first_period::date as first_period,
       last_period::date as last_period, modified as source_modified,
       geographies, observation_count::bigint as observation_count, csv_url,
       selected::boolean as selected
from {{ ref('raw_catalog') }}

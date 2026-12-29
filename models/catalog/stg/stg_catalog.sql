select identifier as dataset_code, title_fr, first_period::date as first_period,
       last_period::date as last_period, modified as source_modified,
       geographies, observation_count::bigint as observation_count, csv_url,
       selected::boolean as selected,
       case when selected::boolean then 'melodi.' || lower(identifier) end as table_name,
       row_count::bigint as row_count, title_ja
from {{ ref('raw_catalog') }}

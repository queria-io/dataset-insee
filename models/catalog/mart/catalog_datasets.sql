select * from {{ ref('stg_catalog') }} order by dataset_code

select dataset_code from {{ ref('catalog_datasets') }}
where dataset_code is null or title_fr is null or (selected and (csv_url is null or table_name is null or row_count is null)) or (observation_count>0 and not selected)
union all
select null from {{ ref('catalog_datasets') }}
having count(*)<>count(distinct dataset_code) or countif(selected)<>count(csv_url) or countif(selected)=0

select dataset_code from {{ ref('catalog_datasets') }}
where dataset_code is null or title_fr is null or (selected and csv_url is null)
union all
select null from {{ ref('catalog_datasets') }}
having count(*)<>count(distinct dataset_code) or countif(selected)<13

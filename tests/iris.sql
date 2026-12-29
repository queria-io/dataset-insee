select area_code from {{ ref('census_indicators_by_area') }}
where year=2023 and (length(area_code) <> 9 or population is null or households is null or dwellings is null
    or population_15_64 is null or abs(population_under_15+population_15_64+population_65_over-population)>0.001)
union all
select null from {{ ref('census_indicators_by_area') }} where year=2023
having count(*) <> count(distinct area_code) or count(*)=0
{% if not var('idf') %}
    or count(*) <> 49219 or countif(has_boundary) <> 49209 or round(sum(population)) <> 68094280
{% endif %}

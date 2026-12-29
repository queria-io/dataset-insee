select municipality_code from {{ ref('census_indicators_by_municipality') }}
where population is null or population_15_64 is null or population_15_64 < 0 or households is null or dwellings is null
   or (median_income_eur is null) <> (income_status <> 'published')
union all
select null from {{ ref('census_indicators_by_municipality') }}
having count(*) <> count(distinct municipality_code)
{% if not var('idf') %}
    or count(*) <> 34858 or sum(population) <> 68094280
    or round(sum(population_15_64)) <> 42072639 or round(sum(population_under_15)) <> 11608866 or round(sum(population_65_over)) <> 14412775
    or round(sum(households)) <> 31220147 or round(sum(dwellings)) <> 37878249
{% endif %}

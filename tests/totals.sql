select municipality_code from {{ ref('census_indicators_by_municipality') }}
where population is null or population_15_64 is null or population_15_64 < 0 or households is null or dwellings is null
   or (median_income_eur is null) <> (income_status <> 'published')
union all
select null from {{ ref('census_indicators_by_municipality') }}
having count(*) <> count(distinct municipality_code)
{% if not var('idf') %}
    or count(*) <> 34858 or sum(population) <> 68094280
    or sum(population_15_64) <> 42072577 or sum(population_under_15) <> 11608986 or sum(population_65_over) <> 14412723
    or sum(households) <> 31220443 or sum(dwellings) <> 37878596
{% endif %}

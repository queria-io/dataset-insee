with statistics as (
    select area_code as municipality_code,
           max(value) filter (indicator_code = 'agelt15') as population_under_15,
           max(value) filter (indicator_code = 'age15t64') as population_15_64,
           max(value) filter (indicator_code = 'agege65') as population_65_over,
           max(value) filter (indicator_code = 'nb_menages') as households,
           max(value) filter (indicator_code = 'dwellings') as dwellings,
           max(value) filter (indicator_code = 'med_sl') as median_income_eur,
           max(status) filter (indicator_code = 'med_sl') as income_status
    from {{ ref('stg_observations') }}
    where area_level = 'municipality' and year = 2023
    group by area_code
)
select c.municipality_code, c.local_name as municipality_name, c.population::integer as population,
       s.population_under_15, s.population_15_64, s.population_65_over,
       s.households, s.dwellings, s.median_income_eur, s.income_status,
       'https://catalogue-donnees.insee.fr/fr/catalogue/recherche' as source_url
from {{ ref('stg_communes') }} c
join statistics s using (municipality_code)
where c.local_code = c.municipality_code and not starts_with(c.local_code, '976')
order by c.municipality_code

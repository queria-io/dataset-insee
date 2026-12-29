with matched as (
    select a.area_code, a.municipality_code, a.area_type, s.population
    from {{ ref('geography_areas') }} a
    full join {{ ref('census_indicators_by_municipality') }} s using (municipality_code)
)
select area_code from matched
where area_code is null or (population is null and left(area_code, 3) not in ('975', '976', '977', '978'))
union all
select municipality_code from matched group by municipality_code
having bool_or(area_type = 'Z') and count(*) <> 1

select area_level, codgeo as area_code, libgeo as area_name,
       indic as indicator_code, time_period::integer as year,
       case when value::double >= 0 then value::double end as value,
       case value::double
           when -9999 then 'missing'
           when -99999 then 'suppressed'
           when -999999 then 'zero_denominator'
           else 'published'
       end as status
from {{ ref('raw_observations') }}
{% if var('idf') %}
where left(codgeo, 2) in ('75','77','78','91','92','93','94','95')
{% endif %}

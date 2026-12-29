select case kind when 'COM' then 'municipality' when 'DEP' then 'department' end as area_level,
       geo as area_code, area_name, metric as indicator_code, yr as year,
       case when conf='F' and mark in ('A', 'W') then amount end as value,
       case when conf='C' then 'suppressed'
            when mark='Z' then 'zero_denominator'
            when mark in ('A','W') and amount is not null then 'published'
            else 'missing' end as status,
       mark as observation_flag
from {{ ref('raw_observations') }}
{% if var('idf') %}
where left(geo, 2) in ('75','77','78','91','92','93','94','95')
{% endif %}

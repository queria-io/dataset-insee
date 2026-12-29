select case when kind='COM' then geo || '0000' else geo end as area_code,
       kind as source_level, yr as year,
       {% for name in ['pop','under15','a15','a25','a40','a55','over65','hh','homes'] %}
       max(amount) filter (metric = '{{ name }}' and conf='F' and mark='A') as {{ name }}
       {% if not loop.last %},{% endif %}
       {% endfor %}
from {{ ref('raw_iris') }}
{% if var('idf') %}
where left(geo, 2) in ('75','77','78','91','92','93','94','95')
{% endif %}
group by all

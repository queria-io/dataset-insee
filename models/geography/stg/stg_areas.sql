select code_iris as area_code, nom_iris as area_name, code_insee as local_code,
       nom_commune as local_name, type_iris as area_type,
       st_geomfromgeojson(json_object('type', 'MultiPolygon', 'coordinates',
           list_transform(geometrie, lambda polygon: list_transform(polygon,
               lambda ring: list_transform(ring, lambda pt: [pt.x, pt.y]))))) as geometry
from {{ ref('raw_areas') }}
{% if var('idf') %}
where left(code_insee, 2) in ('75','77','78','91','92','93','94','95')
{% endif %}

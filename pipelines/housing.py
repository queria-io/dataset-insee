"""住宅と主集計の世帯数。"""
from pipelines.census import YEARS
from pipelines.insee import Indicator

SERIES = (
    Indicator("ds_rp_serie_histo", "nb_menages", "一般世帯数", "世帯", YEARS),
    Indicator("ds_rp_serie_histo", "dwellings", "住宅総数", "戸", YEARS),
    Indicator("ds_rp_serie_histo", "pt_dw_vac", "空き家率", "%", YEARS),
)

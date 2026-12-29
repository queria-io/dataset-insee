"""国勢調査。過去分も地域統計サイトが配布する現在の市町村区画で読む。"""
from pipelines.insee import Indicator

YEARS = (2012, 2017, 2023)
SERIES = (
    Indicator("ds_rp_population", "agelt15", "15歳未満人口", "人", YEARS),
    Indicator("ds_rp_emploi", "age15t64", "15〜64歳人口", "人", YEARS),
    Indicator("ds_rp_population", "agege65", "65歳以上人口", "人", YEARS),
    Indicator("ds_rp_population", "agege80", "80歳以上人口", "人", YEARS),
    Indicator("ds_rp_emploi", "emploi_lt", "従業地別の仕事の数", "件", YEARS),
    Indicator("ds_rp_emploi", "tx_age15t64_empsta1t2", "15〜64歳の労働力率", "%", YEARS),
    Indicator("ds_rp_formation", "educt", "15歳以上の非在学者数", "人", YEARS),
    Indicator("ds_rp_formation", "pt_educ500t700", "15歳以上の非在学者のうち高等教育修了者の割合", "%", YEARS),
    Indicator("ds_rp_fammen", "tph11", "単身世帯数", "世帯", YEARS),
    Indicator("ds_rp_fammen", "nbfam", "家族数", "家族", YEARS),
    Indicator("ds_rp_fammen", "nbfam_tfn1", "ひとり親家族数", "家族", YEARS),
    Indicator("ds_rp_activite", "pt_trans6", "15歳以上の就業者のうち主に公共交通で通勤する割合", "%", YEARS),
    Indicator("ds_rp_activite", "pt_trans5", "15歳以上の就業者のうち主に自動車で通勤する割合", "%", YEARS),
)

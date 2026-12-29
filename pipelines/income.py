"""Filosofi 2。消費単位当たり年間可処分所得の分布を地域別に扱う。"""
from pipelines.insee import DEPARTMENT, Indicator

SERIES = (
    Indicator("ds_filosofi", "med_sl", "生活水準の中央値", "ユーロ", (2023,)),
    Indicator("ds_filosofi", "d1_sl", "生活水準の第1十分位点", "ユーロ", (2023,), DEPARTMENT),
    Indicator("ds_filosofi", "d9_sl", "生活水準の第9十分位点", "ユーロ", (2023,), DEPARTMENT),
    Indicator("ds_filosofi", "pr_md60", "貧困率", "%", (2023,), DEPARTMENT),
)

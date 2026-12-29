"""Statistiques locales の地域別系列。原本の順序・年・単位・非公表件数を照合する。"""
import gzip
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from pipelines.download import download

ROOT = "https://statistiques-locales.insee.fr/"


@dataclass(frozen=True)
class Geography:
    level: str
    code: str
    view: str
    count: int
    filename: str

    @property
    def url(self):
        return ROOT + f"GC_refdata.php?nivgeo={self.code}&extent=fe&lang=fr"


MUNICIPALITY = Geography("municipality", "com_courant", "map1", 34875, "codes.json")
DEPARTMENT = Geography("department", "dep", "map2", 101, "departments.json")
MARKS = {-9999: "eftnath", -99999: "eftssth", -999999: "eftdiv0th"}


@dataclass(frozen=True)
class Indicator:
    dataset: str
    key: str
    title: str
    unit: str
    years: tuple[int, ...]
    geography: Geography = MUNICIPALITY
    time_axis: str = "time_period"

    def url(self, year: int) -> str:
        params = dict(lang="fr", obs="main", indic=self.key, dataset=self.dataset,
                      view=self.geography.view, filters=f"{self.time_axis}={year}")
        return ROOT + "GC_indic.php?" + urlencode(params)

    def filename(self, year: int) -> str:
        # 2023年の保存済み原本もそのまま利用する。
        return f"{self.key}.json" if year == 2023 else f"{self.key}_{year}.json"


def read(path: Path) -> dict:
    data = path.read_bytes()
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    return json.loads(data)["content"]


def checked(path, url, offline, parse):
    if offline:
        return parse(read(path))
    # 検査前の応答で前回の正常な原本を上書きしない。
    return download(url, path, validate=lambda temp: parse(read(temp)))


def territories(content: dict, geography: Geography) -> dict:
    areas = content["territories"]
    codes = areas["codgeo"]
    if (len(codes) != geography.count or len(areas["libgeo"]) != len(codes) or len(set(codes)) != len(codes)
            or not areas["ctrlCodesMD5"] or not all(codes) or not all(areas["libgeo"])):
        raise ValueError("地域の集合が変わりました")
    return areas


def validate_series(content: dict, areas: dict, item: Indicator, year: int) -> dict:
    options = content["options"]
    meta = content["indic"]
    stats = content["distribution"]
    values = stats["values"]
    label = f"{item.dataset}/{item.key}/{year}"
    if (content["nivgeo"] != item.geography.code or meta["c_id_indicateur"] != item.key
            or content["dataset"]["c_id_dataset"] != item.dataset
            or options["axisFilters"] != {item.time_axis: str(year)}
            or options["ctrlCodesMD5"] != areas["ctrlCodesMD5"]
            or len(values) != len(areas["codgeo"]) or not meta["c_lib_indicateur"]):
        raise ValueError(f"{label} の指標・区画・配列順・年を確認してください")
    if meta["c_unite"] != {"%": "%", "ユーロ": "€"}.get(item.unit):
        raise ValueError(f"{label} の単位が変わりました")
    marks = Counter(v for v in values if v < 0)
    if (marks.keys() - MARKS.keys() or any(marks[v] != stats[col] for v, col in MARKS.items())
            or stats["eftvalth"] != len(values) - marks.total()
            or any(not math.isfinite(v) for v in values)):
        raise ValueError(f"{label} の非公表記号または件数を確認してください")
    # 比率と所得分位点には合計の意味がない。
    if item.unit not in ("%", "ユーロ") and sum(v for v in values if v >= 0) != stats["sumth"]:
        raise ValueError(f"{label} の公表合計と一致しません")
    return content

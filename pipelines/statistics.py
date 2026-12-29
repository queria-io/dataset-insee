"""地域別の原数値を、指標の定義とともに書き出す。"""
import csv
from functools import partial
from pathlib import Path

from pipelines import census, housing, income, insee

SERIES = census.SERIES + housing.SERIES + income.SERIES + (
    insee.Indicator("ds_ec_deces_nais", "ec_lvb", "母の居住地別の出生数", "人", (2023, 2024, 2025)),
    insee.Indicator("ds_ec_deces_nais", "ec_dth", "居住地別の死亡数", "人", (2023, 2024, 2025)),
    insee.Indicator("tcrd087_yc_ze", "tx_ch_ensemble", "年平均失業率", "%", (2025,), insee.DEPARTMENT, "annee"),
)


def fetch(folder: Path, *, offline: bool):
    folder.mkdir(exist_ok=True)
    references = {}
    for geo in dict.fromkeys(item.geography for item in SERIES):
        references[geo] = insee.checked(folder / geo.filename, geo.url, offline,
                                        partial(insee.territories, geography=geo))
    with (folder / "indicators.part").open("w", newline="") as meta, (
        folder / "observations.part"
    ).open("w", newline="") as data:
        labels = csv.writer(meta)
        rows = csv.writer(data)
        labels.writerow(["area_level", "dataset", "indic", "time_period", "title", "c_lib_indicateur", "unit", "source_url"])
        rows.writerow(["area_level", "codgeo", "libgeo", "indic", "time_period", "value"])
        if len({item.key for item in SERIES}) != len(SERIES):
            raise ValueError("指標コードが重複しています")
        for item in SERIES:
            areas = references[item.geography]
            level = item.geography.level
            for year in item.years:
                url = item.url(year)
                validate = partial(insee.validate_series, areas=areas, item=item, year=year)
                content = insee.checked(folder / item.filename(year), url, offline, validate)
                labels.writerow([level, item.dataset, item.key, year, item.title,
                                 content["indic"]["c_lib_indicateur"], item.unit, url])
                rows.writerows((level, code, name, item.key, year, value) for code, name, value in
                               zip(areas["codgeo"], areas["libgeo"], content["distribution"]["values"], strict=True))
    for stem in ("observations", "indicators"):
        (folder / f"{stem}.part").replace(folder / f"{stem}.csv")

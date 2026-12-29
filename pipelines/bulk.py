"""Melodi の CSV を集計せず、配布表ごとの列と全行、項目辞書を保存する。"""
import csv
import os
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb
import yaml

from pipelines import melodi

TITLES = yaml.safe_load(Path("titles.yml").read_text())


def read_member(db, archive, name, stage):
    path = stage / "source.csv"
    with archive.open(name) as src, path.open("wb") as dest:
        header = src.readline().rstrip(b"\r\n")
        # 一部の辞書は見出しが4列でも各行の末尾に空の5列目を持つ。
        if name.endswith("_metadata.csv") and header.count(b";") == 3:
            header += b';"GEO_OBJECT"'
        dest.write(header + b"\n")
        shutil.copyfileobj(src, dest)
    table = db.read_csv(str(path), sep=";", header=True, all_varchar=True, null_padding=name.endswith("_metadata.csv"))
    if not all(re.fullmatch("[A-Za-z0-9_]+", col) for col in table.columns):
        raise ValueError(f"列名を確認してください {name} {table.columns}")
    table.create_view("source_csv", replace=True)
    return [c.lower() for c in table.columns]


def convert(db, code, path, expected, stage):
    """一度に展開するのは1ファイル。値、桁、記号を変えずに文字列で保存する。"""
    data_path = stage / (code + ".parquet")
    meta_path = stage / (code + ".labels.parquet")
    with ZipFile(path) as archive:
        data, meta = melodi.members(archive)
        fields = read_member(db, archive, meta, stage)
        if set(fields) - {"cod_var", "lib_var", "cod_mod", "lib_mod", "geo_object"}:
            raise ValueError(f"{code} の項目辞書に新しい列があります {fields}")
        geo = "GEO_OBJECT" if "geo_object" in fields else "null::varchar"
        labels = dict(db.sql("select lower(COD_VAR), min(LIB_VAR) from source_csv group by 1").fetchall())
        db.execute(f"""copy (select '{code}' as dataset_code, COD_VAR as variable_code,
                       LIB_VAR as variable_name_fr, COD_MOD as value_code, LIB_MOD as value_name_fr,
                       {geo} as geo_object from source_csv) to ? (format parquet, compression zstd)""",
                   [str(meta_path)])
        columns = read_member(db, archive, data, stage)
        if "obs_value" not in columns or len(set(columns)) != len(columns):
            raise ValueError(f"{code} の観測値列を確認してください {columns}")
        projection = ", ".join(f'"{col}" as "{col}"' for col in columns)
        count = db.execute(f"copy (select {projection} from source_csv) to ? (format parquet, compression zstd)",
                           [str(data_path)]).fetchall()[0][0]
        if count != expected:
            # 目録にまだ配布されていない期間を含む場合がある。別のパーサーで原本を再照合。
            with (stage / "source.csv").open(encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f, delimiter=";", strict=True)
                next(reader)
                physical = sum(1 for _ in reader)
            if count != physical or not count:
                raise ValueError(f"{code} の CSV {physical} 件に対し変換後は {count} 件です")
            print(f"::warning::{code} 目録 {expected} 件、公式 CSV {physical} 件", flush=True)
    return columns, labels, count


def model(root, row, columns, labels):
    code = row["identifier"]
    name = code.lower()
    title = next(v["content"] for v in row["title"] if v["lang"] == "fr")
    (root / "raw" / f"raw_{name}.sql").write_text(
        f"select * from read_parquet('data/bulk/{code}.parquet')\n")
    (root / "stg" / f"stg_{name}.sql").write_text(
        "select * from {{ ref('raw_" + name + "') }}\n")
    (root / "mart" / f"{name}.sql").write_text(
        "select * from {{ ref('stg_" + name + "') }}\n")
    special = {"obs_value": "原典の観測値。単位と倍率、公表記号を確認してください。",
               "time_period": "原典の対象期間。", "obs_status": "観測値の公表記号。",
               "conf_status": "秘匿区分。", "geo_object": "地域の区分。"}
    doc = {
        "$schema": "https://fdl.queria.io/schemas/table/v1.json",
        "table": "melodi." + name,
        "title": {"ja": TITLES.get(code, code), "fr": title},
        "description": {"ja": f"Insee の {code} の全配布行。期間は time_period、単位と倍率は各表の定義と項目辞書 catalog.codes を参照。"},
        "sources": ["local"],
        "columns": [],
    }
    names = {"unit_measure": "単位", "unit_mult": "単位の倍率", "decimals": "小数桁数",
             "geo": "地域コード", "geo_object": "地域区分", "time_period": "対象期間",
             "obs_status": "公表記号", "obs_value": "観測値", "conf_status": "秘匿区分",
             "sex": "性別", "age": "年齢", "freq": "集計頻度", "base_per": "基準期間",
             "activity": "経済活動", "seasonal_adjust": "季節調整", "educ": "学歴"}
    for col in columns:
        label = (labels.get(col) or col.upper()).strip() or col.upper()
        desc = special.get(col, f"原典の {col.upper()}（{label}）。")
        doc["columns"].append({"name": col, "title": {"ja": names.get(col, col.upper()), "fr": label}, "description": {"ja": desc}})
    (root / "mart" / f"{name}.fdl.yml").write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False))


def prepare(folder, index, paths):
    counts = {}
    root = Path("models/melodi")
    target = folder / "bulk"
    target.mkdir(exist_ok=True)
    for layer in ("raw", "stg", "mart"):
        (root / layer).mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp, duckdb.connect(config={"threads": 2}) as db:
        stage = Path(tmp)
        for code, path in sorted(paths.items()):
            if not re.fullmatch("[A-Z][A-Z0-9_]+", code):
                raise ValueError(code)
            row = index[code]
            cols, labels, counts[code] = convert(db, code, path, row["numObservations"], stage)
            model(root, row, cols, labels)
            for output in stage.glob("*.parquet"):
                output.replace(target / output.name)
            print("Melodi", code, counts[code], flush=True)
    # 配布終了後に前回の表や辞書を混ぜない。
    for path in target.glob("*.parquet"):
        if path.name.split(".")[0] not in paths:
            path.unlink()
    for layer, prefix in (("raw", "raw_"), ("stg", "stg_"), ("mart", "")):
        for path in (root / layer).glob(prefix + "d*"):
            match = re.fullmatch(prefix + r"(d[ds]_[a-z0-9_]+)\.(sql|fdl\.yml)", path.name)
            if match and match[1].upper() not in paths:
                path.unlink()
    if os.getenv("FDL_SOURCE"):
        shutil.copytree(root, Path(os.environ["FDL_SOURCE"]) / root, dirs_exist_ok=True)
    return counts

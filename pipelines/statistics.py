"""Melodi の統計表を項目辞書とともに読み、地域・指標・年ごとの値を取り出す。"""
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb
import yaml

from pipelines import bulk, melodi
from pipelines.download import digest

TABLES = Path(__file__).resolve().parents[1] / "tables.yml"


def conditions(filters):
    for key, val in filters.items():
        if not re.fullmatch("[A-Z_]+", key) or not re.fullmatch("[A-Z0-9_]+", val):
            raise ValueError(f"不正な次元 {key}={val}")
    return " and ".join(f'"{key}"=\'{val}\'' for key, val in filters.items()) or "true"


def extract(db, folder, path, code, spec):
    iris = code.endswith("_IRIS")
    with ZipFile(path) as archive:
        data, metadata = melodi.members(archive)
        for src, dest in [(data, "data.csv"), (metadata, "meta.csv")]:
            with archive.open(src) as f, (folder / dest).open("wb") as out:
                shutil.copyfileobj(f, out)
    for name in ("data", "meta"):
        db.read_csv(str(folder / (name + ".csv")), sep=";", header=True, all_varchar=True).create_view(name, replace=True)
    if code == "DS_ETAT_CIVIL_NAIS_COMMUNES":
        db.execute("""create table areas as select GEO_OBJECT as kind, COD_MOD as geo, LIB_MOD as area_name
                      from meta where COD_VAR='GEO' and GEO_OBJECT in ('COM','DEP')""")
    geo = "('COM','IRIS')" if iris else "('COM','DEP')" if code == "DS_FILOSOFI_CC" else "('COM')"
    secret = "CONF_STATUS" if code == "DS_FILOSOFI_CC" else "'F'"
    cases = []
    for key, filters in spec["measures"].items():
        if not re.fullmatch("[a-z0-9_]+", key):
            raise ValueError(key)
        cases.append(f"when {conditions(filters)} then '{key}'")
    db.execute(f"""
        create or replace temp table selected as
        select GEO_OBJECT as kind, GEO, TIME_PERIOD::integer as yr,
               case {' '.join(cases)} end as metric,
               OBS_VALUE::double as amount, OBS_STATUS as mark, {secret} as conf
        from data where GEO_OBJECT in {geo} and TIME_PERIOD::integer >= ?
        and {conditions(spec['filters'])}
    """, [spec["from_year"]])
    db.execute("delete from selected where metric is null")
    found = dict(db.sql("select metric, list(distinct yr order by yr) from selected group by 1").fetchall())
    if (found.keys() != spec["measures"].keys()
            or len({tuple(years) for years in found.values()}) != 1
            or not set(spec["required_years"]).issubset(next(iter(found.values())))):
        raise ValueError(f"{code} の指標または対象年が不足しています {found}")
    bad = db.sql("""select mark,conf from selected where mark is null or mark not in ('A','W','M','K','O')
                    or conf is null or conf not in ('C','F') or (conf='C' and amount is not null)
                    or not isfinite(amount) or amount < 0 limit 1""").fetchall()
    if bad:
        raise ValueError(f"{code} の公表記号・値を確認してください {bad}")
    if db.sql("select 1 from selected group by kind,geo,yr,metric having count(*)>1 limit 1").fetchall():
        raise ValueError(f"{code} の抽出条件が一意ではありません")
    db.execute("insert into raw select *, ? from selected", [code])
    print(code, found, flush=True)


def unemployment(path):
    rows = []
    for series in ET.parse(path).findall(".//Series"):
        if (series.get("AGE"), series.get("SEXE")) != ("00-", "0"):
            continue
        area = series.get("REF_AREA")
        if not area.startswith("D") or area == "D99":
            continue
        basis = "BIT" if area.startswith("D97") else "LOCALISE"
        if series.get("INDICATEUR") != f"TAUX_CHOMAGE_{basis}_MOYENNE_ANNUELLE":
            raise ValueError("失業率の定義が変わりました")
        if (series.get("FREQ"), series.get("UNIT_MEASURE"), series.get("UNIT_MULT")) != ("A", "POURCENT", "0"):
            raise ValueError("失業率の単位が変わりました")
        for obs in series.findall("Obs"):
            if obs.get("OBS_STATUS") != "A":
                raise ValueError("失業率の公表記号が変わりました")
            rows.append((area[1:], int(obs.get("TIME_PERIOD")), float(obs.get("OBS_VALUE"))))
    if len({(a, y) for a, y, v in rows}) != len(rows) or not rows:
        raise ValueError("失業率の系列が空または重複しています")
    return rows


def load_bdm(db, folder, current, offline):
    if offline:
        sha = json.loads((folder / "manifest.json").read_text())["bdm"]
        path = folder / (sha + ".xml")
        if digest(path) != sha:
            raise ValueError("BDM の保存原本が変わりました")
        rows = unemployment(path)
    else:
        path = folder / "next.xml"
        rows = melodi.Client().fetch(melodi.BDM, path, unemployment)
        sha = digest(path)
        path.replace(folder / (sha + ".xml"))
    if sum(year == 2025 for _, year, _ in rows) != 100:
        raise ValueError("2025年の失業率は100県分必要です")
    current["bdm"] = sha
    db.executemany("""insert into raw values ('DEP', ?, ?, 'tx_ch_ensemble', ?, 'A', 'F',
                    'TCRED-TRAVAIL-EMPLOI-TCHOMA-SA')""", rows)


def export(db, stage, config, index):
    db.execute("create table pop as select * from raw where ends_with(dataset, '_IRIS')")
    db.execute("copy pop to ? (format parquet)", [str(stage / "iris.parquet")])
    db.execute("delete from raw where ends_with(dataset, '_IRIS')")
    db.execute("create table labels(metric varchar, title varchar, name_fr varchar, unit varchar)")
    db.executemany("insert into labels values (?,?,?,?)", [(k,*v) for k,v in config["indicators"].items()])
    db.execute("create table ratios(metric varchar, numerator varchar, denominator varchar)")
    db.executemany("insert into ratios values (?,?,?)", [(k,*v) for k,v in config["percentages"].items()])
    db.execute("""create table obs as
        select kind,geo,yr,metric,amount,mark,conf,dataset from raw join labels using(metric)
        union all
        select a.kind,a.geo,a.yr,r.metric,100*a.amount/nullif(b.amount,0),
               case when a.mark not in ('A','W') then a.mark when b.mark not in ('A','W') then b.mark
                    when b.amount=0 then 'Z' when a.amount is null then a.mark
                    when b.amount is null then b.mark when 'W' in (a.mark,b.mark) then 'W' else 'A' end, 'F',a.dataset
        from ratios r join raw a on r.numerator=a.metric
        join raw b on r.denominator=b.metric and a.kind=b.kind and a.geo=b.geo
                   and a.yr=b.yr and a.dataset=b.dataset""")
    if db.sql("select metric from labels except select metric from obs").fetchall():
        raise ValueError("取得できない指標があります")
    if db.sql("select kind,geo from obs except select kind,geo from areas").fetchall():
        raise ValueError("市町村・県コードと配布範囲が一致しません")
    db.execute("create table sources(dataset varchar, source_url varchar, modified varchar, geo_year integer)")
    db.executemany("insert into sources values (?,?,?,?)", [
        (code, melodi.product(index[code])["accessURL"], index[code]["modified"],
         int(index[code]["spatialTemporal"][:4])) for code in config["datasets"]])
    db.execute("insert into sources values ('TCRED-TRAVAIL-EMPLOI-TCHOMA-SA',?,null,null)", [melodi.BDM])
    db.execute("""create view indicators as
        select distinct kind,yr,metric,title,name_fr,unit,dataset,source_url,modified,geo_year
        from obs join labels using(metric) join sources using(dataset)""")
    db.execute("""create view observations as
        select i.kind, a.geo, a.area_name, i.metric, i.yr, o.amount, o.mark, o.conf
        from indicators i join areas a using(kind)
        left join obs o using(kind,geo,metric,yr)""")
    for table in ("indicators", "observations"):
        db.execute(f"copy {table} to ? (format parquet)", [str(stage / (table + ".parquet"))])


def fetch(folder: Path, *, offline: bool):
    config = yaml.safe_load(TABLES.read_text())
    cache = folder / "melodi"
    index, paths, current = melodi.refresh(cache, offline=offline)
    counts = bulk.prepare(folder, index, paths)
    with TemporaryDirectory(dir=folder) as temp, duckdb.connect(config={"threads": 2}) as db:
        stage = Path(temp)
        db.execute("""create table raw(kind varchar, geo varchar, yr integer, metric varchar,
                       amount double, mark varchar, conf varchar, dataset varchar)""")
        for code in config["datasets"]:
            path = paths[code]
            if code.endswith("_IRIS") and index[code]["spatialTemporal"][:4] != "2025":
                raise ValueError(f"{code} の区画年と境界が一致しません")
            extract(db, stage, path, code, config["datasets"][code])
        load_bdm(db, cache, current, offline)
        export(db, stage, config, index)
        melodi.write_catalog(index, counts, bulk.TITLES, stage / "catalog.csv")
        (stage / "catalog.csv").replace(folder / "catalog.csv")
        for path in stage.glob("*.parquet"):
            path.replace(folder / path.name)
        if not offline:
            lock = stage / "manifest.json"
            lock.write_text(json.dumps(current, indent=2, sort_keys=True))
            lock.replace(cache / lock.name)
            (cache / "pending.json").unlink(missing_ok=True)

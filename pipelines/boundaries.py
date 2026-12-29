"""IGN と行政区画のファイルを取得し、旧区画の DBF からコードを取り出す。"""
import io
import shutil
from pathlib import Path

import libarchive
import shapefile

from pipelines.download import digest, download

IGN = "https://data.geopf.fr/telechargement/download/CONTOURS-IRIS/CONTOURS-IRIS_"
ADMIN = "https://unpkg.com/@etalab/decoupage-administratif@5.3.0/data/"
FILES = {
    "areas.parquet": (
        IGN + "3-0__GEOPARQUET_WGS84G_FRA_2025-01-01/contours_iris.parquet",
        "841ae7131154bd63e86f7dc36b1586bf518956601471803815e5ecd36b1e8af6",
    ),
    "areas.7z": (
        IGN + "2-1__SHP__FRA_2022-01-01/CONTOURS-IRIS_2-1__SHP__FRA_2022-01-01.7z",
        "0548e3d2642dcdf99e388727d4313220be1ed13fa93f0f8b79adcc919148173b",
    ),
    "communes.json": (ADMIN + "communes.json", "9e715d2b08ab864980efe9945c9780d0b03cb8800a7075ab74012fb9647be360"),
    "regions.json": (ADMIN + "regions.json", "98cb7c781d09577634b9e104dfbb92e39a0d10ae0e1c6c20978a49a474e1dba5"),
}


def fetch(folder: Path, *, offline: bool):
    folder.mkdir(exist_ok=True)
    if shutil.disk_usage(folder).free < 8 * 1024**3:
        raise OSError("空き容量が不足しています")
    for name, (url, checksum) in FILES.items():
        if offline or url.startswith(IGN):
            if digest(folder / name) != checksum:
                raise ValueError(name)
        else:
            download(url, folder / name, checksum)
    with libarchive.file_reader(str(folder / "areas.7z")) as archive, (folder / "old.csv").open("w") as out:
        print("CODE_IRIS", file=out)
        for entry in archive:
            if entry.pathname.lower().endswith(".dbf"):
                data = io.BytesIO(b"".join(entry.get_blocks()))
                for row in shapefile.Reader(dbf=data, encoding="latin1").iterRecords():
                    print(row["CODE_IRIS"], file=out)

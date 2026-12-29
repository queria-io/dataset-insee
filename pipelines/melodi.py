"""Insee の公開 API。目録からフランス語の一括配布を選び、改訂単位で保存する。"""
import json
import re
import shutil
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib import request, error
from http.client import IncompleteRead
from zipfile import ZipFile

from pipelines.download import Direct, digest

ROOT = "https://api.insee.fr/melodi/"
CATALOG = ROOT + "catalog/all"
BDM = "https://bdm.insee.fr/series/sdmx/data/TCRED-TRAVAIL-EMPLOI-TCHOMA-SA?startPeriod=2025"


class Client:
    """公式仕様の catalog/all、file、BDM SDMX を使用。画面の探索は行わない。"""

    def __init__(self):
        self.opener = request.build_opener(Direct)

    def fetch(self, url: str, path: Path, validate, size=None):
        if url not in (CATALOG, BDM) and not re.fullmatch(
            re.escape(ROOT) + r"file/[A-Z0-9_]+/[A-Z0-9_]+_CSV_FR", url
        ):
            raise ValueError(f"未対応の配布URL {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
        try:
            with temp.open("wb") as out:
                # 大きな ZIP は HTTP Range で分割する。単一応答の配布先にも対応。
                while True:
                    start = out.tell()
                    headers = {}
                    if size:
                        end = min(start + 7 * 1024**2, size) - 1
                        headers["Range"] = f"bytes={start}-{end}"
                    for attempt in range(3):
                        time.sleep(1.2 * (2 ** attempt))
                        try:
                            req = request.Request(url, headers=headers)
                            with self.opener.open(req, timeout=180) as response:
                                if response.status == 206 and size:
                                    if response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                                        raise ValueError("配布ファイルの範囲が一致しません")
                                elif response.status != 200 or start:
                                    raise ValueError("配布ファイルの応答が不正です")
                                shutil.copyfileobj(response, out)
                            break
                        except (ConnectionError, TimeoutError, IncompleteRead, error.URLError) as exc:
                            if attempt == 2 or (isinstance(exc, error.HTTPError) and exc.code < 500):
                                raise
                            out.seek(start)
                            out.truncate()
                    if response.status == 200:
                        break
                    if out.tell() != end + 1:
                        raise ValueError("配布ファイルが途中で切れています")
                    if out.tell() == size:
                        break
            result = validate(temp)
            temp.replace(path)
            return result
        finally:
            temp.unlink(missing_ok=True)


def catalog(path):
    rows = json.loads(path.read_bytes())
    index = {row["identifier"]: row for row in rows}
    if not rows or len(index) != len(rows):
        raise ValueError("Melodi の識別子が重複または空です")
    return index


def product(row):
    code = row["identifier"]
    items = [item for item in row.get("product", []) if item.get("format") == "CSV"
             and item.get("language") == "FR" and re.fullmatch(
                 re.escape(code) + r"(_[0-9]{4})?_CSV_FR", item["id"])]
    if len(items) != 1:
        raise ValueError(f"{code} のフランス語CSVを一意に特定できません")
    item = items[0]
    if item["accessURL"] != f"{ROOT}file/{code}/{item['id']}":
        raise ValueError(f"{code} の配布先が変わりました")
    return item


def members(archive):
    data, = [n for n in archive.namelist() if n.endswith("_data.csv")]
    meta = data.removesuffix("_data.csv") + "_metadata.csv"
    if meta not in archive.namelist():
        raise ValueError("対応する項目辞書がありません")
    return data, meta


def check_file(path, item):
    if path.stat().st_size != item["byteSize"]:
        raise ValueError(f"{item['id']} のファイルサイズが目録と一致しません")
    with ZipFile(path) as archive:
        members(archive)
        if archive.testzip():
            raise ValueError(f"{item['id']} の ZIP が破損しています")
    return digest(path)


def available(index):
    codes = []
    for code, row in index.items():
        if not row.get("product") and row["numObservations"] == 0:
            continue
        product(row)  # 新しい配布形式は見落とさずに停止する
        codes.append(code)
    return sorted(codes)


def refresh(folder, *, offline):
    client = Client()
    lock = folder / "manifest.json"
    prior = json.loads(lock.read_text()) if lock.exists() else {}
    if offline and not prior:
        raise FileNotFoundError("Melodi の保存済み原本がありません")
    index_file = folder / (prior["catalog"] + ".json") if offline else folder / "next.json"
    if offline:
        index = catalog(index_file)
        if prior.get("catalog") != digest(index_file):
            raise ValueError("保存した目録が変更されています")
    else:
        index = client.fetch(CATALOG, index_file, catalog)
    current = {"catalog": digest(index_file)}
    if not offline:
        index_file.replace(folder / (current["catalog"] + ".json"))
    codes = available(index)
    if not codes:
        raise ValueError("配布表がありません")
    # 中断した場合も検証済みの ZIP は再利用し、前回成功時の manifest は変更しない。
    checkpoint = folder / "pending.json"
    if not offline and checkpoint.exists():
        prior.update(json.loads(checkpoint.read_text()))
    paths = {}
    for position, code in enumerate(codes, 1):
        print(f"[{position}/{len(codes)}] {code}", flush=True)
        item = product(index[code])
        revision = [index[code]["modified"], item["modified"], item["accessURL"], item["byteSize"]]
        old = prior.get(code, {})
        path = folder / (old.get("sha256", "missing") + ".zip")
        if old.get("revision") == revision and path.exists() and digest(path) == old["sha256"]:
            current[code] = old
        elif offline:
            raise ValueError(f"保存した原本を検証できません {code}")
        else:
            temp = folder / "next.zip"
            sha = client.fetch(item["accessURL"], temp, lambda p: check_file(p, item), item["byteSize"])
            path = folder / (sha + ".zip")
            temp.replace(path)
            current[code] = {"revision": revision, "sha256": sha}
            progress = folder / "progress.json"
            progress.write_text(json.dumps(current))
            progress.replace(checkpoint)
        paths[code] = path
    return index, paths, current


def write_catalog(index, counts, titles, path):
    import csv
    with path.open("w", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["identifier", "title_fr", "first_period", "last_period", "modified",
                       "geographies", "observation_count", "csv_url", "selected", "row_count", "title_ja"])
        for key, row in sorted(index.items()):
            title = next(t["content"] for t in row["title"] if t["lang"] == "fr")
            urls = [p["accessURL"] for p in row.get("product", [])
                    if p.get("format") == "CSV" and p.get("language") == "FR"]
            rows.writerow([key, title, row["temporal"].get("startPeriod"),
                           row["temporal"].get("endPeriod"), row.get("modified"),
                           ",".join(g["id"] for g in row.get("spatialResolution", [])),
                           row["numObservations"], urls[0] if len(urls) == 1 else None, key in counts, counts.get(key), titles.get(key)])

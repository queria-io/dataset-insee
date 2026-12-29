"""配布元の取得条件を確認し、検査したファイルだけを保存する。"""
import hashlib
import shutil
import time
from pathlib import Path
from urllib import request, robotparser


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Direct(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url: str, path: Path, expected: str | None = None, *, validate=None):
    if expected and path.exists() and digest(path) == expected:
        return
    opener = request.build_opener(Direct)
    root = url.split("/", 3)[2]
    rules = robotparser.RobotFileParser()
    time.sleep(1.1)
    try:
        with opener.open(f"https://{root}/robots.txt", timeout=60) as response:
            rules.parse(response.read().decode().splitlines())
    except request.HTTPError as error:
        if error.code != 404:
            raise
        rules.parse([])
    if not rules.can_fetch("*", url):
        raise PermissionError(url)
    time.sleep(1.1)
    temp = path.with_suffix(".part")
    with opener.open(url, timeout=300) as response, temp.open("wb") as out:
        shutil.copyfileobj(response, out)
    if expected and digest(temp) != expected:
        raise ValueError(f"{url} の内容が変わりました")
    result = validate(temp) if validate else None
    temp.replace(path)
    return result

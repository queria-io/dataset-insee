"""フランスの地域を取得し、ローカルまたは FDL の作業用カタログに作る。"""
import argparse
import os
from pathlib import Path

from dbt.cli.main import dbtRunner

from pipelines import boundaries, statistics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("local", "idf", "offline", "fdl"))
    mode = parser.parse_args().mode
    if mode == "fdl" and not os.environ.get("FDL_WORKING"):
        parser.error("FDL_WORKING が必要です")
    boundaries.fetch(Path("data"), offline=mode in ("offline", "fdl"))
    # 公開時も統計表は公式目録から更新する。ローカルの package は検証済み原本のみ。
    offline = mode == "offline" or (mode == "fdl" and bool(os.environ.get("FDL_V2_STORE")))
    statistics.fetch(Path("data"), offline=offline)
    args = ["build"]
    if mode != "fdl":
        args += ["--profiles-dir", "ci"]
    if mode == "idf":
        args += ["--vars", '{"idf": true}']
    runner = dbtRunner()
    if not runner.invoke(args).success:
        raise SystemExit(1)
    if mode == "fdl" and not runner.invoke(["docs", "generate"]).success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

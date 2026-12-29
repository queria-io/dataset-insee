#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
archive="${1:?原本の tar を指定してください}"
checksum=6274b0ec97bb713834c328f7b3659e2f04322b23a27ce66985e489dedf062df1
if command -v sha256sum >/dev/null; then
    printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check
else
    printf '%s  %s\n' "$checksum" "$archive" | shasum -a 256 --check
fi
# 旧版の統計 JSON は展開しない。
tar -xf "$archive" data/areas.parquet data/areas.7z data/communes.json data/regions.json

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
archive="${1:?原本の tar を指定してください}"
checksum=6274b0ec97bb713834c328f7b3659e2f04322b23a27ce66985e489dedf062df1
printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check
tar -xf "$archive" data/

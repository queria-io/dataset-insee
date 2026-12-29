#!/usr/bin/env bash
set -euo pipefail
archive="${RUNNER_TEMP:?}/insee-inputs-23.tar"
curl -fsSL --proto '=https' \
    https://github.com/queria-io/dataset-insee/releases/download/inputs-2026-12-29/insee-inputs-23.tar \
    -o "$archive"
scripts/restore.sh "$archive"

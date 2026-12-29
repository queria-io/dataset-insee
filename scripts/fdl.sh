#!/usr/bin/env bash
# 共通ワークフローから FDL_V2 が渡されない場合も、検証済みのバージョンを使う。
set -euo pipefail
dir="$(mktemp -d "${RUNNER_TEMP:?}/insee-fdl.XXXXXX")"
curl -fsSL --proto '=https' -o "$dir/fdl.tar.gz" \
    https://github.com/queria-io/fdl/releases/download/cli-v2.0.0-alpha.8/fdl-x86_64-unknown-linux-gnu.tar.gz
echo "fd72e601743a460e693727ecf2524d2cfb6168d55d2a17cf36826fe3ee22d070  $dir/fdl.tar.gz" | sha256sum -c - >&2
tar -xzf "$dir/fdl.tar.gz" -C "$dir" fdl
echo "$dir/fdl"

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -d shared/macros ]]; then
    [[ ${1:-local} != offline ]] || { echo "shared/ に dataset-shared が必要です" >&2; exit 1; }
    git clone --depth=1 https://github.com/queria-io/dataset-shared.git shared
fi
export DBT_SEND_ANONYMOUS_USAGE_STATS=false
if [[ ${INSEE_PUBLISH:-} == 1 && $# == 0 ]]; then
    [[ ${GITHUB_ACTIONS:-} == true && ${GITHUB_REF:-} == refs/heads/main && ${GITHUB_REPOSITORY:-} == queria-io/dataset-insee ]] || exit 2
    if [[ ! -x ${FDL_V2:-} ]]; then
        echo "共通ワークフローで FDL v2 の取得に失敗しました" >&2
        exit 2
    fi
    set -- publish
fi
case "${1:-local}" in
    offline) uv run --offline --locked python main.py offline ;;
    local|idf)
        if [[ ! -f data/areas.parquet || ! -f data/areas.7z ]]; then
            RUNNER_TEMP=${RUNNER_TEMP:-"${TMPDIR:-/tmp}"} scripts/inputs.sh
        fi
        uv run --locked python main.py "${1:-local}" ;;
    package) : "${FDL_V2_STORE:?ローカルの保存先を指定してください}"; exec shared/scripts/build-fdl.sh python main.py fdl ;;
    publish) exec shared/scripts/build-fdl.sh python main.py fdl ;;
    *) echo 'Usage: scripts/build.sh [local|idf|offline]' >&2; exit 2 ;;
esac

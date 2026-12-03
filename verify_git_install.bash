#!/usr/bin/env bash
# Public Git installation smoke test; run after publishing to both mirrors.
set -euo pipefail
export GIT_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never
export PIP_NO_INPUT=1 PIP_DISABLE_PIP_VERSION_CHECK=1
unset PYTHONPATH PYTHONHOME GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0=''
export GIT_CONFIG_KEY_1=core.askPass GIT_CONFIG_VALUE_1=/bin/false
export GIT_ASKPASS=/bin/false
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PYTHON="${PYTHON:-python3}"
PYTHON=$(command -v "$PYTHON")
MODE="${1:-all}"
HOST="${2:-both}"
case "$MODE" in main|release|all) ;; *) echo 'Usage: bash verify_git_install.bash [main|release|all] [github|gitlab|both]' >&2; exit 2;; esac
case "$HOST" in github|gitlab|both) ;; *) echo 'Invalid host selector' >&2; exit 2;; esac
(( $# <= 2 )) || exit 2
"$PYTHON" -c 'import sys; assert sys.version_info >= (3,13), "Python 3.13+ required"; print(sys.version)'
read -r DIST VERSION < <("$PYTHON" -c 'import sys,tomllib; p=tomllib.load(open(sys.argv[1],"rb"))["project"]; print(p["name"],p["version"])' "$ROOT/pyproject.toml")
REPO="${DIST#dgm-}"
case "$REPO" in pushover|source-monitor) ;; *) echo "Unsupported distribution: $DIST" >&2; exit 2;; esac
WORK=$(mktemp -d)
trap 'rm -rf -- "$WORK"' EXIT
cd "$WORK"
# Isolate credentials, application state and user configuration.
export HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_STATE_HOME="$WORK/state" XDG_CACHE_HOME="$WORK/cache"
mkdir -p "$HOME"
unset PUSHOVER_CONFIG_FILE
run() {
    printf '\n\033[7m'; printf '%q ' "$@"; printf '\033[0m\n'
    "$@"
}
verify() {
    local host=$1 mode=$2 url env py
    if [[ $host == github ]]; then
        url="https://github.com/davidgmccall/$REPO.git"
    else
        url="https://gitlab.com/davidgmccall-group/$REPO.git"
    fi
    if [[ $mode == release ]]; then url="$url@v$VERSION"; fi
    env="$WORK/$host-$mode"
    run "$PYTHON" -m venv "$env"
    py="$env/bin/python"
    run "$py" -m pip --isolated install --no-cache-dir "git+$url"
    run "$py" -m pip show "$DIST"
    run "$py" -m pip check
    run "$py" -I - "$REPO" "$DIST" "$VERSION" <<'PY'
import importlib
import importlib.metadata as md
import pathlib
import sys
repo, dist, version = sys.argv[1:]
module = importlib.import_module(repo.replace("-", "_"))
location = pathlib.Path(module.__file__).resolve()
assert location.is_relative_to(pathlib.Path(sys.prefix).resolve()), location
metadata = md.distribution(dist)
assert not metadata.requires, metadata.requires
assert metadata.version == version, (metadata.version, version)
assert callable(module.SourceMonitor if repo == "source-monitor" else module.pushMessage)
print(f"{dist} {metadata.version}: {location}")
PY
    if [[ $REPO == pushover ]]; then
        run "$py" -I -m pushover --help
        run "$env/bin/pushover" --help
    fi
}
export WORK PYTHON REPO DIST VERSION
export -f run verify
modes=("$MODE"); hosts=("$HOST")
[[ $MODE != all ]] || modes=(main release)
[[ $HOST != both ]] || hosts=(github gitlab)
passed=0; failed=0; results=()
for mode in "${modes[@]}"; do
    for host in "${hosts[@]}"; do
        printf '\n===== %s / %s / %s =====\n' "$REPO" "$host" "$mode"
        if bash -euo pipefail -c 'verify "$@"' _ "$host" "$mode"; then
            results+=("PASS: $REPO / $host / $mode"); passed=$((passed+1))
        else
            status=$?
            results+=("FAIL: $REPO / $host / $mode (exit $status)"); failed=$((failed+1))
        fi
    done
done
printf '\n===== Summary =====\n%s\n' "${results[@]}"
printf '\nPassed: %s; Failed: %s\n' "$passed" "$failed"
(( failed == 0 ))

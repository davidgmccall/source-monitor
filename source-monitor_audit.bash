#!/usr/bin/env bash
# Audit current Git-visible source, history, toolchain and existing distributions.
set -euo pipefail
umask 077
export GIT_PAGER=cat PAGER=cat
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PYTHON=${PYTHON:-python3}
AUDIT=${AUDIT:-$HOME/.cache/picture-frame-audit/bin}
GITLEAKS=${GITLEAKS:-$HOME/.local/bin/gitleaks}
BUILD_PYTHON=${BUILD_PYTHON:-$HOME/.cache/pushover-build/bin/python}
[[ $# == 1 ]] || { echo 'Usage: source-monitor_audit.bash ARTIFACT_DIRECTORY' >&2; exit 2; }
artifacts=$(realpath -e -- "$1")
for tool in "$AUDIT/bandit" "$AUDIT/pip-audit" "$GITLEAKS" "$BUILD_PYTHON"; do
    [[ -x "$tool" ]] || { printf 'Missing executable: %s\n' "$tool" >&2; exit 2; }
done
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
: > "$work/empty.ignore"
run() { printf '\n\033[7m %s \033[0m\n' "$*"; "$@"; }
scan() ( cd "$work"; run "$GITLEAKS" dir --redact=100 --no-banner --gitleaks-ignore-path "$work/empty.ignore" "$1"; )

printf '\n\033[7m Snapshot Git-visible files without staging \033[0m\n'
git ls-files -z --cached --others --exclude-standard > "$work/paths"
"$PYTHON" -I - "$work" <<'PY'
import os
from pathlib import Path
import shutil
import stat
import sys
root = Path.cwd().resolve()
work = Path(sys.argv[1])
paths = sorted(set((work / 'paths').read_bytes().split(b'\0')) - {b''})
for raw in paths:
    name = Path(os.fsdecode(raw))
    source = root / name
    if name.is_absolute() or '..' in name.parts or source.resolve() != source or not stat.S_ISREG(source.lstat().st_mode):
        raise SystemExit(f'Unsafe or missing Git-visible path: {name}')
    if (any(part in {'dist', 'build', '__pycache__', 'htmlcov', '.venv', 'venv'} or part.endswith('.egg-info') for part in name.parts)
            or (name.name != '.coveragerc' and name.name.startswith(('.coverage', '.env'))) or name.suffix in {'.whl', '.pyc', '.pem', '.key', '.log'}):
        raise SystemExit(f'Unexpected generated or private path: {name}')
    target = work / 'source' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
if not paths:
    raise SystemExit('Empty snapshot')
print(f'Git-visible files copied: {len(paths)}')
PY
run git diff --check
run git diff --cached --check
run "$AUDIT/bandit" -r "$work/source/source_monitor" "$work/source/tools" "$work/source/benchmarks"
scan "$work/source"
run "$GITLEAKS" git --redact=100 --no-banner --gitleaks-ignore-path "$work/empty.ignore" --log-opts='--all' .
run "$BUILD_PYTHON" -I -m pip check
purelib=$("$BUILD_PYTHON" -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
export PIPAPI_PYTHON_LOCATION
PIPAPI_PYTHON_LOCATION=$("$BUILD_PYTHON" -I -c 'import sys; print(sys.executable)')
run "$AUDIT/pip-audit" --path "$purelib"
# Audit the actual coverage version, rather than every unrelated application dependency.
coverage_version=$("$PYTHON" -I -c 'from importlib.metadata import version; print(version("coverage"))')
# Resolving a single pinned development requirement uses the vulnerability service.
printf 'coverage==%s\n' "$coverage_version" > "$work/coverage-requirement.txt"
unset PIPAPI_PYTHON_LOCATION
run "$AUDIT/pip-audit" --no-deps --disable-pip -r "$work/coverage-requirement.txt"
run "$PYTHON" -I tools/verify_distributions.py "$artifacts" "$work/distributions"
scan "$work/distributions"
run "$PYTHON" -m benchmarks.benchmark_monitor
run git status --short --untracked-files=all
printf '\nPASS: Source, history, dependency, distribution and benchmark checks completed.\n'

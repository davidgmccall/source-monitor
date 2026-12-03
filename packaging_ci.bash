#!/usr/bin/env bash
# Build from a clean allowlisted tree; test the installed wheel outside it.
set -euo pipefail
umask 077
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
python="$(command -v python3)"
# Derive a stable timestamp before entering the isolated build environment.
SOURCE_DATE_EPOCH="$(git -C "$root" log -1 --format=%ct)"
[[ "$SOURCE_DATE_EPOCH" =~ ^[0-9]+$ ]] || { echo "Missing commit timestamp" >&2; exit 1; }
export SOURCE_DATE_EPOCH TZ=UTC LC_ALL=C
printf 'SOURCE_DATE_EPOCH=%s\n' "$SOURCE_DATE_EPOCH"
run() { printf '\n\033[7m %s \033[0m\n' "$*"; "$@"; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || fail 'Linux x86_64 runner required'
for tool in curl tar sha256sum; do command -v "$tool" >/dev/null || fail "Missing tool: $tool"; done
"$python" -I -c 'import sys; sys.exit(0 if sys.version_info[:2] in ((3, 13), (3, 14)) else "Python 3.13 or 3.14 required")'
work="$(mktemp -d "${TMPDIR:-/tmp}/source-monitor-packaging-ci.XXXXXXXX")"
output=''
published=0
cleanup() {
    if [[ "$published" == 0 && -n "$output" ]]; then rm -rf -- "$output"; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
export HOME="$work/home" XDG_CONFIG_HOME="$work/home/config" XDG_CACHE_HOME="$work/home/cache" XDG_STATE_HOME="$work/home/state"
while IFS= read -r var; do unset "$var"; done < <(compgen -e | grep -E '^(PIP_|PUSHOVER_)' || true)
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
mkdir -p "$HOME/.local/bin" "$work/source/source_monitor" "$work/source/tools" "$work/tests" "$work/wheelhouse" "$work/artifacts"
: > "$work/empty.ignore"
# Same pinned scanner and official Linux x64 archive digest as Pushover CI.
gitleaks_version=8.30.1
gitleaks_sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
archive="$work/gitleaks.tar.gz"
run curl --fail --silent --show-error --location --retry 3 --connect-timeout 30 --max-time 180 \
    --output "$archive" "https://github.com/gitleaks/gitleaks/releases/download/v${gitleaks_version}/gitleaks_${gitleaks_version}_linux_x64.tar.gz"
printf '%s  %s\n' "$gitleaks_sha" "$archive" | sha256sum -c -
run tar -xzf "$archive" -C "$HOME/.local/bin" gitleaks
scanner="$HOME/.local/bin/gitleaks"
[[ -f "$scanner" && ! -L "$scanner" && -x "$scanner" ]] || fail 'Invalid scanner executable'
[[ "$("$scanner" version)" == "$gitleaks_version" ]] || fail 'Unexpected scanner version'
scan() ( cd "$work"; run "$scanner" dir --redact=100 --no-banner --gitleaks-ignore-path "$work/empty.ignore" "$1"; )
# The versions audited in Phase 16j.3e. Download once, then build offline.
pins=('pip==26.3' 'setuptools==84.2.1' 'build==1.6.1' 'packaging==26.4' 'pyproject_hooks==1.3.3')
run "$python" -I -m venv "$work/build-env"
build_python="$work/build-env/bin/python"
run "$build_python" -I -m pip download --index-url https://pypi.org/simple \
    --only-binary=:all: --no-deps --dest "$work/wheelhouse" "${pins[@]}"
run "$build_python" -I -m pip install --no-index --no-deps --find-links "$work/wheelhouse" --upgrade "${pins[@]}"
run "$build_python" -I -m pip check
run "$build_python" -I -c 'from importlib.metadata import version; import sys; sys.exit(0 if all(version(p.split("==")[0]) == p.split("==")[1] for p in sys.argv[1:]) else "Unexpected build toolchain")' "${pins[@]}"
# Explicitly copy only packaged inputs, verifier, and the two test modules.
copy_input() {
    [[ -f "$root/$1" && ! -L "$root/$1" ]] || fail "Missing or unsafe input: $1"
    cp -- "$root/$1" "$2"
}
for file in LICENSE README.md MANIFEST.in pyproject.toml source_monitor/__init__.py source_monitor/monitor.py tools/verify_distributions.py; do
    copy_input "$file" "$work/source/$file"
done
for file in test_source_monitor.py test_source_monitor_regression.py; do
    copy_input "tests/$file" "$work/tests/$file"
done
scan "$work/source"
# build defaults to building the wheel from the newly generated sdist.
(cd "$work/source"; run "$build_python" -I -m build --no-isolation --outdir "$work/artifacts")
version=$("$build_python" -I -c 'import sys,tomllib; print(tomllib.load(open(sys.argv[1],"rb"))["project"]["version"])' "$work/source/pyproject.toml")
base="dgm_source_monitor-$version"
wheel="$base-py3-none-any.whl"
sdist="$base.tar.gz"
run "$build_python" -I "$root/normalize_sdist.py" "$work/artifacts/$sdist"
(cd "$work/artifacts"; sha256sum "$sdist" "$wheel" > SHA256SUMS; run sha256sum -c SHA256SUMS)
run "$build_python" -I "$work/source/tools/verify_distributions.py" "$work/artifacts" "$work/verified"
scan "$work/verified"
# Test actual installed code without a checkout on sys.path or network access.
run "$python" -I -m venv "$work/install-env"
installed="$work/install-env/bin/python"
run "$installed" -I -m pip install --no-index --no-deps "$work/artifacts/$wheel"
(cd "$work"; run "$installed" -I - "$version" <<'PY'
from importlib.metadata import requires, version
from pathlib import Path
import sys
import source_monitor
if version('dgm-source-monitor') != sys.argv[1] or requires('dgm-source-monitor'):
    raise SystemExit('Unexpected installed package metadata')
if not Path(source_monitor.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
    raise SystemExit('Imported package is outside the installation environment')
print('PASS: Installed version, dependency metadata and import location')
PY
run "$installed" -I -m unittest discover -s "$work/tests" -v
run "$installed" -I -m pip check
run "$installed" -I -m pip uninstall -y dgm-source-monitor
run "$installed" -I -c 'from importlib.util import find_spec; import sys; sys.exit(0 if find_spec("source_monitor") is None else "Package remains importable")')
# Publish only the exact verified artifacts; failed runs leave no output.
[[ ! -L "$root/dist" ]] || fail 'Refusing symlinked dist directory'
mkdir -p "$root/dist"
output="$(mktemp -d "$root/dist/ci-packaging-XXXXXXXX")"
for file in "$sdist" "$wheel" SHA256SUMS; do cp -- "$work/artifacts/$file" "$output/$file"; done
(cd "$output"; run sha256sum -c SHA256SUMS)
published=1
printf '\nPASS: packaging CI build, distribution scans and installed-package tests\n'
printf 'Verified artifacts: %s\n' "$output"

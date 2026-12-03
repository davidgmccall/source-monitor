#!/usr/bin/env bash
# With no arguments, perform two audited builds; with two, compare existing sets.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
run() { printf '\n\033[7m %s \033[0m\n' "$*" >&2; "$@"; }
if [[ $# == 0 ]]; then
    work="$(mktemp -d)"
    trap 'rm -rf -- "$work"' EXIT
    builds=()
    for n in 1 2; do
        run bash "$root/packaging_ci.bash" | tee "$work/build-$n.log"
        mapfile -t paths < <(sed -n 's/^Verified artifacts: //p' "$work/build-$n.log")
        [[ ${#paths[@]} == 1 && -d "${paths[0]}" ]] || exit 1
        builds+=("${paths[0]}")
    done
    set -- "${builds[@]}"
elif [[ $# != 2 ]]; then
    echo "Usage: $0 [FIRST_ARTIFACT_DIRECTORY SECOND_ARTIFACT_DIRECTORY]" >&2
    exit 2
fi
run python3 -I - "$root/pyproject.toml" "$1" "$2" <<'PY'
import hashlib
from pathlib import Path
import sys
import tomllib

project = tomllib.loads(Path(sys.argv[1]).read_text())["project"]
base = project["name"].replace("-", "_") + "-" + project["version"]
names = {base + ".tar.gz", base + "-py3-none-any.whl"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def verified(directory):
    root = Path(directory)
    require(root.is_dir(), f"Missing directory: {root}")
    # Support direct artifacts or CI downloads preserving the build directory.
    candidates = [p.parent for p in root.rglob("SHA256SUMS")]
    require(len(candidates) == 1, f"Expected exactly one manifest: {root}")
    folder = candidates[0]
    require({p.name for p in folder.iterdir()} == names | {"SHA256SUMS"},
            f"Unexpected artifact set: {folder}")
    require(all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),
            f"Unsafe artifact set: {folder}")
    manifest = {}
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        require(name not in manifest, f"Duplicate checksum: {name}")
        manifest[name] = digest
    require(set(manifest) == names, "Unexpected checksum manifest")
    result = {}
    for name in sorted(names):
        data = (folder / name).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(digest == manifest[name], f"Invalid checksum: {folder / name}")
        print(f"PASS: {digest}  {folder / name}")
        result[name] = data
    return result


first, second = map(verified, sys.argv[2:])
for name in sorted(names):
    require(first[name] == second[name], f"FAIL: distribution differs: {name}")
    print(f"PASS: byte-for-byte identical: {name}")
print("PASS: reproducibility verified")
PY

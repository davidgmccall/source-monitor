"""Validate exact distribution members and copy verified bytes for secret scans."""
from email.parser import BytesParser
from email.policy import default
import hashlib
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import tomllib
import zipfile


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def verify(artifacts, output):
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    version = project["version"]
    base = f"dgm_source_monitor-{version}"
    sdist = artifacts / (base + ".tar.gz")
    wheel = artifacts / (base + "-py3-none-any.whl")
    expected_inputs = {"LICENSE", "README.md", "MANIFEST.in", "pyproject.toml",
                       "source_monitor/__init__.py", "source_monitor/monitor.py"}
    checksums = {}
    for line in (artifacts / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        require(name not in checksums, "Duplicate checksum entry")
        checksums[name] = digest
    require(set(checksums) == {sdist.name, wheel.name}, "Unexpected checksum entries")
    for path in (sdist, wheel):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == checksums[path.name],
                f"Checksum mismatch: {path.name}")
        print(f"PASS: SHA-256 {path.name}")
    sdist_files = {}
    with tarfile.open(sdist, "r:gz") as archive:
        seen = set()
        for member in archive:
            parts = PurePosixPath(member.name).parts
            require(parts and parts[0] == base and ".." not in parts,
                    "Unsafe source archive path")
            name = "/".join(parts[1:])
            require(name not in seen, "Duplicate source archive member")
            seen.add(name)
            if member.isdir():
                require(name in {"", "source_monitor", "dgm_source_monitor.egg-info"},
                        f"Unexpected source directory: {name}")
                continue
            require(member.isfile(), "Nonregular source archive member")
            require(name in expected_inputs | {"PKG-INFO", "setup.cfg",
                    "dgm_source_monitor.egg-info/SOURCES.txt"}, f"Unexpected source member: {name}")
            sdist_files[name] = archive.extractfile(member).read()
    require(set(sdist_files) == expected_inputs | {"PKG-INFO", "setup.cfg",
            "dgm_source_monitor.egg-info/SOURCES.txt"}, "Missing source archive member")
    for name in expected_inputs:
        require(sdist_files[name] == (root / name).read_bytes(), f"Source mismatch: {name}")
    prefix = base + ".dist-info/"
    wheel_files = {}
    with zipfile.ZipFile(wheel) as archive:
        for member in archive.infolist():
            name = member.filename
            require(not member.is_dir() and name not in wheel_files and
                    not stat.S_ISLNK(member.external_attr >> 16), "Invalid wheel member")
            require(name in {"source_monitor/__init__.py", "source_monitor/monitor.py"} or
                    name in {prefix + item for item in ("licenses/LICENSE", "METADATA", "WHEEL",
                                                        "top_level.txt", "RECORD")},
                    f"Unexpected wheel member: {name}")
            wheel_files[name] = archive.read(member)
    require(set(wheel_files) == {"source_monitor/__init__.py", "source_monitor/monitor.py"} |
            {prefix + item for item in ("licenses/LICENSE", "METADATA", "WHEEL", "top_level.txt", "RECORD")},
            "Missing wheel member")
    for name in ("source_monitor/__init__.py", "source_monitor/monitor.py"):
        require(wheel_files[name] == sdist_files[name], f"Wheel source mismatch: {name}")
    require(wheel_files[prefix + "licenses/LICENSE"] == sdist_files["LICENSE"], "Wheel license mismatch")
    for data in (sdist_files["PKG-INFO"], wheel_files[prefix + "METADATA"]):
        metadata = BytesParser(policy=default).parsebytes(data)
        require(metadata["Name"] == project["name"] and metadata["Version"] == version and
                metadata["Requires-Python"] == project["requires-python"] and
                not metadata.get_all("Requires-Dist"), "Unexpected package metadata")
    for folder, files in (("sdist", sdist_files), ("wheel", wheel_files)):
        for name, data in files.items():
            destination = output / folder / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    print("PASS: Exact distribution allowlists, source bytes and dependency metadata")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: verify_distributions.py ARTIFACTS NEW_OUTPUT_DIRECTORY")
    output = Path(sys.argv[2])
    output.mkdir(mode=0o700)
    verify(Path(sys.argv[1]), output)

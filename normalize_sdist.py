#!/usr/bin/env python3
"""Canonicalize an audited build's source distribution before verification."""
import argparse
import gzip
import io
import os
from pathlib import Path, PurePosixPath
import tarfile
import tempfile


def normalize(path, epoch):
    seen = set()
    members = []
    with tarfile.open(path, "r:gz") as source:
        for member in source:
            name = member.name
            parts = PurePosixPath(name).parts
            if (not parts or name.startswith("/") or ".." in parts
                    or name != "/".join(parts) or name in seen
                    or not (member.isfile() or member.isdir())
                    or member.issparse()):
                raise ValueError(f"Unexpected archive member: {name}")
            seen.add(name)
            data = source.extractfile(member).read() if member.isfile() else b""
            members.append((name, member.isdir(), data))
    if not members or len({name.split("/")[0] for name, _, _ in members}) != 1:
        raise ValueError("Expected a single source distribution root")
    output = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=output,
                       mtime=epoch, compresslevel=9) as compressed:
        with tarfile.open(fileobj=compressed, mode="w",
                          format=tarfile.USTAR_FORMAT) as archive:
            for name, directory, data in sorted(members):
                info = tarfile.TarInfo(name)
                info.type = tarfile.DIRTYPE if directory else tarfile.REGTYPE
                info.mode = 0o755 if directory else 0o644
                info.mtime = epoch
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.size = len(data)
                archive.addfile(info, None if directory else io.BytesIO(data))
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    epoch = int(os.environ["SOURCE_DATE_EPOCH"])
    if not 315532800 <= epoch <= 0xffffffff:
        parser.error("epoch outside supported ZIP/gzip timestamp range")
    path = args.archive
    if not path.is_file() or path.is_symlink():
        parser.error("expected a regular archive")
    data = normalize(path, epoch)
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        target = Path(work) / path.name
        target.write_bytes(data)
        if normalize(target, epoch) != data:
            raise ValueError("Normalization is not idempotent")
        target.replace(path)
    print(f"PASS: normalized source distribution: {path.name}")


if __name__ == "__main__":
    main()

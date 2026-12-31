"""Wrap previously converted FastGPU blocks in a read-only renderer FPK."""
import argparse
from pathlib import Path
import os
import shutil
import struct


def pack(bts, units):
    paths = [(path.name.lower(), path) for path in sorted(bts.glob("C2CMap*.bin"))]
    paths += [("units/" + path.name.lower(), path) for path in sorted(units.glob("*.unt"))]
    for name in ("effects.ufx", "selection.rng"):
        if (units / name).is_file():
            paths.append(("units/" + name, units / name))
    if not paths or len(paths) > 200000:
        raise ValueError("No FastGPU blocks or too many entries")
    entries = []
    offset = 13
    for name, path in paths:
        name = bytes(c+1 for c in name.encode("ascii"))
        field = struct.pack("<I", len(name)) + name + bytes(-len(name) % 4)
        entries.append((field, path, path.stat().st_size))
        offset += len(field) + 16
    target = bts / "d3d9.fpk"
    tmp = target.with_suffix(".fpk.tmp")
    try:
        with tmp.open("wb") as out:
            out.write(struct.pack("<9sI", b"\4\0\0\0FPK_\1", len(entries)))
            for field, _, size in entries:
                if not size or offset + size > 0xffffffff:
                    raise ValueError("Empty block or FPK larger than 4 GiB")
                out.write(field + struct.pack("<4I", 0, 0, size, offset))
                offset += size
            for _, path, size in entries:
                start = out.tell()
                with path.open("rb") as source:
                    shutil.copyfileobj(source, out, 1024*1024)
                if out.tell() - start != size:
                    raise ValueError(f"Block changed while packing {path}")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    print(target, len(entries), "entries", offset, "bytes")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--bts", type=Path, required=True)
    args.add_argument("--cache", type=Path)
    options = args.parse_args()
    pack(options.bts, options.cache or options.bts / "d3d9.unitcache")

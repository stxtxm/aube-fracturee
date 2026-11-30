#!/usr/bin/env python3
"""Utilitaires PCK Godot 4 (format v2) pour mises à jour différentielles.

Usage:
  pck_patch.py diff --old old.pck --new new.pck --out patch.pck
  pck_patch.py list --pck file.pck

Produit un PCK delta contenant uniquement les fichiers ajoutés/modifiés.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys
from dataclasses import dataclass


MAGIC = b"GDPC"
FORMAT_VERSION = 2
HEADER_RESERVED = 16


@dataclass
class PckFile:
    path: str
    offset: int
    size: int
    md5: bytes
    flags: int
    data: bytes | None = None


def read_pck(path: str, with_data: bool = True) -> tuple[dict, list[PckFile]]:
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != MAGIC:
            raise ValueError(f"Magic PCK invalide: {magic!r}")
        fmt_ver, ver_major, ver_minor, ver_patch = struct.unpack("<IIII", f.read(16))
        reserved = [struct.unpack("<I", f.read(4))[0] for _ in range(HEADER_RESERVED)]
        file_count = struct.unpack("<I", f.read(4))[0]
        files: list[PckFile] = []
        for _ in range(file_count):
            path_len = struct.unpack("<I", f.read(4))[0]
            raw_path = f.read(path_len)
            fpath = raw_path.decode("utf-8").replace("\x00", "")
            offset, size = struct.unpack("<QQ", f.read(16))
            md5 = f.read(16)
            flags = struct.unpack("<I", f.read(4))[0] if fmt_ver >= 2 else 0
            files.append(PckFile(fpath, offset, size, md5, flags))
        if with_data:
            for pf in files:
                f.seek(pf.offset)
                pf.data = f.read(pf.size)
    header = {
        "fmt_ver": fmt_ver,
        "version": [ver_major, ver_minor, ver_patch],
        "reserved": reserved,
    }
    return header, files


def write_pck(path: str, header: dict, files: list[PckFile]) -> None:
    fmt_ver = int(header.get("fmt_ver", FORMAT_VERSION))
    ver = header.get("version", [1, 0, 0])
    reserved = header.get("reserved", [0] * HEADER_RESERVED)
    if len(reserved) < HEADER_RESERVED:
        reserved = list(reserved) + [0] * (HEADER_RESERVED - len(reserved))
    reserved = list(reserved[:HEADER_RESERVED])

    # Normalize files: ensure data present
    norm: list[PckFile] = []
    for pf in files:
        data = pf.data if pf.data is not None else b""
        md5 = hashlib.md5(data).digest()
        norm.append(PckFile(pf.path, 0, len(data), md5, pf.flags, data))

    # Build file table
    table = bytearray()
    table += struct.pack("<IIII", fmt_ver, int(ver[0]), int(ver[1]), int(ver[2]))
    for r in reserved:
        table += struct.pack("<I", int(r) & 0xFFFFFFFF)
    table += struct.pack("<I", len(norm))
    # We need to compute offsets. Header = magic(4) + table + file entries.
    # File entries have variable path_len. Offset points to file data start.
    entries = []
    for pf in norm:
        path_bytes = pf.path.encode("utf-8") + b"\x00"
        entries.append(path_bytes)
    # Compute base: 4 (magic) + len(table) + sum(entry sizes)
    base = 4 + len(table)
    for i, pf in enumerate(norm):
        entry_size = 4 + len(entries[i]) + 8 + 8 + 16 + (4 if fmt_ver >= 2 else 0)
        base += entry_size
    # Align data to 16 bytes for cleanliness
    pad = (-base) % 16
    data_offset = base + pad

    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(table)
        cur = data_offset
        for i, pf in enumerate(norm):
            path_bytes = entries[i]
            f.write(struct.pack("<I", len(path_bytes)))
            f.write(path_bytes)
            f.write(struct.pack("<QQ", cur, pf.size))
            f.write(pf.md5)
            if fmt_ver >= 2:
                f.write(struct.pack("<I", pf.flags & 0xFFFFFFFF))
            cur += pf.size
        if pad:
            f.write(b"\x00" * pad)
        for pf in norm:
            f.write(pf.data or b"")


def diff_pcks(old_path: str, new_path: str, out_path: str) -> dict:
    old_header, old_files = read_pck(old_path, with_data=True)
    new_header, new_files = read_pck(new_path, with_data=True)
    old_map = {pf.path: pf for pf in old_files}
    changed: list[PckFile] = []
    for pf in new_files:
        prev = old_map.get(pf.path)
        if prev is None or prev.md5 != pf.md5 or prev.size != pf.size:
            changed.append(pf)
    write_pck(out_path, new_header, changed)
    old_size = os.path.getsize(old_path)
    new_size = os.path.getsize(new_path)
    patch_size = os.path.getsize(out_path)
    return {
        "old_files": len(old_files),
        "new_files": len(new_files),
        "changed_files": len(changed),
        "old_size": old_size,
        "new_size": new_size,
        "patch_size": patch_size,
    }


def cmd_diff(args: argparse.Namespace) -> int:
    stats = diff_pcks(args.old, args.new, args.out)
    print(
        f"delta: {stats['changed_files']}/{stats['new_files']} fichiers, "
        f"{stats['patch_size']} o / {stats['new_size']} o"
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    header, files = read_pck(args.pck, with_data=False)
    print(f"fmt={header['fmt_ver']} version={'.'.join(map(str, header['version']))} files={len(files)}")
    for pf in files:
        print(f"{pf.size:10d}  {pf.md5.hex()}  {pf.path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff")
    d.add_argument("--old", required=True)
    d.add_argument("--new", required=True)
    d.add_argument("--out", required=True)
    d.set_defaults(fn=cmd_diff)
    l = sub.add_parser("list")
    l.add_argument("--pck", required=True)
    l.set_defaults(fn=cmd_list)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())

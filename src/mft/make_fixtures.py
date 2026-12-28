#!/usr/bin/env python3
"""Synthetic NTFS MFT record fixtures for FaislaDisk Sprint 0.

Builds byte-exact synthetic FILE records (1024 bytes, 512-byte sectors,
valid fixup/USA) covering the cases the parser must handle. These are
*constructed* records, not dumps from a real volume — they validate parser
logic against the documented layout, not against Microsoft's writer.
Real-volume validation still needs an admin $MFT dump from Windows
(see README.md).

Usage:
    python3 make_fixtures.py [output_dir]   # writes .bin files + manifest.json
    from make_fixtures import build_all     # dict name -> bytes, for tests
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

RECORD_SIZE = 1024
SECTOR_SIZE = 512
USA_OFFSET = 48  # right after the 48-byte header

# Attribute types (mirrored from mft_parser to keep fixtures self-contained)
AT_STANDARD_INFORMATION = 0x10
AT_ATTRIBUTE_LIST = 0x20
AT_FILE_NAME = 0x30
AT_DATA = 0x80
AT_INDEX_ROOT = 0x90
AT_INDEX_ALLOCATION = 0xA0
AT_REPARSE_POINT = 0xC0
AT_END = 0xFFFFFFFF

NS_WIN32 = 1
NS_DOS = 2

FILE_ATTR_ARCHIVE = 0x20
FILE_ATTR_DIRECTORY = 0x10000000
FILE_ATTR_REPARSE_POINT = 0x400

# A plausible FILETIME (2026-01-01-ish); exact value is arbitrary for fixtures.
FILETIME = 134_000_000_000_000_000


def _align8(n: int) -> int:
    return (n + 7) & ~7


def _attr_name(name: str, header_size: int) -> tuple[bytes, int, int]:
    """Return (name bytes, name_len_chars, name_offset) for an attribute."""
    if not name:
        return b"", 0, 0
    return name.encode("utf-16-le"), len(name), header_size


def resident_attr(attr_type: int, value: bytes, name: str = "",
                  flags: int = 0, instance: int = 0) -> bytes:
    name_bytes, name_len, name_offset = _attr_name(name, 24)
    value_offset = 24 + len(name_bytes)
    total = _align8(value_offset + len(value))
    buf = bytearray(total)
    struct.pack_into("<IIBBHHH", buf, 0, attr_type, total, 0,
                     name_len, name_offset, flags, instance)
    struct.pack_into("<IHBB", buf, 16, len(value), value_offset, 0, 0)
    buf[name_offset:name_offset + len(name_bytes)] = name_bytes
    buf[value_offset:value_offset + len(value)] = value
    return bytes(buf)


def encode_runlist(runs: list) -> bytes:
    """Encode [(lcn|None, length_clusters)] as an NTFS runlist."""
    out = bytearray()
    current_lcn = 0
    for lcn, length in runs:
        len_bytes = length.to_bytes((length.bit_length() + 7) // 8 or 1, "little")
        if lcn is None:
            out.append(len(len_bytes))  # offset size 0 = sparse hole
            out += len_bytes
        else:
            delta = lcn - current_lcn
            current_lcn = lcn
            for size in range(1, 9):
                try:
                    delta_bytes = delta.to_bytes(size, "little", signed=True)
                    break
                except OverflowError:
                    continue
            out.append((len(delta_bytes) << 4) | len(len_bytes))
            out += len_bytes
            out += delta_bytes
    out.append(0)
    return bytes(out)


def nonresident_attr(attr_type: int, allocated: int, real: int,
                     runs: list, name: str = "", flags: int = 0,
                     lowest_vcn: int = 0, instance: int = 0) -> bytes:
    name_bytes, name_len, name_offset = _attr_name(name, 64)
    runlist = encode_runlist(runs)
    runlist_offset = 64 + len(name_bytes)
    total = _align8(runlist_offset + len(runlist))
    highest_vcn = lowest_vcn + sum(length for _, length in runs) - 1
    buf = bytearray(total)
    struct.pack_into("<IIBBHHH", buf, 0, attr_type, total, 1,
                     name_len, name_offset, flags, instance)
    struct.pack_into("<QQHHIQQQ", buf, 16, lowest_vcn, highest_vcn,
                     runlist_offset, 0, 0, allocated, real, real)
    buf[name_offset:name_offset + len(name_bytes)] = name_bytes
    buf[runlist_offset:runlist_offset + len(runlist)] = runlist
    return bytes(buf)


def std_info_value(dos_permissions: int = FILE_ATTR_ARCHIVE) -> bytes:
    buf = bytearray(72)
    struct.pack_into("<QQQQ", buf, 0, FILETIME, FILETIME, FILETIME, FILETIME)
    struct.pack_into("<I", buf, 32, dos_permissions)
    return bytes(buf)


def file_name_value(name: str, parent_record: int, namespace: int = NS_WIN32,
                    dos_flags: int = FILE_ATTR_ARCHIVE, reparse_tag: int = 0,
                    cached_allocated: int = 0, cached_real: int = 0,
                    parent_sequence: int = 1) -> bytes:
    name_bytes = name.encode("utf-16-le")
    buf = bytearray(66 + len(name_bytes))
    parent_ref = parent_record | (parent_sequence << 48)
    struct.pack_into("<Q", buf, 0, parent_ref)
    struct.pack_into("<QQQQ", buf, 8, FILETIME, FILETIME, FILETIME, FILETIME)
    struct.pack_into("<QQII", buf, 40, cached_allocated, cached_real,
                     dos_flags, reparse_tag)
    buf[64] = len(name)
    buf[65] = namespace
    buf[66:] = name_bytes
    return bytes(buf)


def reparse_value(tag: int, payload: bytes = b"") -> bytes:
    buf = bytearray(8 + len(payload))
    struct.pack_into("<IHH", buf, 0, tag, len(payload), 0)
    buf[8:] = payload
    return bytes(buf)


def build_record(record_number: int, attributes: list, *,
                 flags: int = 0x0001, link_count: int = 1,
                 sequence: int = 1, base_record: int = 0,
                 base_sequence: int = 0, usn: int = 0x2A2A) -> bytes:
    """Assemble a 1024-byte FILE record with valid fixup applied.

    flags: 0x1 in-use, 0x2 directory. base_record != 0 => extension record.
    """
    usa_count = RECORD_SIZE // SECTOR_SIZE + 1
    attrs_offset = _align8(USA_OFFSET + usa_count * 2)
    body = b"".join(attributes) + struct.pack("<II", AT_END, 0)
    bytes_used = attrs_offset + len(body)
    assert bytes_used <= RECORD_SIZE, f"record overflow: {bytes_used}"

    buf = bytearray(RECORD_SIZE)
    buf[0:4] = b"FILE"
    struct.pack_into("<HH", buf, 4, USA_OFFSET, usa_count)
    struct.pack_into("<Q", buf, 8, 0)                    # $LogFile LSN
    struct.pack_into("<HHHH", buf, 16, sequence, link_count,
                     attrs_offset, flags)
    struct.pack_into("<II", buf, 24, bytes_used, RECORD_SIZE)
    struct.pack_into("<Q", buf, 32,
                     base_record | (base_sequence << 48))
    struct.pack_into("<HHI", buf, 40, len(attributes), 0, record_number)
    buf[attrs_offset:attrs_offset + len(body)] = body

    # Apply fixup: save sector-tail words into USA, stamp USN over them.
    struct.pack_into("<H", buf, USA_OFFSET, usn)
    for i in range(usa_count - 1):
        tail = (i + 1) * SECTOR_SIZE - 2
        original = struct.unpack_from("<H", buf, tail)[0]
        struct.pack_into("<H", buf, USA_OFFSET + 2 + i * 2, original)
        struct.pack_into("<H", buf, tail, usn)
    return bytes(buf)


# --------------------------------------------------------------------------
# Fixture set
# --------------------------------------------------------------------------

def build_all() -> dict:
    """Return {fixture_name: record_bytes}. See manifest() for expectations."""
    fixtures = {}

    # 1. Normal file: Win32 name + DOS alias, unnamed $DATA + named ADS.
    fixtures["normal_file"] = build_record(100, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "report.pdf", parent_record=5,
            cached_allocated=8192, cached_real=5000)),
        resident_attr(AT_FILE_NAME, file_name_value(
            "REPORT~1.PDF", parent_record=5, namespace=NS_DOS)),
        nonresident_attr(AT_DATA, allocated=8192, real=5000,
                         runs=[(1000, 2)]),
        nonresident_attr(AT_DATA, allocated=4096, real=3000,
                         runs=[(2000, 1)], name="thumb"),
    ])

    # 2. Folder: directory flag, $INDEX_ROOT + $INDEX_ALLOCATION space.
    fixtures["folder"] = build_record(101, [
        resident_attr(AT_STANDARD_INFORMATION,
                      std_info_value(FILE_ATTR_DIRECTORY)),
        resident_attr(AT_FILE_NAME, file_name_value(
            "Documents", parent_record=5, dos_flags=FILE_ATTR_DIRECTORY)),
        resident_attr(AT_INDEX_ROOT, bytes(32), name="$I30"),
        nonresident_attr(AT_INDEX_ALLOCATION, allocated=4096, real=4096,
                         runs=[(3000, 1)], name="$I30"),
    ], flags=0x0001 | 0x0002)

    # 3. Hardlinked file: two Win32 names, different parents, link_count 2.
    #    Allocated must be counted ONCE (16384, not 32768).
    fixtures["hardlinked_file"] = build_record(102, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "movie.mkv", parent_record=101)),
        resident_attr(AT_FILE_NAME, file_name_value(
            "movie-copy.mkv", parent_record=5)),
        nonresident_attr(AT_DATA, allocated=16384, real=15000,
                         runs=[(4000, 4)]),
    ], link_count=2)

    # 4. Resident small file: data inside the record, allocated 0.
    fixtures["resident_file"] = build_record(103, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "note.txt", parent_record=5)),
        resident_attr(AT_DATA, b"hello faisla"),
    ])

    # 5. Non-resident multi-run with a sparse hole and a backwards delta.
    fixtures["multi_run_file"] = build_record(104, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "big.iso", parent_record=5)),
        nonresident_attr(AT_DATA, allocated=40960, real=40000,
                         runs=[(5000, 4), (4500, 3), (None, 2), (9000, 1)],
                         flags=0x8000),  # sparse
    ])

    # 6. Reparse point (symlink): leaf, tag extracted, never followed.
    fixtures["reparse_symlink"] = build_record(105, [
        resident_attr(AT_STANDARD_INFORMATION,
                      std_info_value(FILE_ATTR_REPARSE_POINT)),
        resident_attr(AT_FILE_NAME, file_name_value(
            "link-to-docs", parent_record=5,
            dos_flags=FILE_ATTR_REPARSE_POINT,
            reparse_tag=0xA000000C)),
        resident_attr(AT_REPARSE_POINT, reparse_value(0xA000000C, bytes(20))),
    ])

    # 7. Corrupt fixup: valid record, then one sector tail stomped.
    bad = bytearray(build_record(106, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "victim.bin", parent_record=5)),
        nonresident_attr(AT_DATA, allocated=4096, real=10, runs=[(7000, 1)]),
    ]))
    struct.pack_into("<H", bad, SECTOR_SIZE - 2, 0xDEAD)
    fixtures["corrupt_fixup"] = bytes(bad)

    # 8. Truncated record: first 300 bytes of a valid record only.
    fixtures["truncated"] = fixtures["normal_file"][:300]

    # 9. Deleted record: in-use flag clear.
    fixtures["deleted"] = build_record(107, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_FILE_NAME, file_name_value(
            "gone.txt", parent_record=5)),
        resident_attr(AT_DATA, b"bye"),
    ], flags=0x0000)

    # 10. Extension record + base with $ATTRIBUTE_LIST (merge is Sprint 3;
    #     Sprint 0 only flags both sides).
    fixtures["base_with_attr_list"] = build_record(108, [
        resident_attr(AT_STANDARD_INFORMATION, std_info_value()),
        resident_attr(AT_ATTRIBUTE_LIST, bytes(26)),
        resident_attr(AT_FILE_NAME, file_name_value(
            "many-streams.bin", parent_record=5)),
    ])
    fixtures["extension_record"] = build_record(109, [
        nonresident_attr(AT_DATA, allocated=8192, real=6000,
                         runs=[(8000, 2)], name="extra"),
    ], base_record=108, base_sequence=1)

    # 11. BAAD signature (chkdsk-corrupt) and an all-zero slot.
    baad = bytearray(fixtures["normal_file"])
    baad[0:4] = b"BAAD"
    fixtures["baad_signature"] = bytes(baad)
    fixtures["empty_slot"] = bytes(RECORD_SIZE)

    return fixtures


def manifest() -> dict:
    """Expected parse outcomes, for humans and the test suite."""
    return {
        "normal_file": {"ok": True, "record": 100, "names": 2,
                        "canonical_names": ["report.pdf"],
                        "total_allocated": 12288, "total_logical": 5000},
        "folder": {"ok": True, "record": 101, "is_directory": True,
                   "total_allocated": 4096},
        "hardlinked_file": {"ok": True, "record": 102, "link_count": 2,
                            "canonical_names": ["movie.mkv", "movie-copy.mkv"],
                            "total_allocated": 16384, "total_logical": 15000},
        "resident_file": {"ok": True, "record": 103,
                          "total_allocated": 0, "total_logical": 12},
        "multi_run_file": {"ok": True, "record": 104,
                           "total_allocated": 40960, "total_logical": 40000,
                           "runs": [[5000, 4], [4500, 3], [None, 2], [9000, 1]]},
        "reparse_symlink": {"ok": True, "record": 105,
                            "reparse_tag": 0xA000000C, "total_allocated": 0},
        "corrupt_fixup": {"ok": False, "skip_reason": "fixup_mismatch"},
        "truncated": {"ok": False, "skip_reason": "truncated"},
        "deleted": {"ok": False, "skip_reason": "not_in_use"},
        "base_with_attr_list": {"ok": True, "record": 108,
                                "has_attribute_list": True},
        "extension_record": {"ok": True, "record": 109,
                             "is_extension": True, "base_record": 108,
                             "total_allocated": 8192},
        "baad_signature": {"ok": False, "skip_reason": "bad_signature"},
        "empty_slot": {"ok": False, "skip_reason": "empty"},
    }


def main(argv: list) -> int:
    out_dir = Path(argv[1]) if len(argv) > 1 else Path(__file__).parent / "fixtures"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in build_all().items():
        (out_dir / f"{name}.bin").write_bytes(data)
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(build_all())} fixtures + manifest.json to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
